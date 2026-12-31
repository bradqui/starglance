<script lang="ts">
  // Quarry's page, id mining (decisions 272.3 and 289.1; spaceport product/tools/mining.md, "The
  // Mining tool"): Now and a summary in one card; By ship and bag, with bags in transit or at a
  // station, over By ore and quality, each ore in its colour, over what your lists still need (366.1); and Update contents, always
  // beside them (under them on an upright tablet, a sheet on a phone: decision 293.2). Framed
  // (293.4), the Now card stays and each column scrolls by itself. Rates, screenshots and
  // history are in Settings (MiningSettings).
  import { when } from "../../../lib/tools.svelte";
  import {
    aboardSaid,
    addUp,
    assignSlots,
    auec,
    bagNames,
    bagRows,
    bagsFor,
    freePods,
    bandOf,
    inertShare,
    loadSlots,
    miningCall,
    misfit,
    oreColour,
    ownedTwin,
    percent,
    podKind,
    podShort,
    podSized,
    rateOf,
    roomOf,
    sameBag,
    saveSlots,
    scu,
    shipLines,
    sumCap,
    type MiningState,
  } from "../../../lib/mining";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { didSayAll } from "../../../lib/didsay";
  import { bagName, bandName, isUnknown, whatName } from "../../../lib/toolwords";
  import { placeSaid } from "../../../lib/cargo";
  import { listed, t } from "../../../lib/lang/lang.svelte";
  import { onMount, tick, untrack } from "svelte";
  import { dialog, fold } from "../../../lib/motion";
  import { duration, undoSaid, unsaved, type ToolHostInfo } from "../../../lib/tools.svelte";
  import { pageSize } from "../../../lib/fill.svelte";
  import { edge } from "../../../lib/edge";
  import { phone } from "../../../lib/phone.svelte";
  import { findModels } from "../../../lib/suggest.svelte";
  import PlaceField from "../PlaceField.svelte";
  import OreBar from "./OreBar.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Suggest from "../../settings/Suggest.svelte";
  import Toggle from "../../settings/Toggle.svelte";
  import T from "../../T.svelte";
  import ContentsEditor from "./ContentsEditor.svelte";
  import MiningSettings from "./MiningSettings.svelte";
  import RemoveForm from "./RemoveForm.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import { followWorks } from "../../../lib/refineries.svelte";
  import UexCredit from "../UexCredit.svelte";
  import { hereNow } from "../../../lib/suggest.svelte";
  import OreAsk from "../OreAsk.svelte";
  import SellForm from "./SellForm.svelte";
  import ShipCard from "./ShipCard.svelte";
  import Wanted from "./Wanted.svelte";

  let { state: m, host }: { state: MiningState; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  const writes = $derived(host.writes);
  const framed = $derived(host.framed);
  const mats = $derived(host.materials);
  const running = $derived(host.session.running);
  // The best refinery for each ship's ore, where the player said yes to UEX's lists.
  followWorks("mining", () => host);

  let settings = $state(false);

  // Open: the PC reads what ships are from the game's files, if it hasn't for this version
  // (decision 363.1). What came of it is in the state.
  onMount(() => void fetch("/api/shipfacts", { cache: "no-store" }).catch(() => {}));

  // ---------------------------------------------------------------- summary
  const held = $derived(addUp([...m.ships.map((s) => s.lines), ...m.bags.map((b) => b.lines)]));
  const aboard = $derived(held.reduce((x, l) => x + l.amount, 0));
  const inert = $derived(held.filter((l) => l.kind === "inert").reduce((x, l) => x + l.amount, 0));
  const heldValue = $derived(held.reduce((x, l) => x + (l.kind === "inert" ? 0 : l.amount * (rateOf(m.rates, l.what) ?? 0)), 0));
  const unratedHeld = $derived(held.some((l) => l.kind !== "inert" && rateOf(m.rates, l.what) == null));

  // ---------------------------------------------------------------- ore colours (289.1)
  // Each ore held keeps its slot, remembered by this browser; the page's own state, so a
  // colour never changes while you look.
  let savedSlots = $state(loadSlots());
  const heldOres = $derived(
    [...held, ...(m.session?.lines.map((l) => ({ ...l, kind: "ore" })) ?? [])]
      // (A line Capture Cargo couldn't name has no colour of its own: the agent marks one.)
      .filter((l) => l.kind !== "inert" && !isUnknown(l))
      .map((l) => l.what),
  );
  const slots = $derived(assignSlots(heldOres, savedSlots));
  $effect(() => {
    const s = slots;
    if (JSON.stringify(s) !== JSON.stringify(savedSlots)) {
      saveSlots(s);
      savedSlots = s;
    }
  });

  // ---------------------------------------------------------------- by ore and quality
  let unit = $state<"scu" | "auec">("scu");
  const BANDS = $derived([...mats.bands.map((b) => b.id as string), "na"]);
  const matrix = $derived.by(() => {
    const ores = [...new Set(held.filter((l) => l.kind !== "inert").map((l) => l.what))].sort();
    const cell = (what: string, band: string) =>
      held.filter((l) => l.what === what && l.kind !== "inert" && bandOf(l.quality, mats.bands) === band).reduce((x, l) => x + l.amount, 0);
    // (`line`: one of its lines, for what the agent says of the name.)
    return ores.map((what) => ({ what, line: held.find((l) => l.what === what && l.kind !== "inert") ?? { what }, cells: BANDS.map((b) => cell(what, b)) }));
  });
  const shownBands = $derived(BANDS.filter((_, i) => matrix.some((r) => r.cells[i] > 0.0005)));
  /** Each band's ore, and the band holding the most, highlighted (most ore lands in one). */
  const bandTotals = $derived(BANDS.map((_, i) => matrix.reduce((x, r) => x + r.cells[i], 0)));
  const usefulOre = $derived(bandTotals.reduce((x, y) => x + y, 0));
  const topBand = $derived.by(() => {
    let best = -1;
    for (const b of shownBands) {
      const i = BANDS.indexOf(b);
      if (b !== "na" && (best < 0 || bandTotals[i] > bandTotals[best])) best = i;
    }
    return best >= 0 && matrix.length > 1 ? BANDS[best] : null;
  });
  const valTotal = (amountByOre: (what: string) => number) =>
    unit === "scu" ? scu(matrix.reduce((x, r) => x + amountByOre(r.what), 0)) : auec(matrix.reduce((x, r) => x + amountByOre(r.what) * (rateOf(m.rates, r.what) ?? 0), 0));
  const val = (what: string, amount: number) => {
    if (unit === "scu") return scu(amount);
    const rate = rateOf(m.rates, what);
    return rate != null ? auec(amount * rate) : "–";
  };

  // ---------------------------------------------------------------- the editor's pick
  // Until one is picked: the mining ship you're in, else your first.
  const firstShip = $derived(
    m.ships.find((s) => s.aboard && s.role === "mining") ?? m.ships.find((s) => s.role === "mining") ?? m.ships[0],
  );
  let chosen = $state<{ kind: "ship" | "bag"; id: string } | null>(null);
  const pick = $derived.by(() => {
    const c = chosen;
    if (c && (c.kind === "ship" ? m.ships.some((s) => s.id === c.id) : m.bags.some((b) => b.id === c.id))) return c;
    return firstShip ? { kind: "ship" as const, id: firstShip.id } : null;
  });
  let dirty = $state(false);
  /** Another ship or bag was picked, or the sheet closed, with changes not saved. */
  let blocked = $state(false);

  // ---------------------------------------------------------------- Update contents (293.2)
  // Always there, on the ship or bag picked: the right column, or on an upright tablet the
  // lower half. Without the room (a phone, a small window) it's a full-screen sheet: ships are
  // picked the same way, and the Now card's button opens it on the one picked.
  const onPhone = $derived(phone.on);
  let width = $state(0);
  let leftW = $state(0); // the left column with and without its scrollbar, which goes in the gap
  let leftIn = $state(0);
  const wide = $derived(!onPhone && width >= 900);
  const tall = $derived(framed && !wide && pageSize().h >= 900);
  const docked = $derived(wide || tall);
  /** The sheet is open. */
  let editing = $state(false);
  const open = $derived((docked || editing) && !!pick);
  // A window that loses the room: unsaved changes stay in view, as the sheet.
  let was = false;
  $effect.pre(() => {
    if (docked === was) return;
    was = docked;
    untrack(() => (editing = !docked && dirty));
  });
  // The pick stays until another is made: leaving a ship never moves the panel. Boarding one
  // you mine in does, unless there are changes to save.
  let boarded = "";
  $effect(() => {
    const s = m.ships.find((x) => x.aboard);
    const first = pick;
    untrack(() => {
      if (s && s.id !== boarded) {
        boarded = s.id;
        if ((docked || !editing) && !dirty && s.role === "mining") chosen = { kind: "ship", id: s.id };
      }
      if (!chosen && first) chosen = first;
    });
  });
  /** Capture Cargo as it opens (the Now card's button on a phone). */
  let captureFirst = $state(false);
  let opener: HTMLElement | null = null;
  let topH = $state(0); // its pinned top; the editor pins its buttons under it
  /** The ship to go back to from a bag that's in none. */
  let before: { kind: "ship" | "bag"; id: string } | null = null;
  function openEditor(p: { kind: "ship" | "bag"; id: string }, capture = false) {
    opener = document.activeElement as HTMLElement | null;
    if (pick?.kind === "ship") before = pick;
    chosen = p;
    blocked = false;
    captureFirst = capture;
    editing = true;
  }
  function closeEditor(saved = false) {
    if (dirty && !saved) {
      blocked = true;
      return;
    }
    editing = false;
    captureFirst = false;
    blocked = false;
    // A bag is updated and left: the page behind has a ship picked.
    if (!docked && pickedBag) chosen = pickedBag.in ? { kind: "ship", id: pickedBag.in } : before;
    void tick().then(() => opener?.isConnected && opener.focus({ preventScroll: true }));
  }
  function choose(p: { kind: "ship" | "bag"; id: string }) {
    if (!open) {
      if (p.kind === "ship") chosen = p;
      else openEditor(p);
      return;
    }
    if (pick && pick.kind === p.kind && pick.id === p.id) return;
    if (dirty) {
      blocked = true;
      return;
    }
    blocked = false;
    chosen = p;
  }
  // What it's open on was removed (here or on another device): a sheet closes, and the
  // panel goes back to a ship of yours.
  const missing = $derived(!!chosen && (pick?.kind !== chosen.kind || pick.id !== chosen.id));
  $effect(() => {
    if (!pick || missing) {
      editing = false;
      chosen = null;
      dirty = false;
    }
  });
  /** As a sheet it lives at the end of the document: the page is a size container, and a
   * fixed element inside a container is fixed to it, not the screen. Turning a tablet moves
   * the same panel, so what's typed in it stays. */
  function portal(node: HTMLElement, away: boolean) {
    const home = document.createComment("contents");
    const put = (a: boolean) => {
      if (a && !home.isConnected) {
        node.replaceWith(home);
        document.body.appendChild(node);
      } else if (!a && home.isConnected) home.replaceWith(node);
    };
    put(away);
    return {
      update: put,
      destroy() {
        home.remove();
        node.remove();
      },
    };
  }
  /** A sheet comes and goes as every dialog does. Docked, it's part of the page. */
  const comes = (node: Element) =>
    ((way: { direction: "in" | "out" }) =>
      node.classList.contains("psheet") ? dialog(node, undefined, way) : { duration: 0 }) as () => { duration?: number };

  const pickedShip = $derived(pick?.kind === "ship" ? m.ships.find((s) => s.id === pick.id) : undefined);
  const pickedBag = $derived(pick?.kind === "bag" ? m.bags.find((b) => b.id === pick.id) : undefined);
  // The Now card's ship on a phone: the one picked, or the one the picked bag is in.
  const nowShip = $derived(pickedShip ?? m.ships.find((s) => s.id === pickedBag?.in) ?? firstShip);
  const nowLines = $derived(nowShip ? shipLines(m, nowShip) : []);
  const nowBags = $derived(nowShip ? m.bags.filter((b) => b.in === nowShip.id) : []);
  // A sheet that's saved closes before the new contents arrive, so its editor is gone before it
  // can say there's nothing left to save: closed, there's nothing.
  $effect(() => {
    if (!open && dirty) dirty = false;
  });
  // (`t()` is read here, so what's unsaved is named again when the language changes.)
  $effect(() => {
    if (!dirty) blocked = false;
    unsaved.what = dirty ? t("quarry.contents.update") : null;
    return () => void (unsaved.what = null);
  });

  // ---------------------------------------------------------------- actions
  // What went wrong, kept as what to say: the agent's own words as they came, or the page's.
  let error = $state.raw<Said | null>(null);
  const failed = $derived(error ? error() : "");
  /** A card or a form says what went wrong, or null that nothing did. */
  const fail = (e: Said | null) => void (error = e);
  /** What the last change wrote, each line by its codes where the page has the words. */
  const resultLines = $derived(m.result ? didSayAll(m.result.lines, m.result.lines_told) : []);
  let busy = $state(false);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    error = null;
    try {
      await miningCall(body);
      return true;
    } catch (e) {
      error = sayOf(e);
      return false;
    } finally {
      busy = false;
    }
  }

  // Did you sell ore? The form for it is in the question itself (decision 446.1).
  let soldOpen = $state(false);
  let soldFrom = $state("");
  const soldShips = $derived((m.sold_ore?.ships ?? []).map((id) => m.ships.find((s) => s.id === id)).filter((s) => !!s));
  const soldShip = $derived(soldShips.find((s) => s.id === soldFrom) ?? soldShips[0]);

  // + Ship: one you own that isn't here yet (`shipPick`), or another, typed.
  const owned = $derived(m.owned ?? []);
  let shipPick = $state("");
  const shipOwn = $derived(owned.find((o) => o.id === shipPick));
  function pickShip(id: string) {
    const o = owned.find((x) => x.id === id);
    shipPick = o ? id : "";
    shipType = "";
    shipName = o?.name ?? "";
  }
  let addingShip = $state(false);
  let shipName = $state("");
  let shipType = $state("");
  let shipRole = $state<"mining" | "carrier">("mining");
  let shipRack = $state(4);
  let shipBagType = $state("");
  let shipBags = $state(true);
  // What the game's files say of the ship picked or typed fills in the rest, once: what's
  // changed after that stays.
  const shipRoom = $derived(shipOwn ? (shipOwn.room ?? null) : roomOf(m, shipType));
  const shipKinds = $derived(bagsFor(m, shipRoom, shipBagType));
  const roomKey = $derived(addingShip ? `${shipPick}|${shipRoom ? `${shipRoom.slots}|${shipRoom.bags[0] ?? ""}` : ""}` : "");
  $effect.pre(() => {
    if (!roomKey) return;
    untrack(() => {
      if (!shipRoom) return;
      shipRole = shipRoom.slots ? "mining" : "carrier";
      if (!shipRoom.slots) return;
      shipRack = shipRoom.slots;
      shipBagType = bagsFor(m, shipRoom)[0]?.id ?? "";
      shipBags = true;
    });
  });
  /** With its bags: only a ship whose slots are known came with them. */
  const withBags = $derived(shipRole === "mining" && !!shipRoom?.slots && !!shipBagType && !shipOwn?.bags);
  const twin = $derived(shipOwn ? undefined : ownedTwin(owned, shipType));
  function openShip() {
    const seen = m.seen_ship && !m.ships.some((s) => s.type === m.seen_ship) ? m.seen_ship : "";
    pickShip(owned[0]?.id ?? "");
    if (!owned.length) {
      shipType = seen;
      shipName = seen.split(" ").slice(1).join(" ") || seen;
    }
    shipRole = "mining";
    shipRack = 4;
    shipBagType = m.bag_types[0]?.id ?? "";
    addingShip = true;
  }
  async function saveShip() {
    const ok = await call({
      action: "ship_add",
      ...(shipOwn ? { id: shipOwn.id } : {}),
      name: shipName,
      type: shipType,
      role: shipRole,
      rack: shipRole === "mining" ? shipRack : 0,
      bag_type: shipRole === "mining" && shipBagType ? shipBagType : null,
      with_bags: withBags && shipBags,
    });
    if (ok) addingShip = false;
  }

  // + Bags: type, how many, where.
  let addingBags = $state(false);
  let bagType = $state("");
  let bagCount = $state(4);
  let bagWhere = $state("");
  let bagHow = $state<"attached" | "stowed">("stowed");
  let bagPlace = $state("");
  let newTypeName = $state("");
  let newTypeCap = $state(12);
  const bagKinds = $derived([
    ...m.bag_types,
    ...m.bag_presets.filter((p) => p.id || !m.bag_types.some((k) => sameBag(k, p))).map((p) => ({ ...p, id: p.id ?? `preset:${p.cls ?? p.name}` })),
  ]);
  const typeChoices = $derived([...bagKinds.map((k) => ({ id: k.id, label: podKind(k) })), { id: "new", label: t("quarry.bags.add.type_new") }]);
  /** Said, never refused: the player may know better than the files. */
  const bagMisfit = $derived.by(() => {
    const ship = m.ships.find((s) => s.id === bagWhere);
    return ship?.role === "mining" && bagHow === "attached" ? misfit(bagKinds.find((k) => k.id === bagType), ship.room, ship.name) : "";
  });
  /** Pods of the kind picked that are on no ship: those first, so none is there twice (450.1). */
  const spare = $derived(bagWhere === "station" ? [] : freePods(m.bags, bagKinds.find((k) => k.id === bagType)));
  const spareAt = $derived([...new Set(spare.map((b) => (b.place ? placeSaid(b.place) : t("ledger.unsaid"))))]);
  const useN = $derived(Math.min(spare.length, Math.max(1, bagCount)));
  async function useSpare() {
    if (await call({ action: "bags_move", ids: spare.slice(0, useN).map((b) => b.id), to: bagWhere, how: bagHow })) addingBags = false;
  }
  function openBags(shipId?: string) {
    const ship = m.ships.find((s) => s.id === shipId);
    bagWhere = shipId ?? m.ships[0]?.id ?? "station";
    const free = ship?.role !== "mining" ? 0 : ship.rack == null ? 4 : ship.rack - m.bags.filter((b) => b.in === ship.id && b.how === "attached").length;
    bagHow = ship && free > 0 ? "attached" : "stowed";
    bagCount = ship && free > 0 ? free : 4;
    const its = ship?.bag_type && m.bag_types.some((k) => k.id === ship.bag_type) ? ship.bag_type : ship?.room?.slots ? bagsFor(m, ship.room)[0]?.id : undefined;
    bagType = its ?? typeChoices[0]?.id ?? "new";
    bagPlace = hereNow(true);
    addingBags = true;
  }
  async function saveBags() {
    let tid = bagType;
    if (tid === "new" || tid.startsWith("preset:")) {
      const preset = m.bag_presets.find((p) => `preset:${p.cls ?? p.name}` === tid);
      const name = preset?.name ?? newTypeName;
      const capacity = preset?.capacity ?? newTypeCap;
      busy = true;
      try {
        const r = await miningCall<{ id: string }>({ action: "bag_type", name, capacity });
        tid = r.id;
      } catch (e) {
        error = sayOf(e);
        busy = false;
        return;
      }
      busy = false;
    }
    const station = bagWhere === "station";
    const ok = await call({
      action: "bags_add",
      type: tid,
      count: bagCount,
      ship: station ? null : bagWhere,
      how: station ? "station" : bagHow,
      place: station ? bagPlace : null,
    });
    if (ok) addingBags = false;
  }

  // A picked bag's moves.
  let moveTo = $state("");
  let moveHow = $state<"attached" | "stowed">("stowed");
  let movePlace = $state("");
  let moving = $state(false);
  function openMove() {
    moveTo = m.ships.find((s) => s.id !== pickedBag?.in)?.id ?? m.ships[0]?.id ?? "station";
    moveHow = "stowed";
    movePlace = hereNow(true);
    moving = true;
  }
  async function saveMove() {
    if (!pickedBag) return;
    const station = moveTo === "station";
    const ok = await call({
      action: "bags_move",
      ids: [pickedBag.id],
      to: station ? null : moveTo,
      how: station ? "station" : moveHow,
      place: station ? movePlace : null,
    });
    if (ok) moving = false;
  }

  /** The picked bag is gone (decision 308.1): the panel goes back to its ship, or closes. */
  async function removeBag(b: { id: string; in: string | null }) {
    const was = chosen;
    dirty = false;
    if (b.in) chosen = { kind: "ship", id: b.in }; // first, so the panel never closes between
    if (!(await call({ action: "bags_remove", ids: [b.id] }))) chosen = was;
    else if (!b.in) closeEditor(true);
  }
  /** Where bags out of a ship are, as the page groups them. */
  const LOOSE = ["transit", "station"] as const;
  let removingLoose = $state<(typeof LOOSE)[number] | "">("");
  /** Takes the last change back, where it can be (decision 380.1): said in the result line. */
  const undo = $derived(m.undo && writes ? () => void call({ action: "undo", rev: m.undo!.rev }) : undefined);
  /** What that would take back, by its codes where the agent sends them: the button's title. */
  const undoes = $derived(m.undo ? undoSaid(m.undo) : undefined);

  // Bags not in a ship: in transit, or at a station.
  const loose = $derived(m.bags.filter((b) => b.in == null));
  const transit = $derived(loose.filter((b) => b.how === "transit"));
  const atStation = $derived(loose.filter((b) => b.how !== "transit"));

  // Your pods, by type: "16 × Kite Ore Pod (4 empty) · 4 × Barge Ore Pod (0 empty)".
  const inventory = $derived.by(() => {
    const by = new Map<string, { name: string; n: number; empty: number }>();
    for (const b of m.bags) {
      const kind = by.get(b.type) ?? { name: b.type_name, n: 0, empty: 0 };
      kind.n += 1;
      if (b.fill < 0.0005) kind.empty += 1;
      by.set(b.type, kind);
    }
    return [...by.values()].map((k) => t("quarry.inventory.type", { n: k.n, type: k.name, empty: k.empty })).join(" · ");
  });
