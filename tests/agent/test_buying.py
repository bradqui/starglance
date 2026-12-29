"""What Game.log says you bought and sold. The lines have the real shape (5.0 LIVE); the shops,
things, prices and ids in them are made up."""

import pytest
from starglance.buying import (
    BOXES_MS,
    MAX_WAITING,
    ORE_SENT_MS,
    ORE_YES_MS,
    SHELF_MS,
    Bought,
    OreSold,
    Sold,
    Till,
    parse,
)

TS = "<2026-12-01T20:14:05.120Z> [Notice] "
END = " [Team_CoreGameplayFeatures][Shops][UI]"
ME = "200000000001"
COOLER, COLA, ROVER, ALLOY = (f"{x * 8}-0000-4000-8000-000000000001" for x in "abcd")
T = 1_000_000


def kiosk(item=COOLER, cls="COOL_Example_S01", n=1, price=4200, at="7", shop="31"):
    return (
        f"{TS}<CEntityComponentShopUIProvider::SendShopBuyRequest> Sending SShopBuyRequest - "
        f"playerId[{ME}] shopId[{shop}] shopName[SCShop_Example] kioskId[{at}] "
        f"client_price[{price}.000000] itemClassGUID[{item}] itemName[{cls}] quantity[{n}]{END}"
    )


def answered(result="Success", at="7", shop="31", type_="Buying"):
    return (
        f"{TS}<CEntityComponentShopUIProvider::RmShopFlowResponse> Received ShopFlowResponse - "
        f"playerId[{ME}] shopId[{shop}] shopName[SCShop_Example] kioskId[{at}] "
        f"kioskState[BuyRequestProcessing] result[{result}] type[{type_}]{END}"
    )


def shelf(item=COLA, cls="Drink_example_01_a", price=6, at="0"):
    return (
        f"{TS}<CEntityComponentShoppingProvider::SendStandardItemBuyRequest> Sending "
        f"SShopBuyRequest - playerId[{ME}] shopId[32] shopName[SCShop_Example_2] kioskId[{at}] "
        f"client_price[{price}.000000] itemClassGUID[{item}] itemName[{cls}] quantity[1] "
        f"currencyType[UEC]{END}"
    )


def shelf_answered(result="Success"):
    return (
        f"{TS}<CEntityComponentShoppingProvider::RmShopFlowResponse> Shop Flow Response - "
        f"playerId[{ME}] result[{result}]{END}"
    )


def commodity(much="1000.000000 cSCU", price=8200, shop="33"):
    return (
        f"{TS}<CEntityComponentCommodityUIProvider::SendCommodityBuyRequest> Sending "
        f"SShopCommodityBuyRequest - playerId[{ME}] shopId[{shop}] shopName[SCShop_Example_3] "
        f"kioskId[9] price[{price}.000000] shopPricePerCentiSCU[8.200000] resourceGUID[{ALLOY}] "
        f"autoLoading[0] quantity[{much}] Cargo Box Data: boxSize[1.000000] | unitAmount[10]{END}"
    )


def boxes(shop="33"):
    return (
        f"{TS}<CEntityComponentCommodityUIProvider::AddPlayerCommodityItem> AddingCommodityBox - "
        f"playerId[{ME}] shopId[{shop}] shopName[SCShop_Example_3] commodityName[] "
        f"Cargo Box Data:  [boxSize[1] | unitAmount[10]]{END}"
    )


STOCK = (
    f"{TS}<CEntityComponentCommodityUIProvider::LoadShopInventoryData::<lambda_1>::operator ()> "
    f"AddingCommodityBox - playerId[{ME}] shopId[33] shopName[SCShop_Example_3] "
    f"commodityName[ResourceType.Example] Available Box Sizes: 1{END}"
)
SELL = (
    f"{TS}<CEntityComponentCommodityUIProvider::SendCommoditySellRequest> Sending "
    f"SShopCommoditySellRequest - playerId[{ME}] shopId[33] shopName[SCShop_Example_3] kioskId[9] "
    f"amount[9100.000000] resourceGUID[{ALLOY.upper()}] autoLoading[0] quantity[1] "
    f"transactionMode[Entities] Cargo Box Data:{END}"
)


def at_console(what: str) -> str:
    said = f"Shopping Kiosk Context Component {what}"
    return f"{TS}<CShoppingKioskContextComponent::{what}> {said}{END}"


