<script lang="ts">
  // The Mining page (decisions 272.3 and 289.1; spaceport product/tools/mining.md, "The
  // Mining tool"): Now and a summary in one card, By ship and bag over By ore and quality, each ore in its colour, Update contents as a
  // panel you open and close (decision 293.2: a column beside them, or a full-screen sheet), bags
  // in transit or at a station, Capture Cargo's screenshots, and your rates.
  import { when } from "../../../lib/tools.svelte";
  import {
    addUp,
    assignSlots,
    auec,
    bagNames,
    bagRows,
    bandOf,
    inertShare,
    loadSlots,
    miningCall,
    oreColour,
    saveSlots,
    scu,
    shipLines,
    sumCap,
    type MiningState,
  } from "../../../lib/mining";
  import { tick } from "svelte";
  import { dialog, ease, fold } from "../../../lib/motion";
  import { duration } from "../../../lib/tools.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import OreBar from "./OreBar.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Toggle from "../../settings/Toggle.svelte";
  import ContentsEditor from "./ContentsEditor.svelte";
  import ShipCard from "./ShipCard.svelte";

  let {
    m,
    now,
    running,
    writes,
    nowLine,
    endOffer = false,
    onstart,
    onend,
    sessionBusy = false,
    sessionError = "",
  }: {
    m: MiningState;
    now: number;
    running: boolean;
    writes: boolean;
    /** The session in a line ("Mining · Aaron Halo · 2h 14m · Prospector"), or why there's
     * none: the Tools view's Now, folded into the summary (decision 289.1). */
    nowLine: string;
    /** The game closed with a session running: say it can be ended. */
    endOffer?: boolean;
    /** Start or end the session, where this page may (decision 271.4); absent: it can't. */
    onstart?: () => void;
    onend?: () => void;
    sessionBusy?: boolean;
    sessionError?: string;
  } = $props();

  // ---------------------------------------------------------------- summary
  const held = $derived(addUp([...m.ships.map((s) => s.lines), ...m.bags.map((b) => b.lines)]));
  const aboard = $derived(held.reduce((x, l) => x + l.amount, 0));
  const inert = $derived(held.filter((l) => l.kind === "inert").reduce((x, l) => x + l.amount, 0));
  const heldValue = $derived(held.reduce((x, l) => x + (l.kind === "inert" ? 0 : l.amount * (m.rates[l.what] ?? 0)), 0));
  const unratedHeld = $derived(held.some((l) => l.kind !== "inert" && m.rates[l.what] == null));

  // ---------------------------------------------------------------- ore colours (289.1)
  // Each ore held keeps its slot, remembered by this browser; the page's own state, so a
  // colour never changes while you look.
  let savedSlots = $state(loadSlots());
  const heldOres = $derived(
    [...held, ...(m.session?.lines.map((l) => ({ ...l, kind: "ore" })) ?? [])]
      .filter((l) => l.kind !== "inert" && !l.what.startsWith("Unknown ore"))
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
  const BANDS = $derived([...m.bands.map((b) => b.id as string), "na"]);
  const matrix = $derived.by(() => {
    const ores = [...new Set(held.filter((l) => l.kind !== "inert").map((l) => l.what))].sort();
    const cell = (what: string, band: string) =>
      held.filter((l) => l.what === what && l.kind !== "inert" && bandOf(l.quality, m.bands) === band).reduce((x, l) => x + l.amount, 0);
    return ores.map((what) => ({ what, cells: BANDS.map((b) => cell(what, b)) }));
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
    unit === "scu" ? scu(matrix.reduce((x, r) => x + amountByOre(r.what), 0)) : auec(matrix.reduce((x, r) => x + amountByOre(r.what) * (m.rates[r.what] ?? 0), 0));
  const val = (what: string, amount: number) => (unit === "scu" ? scu(amount) : m.rates[what] != null ? auec(amount * m.rates[what]) : "–");

  // ---------------------------------------------------------------- the editor's pick
  const firstShip = $derived(m.ships.find((s) => s.aboard) ?? m.ships.find((s) => s.role === "mining") ?? m.ships[0]);
  let chosen = $state<{ kind: "ship" | "bag"; id: string } | null>(null);
  const pick = $derived.by(() => {
    const c = chosen;
    if (c && (c.kind === "ship" ? m.ships.some((s) => s.id === c.id) : m.bags.some((b) => b.id === c.id))) return c;
    return firstShip ? { kind: "ship" as const, id: firstShip.id } : null;
  });
  let dirty = $state(false);
  let blocked = $state("");

  // ---------------------------------------------------------------- Update contents (293.2)
  // One panel, opened and closed the same way everywhere. With room for two columns it's the
  // right one, and what you have narrows beside it; without (a phone, a tablet upright, a
  // narrow window) it's a full-screen sheet.
  const onPhone = $derived(phone.on);
  let width = $state(0);
  const wide = $derived(!onPhone && width >= 900);
  let editing = $state(false);
  const open = $derived(editing && !!pick);
  /** Capture Cargo as it opens (the Now card's button on a phone). */
  let captureFirst = $state(false);
  let opener: HTMLElement | null = null;
  let topH = $state(0); // its pinned top; the editor pins its buttons under it
  function openEditor(p: { kind: "ship" | "bag"; id: string }, capture = false) {
    opener = document.activeElement as HTMLElement | null;
    chosen = p;
    blocked = "";
    captureFirst = capture;
    editing = true;
  }
  function closeEditor(saved = false) {
    if (dirty && !saved) {
      blocked = "Save or undo these changes first.";
      return;
    }
    editing = false;
    captureFirst = false;
    blocked = "";
    void tick().then(() => opener?.isConnected && opener.focus({ preventScroll: true }));
  }
  function choose(p: { kind: "ship" | "bag"; id: string }) {
    if (!open) return openEditor(p);
    if (pick && pick.kind === p.kind && pick.id === p.id) return;
    if (dirty) {
      blocked = "Save or undo these changes first.";
      return;
    }
    blocked = "";
    chosen = p;
  }
  /** A ship's Update contents button: opens the panel on it, and closes it again. */
  function toggleShip(id: string) {
    const on = pick?.kind === "ship" ? pick.id : m.bags.find((b) => b.id === pick?.id)?.in;
    if (open && on === id) closeEditor();
    else choose({ kind: "ship", id });
  }
  $effect(() => {
    if (!pick) editing = false;
  });
  /** As a sheet it lives at the end of the document: the page is a size container, and a
   * fixed element inside a container is fixed to it, not the screen. Turning a tablet moves
   * the same panel, so what's typed in it stays. */
  function portal(node: HTMLElement, away: boolean) {
    const home = document.createComment("Update contents");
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
  /** A sheet comes and goes as every dialog does. The column rises into the room
   * made for it, and is just gone. */
  const comes = (node: Element) =>
    ((way: { direction: "in" | "out" }) =>
      wide ? (way.direction === "in" ? ease(node) : { duration: 0 }) : dialog(node, undefined, way)) as () => { duration?: number };

  // The Now card's ship: the one you're in, else your first mining ship.
  const nowShip = $derived(m.ships.find((s) => s.aboard) ?? m.ships.find((s) => s.role === "mining") ?? m.ships[0]);
  const nowLines = $derived(nowShip ? shipLines(m, nowShip) : []);
  const nowBags = $derived(nowShip ? m.bags.filter((b) => b.in === nowShip.id) : []);
  $effect(() => {
    if (!dirty) blocked = "";
  });
  const pickedBag = $derived(pick?.kind === "bag" ? m.bags.find((b) => b.id === pick.id) : undefined);

  // ---------------------------------------------------------------- actions
  let error = $state("");
  let busy = $state(false);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    error = "";
    try {
      await miningCall(body);
      return true;
    } catch (e) {
      error = (e as Error).message;
      return false;
    } finally {
      busy = false;
    }
  }

  // + Ship
  let addingShip = $state(false);
  let shipName = $state("");
  let shipType = $state("");
  let shipRole = $state<"mining" | "carrier">("mining");
  let shipRack = $state(4);
  let shipBagType = $state("");
  function openShip() {
    const seen = m.seen_ship && !m.ships.some((s) => s.type === m.seen_ship) ? m.seen_ship : "";
    shipType = seen;
    shipName = seen.split(" ").slice(1).join(" ") || seen;
    shipRole = "mining";
    shipRack = 4;
    shipBagType = m.bag_types[0]?.id ?? "";
    addingShip = true;
  }
  async function saveShip() {
    const ok = await call({
      action: "ship_add",
      name: shipName,
      type: shipType,
      role: shipRole,
      rack: shipRole === "mining" ? shipRack : 0,
      bag_type: shipRole === "mining" && shipBagType ? shipBagType : null,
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
  const typeChoices = $derived([
    ...m.bag_types.map((t) => ({ id: t.id, label: `${t.name} · ${t.capacity} SCU` })),
    ...m.bag_presets
      .filter((p) => !m.bag_types.some((t) => t.name === p.name))
      .map((p) => ({ id: `preset:${p.name}`, label: `${p.name} · ${p.capacity} SCU` })),
    { id: "new", label: "Another type…" },
  ]);
  function openBags(shipId?: string) {
    const ship = m.ships.find((s) => s.id === shipId);
    bagWhere = shipId ?? m.ships[0]?.id ?? "station";
    const free = !ship ? 0 : ship.rack == null ? (ship.role === "mining" ? 4 : 0) : ship.rack - m.bags.filter((b) => b.in === ship.id && b.how === "attached").length;
    bagHow = ship && free > 0 ? "attached" : "stowed";
    bagCount = ship && free > 0 ? free : 4;
    bagType = (ship?.bag_type && m.bag_types.some((t) => t.id === ship.bag_type) ? ship.bag_type : typeChoices[0]?.id) ?? "new";
    bagPlace = "";
    addingBags = true;
  }
  async function saveBags() {
    let tid = bagType;
    if (tid === "new" || tid.startsWith("preset:")) {
      const preset = m.bag_presets.find((p) => `preset:${p.name}` === tid);
      const name = preset?.name ?? newTypeName;
      const capacity = preset?.capacity ?? newTypeCap;
      busy = true;
      try {
        const r = (await miningCall({ action: "bag_type", name, capacity })) as { result: { id: string } };
        tid = r.result.id;
      } catch (e) {
        error = (e as Error).message;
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
    movePlace = "";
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

  // Bags not in a ship: in transit, or at a station.
  const loose = $derived(m.bags.filter((b) => b.in == null));
  const transit = $derived(loose.filter((b) => b.how === "transit"));
  const atStation = $derived(loose.filter((b) => b.how !== "transit"));

  // Your bags, by type: "16 MOLE bags (4 empty) · 4 Prospector bags (0 empty)".
  const inventory = $derived.by(() => {
    const by = new Map<string, { n: number; empty: number }>();
    for (const b of m.bags) {
      const t = by.get(b.type_name) ?? { n: 0, empty: 0 };
      t.n += 1;
      if (b.fill < 0.0005) t.empty += 1;
      by.set(b.type_name, t);
    }
    return [...by].map(([name, t]) => `${t.n} ${name}${t.n === 1 ? "" : "s"} (${t.empty} empty)`).join(" · ");
  });

  // Rates: the ores you have or mined, and any with a rate.
  let extra = $state<string[]>([]);
  const rateOres = $derived(
    [
      ...new Set([
        ...held.filter((l) => l.kind !== "inert").map((l) => l.what),
        ...Object.keys(m.rates),
        ...(m.session?.lines.map((l) => l.what) ?? []),
        ...extra,
      ]),
    ].sort(),
  );
  let rateDraft = $state<Record<string, string>>({});
  async function saveRate(what: string) {
    const raw = (rateDraft[what] ?? "").trim();
    const rate = raw === "" ? null : Number(raw.replace(/[, ]/g, ""));
    if (rate != null && !Number.isFinite(rate)) {
      error = `${what}: a rate in aUEC per SCU.`;
      return;
    }
    if (await call({ action: "rate", what, rate })) {
      const { [what]: _, ...rest } = rateDraft;
      rateDraft = rest;
    }
  }
  let newRateOre = $state("");
</script>

{#snippet resultLine()}
  <div class="result" class:said={!!error || !!m.result} aria-live="polite">
    {#key error || m.result?.lines.join("\n")}
      {#if error}
        <p class="warn">{error}</p>
      {:else if m.result}
        {#each m.result.lines as l, i (i)}<p>{l}</p>{/each}
      {/if}
    {/key}
  </div>
{/snippet}

{#snippet editorBlock(pick: { kind: "ship" | "bag"; id: string })}
        <!-- Always a line here, so the editor under it never moves when the pick changes. -->
        <div class="ptop" bind:offsetHeight={topH}>
          <div class="pwhat">
          <span class="label">{pickedBag ? `${pickedBag.name} · ${pickedBag.type_name}, ${scu(pickedBag.capacity)} SCU` : `${writes ? "Update contents" : "Contents"} · ${m.ships.find((s) => s.id === pick.id)?.name ?? ""}`}</span>
          {#if pickedBag && writes}
            {#if moving}
              <select class="set-select" aria-label="Move to" bind:value={moveTo}>
                {#each m.ships as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
                <option value="station">A station</option>
              </select>
              {#if moveTo === "station"}
                <input class="set-input place" aria-label="Which station" placeholder="ARC-L1" bind:value={movePlace} />
              {:else if m.ships.find((s) => s.id === moveTo)?.role === "mining"}
                <Seg options={[{ id: "attached", label: "On the rack" }, { id: "stowed", label: "Stowed" }]} bind:value={moveHow} label="How" />
              {/if}
              <button type="button" class="set-btn small" onclick={() => (moving = false)}>Cancel</button>
              <button type="button" class="set-btn small primary" disabled={busy || (moveTo === "station" && !movePlace.trim())} onclick={saveMove}>Move</button>
            {:else}
              <button type="button" class="set-btn small" onclick={openMove}>Move…</button>
              {#if pickedBag.in}<button type="button" class="set-btn small" disabled={busy} onclick={() => call({ action: "bags_move", ids: [pickedBag.id], to: null, how: "transit" })}>Detach</button>{/if}
              {#if pickedBag.fill < 0.0005}
                <Ask class="set-btn small danger" label="Remove" question="Remove {pickedBag.name}?" yes="Remove it" no="Keep it" danger onyes={() => call({ action: "bag_remove", id: pickedBag.id })} />
              {/if}
            {/if}
          {/if}
          </div>
          <button type="button" class="set-btn pclose" aria-label="Close" title="Close" onclick={() => closeEditor()}>×</button>
        </div>
        <ContentsEditor {m} target={pick} {running} {writes} {slots} bind:dirty {blocked} onpick={choose} capture={captureFirst} onsaved={() => !wide && closeEditor(true)} said={wide ? (m.result?.lines ?? []) : []} failed={error} />
{/snippet}

<div class="mining" bind:clientWidth={width}>
  <section class="card panel-frame summary" aria-label="Now">
    <div class="nowrow">
      <span class="label">Now</span>
      <span class="nowline">{nowLine}</span>
      {#if onend}
        <button type="button" class="set-btn small" disabled={sessionBusy} onclick={onend}>End session</button>
      {:else if onstart}
        <button type="button" class="set-btn small primary" disabled={sessionBusy} onclick={onstart}>Start a session</button>
      {/if}
    </div>
    {#if endOffer}<p class="set-alert">The game closed. End the session if you're done; it carries on if you go back in.</p>{/if}
    {#if sessionError}<p class="set-alert warn">{sessionError}</p>{/if}
    {#if onPhone && nowShip}
      <!-- A phone (decision 293.1): the ship you're in, big, and the two ways to update it. -->
      <div class="pnow">
        <span class="pbig num">{scu(nowShip.fill)}<small> / {scu(nowShip.capacity || nowShip.fill)} SCU</small></span>
        <OreBar lines={nowLines} capacity={nowShip.capacity || nowShip.fill} assumed={nowBags.some((b) => !b.entered && b.lines.some((l) => l.basis === "assumed"))} {slots} />
        <span class="muted small">{nowShip.name}{nowBags.length ? ` · ${nowBags.length} bag${nowBags.length === 1 ? "" : "s"}` : ""}{nowShip.fill > 0.0005 ? ` · inert ${inertShare(nowLines)}%` : ""}{m.session ? ` · mined ${scu(m.session.ore)} SCU ≈ ${auec(m.session.value)}` : ""}</span>
        {#if nowShip.mined_since_ms >= 60000}<span class="pnudge">You've mined for {duration(nowShip.mined_since_ms)} since your last update.</span>{/if}
        {#if writes}
          <button type="button" class="set-btn primary pbtn" onclick={() => openEditor({ kind: "ship", id: nowShip.id })}>Update contents</button>
          <button type="button" class="set-btn pbtn" onclick={() => openEditor({ kind: "ship", id: nowShip.id }, true)}>Capture Cargo</button>
        {/if}
      </div>
    {/if}
    <div class="kpis num" class:phonehide={onPhone && nowShip}>
      <div>
        <span class="label">Mined this session</span>
        {#if m.session}
          <span class="v">{scu(m.session.ore)} <small>SCU</small></span><span class="sub">useful ore · ≈ {auec(m.session.value)} aUEC{m.session.unrated > 0 ? `, ${scu(m.session.unrated)} SCU unrated` : ""}</span>
        {:else}
          <span class="v muted">–</span><span class="sub">No session running</span>
        {/if}
      </div>
      <div><span class="label">Inert</span><span class="v">{scu(inert)} <small>{aboard > 0 ? Math.round((inert / aboard) * 100) : 0}%</small></span><span class="sub">of what's aboard, no value</span></div>
      <div><span class="label">Holding now</span><span class="v">{scu(aboard)} <small>SCU</small></span><span class="sub">{m.ships.length} ship{m.ships.length === 1 ? "" : "s"}, {m.bags.length} bag{m.bags.length === 1 ? "" : "s"}</span></div>
      <div><span class="label">Worth now</span><span class="v">≈ {auec(heldValue)}</span><span class="sub">aUEC at your rates{unratedHeld ? ", some unrated" : ""} · an estimate</span></div>
    </div>
  </section>

  <!-- What you have first, then the ore table under it, always: Update contents opens in a
       column beside the two, which only narrow for it. -->
  <div class="split" class:open={open && wide}>
    <section class="card panel-frame have" aria-label="By ship and bag">
      <div class="row">
        <span class="label">By ship and bag</span>
        {#if writes}
          <span class="btns">
            <button type="button" class="set-btn small" onclick={() => openBags()}>+ Bags</button>
            <button type="button" class="set-btn small" onclick={openShip}>+ Ship</button>
          </span>
        {/if}
      </div>
      {#if addingShip}
        <div class="form" transition:fold>
          <label class="set-field">The game's name for it<input class="set-input" bind:value={shipType} placeholder="MISC Prospector" /></label>
          <label class="set-field">Your name for it<input class="set-input" bind:value={shipName} placeholder="Prospector" /></label>
          <div class="set-field">For<Seg options={[{ id: "mining", label: "Mining" }, { id: "carrier", label: "Carrying bags" }]} bind:value={shipRole} label="What it's for" /></div>
          {#if shipRole === "mining"}
            <label class="set-field">Bag slots<input class="set-input num" type="number" min="1" max="12" bind:value={shipRack} /></label>
            <label class="set-field">
              Bags it takes
              <select class="set-select" bind:value={shipBagType}>
                <option value="">Not set</option>
                {#each m.bag_types as t (t.id)}<option value={t.id}>{t.name} · {t.capacity} SCU</option>{/each}
              </select>
            </label>
          {/if}
          <p class="muted small full">{m.seen_ship ? `The game calls the ship you're in “${m.seen_ship}”. ` : ""}The game's name lets Starglance know when you're in it.</p>
          <span class="btns full">
            <button type="button" class="set-btn" onclick={() => (addingShip = false)}>Cancel</button>
            <button type="button" class="set-btn primary" disabled={busy || !shipName.trim() || !shipType.trim()} onclick={saveShip}>Add ship</button>
          </span>
        </div>
      {/if}
      {#if addingBags}
        <div class="form" transition:fold>
          <label class="set-field">
            Type
            <select class="set-select" bind:value={bagType}>
              {#each typeChoices as t (t.id)}<option value={t.id}>{t.label}</option>{/each}
            </select>
          </label>
          {#if bagType === "new"}
            <label class="set-field">Its name<input class="set-input" bind:value={newTypeName} placeholder="MOLE bag" /></label>
            <label class="set-field">Capacity, SCU<input class="set-input num" type="number" min="1" step="0.5" bind:value={newTypeCap} /></label>
          {/if}
          <label class="set-field">How many<input class="set-input num" type="number" min="1" max="64" bind:value={bagCount} /></label>
          <label class="set-field">
            Where
            <select class="set-select" bind:value={bagWhere}>
              {#each m.ships as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
              <option value="station">At a station</option>
            </select>
          </label>
          {#if bagWhere === "station"}
            <label class="set-field">Which station<input class="set-input" bind:value={bagPlace} placeholder="ARC-L1" /></label>
          {:else if m.ships.find((s) => s.id === bagWhere)?.role === "mining"}
            <div class="set-field">On the ship<Seg options={[{ id: "attached", label: "On the rack" }, { id: "stowed", label: "Stowed" }]} bind:value={bagHow} label="How" /></div>
          {/if}
          <p class="muted small full">Bags you already have that are full: add them, then Update contents of each bag. They're ore you had, not mined.</p>
          <span class="btns full">
            <button type="button" class="set-btn" onclick={() => (addingBags = false)}>Cancel</button>
            <button type="button" class="set-btn primary" disabled={busy || bagCount < 1 || (bagType === "new" && !newTypeName.trim())} onclick={saveBags}>Add bags</button>
          </span>
        </div>
      {/if}
      {#if m.bags.length}
        <div class="legendrow">
          <span class="legend">
            <span><i class="sample assumed"></i>split by capacity, assumed</span>
            <span><i class="sample"></i>entered</span>
          </span>
          <span class="muted small">Pick a ship or a bag to update it</span>
        </div>
        <p class="muted small inv">Your bags: {inventory}</p>
      {/if}
      {#if !m.ships.length && !addingShip}
        <p class="muted small">
          {writes
            ? "Add the ships you mine with and the one you carry bags in. Each has its own hold; bags come after."
            : "No ships yet. They're added on the PC, or from a device with Full control."}
        </p>
      {/if}
      <div class="ships">
        {#each m.ships as s (s.id)}
          <ShipCard {m} ship={s} {now} pick={open ? pick : null} {writes} {slots} folds={onPhone} onpick={choose} ontoggle={toggleShip} onaddbags={(id) => openBags(id)} onresult={(e) => (error = e)} />
        {/each}
      </div>
      {#each [{ title: "In transit", list: transit }, { title: "At a station", list: atStation }] as group (group.title)}
        {#if group.list.length}
          <!-- Bags out of a ship (decision 289.1): where they came from and are, and what's in them. -->
          <div class="loose">
            <span class="label">{group.title}</span>
            {#each bagRows(group.list) as r (r.kind === "one" ? r.bag.id : r.key)}
              {@const list = r.kind === "one" ? [r.bag] : r.bags}
              {@const lines = addUp(list.map((b) => b.lines))}
              {@const first = list[0]}
              <button type="button" class="looseb" class:on={open && pick?.kind === "bag" && list.some((b) => b.id === pick?.id)} onclick={() => choose({ kind: "bag", id: first.id })}>
                <span class="ln1">
                  <span>{bagNames(list)}{list.length > 1 ? ` ×${list.length}` : ""}</span>
                  <OreBar {lines} capacity={sumCap(list)} assumed={list.some((b) => !b.entered && b.lines.some((l) => l.basis === "assumed"))} {slots} />
                  <span class="num">{scu(list.reduce((x, b) => x + b.fill, 0))} / {scu(sumCap(list))} · {first.type_name.replace(/\s*bag$/i, "")}{lines.length ? ` · ${inertShare(lines)}% inert` : ""}</span>
                </span>
                <span class="muted small">
                  {[first.came_from ? `from the ${first.came_from}` : "", first.how === "transit" ? (first.place ? `last at ${first.place}` : "") : `at ${first.place ?? "a station"}`, first.last_known ? when(first.last_known, now) : ""].filter(Boolean).join(" · ") || "Where it is isn't known"}
                </span>
              </button>
            {/each}
          </div>
        {/if}
      {/each}

      <!-- Its room is kept so nothing jumps; while the panel's open it's by Save there. -->
      {#if !(open && writes)}{@render resultLine()}{/if}
    </section>

    <section class="card panel-frame ores" aria-label="By ore and quality">
      <div class="row">
        <span class="label">By ore and quality</span>
        <Seg options={[{ id: "scu", label: "SCU" }, { id: "auec", label: "aUEC" }]} bind:value={unit} label="Show" />
      </div>
      {#if matrix.length}
        <div class="mx">
          <table>
            <thead><tr><th scope="col">Ore</th>{#each shownBands as b (b)}<th scope="col">{b === "na" ? "Not entered" : (m.bands.find((x) => x.id === b)?.label ?? b)}</th>{/each}<th scope="col">Total</th></tr></thead>
            <tbody>
              {#each matrix as r (r.what)}
                <tr>
                  <th scope="row"><i class="sw" style:background={oreColour({ what: r.what, kind: "ore" }, slots)}></i>{r.what}</th>
                  {#each shownBands as b (b)}{@const v = r.cells[BANDS.indexOf(b)]}<td class:z={v < 0.0005} class:hi={b === topBand && v >= 0.0005}>{v < 0.0005 ? "·" : val(r.what, v)}</td>{/each}
                  <td class="tot">{val(r.what, r.cells.reduce((x, y) => x + y, 0))}</td>
                </tr>
              {/each}
              <tr class="inert"><th scope="row"><i class="sw" style:background="var(--text-3)"></i>{m.inert}</th><td colspan={shownBands.length} class="z">no quality, no value</td><td class="tot">{unit === "scu" ? scu(inert) : "–"}</td></tr>
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">Useful ore</th>
                {#each shownBands as b (b)}{@const i = BANDS.indexOf(b)}<td class:hi={b === topBand}>{valTotal((what) => matrix.find((r) => r.what === what)?.cells[i] ?? 0)}</td>{/each}
                <td class="tot">{unit === "scu" ? scu(usefulOre) : valTotal((what) => matrix.find((r) => r.what === what)?.cells.reduce((x, y) => x + y, 0) ?? 0)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      {:else}
        <p class="muted small">No ore aboard yet. Update contents copies it from the game's cargo panel.</p>
      {/if}
      <p class="muted small">What you hold now, in your ships and bags. Moving it changes nothing here; mined is the session's.</p>
    </section>

    {#if open && pick}
      <section
        class="edpanel"
        class:card={wide}
        class:panel-frame={wide}
        class:psheet={!wide}
        style:--ptop="{topH}px"
        role={wide ? undefined : "dialog"}
        aria-modal={wide ? undefined : "true"}
        aria-label="Update contents"
        transition:comes
        use:portal={!wide}
      >
        {@render editorBlock(pick)}
      </section>
    {/if}
  </div>

  {#if m.captures}
    <!-- Capture Cargo's own screenshots (decision 280.3): the game keeps every one, so here's
         how many are left and a way to delete them, never the player's own. -->
    <section class="card panel-frame" aria-label="Screenshots">
      <div class="row">
        <span class="label">Screenshots</span>
        <span class="muted small">Only the ones Capture Cargo had the game take; never your own.</span>
      </div>
      <div class="shots">
        <span>
          {#if m.captures.count}
            <span class="num">{m.captures.count}</span> screenshot{m.captures.count === 1 ? "" : "s"} in the game's folder,
            <span class="num">{(m.captures.bytes / 1_048_576).toFixed(1)}</span> MB{#if m.captures.session}, {m.captures.session} this session{/if}.
          {:else}
            None kept. Capture Cargo's screenshots stay in the game's screenshots folder until you delete them here, or switch on deleting them once read.
          {/if}
        </span>
        {#if writes && m.captures.count}
          <Ask class="set-btn small" label="Delete them" question="Delete {m.captures.count} screenshot{m.captures.count === 1 ? '' : 's'}?" yes="Delete them" no="Keep them" danger onyes={() => call({ action: "captures_delete" })} />
        {/if}
      </div>
      {#if writes}
        <Toggle label="Delete each one once it's read" hint="Off: they stay in the game's screenshots folder until you delete them here." checked={m.captures.auto_delete} onchange={(on) => call({ action: "captures_auto", on })} />
      {/if}
    </section>
  {/if}

  <section class="card panel-frame" aria-label="Rates">
    <div class="row"><span class="label">Your rates</span><span class="muted small">aUEC per SCU of raw ore: what a run is worth until you sell</span></div>
    <div class="rates">
      {#each rateOres as what (what)}
        <label class="rate">
          <span>{what}</span>
          <input
            class="set-input num"
            inputmode="numeric"
            placeholder="No rate"
            readonly={!writes}
            value={rateDraft[what] ?? (m.rates[what] != null ? String(m.rates[what]) : "")}
            oninput={(e) => (rateDraft = { ...rateDraft, [what]: (e.currentTarget as HTMLInputElement).value })}
            onchange={() => saveRate(what)}
          />
        </label>
      {/each}
      {#if writes}
        <span class="rate">
          <input class="set-input" list="sg-rate-ores" placeholder="Another ore" aria-label="Another ore" bind:value={newRateOre} />
          <datalist id="sg-rate-ores">{#each m.ores as o (o)}<option value={o}></option>{/each}</datalist>
          <button
            type="button"
            class="set-btn small"
            disabled={!newRateOre.trim()}
            onclick={() => {
              extra = [...extra, newRateOre.trim()];
              newRateOre = "";
            }}>Add</button
          >
        </span>
      {/if}
    </div>
    <p class="muted small">A mined line keeps the rate it was valued at, so changing one never rewrites a run.</p>
  </section>
</div>

<style>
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
    gap: 6px;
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
  /* Update contents open: what you have stays stacked and only narrows, 60 to 40. */
  .split.open {
    grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
    grid-template-rows: auto 1fr;
  }
  .split.open > .ores {
    grid-area: 2 / 1;
  }
  .mx {
    overflow-x: auto;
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
  .kpis.phonehide {
    display: none;
  }
  /* Update contents (decision 293.2). `--under` is what's behind it, for its pinned top and foot. */
  .edpanel {
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow-y: auto;
  }
  /* The right column: it stays in view while what you have scrolls beside it. */
  .edpanel.card {
    --under: var(--panel);
    --clear: calc(76px + var(--safe-top)); /* the top bar's room */
    grid-area: 1 / 2 / span 2;
    position: sticky;
    top: var(--clear);
    max-height: calc(100dvh / var(--z, 1) - var(--clear) - var(--safe-bottom) - 12px);
    box-sizing: border-box;
    padding-block: 0;
  }
  .edpanel.psheet {
    --under: var(--bg);
    position: fixed;
    inset: 0;
    z-index: 60;
    background: var(--bg);
    overscroll-behavior: contain;
    padding: 0 max(12px, calc(50% - 360px));
  }
  .ptop {
    position: sticky;
    top: 0;
    z-index: 2;
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 0 4px;
    background: linear-gradient(var(--under), var(--under)), var(--bg);
  }
  .psheet .ptop {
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
  .ptop .place {
    width: 10em;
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
  .inv {
    margin: 0;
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
  .shots {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
  }
  .rates {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 6px 14px;
  }
  .rate {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 8em;
    gap: 8px;
    align-items: center;
    font-size: 0.84rem;
  }
  .rate .set-input {
    text-align: right;
  }
</style>