</script>

<!-- What a message writes small (its <small>), and the ship's name in the phone's line. -->
{#snippet quiet(words: string)}<small>{words}</small>{/snippet}
{#snippet shipNamed(words: string)}<b class="pname">{words}</b>{/snippet}

{#snippet resultLine()}
  <div class="result" class:said={!!failed || !!m.result} aria-live="polite">
    {#key failed || m.result?.lines.join("\n")}
      {#if failed}
        <p class="warn">{failed}</p>
      {:else if m.result}
        {#each resultLines as l, i (i)}<p>{l()}</p>{/each}
        {#if undo}<button type="button" class="set-btn small" disabled={busy} title={undoes} onclick={undo}>{t("tools.said.undo")}</button>{/if}
      {/if}
    {/key}
  </div>
{/snippet}

{#snippet editorBlock(pick: { kind: "ship" | "bag"; id: string })}
        <!-- Always a line here, so the editor under it never moves when the pick changes. -->
        <div class="ptop" bind:offsetHeight={topH}>
          <div class="pwhat">
          <span class="label">{pickedBag ? t("quarry.contents.bag", { bag: bagName(pickedBag), type: pickedBag.type_name, capacity: pickedBag.capacity, sized: podSized(pickedBag.type_name) ? "yes" : "no" }) : t(writes ? "quarry.contents.update_ship" : "quarry.contents.view_ship", { ship: m.ships.find((s) => s.id === pick.id)?.name ?? "" })}</span>
          {#if pickedShip?.updated}<span class="muted small">{now - pickedShip.updated < 60000 ? t("quarry.contents.saved.now") : t("quarry.contents.saved.ago", { time: duration(now - pickedShip.updated) })}</span>{/if}
          {#if pickedBag && writes}
            {#if moving}
              <select class="set-select" aria-label={t("quarry.move.to")} bind:value={moveTo}>
                {#each m.ships as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
                <option value="station">{t("quarry.move.station")}</option>
              </select>
              {#if moveTo === "station"}
                <span class="place"><PlaceField bare bind:value={movePlace} label={t("quarry.station.which")} /></span>
              {:else if m.ships.find((s) => s.id === moveTo)?.role === "mining"}
                <Seg options={[{ id: "attached", label: t("quarry.how.attached") }, { id: "stowed", label: t("quarry.how.stowed") }]} bind:value={moveHow} label={t("quarry.how.label")} />
              {/if}
              <button type="button" class="set-btn small" onclick={() => (moving = false)}>{t("kit.cancel")}</button>
              <button type="button" class="set-btn small primary" disabled={busy || (moveTo === "station" && !movePlace.trim())} onclick={saveMove}>{t("quarry.move.go")}</button>
            {:else}
              <button type="button" class="set-btn small" onclick={openMove}>{t("quarry.move.open")}</button>
              {#if pickedBag.in}<button type="button" class="set-btn small" disabled={busy} onclick={() => call({ action: "bags_move", ids: [pickedBag.id], to: null, how: "transit" })}>{t("quarry.bag.detach")}</button>{/if}
              <Ask class="set-btn small danger" label={t("quarry.bag.remove.button")} question={t("quarry.bag.remove.ask", { bag: bagName(pickedBag), full: pickedBag.fill > 0.0005 ? "yes" : "no", amount: scu(pickedBag.fill) })} yes={t("quarry.bag.remove.yes")} no={t("quarry.bag.remove.no")} danger onyes={() => removeBag(pickedBag)} />
            {/if}
          {/if}
          </div>
          {#if !docked}<button type="button" class="set-btn pclose" aria-label={t("kit.close")} title={t("kit.close")} onclick={() => closeEditor()}>×</button>{/if}
        </div>
        <ContentsEditor {m} {mats} target={pick} {running} {writes} {slots} bind:dirty blocked={blocked ? t("quarry.contents.blocked") : ""} onpick={choose} capture={captureFirst} onsaved={() => !docked && closeEditor(true)} said={docked ? resultLines : []} onundo={docked && !busy ? undo : undefined} {undoes} {failed} />
{/snippet}

<div class="mining" class:framed bind:clientWidth={width}>
  {#if m.sold_ore && soldShip}
    {@const seen = m.sold_ore}
    <OreAsk {seen} {now} {writes} {busy} say={t("sell.ore.say")} open={soldOpen} onsay={() => (soldOpen = true)} onno={() => void call({ action: "not_sold", id: seen.id })}>
      {#snippet form()}
        {#if soldShips.length > 1}
          <label class="set-field soldfrom"><span>{t("sell.ore.ship")}</span><select class="set-select" value={soldShip.id} onchange={(e) => (soldFrom = e.currentTarget.value)}>{#each soldShips as s (s.id)}<option value={s.id}>{s.name}</option>{/each}</select></label>
        {/if}
        {#key soldShip.id}
          <SellForm ship={soldShip} lines={shipLines(m, soldShip)} {slots} dirty={open && dirty} at={seen.place} onclose={() => (soldOpen = false)} onresult={fail} />
        {/key}
      {/snippet}
    </OreAsk>
  {/if}
  <section class="card panel-frame summary" aria-label={t("quarry.now.title")}>
    <div class="nowrow">
      <span class="label">{t("quarry.now.title")}</span>
      <span class="nowline">{host.session.line}</span>
      {#if host.session.end}
        <button type="button" class="set-btn small" disabled={host.session.busy} onclick={host.session.end}>{t("quarry.now.end")}</button>
      {:else if host.session.start}
        <button type="button" class="set-btn small primary" disabled={host.session.busy} onclick={host.session.start}>{t("quarry.now.start")}</button>
      {/if}
      <button type="button" class="set-btn small gear" aria-haspopup="dialog" aria-label={t("quarry.now.settings.label", { tool: t("tool.mining.name") })} title={t("quarry.now.settings.title")} onclick={() => (settings = true)}>{t("quarry.now.settings.button")}</button>
    </div>
    {#if host.session.endOffer}<p class="set-alert">{t("quarry.now.game_closed")}</p>{/if}
    {#if host.session.error}<p class="set-alert warn">{host.session.error()}</p>{/if}
    {#if onPhone && nowShip}
      <!-- A phone (decision 293.1): the ship picked, big, and the two ways to update it. -->
      <div class="pnow">
        <span class="pbig num"><T id="quarry.fill.of" values={{ have: scu(nowShip.fill), capacity: scu(nowShip.capacity || nowShip.fill) }} small={quiet} /></span>
        <OreBar lines={nowLines} capacity={nowShip.capacity || nowShip.fill} assumed={nowBags.some((b) => !b.entered && b.lines.some((l) => l.basis === "assumed"))} {slots} />
        <span class="muted small"><T id="quarry.now.ship" values={{ name: nowShip.name, bags: nowBags.length, has_inert: nowShip.fill > 0.0005 ? "yes" : "no", inert: percent(inertShare(nowLines)) }} b={shipNamed} /></span>
        {#if m.session}<span class="muted small">{t("quarry.now.mined", { ore: scu(m.session.ore), value: auec(m.session.value) })}</span>{/if}
        {#if nowShip.mined_since_ms >= 60000}<span class="pnudge">{t("quarry.nudge", { time: duration(nowShip.mined_since_ms) })}</span>{/if}
        {#if writes}
          <button type="button" class="set-btn primary pbtn" onclick={() => openEditor({ kind: "ship", id: nowShip.id })}>{t("quarry.contents.update")}</button>
          <button type="button" class="set-btn pbtn" onclick={() => openEditor({ kind: "ship", id: nowShip.id }, true)}>{t("quarry.contents.capture")}</button>
        {/if}
      </div>
    {/if}
    <div class="kpis num" class:phonehide={onPhone && nowShip}>
      <div>
        <span class="label">{t("quarry.kpi.mined.label")}</span>
        {#if m.session}
          <span class="v"><T id="quarry.kpi.scu" values={{ n: scu(m.session.ore) }} small={quiet} /></span><span class="sub">{t("quarry.kpi.mined.sub", { value: auec(m.session.value), has_unrated: m.session.unrated > 0 ? "yes" : "no", unrated: scu(m.session.unrated), has_lost: m.session.lost ? "yes" : "no", lost: scu(m.session.lost ?? 0) })}</span>
        {:else}
          <span class="v muted">–</span><span class="sub">{t("quarry.kpi.mined.none")}</span>
        {/if}
      </div>
      <div><span class="label">{t("quarry.kpi.inert.label")}</span><span class="v">{scu(inert)} <small>{percent(aboard > 0 ? Math.round((inert / aboard) * 100) : 0)}</small></span><span class="sub">{t("quarry.kpi.inert.sub")}</span></div>
      <div><span class="label">{t("quarry.kpi.holding.label")}</span><span class="v"><T id="quarry.kpi.scu" values={{ n: scu(aboard) }} small={quiet} /></span><span class="sub">{t("quarry.kpi.holding.sub", { ships: m.ships.length, bags: m.bags.length })}</span></div>
      <div><span class="label">{t("quarry.kpi.worth.label")}</span><span class="v">≈ {auec(heldValue)}</span><span class="sub">{t("quarry.kpi.worth.sub", { unrated: unratedHeld ? "yes" : "no" })}</span></div>
    </div>
    {#if !docked && !onPhone && writes && nowShip}
      <!-- A small window: no room for the panel, so its ship and its button are here. -->
      <button type="button" class="set-btn primary opened" onclick={() => openEditor({ kind: "ship", id: nowShip.id })}>{t("quarry.contents.update_ship", { ship: nowShip.name })}</button>
    {/if}
  </section>

  <!-- What you have first, then the ore table under it, always: Update contents opens in a
       column beside the two, which only narrow for it. -->
  <div class="split" class:open={open && wide} class:tall={open && tall}>
    <div class="left" bind:offsetWidth={leftW} bind:clientWidth={leftIn} style:--bar="{leftW - leftIn}px">
      <section class="card panel-frame have" aria-label={t("quarry.have.title")}>
        <div class="row">
          <span class="label">{t("quarry.have.title")}</span>
          {#if writes}
            <span class="btns">
              <button type="button" class="set-btn small" onclick={() => openBags()}>{t("quarry.have.add_bags")}</button>
              <button type="button" class="set-btn small" onclick={openShip}>{t("quarry.have.add_ship")}</button>
            </span>
          {/if}
        </div>
        {#if addingShip}
          <div class="form" transition:fold>
            {#if owned.length}
              <div class="set-field full">
                {t("quarry.ship.add.which")}
                <div class="owned" role="radiogroup" aria-label={t("quarry.ship.add.which")}>
                  {#each owned as o (o.id)}
                    <label class:on={shipPick === o.id}><input type="radio" name="own-ship" checked={shipPick === o.id} onchange={() => pickShip(o.id)} /><span>{o.type}{#if o.name !== o.type && !o.type.endsWith(` ${o.name}`)}<span class="muted">{` · ${o.name}`}</span>{/if}</span><small class="muted">{[o.place, aboardSaid(o.aboard, o.aboard_told)].filter(Boolean).join(" · ")}</small></label>
                  {/each}
                  <label class:on={!shipOwn}><input type="radio" name="own-ship" checked={!shipOwn} onchange={() => pickShip("")} /><span>{t("quarry.ship.add.another")}</span></label>
                </div>
              </div>
            {/if}
            {#if !shipOwn}
              <Suggest bind:value={shipType} label={t("quarry.ship.add.type")} placeholder={t("quarry.ship.add.type_example")} find={findModels} />
            {/if}
            <label class="set-field">{t("quarry.ship.add.name")}<input class="set-input" bind:value={shipName} placeholder={t("quarry.ship.add.name_example")} /></label>
            <div class="set-field">{t("quarry.ship.add.role")}<Seg options={[{ id: "mining", label: t("quarry.role.mining") }, { id: "carrier", label: t("quarry.ship.add.carrying") }]} bind:value={shipRole} label={t("quarry.ship.add.role_label")} /></div>
            {#if shipRole === "mining"}
              <label class="set-field">{t("quarry.ship.add.slots")}<input class="set-input num" type="number" min="1" max="12" bind:value={shipRack} /></label>
              <label class="set-field">
                {t("quarry.ship.add.bags")}
                <select class="set-select" bind:value={shipBagType}>
                  <option value="">{t("quarry.ship.add.bags_unset")}</option>
                  {#each shipKinds as k (k.id)}<option value={k.id}>{podKind(k)}</option>{/each}
                </select>
              </label>
              {#if withBags}
                <div class="full"><Toggle label={t("quarry.ship.add.with_bags.label")} hint={t("quarry.ship.add.with_bags.hint", { n: shipRack || 0 })} bind:checked={shipBags} /></div>
              {/if}
            {/if}
            {#if twin}
              <p class="small full twin" aria-live="polite">{t("quarry.ship.add.twin", { has_place: twin.place ? "yes" : "no", place: twin.place ?? "" })} <button type="button" class="set-btn small" onclick={() => pickShip(twin.id)}>{t("quarry.ship.add.twin_use")}</button></p>
            {/if}
            {#if m.seen_ship && !shipOwn}<p class="muted small full">{t("quarry.ship.add.seen", { ship: m.seen_ship })}</p>{/if}
            <span class="btns full">
              <button type="button" class="set-btn" onclick={() => (addingShip = false)}>{t("kit.cancel")}</button>
              <button type="button" class="set-btn primary" disabled={busy || !shipName.trim() || (!shipOwn && !shipType.trim())} onclick={saveShip}>{t("quarry.ship.add.go")}</button>
            </span>
          </div>
        {/if}
        {#if addingBags}
          <div class="form" transition:fold>
            <label class="set-field">
              {t("quarry.bags.add.type")}
              <select class="set-select" bind:value={bagType}>
                {#each typeChoices as c (c.id)}<option value={c.id}>{c.label}</option>{/each}
              </select>
            </label>
            {#if bagType === "new"}
              <label class="set-field">{t("quarry.bags.add.name")}<input class="set-input" bind:value={newTypeName} placeholder={t("quarry.bags.add.name_example")} /></label>
              <label class="set-field">{t("quarry.bags.add.capacity")}<input class="set-input num" type="number" min="1" step="0.5" bind:value={newTypeCap} /></label>
            {/if}
            <label class="set-field">{t("quarry.bags.add.count")}<input class="set-input num" type="number" min="1" max="64" bind:value={bagCount} /></label>
            <label class="set-field">
              {t("quarry.bags.add.where")}
              <select class="set-select" bind:value={bagWhere}>
                {#each m.ships as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
                <option value="station">{t("quarry.bags.add.station")}</option>
              </select>
            </label>
            {#if bagWhere === "station"}
              <PlaceField bind:value={bagPlace} label={t("quarry.station.which")} />
            {:else if m.ships.find((s) => s.id === bagWhere)?.role === "mining"}
              <div class="set-field">{t("quarry.bags.add.how")}<Seg options={[{ id: "attached", label: t("quarry.how.attached") }, { id: "stowed", label: t("quarry.how.stowed") }]} bind:value={bagHow} label={t("quarry.how.label")} /></div>
            {/if}
            {#if spare.length}
              <p class="small full spare" aria-live="polite">{t("quarry.bags.add.have", { n: spare.length, where: listed(spareAt) })} <button type="button" class="set-btn small" disabled={busy} onclick={useSpare}>{t("quarry.bags.add.use", { n: useN })}</button></p>
            {/if}
            {#if bagMisfit}<p class="muted small full" aria-live="polite">{bagMisfit}</p>{/if}
            <span class="btns full">
              <button type="button" class="set-btn" onclick={() => (addingBags = false)}>{t("kit.cancel")}</button>
              <button type="button" class="set-btn primary" disabled={busy || bagCount < 1 || (bagType === "new" && !newTypeName.trim())} onclick={saveBags}>{t("quarry.bags.add.go")}</button>
            </span>
          </div>
        {/if}
        {#if m.bags.length}
          <div class="legendrow">
            <span class="legend">
              <span><i class="sample assumed"></i>{t("quarry.legend.assumed")}</span>
              <span><i class="sample"></i>{t("quarry.legend.entered")}</span>
            </span>
            <span class="muted small">{inventory}</span>
          </div>
        {/if}
        {#if !m.ships.length && !addingShip}
          <p class="muted small">
            {writes ? t("quarry.have.none.writes") : t("quarry.have.none.view")}
          </p>
        {/if}
        <div class="ships">
          {#each m.ships as s (s.id)}
            <ShipCard {m} ship={s} {now} {pick} {writes} refines={host.may("refinery")} {slots} dirty={open && dirty} folds={onPhone} onpick={choose} onupdate={() => (docked ? choose({ kind: "ship", id: s.id }) : openEditor({ kind: "ship", id: s.id }))} onaddbags={(id) => openBags(id)} onresult={fail} />
          {/each}
        </div>
        {#each LOOSE as where (where)}
          {@const group = where === "transit" ? transit : atStation}
          {#if group.length}
            <!-- Bags out of a ship (decision 289.1): where they came from and are, and what's in them. -->
            <div class="loose">
              <div class="row">
                <span class="label">{t(`quarry.loose.${where}`)}</span>
                {#if writes}<button type="button" class="set-btn small" aria-expanded={removingLoose === where} onclick={() => (removingLoose = removingLoose === where ? "" : where)}>{t("quarry.remove.open")}</button>{/if}
              </div>
              {#if removingLoose === where}
                <RemoveForm {m} bags={group} {dirty} onclose={() => (removingLoose = "")} onresult={fail} />
              {/if}
              {#each bagRows(group) as r (r.kind === "one" ? r.bag.id : r.key)}
                {@const list = r.kind === "one" ? [r.bag] : r.bags}
                {@const lines = addUp(list.map((b) => b.lines))}
                {@const first = list[0]}
                <button type="button" class="looseb" class:on={open && pick?.kind === "bag" && list.some((b) => b.id === pick?.id)} onclick={() => choose({ kind: "bag", id: first.id })}>
                  <span class="ln1">
                    <span>{bagNames(list)}{list.length > 1 ? ` ×${list.length}` : ""}</span>
                    <OreBar {lines} capacity={sumCap(list)} assumed={list.some((b) => !b.entered && b.lines.some((l) => l.basis === "assumed"))} {slots} />
                    <span class="num">{t("quarry.bag.figures", { have: scu(list.reduce((x, b) => x + b.fill, 0)), capacity: scu(sumCap(list)), type: podShort(first.type_name), has_inert: lines.length ? "yes" : "no", inert: percent(inertShare(lines)) })}</span>
                  </span>
                  <span class="muted small">
                    {[first.came_from ? t("quarry.loose.from", { ship: first.came_from }) : "", first.how === "transit" ? (first.place ? t("quarry.loose.last_at", { place: first.place }) : "") : first.place ? t("quarry.loose.at", { place: first.place }) : t("quarry.loose.at_station"), first.last_known ? when(first.last_known, now) : ""].filter(Boolean).join(" · ") || t("quarry.loose.unknown")}
                  </span>
                </button>
              {/each}
            </div>
          {/if}
        {/each}

        <!-- Its room is kept so nothing jumps; while the panel's open it's by Save there. -->
        {#if !(open && writes)}{@render resultLine()}{/if}
      </section>

      <section class="card panel-frame ores" aria-label={t("quarry.ores.title")}>
        <div class="row">
          <span class="label">{t("quarry.ores.title")}</span>
          <Seg options={[{ id: "scu", label: t("quarry.unit.scu") }, { id: "auec", label: t("quarry.unit.auec") }]} bind:value={unit} label={t("quarry.ores.show")} />
        </div>
        {#if matrix.length}
          <!-- (It scrolls sideways when it holds more bands than fit, in English too.) -->
          <div class="mx" data-fit="scroll" use:edge>
            <table>
              <thead><tr><th scope="col">{t("quarry.ores.col.ore")}</th>{#each shownBands as b (b)}<th scope="col">{b === "na" ? t("quarry.ores.col.none") : bandName(mats.bands.find((x) => x.id === b) ?? { id: b, label: b })}</th>{/each}<th scope="col">{t("quarry.ores.col.total")}</th></tr></thead>
              <tbody>
                {#each matrix as r (r.what)}
                  <tr>
                    <th scope="row"><i class="sw" style:background={oreColour({ what: r.what, kind: "ore" }, slots)}></i>{whatName(r.line)}</th>
                    {#each shownBands as b (b)}{@const v = r.cells[BANDS.indexOf(b)]}<td class:z={v < 0.0005} class:hi={b === topBand && v >= 0.0005}>{v < 0.0005 ? "·" : val(r.what, v)}</td>{/each}
                    <td class="tot">{val(r.what, r.cells.reduce((x, y) => x + y, 0))}</td>
                  </tr>
                {/each}
                <tr class="inert"><th scope="row"><i class="sw" style:background="var(--text-3)"></i>{t("tools.inert")}</th><td colspan={shownBands.length} class="z">{t("quarry.ores.inert")}</td><td class="tot">{unit === "scu" ? scu(inert) : "–"}</td></tr>
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">{t("quarry.ores.useful")}</th>
                  {#each shownBands as b (b)}{@const i = BANDS.indexOf(b)}<td class:hi={b === topBand}>{valTotal((what) => matrix.find((r) => r.what === what)?.cells[i] ?? 0)}</td>{/each}
                  <td class="tot">{unit === "scu" ? scu(usefulOre) : valTotal((what) => matrix.find((r) => r.what === what)?.cells.reduce((x, y) => x + y, 0) ?? 0)}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        {:else}
          <p class="muted small">{t("quarry.ores.none")}</p>
        {/if}
      </section>

      <Wanted {host} />
    </div>

    {#if open && pick}
      <section
        class="edpanel"
        class:card={docked}
        class:panel-frame={docked}
        class:psheet={!docked}
        style:--ptop="{topH}px"
        role={docked ? undefined : "dialog"}
        aria-modal={docked ? undefined : "true"}
        aria-label={t("quarry.contents.update")}
        transition:comes
        use:portal={!docked}
      >
        {@render editorBlock(pick)}
      </section>
    {/if}
  </div>
  <!-- The best refinery for a ship's ore is worked out from what players report to UEX. -->
  {#if lists.state?.uex.on}<UexCredit id="refinery.best.credit" />{/if}
</div>

<!-- Outside the page's own box: it's a size container, which would hold a fixed dialog. -->
{#if settings}<MiningSettings {m} {mats} {now} {writes} history={host.session.history} onClose={() => (settings = false)} />{/if}

<style>
  .soldfrom {
    max-width: 260px;
  }
  .mining {
    display: flex;
    flex-direction: column;
    gap: 12px;
    container-type: inline-size;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px 12px;
    flex-wrap: wrap;
  }
  .btns {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  .warn {
    color: var(--warn);
  }
  .kpis {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
  }
  @container (max-width: 640px) {
    .kpis {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  .kpis > div {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .v {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.3rem;
  }
  .v small {
    font-size: 0.75rem;
    color: var(--text-3);
    font-weight: 400;
  }
  .sub {
    font-size: 0.76rem;
    color: var(--text-3);
  }
  .split {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
    align-items: start;
  }
  /* What you have, stacked, and Update contents beside it, 60 to 40. */
  .split.open {
    grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  }
  /* An upright tablet: Update contents is the lower half. */
  .framed > .split.tall {
    grid-template-rows: minmax(0, 1fr) minmax(0, 1fr);
  }
  .split.tall > .edpanel.card {
    grid-area: 2 / 1;
  }
  .left {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }
  /* Framed (decision 293.4): the page is the screen's height, the Now card stays, and what
     you have and Update contents each scroll by themselves. The left one's scrollbar has its
     room kept, in the gap beside it, so the cards line up with the Now card's edge. */
  .framed {
    flex: 1;
    min-height: 0;
  }
  .framed > .summary {
    flex: none;
  }
  .framed > .split {
    flex: 1;
    min-height: 0;
    grid-template-rows: minmax(0, 1fr);
    align-items: stretch;
  }
  .framed .left {
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: thin;
    scrollbar-gutter: stable;
    margin-right: calc(-1 * var(--bar, 0px));
  }
  .framed .left > :global(*) {
    flex: none;
  }
  .mx {
    overflow-x: auto;
  }
  .mx:global([data-more]) {
    mask-image: linear-gradient(90deg, #000 calc(100% - 28px), transparent);
  }
  table {
    border-collapse: collapse;
    width: 100%;
    font-size: 0.84rem;
    font-variant-numeric: tabular-nums;
  }
  th,
  td {
    padding: 5px 8px;
    border-bottom: 1px solid var(--line);
    text-align: right;
    white-space: nowrap;
  }
  thead th {
    font-size: 0.66rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
    font-weight: 600;
  }
  thead th:first-child,
  tbody th {
    text-align: left;
  }
  tbody th {
    font-weight: 500;
  }
  td.z {
    color: var(--text-3);
  }
  td.tot {
    font-weight: 600;
  }
  tr.inert td.z {
    text-align: left;
    font-style: italic;
  }
  /* The words beside Inert take a second line before they push Total out of sight on a phone, in
     another language on any screen (decision 343.1). */
  :global(:is(html.phone, :root:not([lang="en"]))) tr.inert td.z {
    white-space: normal;
  }
  :global(html.phone) :is(th, td) {
    padding-inline: 4px;
  }
  :global(html.phone) thead th {
    letter-spacing: 0.02em;
  }
  /* The band holding the most ore (decision 289.1). */
  td.hi {
    background: var(--accent-dim);
    color: var(--accent);
    font-weight: 600;
  }
  tfoot th,
  tfoot td {
    border-bottom: 0;
    border-top: 1px solid var(--line-2);
    font-weight: 600;
  }
  tfoot th {
    text-align: left;
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 8px 10px;
    padding: 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
  }
  .form .full {
    grid-column: 1 / -1;
  }
  .owned {
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    max-height: 15rem;
    overflow-y: auto;
  }
  .owned label {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    font-size: 0.86rem;
    color: var(--text);
  }
  .owned label + label {
    border-top: 1px solid var(--line);
  }
  .owned label.on {
    background: var(--accent-dim);
  }
  .owned input {
    margin: 0;
    flex: none;
    accent-color: var(--accent);
  }
  .owned small {
    text-align: right;
    max-width: 50%;
    overflow-wrap: anywhere;
  }
  .owned label > span {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  @media (pointer: coarse) {
    .owned label {
      min-height: 44px;
    }
  }
  .twin {
    margin: 0;
  }
  .ships {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  /* A phone (decision 293.1). */
  .pnow {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .pbig {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 2rem;
    line-height: 1.1;
  }
  .pbig small {
    font-size: 0.9rem;
    color: var(--text-3);
    font-weight: 400;
  }
  .pname {
    color: var(--text);
    font-weight: 600;
  }
  .pnudge {
    font-size: 0.84rem;
    color: var(--warn);
    border: 1px solid var(--warn-dim);
    background: var(--warn-dim);
    border-radius: var(--radius-sm);
    padding: 4px 8px;
  }
  .pbtn {
    width: 100%;
    min-height: 48px;
    justify-content: center;
  }
  .opened {
    align-self: flex-start;
  }
  .kpis.phonehide {
    display: none;
  }
  /* Update contents (decision 293.2). */
  .edpanel {
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow-y: auto;
  }
  /* The right column: it stays in view while what you have scrolls beside it. */
  .edpanel.card {
    --clear: calc(76px + var(--safe-top)); /* the top bar's room */
    grid-area: 1 / 2;
    position: sticky;
    top: var(--clear);
    max-height: calc(100dvh / var(--z, 1) - var(--clear) - var(--safe-bottom) - 12px);
    box-sizing: border-box;
    padding-block: 0;
  }
  .framed .edpanel.card {
    position: static;
    max-height: none;
  }
  /* It's over the whole page, so it steps aside for Settings, which its "?" opens (502.1), and keeps
     what's typed in it. */
  :global(html.in-settings) .edpanel.psheet {
    visibility: hidden;
  }
  .edpanel.psheet {
    position: fixed;
    inset: 0;
    z-index: 60;
    background: var(--bg);
    overscroll-behavior: contain;
    padding: 0 max(12px, calc(50% - 360px));
  }
  .ptop {
    flex: none;
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 0 4px;
  }
  .psheet .ptop {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--bg);
    padding-top: max(8px, env(safe-area-inset-top));
  }
  /* What's picked and a bag's moves; they wrap, and × stays in the corner. */
  .pwhat {
    flex: 1;
    min-width: 0;
    min-height: 32px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
  }
  .pwhat > .label {
    flex: 1 1 8em;
    min-width: 0;
  }
  /* Another language's longest word ("AKTUALISIEREN") is wider than the label can be squeezed
     to: it keeps that word's room, and what's beside it takes the next line. */
  :global(:root:not([lang="en"])) .pwhat > .label {
    min-width: min-content;
  }
  .ptop .place {
    width: 15em;
  }
  .pclose {
    min-width: 32px;
    min-height: 32px;
    padding: 0;
    font-size: 1.2rem;
    line-height: 1;
    justify-content: center;
  }
  @media (pointer: coarse) {
    .pclose {
      min-width: 44px;
    }
    .pclose,
    .pwhat {
      min-height: 44px;
    }
  }
  .loose {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .looseb {
    all: unset;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 4px 6px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    font-size: 0.82rem;
    transition: background-color var(--quick);
  }
  @media (hover: hover) {
    .looseb:hover {
      background: var(--bg-2);
    }
  }
  .looseb .ln1 {
    display: grid;
    grid-template-columns: minmax(5.5em, 9em) minmax(40px, 1fr) auto;
    gap: 10px;
    align-items: center;
  }
  @media (pointer: coarse) {
    .looseb {
      min-height: 44px;
    }
  }
  @container (max-width: 520px) {
    .looseb .ln1 {
      grid-template-columns: minmax(0, 1fr) auto;
      row-gap: 4px;
    }
    .looseb .ln1 > :global(.bar) {
      grid-column: 1 / -1;
      grid-row: 2;
    }
  }
  /* Now and the summary in one card (decision 289.1). */
  .summary {
    gap: 10px;
  }
  .nowrow {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
  }
  /* Always at the end, whatever's beside it. */
  .gear {
    margin-left: auto;
  }
  .nowline {
    flex: 1 1 18em;
    color: var(--text-2);
    font-size: 0.86rem;
  }
  .sw {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
    margin-right: 7px;
    vertical-align: 0;
  }
  .legendrow {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 4px 12px;
    align-items: center;
  }
  .legend {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    font-size: 0.76rem;
    color: var(--text-2);
  }
  .legend > span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .sample {
    position: relative;
    display: inline-block;
    width: 22px;
    height: 9px;
    border-radius: 2px;
    background: var(--text-2);
    overflow: hidden;
  }
  .sample.assumed::after {
    content: "";
    position: absolute;
    inset: 0;
    background: repeating-linear-gradient(135deg, transparent 0 3px, var(--panel) 3px 5px);
    opacity: 0.75;
  }
  .looseb.on {
    background: var(--accent-dim);
    outline: 1px solid var(--accent);
  }
  .looseb:focus-visible {
    outline: 2px solid var(--accent);
  }
  .result {
    min-height: 1.6em;
    border-left: 3px solid transparent;
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    padding: 6px 10px;
    font-size: 0.84rem;
  }
  .result.said {
    border-left-color: var(--good);
    background: var(--bg-2);
  }
  .result p {
    margin: 0;
    animation: appear var(--quick) var(--come);
  }
</style>