ORE_SALE = (
    at_console("FlashCallback_OnSellToRefineryPressed"),
    at_console("OnConfirmPopupReturned"),
    f"{TS}<CEntityComponentMiningShopUIProvider::OnRefineryRequest> Sending SShopRefineryRequest "
    f"- playerId[{ME}] shopId[34] shopName[SCShop_Example_4] kioskId[3] request[] "
    f"currencyType[UEC]{END}",
)
"""Raw ore sold to a refinery: the button, the game's question answered, and the request."""


def sold(item=COOLER, n=1, price=341, at="7", shop="31"):
    """An item sold at a kiosk; ``answered(type_="Selling")`` is its answer."""
    said = kiosk(item, n=n, price=price, at=at, shop=shop)
    return said.replace("ShopBuyRequest", "ShopSellRequest")


def came(*said: tuple[str, int]) -> list:
    """What comes of lines, each with how long after the first it was written."""
    till, out = Till(), []
    for text, ms in said:
        line = parse(text)
        assert line is not None, text
        if (x := till.take(line, T + ms)) is not None:
            out.append(x)
    return out


def test_a_kiosk_says_what_was_bought_and_that_it_went_through():
    assert came((kiosk(n=6, price=42), 0), (answered(), 440)) == [
        Bought(T, COOLER, "COOL_Example_S01", 6, "count", 42, True)
    ]


def test_a_kiosk_may_take_its_time():
    assert len(came((kiosk(), 0), (answered(), 37_100))) == 1


def test_nothing_is_bought_without_a_yes():
    assert came((kiosk(), 0)) == []
    assert came((answered(), 0)) == []
    assert came((kiosk(), 0), (answered("InsufficientFunds"), 400)) == []
    # A refusal settles it: another yes isn't for this one.
    assert came((kiosk(), 0), (answered("Failed"), 400), (answered(), 800)) == []


def test_a_kiosks_answer_is_for_that_kiosk():
    first, second = kiosk(COOLER, at="7"), kiosk(COLA, at="8")
    assert [x.item for x in came((first, 0), (second, 100), (answered(at="8"), 500))] == [COLA]
    assert came((kiosk(shop="31"), 0), (answered(shop="99"), 500)) == []


def test_two_at_one_kiosk_are_answered_in_their_order():
    both = came((kiosk(COOLER), 0), (kiosk(COLA), 100), (answered(), 500), (answered(), 600))
    assert [(x.item, x.t) for x in both] == [(COOLER, T), (COLA, T + 100)]


def test_an_answer_about_something_else_is_no_answer():
    assert parse(answered(type_="Renting")) is None
    # At one kiosk a sale's answer settles no purchase, nor the other way round.
    assert came((kiosk(), 0), (answered(type_="Selling"), 400)) == []
    assert came((sold(), 0), (answered(), 400)) == []


def test_off_a_shelf_the_answer_names_nothing():
    assert came((shelf(), 0), (shelf_answered(), 250)) == [
        Bought(T, COLA, "Drink_example_01_a", 1, "count", 6, True)
    ]


def test_a_ship_dealer_answers_the_same_way():
    bought = came((shelf(ROVER, "EXMP_Rover_Variant", 61500, at="12"), 0), (shelf_answered(), 790))
    assert [(x.item, x.cls, x.paid) for x in bought] == [(ROVER, "EXMP_Rover_Variant", 61500)]


def test_off_a_shelf_the_oldest_is_answered_first():
    said = (shelf(COLA), 0), (shelf(ROVER), 100), (shelf_answered("Failed"), 300)
    assert [x.item for x in came(*said, (shelf_answered(), 400))] == [ROVER]


def test_one_off_a_shelf_doesnt_wait_for_ever():
    late = SHELF_MS + 1
    assert came((shelf(), 0), (shelf_answered(), late)) == []
    # So one that never got its answer isn't taken for the next.
    after = came((shelf(COLA), 0), (shelf(ROVER), late), (shelf_answered(), late + 300))
    assert [x.item for x in after] == [ROVER]


def test_the_two_sorts_of_answer_are_never_mixed():
    assert came((kiosk(), 0), (shelf_answered(), 300)) == []
    assert came((shelf(), 0), (answered(shop="32", at="0"), 300)) == []


def test_a_commodity_is_worked_out_from_the_boxes_that_came():
    assert came((commodity(), 0), (boxes(), 1260)) == [Bought(T, ALLOY, "", 10, "SCU", 8200, False)]


