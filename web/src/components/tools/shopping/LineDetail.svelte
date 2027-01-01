<script lang="ts">
  // One line of a list: how many, what you got for it, and where to get it (decision
  // 290.2). Every change applies at once; the result line has Undo.
  import { untrack } from "svelte";
  import { finderItem, picked, priced, type FinderItem, type Way } from "../../../lib/finder.svelte";
  import { shelfSaid } from "../../../lib/commodity";
  import { justBought, type Purchase } from "../../../lib/justbought";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import { MATERIALS } from "../../../lib/sections";
  import { lootPicks, lootPlaceSaid, lootSites } from "../../../lib/loot";
  import { craftTime } from "../../../lib/recipes";
  import { addBlueprint, forShips, canCraft, changeShopping, much, parsePrice, shopping, lineName, type Line, type Material } from "../../../lib/shopping.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { pickTool } from "../../../lib/tools.svelte";
  import PlaceField from "../PlaceField.svelte";
  import Best from "../finder/Best.svelte";
  import ItemPicture from "../ItemPicture.svelte";
  import ItemText from "../ItemText.svelte";
  import PartStats from "../PartStats.svelte";
  import SectionTile from "../SectionTile.svelte";
  import Amount from "./Amount.svelte";
  import JustBought from "./JustBought.svelte";
  import Shops from "./Shops.svelte";
  import Yours from "./Yours.svelte";

  let {
    line,
    list,
    materials,
    printed,
    onown,
    purchases,
    renew,
    now,
    here,
    prefs,
    writes,
    back,
    where,
    onpick,
    onclose,
  }: {
    line: Line;
    /** The list it's on. */
    list: string;
    /** The blueprint it wants is on that list too. */
    printed: boolean;
    /** You have that blueprint, by the game's id; null: that can't be said from here. */
    onown: ((id: string) => void) | null;
    /** The list's, for one that's crafted. */
    materials: Material[];
    /** What the game's log says you bought. */
    purchases: Purchase[];
    /** Its recipe is another in the version that's installed now. */
    renew: boolean;
    /** A material was picked, to see how to get it. */
    onpick: (id: string) => void;
    now: number; here: string | null; prefs: Prefs; writes: boolean; back: boolean; where: string;
    onclose: () => void;
  } = $props();

  // The list is asked for again after every change, anyone's: only another line, or another
  // number left, starts these over, never what's being typed.
  const lineId = $derived(line.id);
  const left = $derived(line.left);
  const itemId = $derived(line.item ?? null);

  let found = $state.raw<FinderItem | null>(null);
  /** What the Market has on it: never another line's, while this one's is looked up. */
  const item = $derived(found && found.id === itemId ? { ...found, offers: priced(found.offers, line.unit === "SCU") } : null);
  $effect(() => {
    void where;
    const id = itemId;
    if (!id) {
      found = null;
      return;
    }
    const stop = new AbortController();
    finderItem(id, stop.signal).then(
      (i) => (found = i),
      (e: Error) => {
        if (e.name !== "AbortError") found = null;
      },
    );
    return () => stop.abort();
  });

  // Got it: how many, where they are, what each cost. Filled in afresh for each line.
  let n = $state(1);
  let place = $state("");
  let paid = $state("");
  $effect(() => {
    void lineId;
    n = Math.max(1, left);
    untrack(() => {
      place = here ?? "";
      paid = "";
    });
  });
  const cost = $derived(parsePrice(paid));
  const badCost = $derived(Number.isNaN(cost));
  // Bought or looted just now, and entered: is it the same one? (407.2)
  let asking = $state<number | null>(null);
  let again: () => void = got;
  $effect(() => {
    void lineId;
    asking = null;
  });
  function sure(then: () => void) {
    if (justBought(purchases, line.id, now)) {
      again = then;
      asking = n;
    } else then();
  }
  const another = () => void changeShopping({ action: "got", need: line.id, amount: n, place });
  async function got() {
    if (badCost && !looting) return;
    await changeShopping({ action: "got", need: line.id, amount: n, place, ...(cost !== null && !looting ? { price: cost } : {}) });
  }

  const WAYS: Way[] = ["buy", "rent"];
  /** By the piece here, and by the SCU elsewhere: its prices say which. */
  const commodity = $derived(line.section === MATERIALS);
  // Looting it (decision 369.3): where the game's files say, or a place of the player's own. A
  // place's sites can be picked by name (379.2). What a line keeps is the text (`kept`,
  // `place`), which stays as it is in every language; `name` and `label` are what's shown.
  const looting = $derived(line.how?.t === "loot");
  const places = $derived(lootSites(item?.loot).map((at) => ({ ...at, groups: lootPicks(at) })));
  const known = $derived(places.flatMap((at) => [at.kept, ...at.groups.flatMap((g) => g.picks.map((p) => p.place))]));
  const picks = $derived(looting ? (line.how?.place ?? "") : "");
  /** The place of the player's own that's kept: only another one starts the field over, not the
   * item being looked up again. */
  const own = $derived(known.includes(picks) ? "" : picks);
  let spot = $state("");
  $effect(() => {
    void lineId;
    spot = own;
  });
  const lootAt = (at: string) => changeShopping({ action: "way", need: line.id, way: "loot", ...(at.trim() ? { place: at } : {}) });
  /** Its materials, each with how the list gets it. */
  const takes = $derived(
    (line.craft?.of ?? []).map((of) => ({ ...of, m: materials.find((m) => m.unit === of.unit && m.what.toLowerCase() === of.what.toLowerCase()) })),
  );
  const ready = $derived(canCraft(line, materials));
  const crafted = () => changeShopping({ action: "crafted", need: line.id, amount: n, place });
  function wayOf(m: Material): string {
    if (!m.left) return t("req.status.have");
    if (m.met) return t("req.takes.so_far", { met: much(m.met, "count"), amount: much(m.amount, m.unit) });
    if (m.how?.t === "mine") return m.how.place ? t("req.takes.mine_at", { place: m.how.place }) : t("req.takes.mine");
    if (m.offer) return t("req.takes.buy_at", { where: [...new Set([m.offer.shop, m.offer.place])].join(", ") });
    return t("req.takes.find");
  }
  /** How many of what's left the counted materials are enough for, as the line under Crafted says it. */
  const enough = $derived(!ready ? "none" : ready < line.left ? "some" : ready === 1 ? "one" : "all");
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("req.back") : t("kit.close")}</button>
</div>
{#snippet words()}
  <p class="sub">{shelfSaid(line.section, line.category, line.form)}</p>
  <h2 class="display">{lineName(line)}</h2>
  {#if line.ships}<p class="sub">{forShips(line)}</p>{/if}
{/snippet}
<!-- A picture needs what the price lists know of it (its id and its maker): without that, the tile. -->
{#if item}
  <ItemPicture {item} {prefs}>{@render words()}</ItemPicture>
{:else}
  <header>
    <SectionTile section={line.section} big />
    <div>{@render words()}</div>
  </header>
{/if}
<ItemText name={line.what} id={line.ref} ship={line.kind === "ship"} />
{#if item?.stats}
  <p class="sub">{t("item.stat.size", { size: String(item.stats.size) })}</p>
  <PartStats stats={item.stats} />
{/if}

<div class="want">
  <span class="big num" class:met={!line.left}>{line.met} / {line.amount}</span>
  {#if writes}
    <Amount label={t("req.amount.want")} value={line.amount} onchange={(amount) => changeShopping({ action: "amount", need: line.id, amount })} />
  {/if}
</div>

{#if item?.offers.length && line.left && !line.craft && line.how?.t !== "loot"}<Best offers={item.offers} each={commodity} patch={lists.state?.patch} {now} />{/if}

<JustBought need={line.id} unit={line.unit} rows={purchases} {now} {writes} />

{#if line.craft && line.left}
  <section>
    <h3><span class="chip waychip craft">{t("req.way.craft")}</span><span class="sub">{t("req.craft.each", { time: craftTime(line.craft.s) })}</span></h3>
    {#if line.blueprint}
      <div class="print">
        <span class="sub">{printed ? t("req.print.listed") : t("req.print.missing")}</span>
        {#if writes && !printed}<button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => addBlueprint(line.blueprint!, list)}>{t("req.print.add")}</button>{/if}
        {#if onown}<button type="button" class="set-btn small" onclick={() => onown(line.blueprint!)}>{t("req.print.own")}</button>{/if}
      </div>
    {/if}
    {#if renew}
      <p class="set-alert warn">
        {t("req.renew.note")}
        {#if writes}<button type="button" class="set-btn small" onclick={() => changeShopping({ action: "way", need: line.id, way: "craft" })}>{t("req.renew.use")}</button>{/if}
      </p>
    {/if}
    <ul>
      {#each takes as of (of.unit + of.what)}
        <li>
          <button type="button" class="pickway" disabled={!of.m} onclick={() => of.m && onpick(of.m.id)}>
            <span class="at"><b>{of.what}</b>{#if of.m}<span class="sub">{wayOf(of.m)}</span>{/if}</span>
            <span class="cost"><span class="price num">{much(of.n * line.left, of.unit)}</span>{#if line.left > 1}<span class="sub num">{t("req.takes.each", { amount: much(of.n, of.unit) })}</span>{/if}</span>
          </button>
        </li>
      {/each}
    </ul>
    {#if line.craft.choice}<p class="sub">{t("req.craft.choice")}</p>{/if}
    {#if writes}
      <div class="form">
        <span class="set-field"><span>{t("req.form.how_many")}</span><Amount label={t("req.form.crafted")} max={line.left} bind:value={n} /></span>
        <PlaceField bind:value={place} label={t("req.form.where_they")} placeholder={t("req.form.optional")} />
        <button type="button" class="set-btn primary" disabled={shopping.busy} onclick={crafted}>{t("req.craft.button")}</button>
      </div>
      <p class="sub after">{t("req.craft.after", { have: enough, n: String(ready), button: t("req.craft.button") })}</p>
      <button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => sure(another)}>{t("req.got.another")}</button>
      <JustBought question need={line.id} unit={line.unit} rows={purchases} {now} {writes} bind:asking onmore={() => again()} />
    {/if}
  </section>
{:else if writes && line.left}
  <section>
    <h3>{t("req.got.title")}</h3>
    <div class="form">
      <span class="set-field"><span>{t("req.form.how_many")}</span><Amount label={t("req.form.got")} bind:value={n} /></span>
      <PlaceField bind:value={place} label={t("req.form.where_they")} placeholder={t("req.form.optional")} />
      {#if !looting}<label class="set-field"><span>{t("req.form.paid_each")}</span><input class="set-input num" inputmode="numeric" placeholder={t("req.form.optional")} bind:value={paid} /></label>{/if}
      <button type="button" class="set-btn primary" disabled={shopping.busy || (badCost && !looting)} onclick={() => sure(got)}>{t("req.got.it")}</button>
    </div>
    {#if badCost && !looting}<p class="set-alert warn">{t("req.wrong.paid")}</p>{/if}
    <JustBought question need={line.id} unit={line.unit} rows={purchases} {now} {writes} bind:asking onmore={() => again()} />
  </section>
{/if}

<Yours {line} {purchases} {now} {writes} />

{#if item}
  <section>
    <h3>{t("req.how.get_it")}</h3>
    {#if item.craft}
      <button type="button" class="pickway" aria-pressed={!!line.craft} disabled={!writes} onclick={() => !line.craft && changeShopping({ action: "way", need: line.id, way: "craft" })}>
        <span class="at"><b>{t("req.how.craft")}</b><span class="sub">{t("req.how.craft_note")}</span></span>
        <span class="chip waychip craft">{t("req.way.craft")}</span>
      </button>
    {/if}
    {#if item.offers.length}
      <button type="button" class="pickway" aria-pressed={!line.how} disabled={!writes} onclick={() => line.how && changeShopping({ action: "way", need: line.id })}>
        <span class="at"><b>{t("req.how.any_shop")}</b><span class="sub">{t("req.how.any_shop_note")}</span></span>
      </button>
    {/if}
    {#if item.loot || looting}
      <h4><span class="chip waychip loot">{t("req.way.loot")}</span>{#if item.loot?.rarity}<span class="sub">{item.loot.rarity}</span>{/if}</h4>
      {#each places as at (at.id)}
        <button type="button" class="pickway" aria-pressed={picks === at.kept} disabled={!writes} onclick={() => lootAt(at.kept)}>
          <span class="at"><b>{at.name}</b><span class="sub">{at.count > 1 ? t("req.loot.any_of", { n: String(at.count) }) : t("req.loot.here")}</span></span>
        </button>
        {#if at.groups.some((g) => g.picks.length)}
          <details class="pickone" open={at.groups.some((g) => g.picks.some((p) => p.place === picks))}>
            <summary>{at.many ? t("req.loot.pick_body") : t("req.loot.pick_one")}</summary>
            {#each at.groups as g (g.on)}
              {#if g.on}<p class="sub">{g.on}</p>{/if}
              {#each g.picks as p (p.place)}
                <button type="button" class="pickway" aria-pressed={picks === p.place} disabled={!writes} onclick={() => lootAt(p.place)}>
                  <span class="at"><b>{p.label}</b></span>
                </button>
              {/each}
            {/each}
          </details>
        {/if}
      {/each}
      <button type="button" class="pickway" aria-pressed={looting && !line.how?.place} disabled={!writes} onclick={() => lootAt("")}>
        <span class="at"><b>{t("req.loot.anywhere_pick")}</b>{#if !places.length}<span class="sub">{t("req.loot.many")}</span>{/if}</span>
      </button>
      {#if own}
        <button type="button" class="pickway" aria-pressed="true" disabled={!writes}><span class="at"><b>{lootPlaceSaid(picks)}</b><span class="sub">{t("req.loot.own")}</span></span></button>
      {/if}
      {#if writes}
        <form class="form spot" onsubmit={(e) => (e.preventDefault(), lootAt(spot))}>
          <PlaceField bind:value={spot} label={t("req.loot.spot.label")} placeholder={t("req.loot.spot.example")} />
          <button type="submit" class="set-btn" disabled={shopping.busy || !spot.trim() || (looting && spot.trim() === line.how?.place)}>{t("req.loot.spot.button")}</button>
        </form>
      {/if}
    {/if}
    {#each WAYS as way (way)}
      {#if item.offers.some((o) => o.way === way)}
        <h4><span class="chip waychip {way}">{t(`req.way.${way}`)}</span>{#if way === "rent"}<span class="sub">{t("req.rent.per_day")}</span>{/if}</h4>
        <Shops key={line.id} offers={item.offers} each={commodity} {way} picked={line.how?.t === way ? line.how.at : undefined} {now} disabled={!writes} onpick={(o) => changeShopping({ action: "way", need: line.id, way, shop: o.at })} />
      {/if}
    {/each}
  </section>
{:else if line.how?.shop}
  <section>
    <h3>{t("req.where.title")}</h3>
    <p class="sub">{t("req.where.picked", { shop: line.how.shop, place: line.how.place ?? "", tool: t("tool.finder.name") })}</p>
  </section>
{/if}

<div class="foot">
  {#if line.item}
    <button
      type="button"
      class="set-btn small"
      onclick={() => {
        picked.id = line.item ?? null;
        pickTool("finder");
      }}>{t("req.see.market", { tool: t("tool.finder.name") })}</button
    >
  {/if}
  {#if writes}<button type="button" class="set-btn small danger" onclick={() => changeShopping({ action: "remove", need: line.id })}>{t("req.remove")}</button>{/if}
</div>

<style>
  .top {
    margin-bottom: 10px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 0 0 12px;
  }
  header > div {
    min-width: 0;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  h3 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0 0 6px;
    font-size: 0.92rem;
  }
  h4 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 12px 0 0;
  }
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .sub {
    margin: 0;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .want {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 14px;
    padding-bottom: 12px;
  }
  .big {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .big.met {
    color: var(--good);
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
    align-items: end;
    gap: 8px 10px;
  }
  .pickone {
    margin-left: 8px;
    padding-left: 10px;
    border-left: 1px solid var(--line);
  }
  .pickone summary {
    padding: 6px 0;
    color: var(--text-2);
    font-size: 0.82rem;
    cursor: pointer;
  }
  .pickone p {
    margin: 6px 0 2px;
  }
  @media (pointer: coarse) {
    .pickone summary {
      min-height: 44px;
      box-sizing: border-box;
      padding: 12px 0;
    }
  }
  .spot {
    margin-top: 10px;
  }
  /* On a phone the field's hint is longer than half the row in another language: the field takes
     the row, and its button the next (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"])) .spot {
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  }
  /* A row of its own: "Mark as crafted" is wider than a field in some languages. (The amount's
     own − and + are inside its field.) */
  .form > .set-btn {
    grid-column: 1 / -1;
    justify-self: start;
    justify-content: center;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .foot {
    justify-content: space-between;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
  ul {
    list-style: none;
    margin: 0 0 8px;
    padding: 0;
  }
  .print {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    margin: 0 0 8px;
  }
  .after {
    margin: 8px 0;
  }
</style>