def test_a_commoditys_boxes_come_soon_and_from_that_shop():
    assert came((commodity(), 0), (boxes(), BOXES_MS + 1)) == []
    assert came((commodity(shop="33"), 0), (boxes(shop="34"), 1000)) == []
    assert came((boxes(), 0)) == []
    assert len(came((commodity(), 0), (boxes(), 900), (boxes(), 950))) == 1


@pytest.mark.parametrize(
    ("much", "scu"), [("100.000000 cSCU", 1), ("12.500000 cSCU", 0.125), ("4.000000 SCU", 4)]
)
def test_how_much_of_a_commodity(much, scu):
    assert came((commodity(much), 0), (boxes(), 900))[0].n == scu


def test_a_sale_is_only_that_you_asked():
    assert came((SELL, 0)) == [Sold(T, ALLOY, 9100)]


def test_an_item_sold_is_confirmed():
    yes = answered(type_="Selling")
    assert came((sold(), 0), (yes, 800)) == [Sold(T, COOLER, 341, n=1)]
    assert came((sold(n=3), 0), (yes, 800))[0].n == 3
    assert came((sold(), 0)) == [], "nothing without the kiosk's yes"
    assert came((sold(), 0), (answered("Failed", type_="Selling"), 800), (yes, 900)) == []
    assert came((sold(at="7"), 0), (answered(at="8", type_="Selling"), 800)) == []


def test_sold_bought_and_sold_again_at_one_kiosk():
    yes = answered(type_="Selling")
    lines = (sold(), 0), (yes, 800), (kiosk(), 60_000), (answered(), 60_700)
    all_of_it = came(*lines, (sold(price=340), 113_000), (yes, 113_900))
    assert [(type(x), x.t) for x in all_of_it] == [
        (Sold, T),
        (Bought, T + 60_000),
        (Sold, T + 113_000),
    ]


def test_the_stock_list_isnt_a_purchase():
    assert parse(STOCK) is None


@pytest.mark.parametrize(
    "line",
    [
        kiosk(item="not-an-id"),
        kiosk(item="00000000-0000-0000-0000-000000000000"),
        kiosk(n=0),
        kiosk(price="nan").replace("nan.000000", "nan"),
        kiosk(price="-5"),
        kiosk().replace(f" itemClassGUID[{COOLER}]", ""),
        commodity("10 crates"),
        commodity(""),
        "",
    ],
)
def test_a_line_that_cant_be_read_is_left_out(line):
    assert parse(line) is None


def test_what_somebody_writes_isnt_a_shops_line():
    said = f'{TS}<UpdateNotificationItem> Notification "{kiosk()[len(TS) :]}" [7], Action: Next'
    assert parse(said) is None


def test_the_account_number_is_never_read():
    for text in (
        kiosk(),
        answered(),
        shelf(),
        shelf_answered(),
        commodity(),
        boxes(),
        SELL,
        sold(),
        *ORE_SALE,
    ):
        assert ME not in repr(parse(text))


def test_raw_ore_sold_is_three_lines_and_says_nothing_of_what_it_was():
    pressed, yes, sent = ORE_SALE
    assert came((pressed, 0), (yes, 14_000), (sent, 14_100)) == [OreSold(T + 14_100)]
    for other in (
        [(sent, 0)],  # an order to refine it may be this line alone
        [(yes, 0), (sent, 100)],
        [(pressed, 0), (sent, 100)],
        [(pressed, 0), (yes, ORE_YES_MS + 1), (sent, ORE_YES_MS + 100)],
        [(pressed, 0), (yes, 5_000), (sent, 5_001 + ORE_SENT_MS)],
        [(pressed, 0), (yes, 5_000), (yes, 6_000), (sent, 6_100)],
    ):
        assert came(*other) == []
    till = Till()
    till.take(parse(pressed), T)
    till.new_log()
    assert not till.take(parse(yes), T + 1) and not till.take(parse(sent), T + 2)
    assert not came((kiosk(), 0), (pressed, 1), (yes, 2)), "it answers nothing else"


def test_a_new_log_ends_the_wait():
    till = Till()
    till.take(parse(kiosk()), T)
    till.new_log()
    assert till.take(parse(answered()), T + 400) is None


def test_what_waits_has_an_end():
    till = Till()
    for i in range(MAX_WAITING + 5):
        till.take(parse(kiosk()), T + i)
    got = [till.take(parse(answered()), T + 1000) for _ in range(MAX_WAITING + 5)]
    assert [x.t for x in got if x] == [T + i for i in range(5, MAX_WAITING + 5)]
