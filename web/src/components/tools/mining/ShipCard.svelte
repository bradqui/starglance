<script lang="ts">
  // One ship in By ship and bag (decisions 272.3 and 289.1; spaceport product/tools.md, "A
  // tool's page"): a header band with its name, role and fill; its slots, loadout and where
  // it was last known, with its actions; then its bags (those sharing an assumed split as one
  // row ×N, empties folded by type), each bar split by ore colour, and its own hold.
  import { best, loadOf } from "../../../lib/bestrefinery";
  import { handoff } from "../../../lib/refinery";
  import { works } from "../../../lib/refineries.svelte";
  import { duration, pickTool, when } from "../../../lib/tools.svelte";
  import {
    addUp,
    bagNames,
    bagRows,
    inertShare,
    oreColour,
    percent,
    podShort,
    qualityLabel,
    miningCall,
    scu,
    sumCap,
    sumFill,
    type MBag,
    type MiningState,
    type MShip,
  } from "../../../lib/mining";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { LEAST } from "../../../lib/scu";
  import { bagName, whatName } from "../../../lib/toolwords";
  import { t, whole } from "../../../lib/lang/lang.svelte";
  import { fold } from "../../../lib/motion";
  import T from "../../T.svelte";
  import EditForm from "./EditForm.svelte";
  import OreBar from "./OreBar.svelte";
  import RemoveForm from "./RemoveForm.svelte";
  import SellForm from "./SellForm.svelte";

  let {
    m,
    ship,
    now,
    pick,
    writes,
    refines = false,
    onpick,
    onaddbags,
    onresult,
    slots,
    dirty = false,
    folds = false,
    onupdate,
  }: {
    /** Update contents has changes not saved. */
    dirty?: boolean;
    /** A phone (decision 293.1): the card is one row until it's opened. */
    folds?: boolean;
    m: MiningState;
    ship: MShip;
    /** Each ore's colour slot (decision 289.1). */
    slots: Record<string, number>;
    now: number;
    /** What Update contents is on. */
    pick: { kind: "ship" | "bag"; id: string } | null;
    writes: boolean;
    /** A refinery job can be started from here: Refine › is offered. */
    refines?: boolean;
    onpick: (p: { kind: "ship" | "bag"; id: string }) => void;
    /** Go to Update contents, on this ship: from Unload, when it's due first. */
    onupdate: () => void;
    onaddbags: (shipId: string) => void;
    /** What went wrong, null for nothing: what the agent said or the page's own words, as
     * what to say (they follow the language). */
    onresult: (error: Said | null) => void;
  } = $props();

  const bags = $derived(m.bags.filter((b) => b.in === ship.id));
  const attached = $derived(bags.filter((b) => b.how === "attached"));
  const stowed = $derived(bags.filter((b) => b.how === "stowed"));
  const picked = (kind: "ship" | "bag", id: string) => pick?.kind === kind && pick.id === id;
  const onCard = $derived(picked("ship", ship.id) || (pick?.kind === "bag" && bags.some((b) => b.id === pick.id)));
  const carriers = $derived(m.ships.filter((s) => s.id !== ship.id && s.role === "carrier"));

  let open = $state<Record<string, boolean>>({});
  // A folded card (a phone) opens by its arrow, or a tap once it's picked.
  let expanded = $state(false);
  const shut = $derived(folds && !expanded);
  const allLines = $derived(addUp([ship.lines, ...bags.map((b) => b.lines)]));

  function where(): string {
    if (ship.aboard) return ship.place ? t("quarry.ship.here_at", { place: ship.place }) : t("quarry.ship.here");
    if (ship.place) return t("quarry.ship.last_at", { place: ship.place, when: ship.last_known ? when(ship.last_known, now) : "" });
    return ship.last_known ? t("quarry.ship.last", { when: when(ship.last_known, now) }) : t("quarry.ship.unseen");
  }

  // Unload: the full bags go to a carrier; the empties picked go on the rack.
  let unloading = $state(false);
  let removing = $state(false);
  let editing = $state(false);
  let selling = $state(false);
  let carrier = $state("");
  let chosen = $state<string[]>([]);
  const full = $derived(attached.filter((b) => b.fill >= 0.0005));
  const empties = $derived(m.bags.filter((b) => b.in === carrier && b.how === "stowed" && b.fill < 0.0005));
  // A ship a session added has no slots set (rack null): no limit until the player sets one.
  const room = $derived(ship.rack == null ? Infinity : ship.rack - (attached.length - full.length));
  function openUnload() {
    carrier = carriers[0]?.id ?? "";
    suggest();
    removing = editing = selling = false;
    unloading = true;
  }
  function suggest() {
    const pool = m.bags.filter((b) => b.in === carrier && b.how === "stowed" && b.fill < 0.0005);
    const want = pool.filter((b) => b.type === ship.bag_type);
    chosen = [...want, ...pool.filter((b) => b.type !== ship.bag_type)].slice(0, Math.max(0, room)).map((b) => b.id);
  }
  function toggle(id: string) {
    chosen = chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id];
  }
  let busy = $state(false);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    try {
      await miningCall(body);
      onresult(null);
      return true;
    } catch (e) {
      onresult(sayOf(e));
      return false;
    } finally {
      busy = false;
    }
  }
  async function unload() {
    if (await call({ action: "unload", ship: ship.id, carrier, attach: chosen })) unloading = false;
  }
  /** Anywhere but its own buttons and forms. A group of bags opens, and picks the ship too
   * unless one of its bags is picked already. */
  function pickCard(e: MouseEvent) {
    const el = e.target as Element;
    if (el.closest(".acts, .unload, .rm, .bag:not(.grp), .name, .opens")) return;
    if (el.closest(".band, .short")) return tap();
    if (el.closest(".grp") ? !onCard : !picked("ship", ship.id)) onpick({ kind: "ship", id: ship.id });
  }
  /** Its name, or its folded row: picks it, and on a phone opens or folds one already picked. */
  function tap() {
    if (!picked("ship", ship.id)) onpick({ kind: "ship", id: ship.id });
    else if (folds) expanded = !expanded;
  }
  const stale = $derived(ship.mined_since_ms >= 60000);
  /** The best refinery for its ore, as a line: none without UEX's lists, or a system. */
  const refinery = $derived.by(() => {
    const b = works.known && refines ? best(works.known, loadOf(allLines.filter((l) => l.kind === "ore" && !l.unknown && l.amount > LEAST))) : null;
    if (!b) return null;
    const more = Math.round(b.gain * 100);
    const values = { place: b.pick.name, away: whole(b.pick.away ?? 0), percent: t("amount.percent", { n: String(more) }) };
    const id = b.pick.here ? "here" : !b.closest || !b.pick.away ? "plain" : b.pick === b.closest ? "closest" : "far";
    return { id: `quarry.ship.best.${id}` as const, values };
  });
  /** Its ore to a new refinery job, in Refinery (decision 309.1). */
  const hasOre = $derived(allLines.some((l) => l.kind === "ore" && l.amount > LEAST));
  function refine() {
    if (dirty) return onresult(() => t("quarry.ship.save_first", { update: t("quarry.contents.update") }));
    handoff.ship = ship.id;
    pickTool("refinery");
  }

  // The line under the name (decision 289.1): slots and loadout for a mining ship, what's
  // stowed for a carrier, then where it is.
  const loadout = $derived.by(() => {
    const types = new Map<string, { name: string; n: number }>();
    for (const b of attached) types.set(b.type, { name: b.type_name, n: (types.get(b.type)?.n ?? 0) + 1 });
    return [...types.values()].map((k) => t("quarry.ship.loadout.one", { n: k.n, type: k.name })).join(", ");
  });
  const meta = $derived.by(() => {
    const parts: string[] = [];
    if (ship.role === "mining") {
      parts.push(ship.rack == null ? t("quarry.ship.rack.unset", { n: attached.length }) : t("quarry.ship.rack.used", { n: attached.length, slots: ship.rack }));
      if (loadout) parts.push(t("quarry.ship.loadout.all", { bags: loadout }));
      if (stowed.length) parts.push(t("quarry.ship.stowed", { n: stowed.length }));
    } else if (stowed.length || attached.length) {
      parts.push(t("quarry.ship.carrier.stowed", { n: stowed.length + attached.length }));
    }
    parts.push(where());
    return parts.join(" · ");
  });
  const unloadTo = $derived(carriers.length === 1 ? t("quarry.unload.to_ship", { ship: carriers[0].name }) : t("quarry.unload.open"));
  /** How many slots the rack has left, for the line over the empties. */
  const slotsSaid = $derived({ limited: Number.isFinite(room) ? "yes" : "no", slots: Number.isFinite(room) ? room : 0 });
</script>

<!-- What a message writes quietly beside a figure, and its warning. -->
{#snippet quiet(words: string)}<span class="of">{words}</span>{/snippet}
{#snippet warned(words: string)}<span class="warn">{words}</span>{/snippet}

{#snippet bagButton(b: MBag)}
  <button type="button" class="bag" class:on={picked("bag", b.id)} onclick={() => onpick({ kind: "bag", id: b.id })} aria-pressed={picked("bag", b.id)}>
    <span class="bn">{bagName(b)}</span>
    <OreBar lines={b.lines} capacity={b.capacity} assumed={!b.entered && b.lines.some((l) => l.basis === "assumed")} {slots} />
    <span class="num bf">{t("quarry.bag.figures", { have: scu(b.fill), capacity: scu(b.capacity), type: podShort(b.type_name), has_inert: b.fill > 0.0005 ? "yes" : "no", inert: percent(inertShare(b.lines)) })}</span>
  </button>
{/snippet}

<!-- A click anywhere on the card picks it (decision 293.2). For the keyboard that's its name. -->
<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<article class="ship" class:on={onCard} class:here={ship.aboard} class:folds aria-label={ship.name} onclick={pickCard}>
  <header class="band">
    {#if folds}
      <button type="button" class="opens" aria-expanded={expanded} aria-label={t("quarry.ship.opens", { ship: ship.name })} onclick={() => (expanded = !expanded)}><span class="caret" class:open={expanded} aria-hidden="true">▸</span></button>
    {/if}
    <button type="button" class="name" onclick={tap} aria-pressed={picked("ship", ship.id)}>{ship.name}</button>
    <span class="type">{ship.role === "mining" ? t("quarry.role.mining") : t("quarry.role.carrier")}</span>
    <span class="fill num">
      {#if ship.role === "mining" && ship.capacity}<T id="quarry.fill.of" values={{ have: scu(ship.fill), capacity: scu(ship.capacity) }} small={quiet} />{:else}<T id="quarry.fill.aboard" values={{ have: scu(ship.fill) }} small={quiet} />{/if}
    </span>
  </header>
  {#if shut}
    <!-- Folded (a phone): what's aboard in one row; its arrow opens the card. The one shape
         folds away as the other opens, so what's under the card moves once. -->
    <div class="short" transition:fold>
    <div class="foldrow">
      <OreBar lines={allLines} capacity={ship.capacity || ship.fill} assumed={bags.some((b) => !b.entered && b.lines.some((l) => l.basis === "assumed"))} {slots} />
      <span class="num small muted">{t("quarry.ship.folded", { bags: bags.length, has_inert: ship.fill > 0.0005 ? "yes" : "no", inert: percent(inertShare(allLines)) })}</span>
    </div>
    {#if stale}<p class="nudge small foldnudge">{t("quarry.nudge", { time: duration(ship.mined_since_ms) })}</p>{/if}
    </div>
  {:else}
  <div class="whole" transition:fold>
  <div class="meta">
    <span class="muted mtext" title={ship.type}>{meta}</span>
    {#if writes}
      <span class="acts">
        {#if ship.role === "mining" && carriers.length}
          <button type="button" class="set-btn small" disabled={busy} onclick={openUnload}>{unloadTo}</button>
        {/if}
        {#if hasOre && refines}<button type="button" class="set-btn small" onclick={refine}>{t("quarry.ship.refine")}</button>{/if}
        {#if allLines.some((l) => l.amount > LEAST)}<button type="button" class="set-btn small" aria-expanded={selling} onclick={() => ((unloading = removing = editing = false), (selling = !selling))}>{t("quarry.ship.sell")}</button>{/if}
        <button type="button" class="set-btn small" onclick={() => onaddbags(ship.id)}>{t("quarry.have.add_bags")}</button>
        <button type="button" class="set-btn small" aria-expanded={editing} onclick={() => ((unloading = removing = selling = false), (editing = !editing))}>{t("quarry.ship.edit")}</button>
        <button type="button" class="set-btn small" aria-expanded={removing} onclick={() => ((unloading = editing = selling = false), (removing = !removing))}>{t("quarry.remove.open")}</button>
      </span>
    {/if}
    {#if refinery}<span class="muted small bestat"><T id={refinery.id} values={refinery.values} /></span>{/if}
    {#if stale}<span class="nudge">{t("quarry.nudge", { time: duration(ship.mined_since_ms) })}</span>{/if}
  </div>
  {#if editing && writes}
    <div class="rm"><EditForm {m} {ship} {attached} {dirty} onclose={() => (editing = false)} {onresult} /></div>
  {/if}
  {#if removing}
    <div class="rm"><RemoveForm {m} {ship} {bags} {dirty} onclose={() => (removing = false)} {onresult} /></div>
  {/if}
  {#if selling}
    <div class="rm"><SellForm {ship} lines={allLines} {slots} {dirty} onclose={() => (selling = false)} {onresult} /></div>
  {/if}
  {#if unloading}
    <div class="unload" transition:fold>
      {#if stale}
        <p class="warn small">{t("quarry.unload.stale", { time: duration(ship.mined_since_ms) })}</p>
      {/if}
      <label class="set-field">
        {t("quarry.unload.to")}
        <select class="set-select" bind:value={carrier} onchange={suggest}>
          {#each carriers as c (c.id)}<option value={c.id}>{c.name}</option>{/each}
        </select>
      </label>
      <p class="small">
        {#if full.length}{t("quarry.unload.full", { n: full.length, bags: bagNames(full), amount: scu(sumFill(full)), ship: m.ships.find((s) => s.id === carrier)?.name ?? "" })}{:else}{t("quarry.unload.none")}{/if}
      </p>
      <div class="small">
        {#if empties.length}
          {t("quarry.unload.empties.some", slotsSaid)}
          <span class="picks">
            {#each empties as b (b.id)}
              <label class="pickb"><input type="checkbox" class="set-check" checked={chosen.includes(b.id)} onchange={() => toggle(b.id)} /> {bagName(b)} <span class="muted">{b.type_name}</span></label>
            {/each}
          </span>
        {:else}
          <T id="quarry.unload.empties.none" values={slotsSaid} warn={warned} />
        {/if}
        {#if chosen.length > room}<span class="warn">{t("quarry.unload.empties.over")}</span>{/if}
        {#if empties.length && Number.isFinite(room) && chosen.length < room}<span class="muted">{t("quarry.unload.empties.under", { slots: ship.rack ?? 0 })}</span>{/if}
      </div>
      <div class="acts">
        {#if stale}<button type="button" class="set-btn small" onclick={() => { unloading = false; onupdate(); }}>{t("quarry.unload.update_first")}</button>{/if}
        <button type="button" class="set-btn small" onclick={() => (unloading = false)}>{t("kit.cancel")}</button>
        <button type="button" class="set-btn small primary" disabled={busy || !carrier || chosen.length > room || (!full.length && !chosen.length)} onclick={unload}>{t("quarry.unload.go")}</button>
      </div>
    </div>
  {/if}
  <div class="body" class:cols={ship.role === "carrier"}>
    {#each bagRows(bags) as r (r.kind === "one" ? r.bag.id : r.key)}
      {#if r.kind === "one"}
        {@render bagButton(r.bag)}
      {:else}
        {@const key = r.key}
        {@const lines = addUp(r.bags.map((b) => b.lines))}
        <button type="button" class="bag grp" class:emptyrow={r.kind === "empty"} aria-expanded={!!open[key]} onclick={() => (open = { ...open, [key]: !open[key] })}>
          {#if r.kind === "empty"}
            <span class="bn muted"><span class="caret" class:open={open[key]} aria-hidden="true">▸</span>{t("quarry.bags.empty", { n: r.bags.length, type: r.bags[0].type_name, bags: bagNames(r.bags), rack: r.bags[0].how === "attached" ? "yes" : "no" })}</span>
          {:else}
            <span class="bn"><span class="caret" class:open={open[key]} aria-hidden="true">▸</span>{bagNames(r.bags)} <b class="count">×{r.bags.length}</b></span>
            <OreBar {lines} capacity={sumCap(r.bags)} assumed {slots} />
            <span class="num bf">{t("quarry.bag.figures", { have: scu(sumFill(r.bags)), capacity: scu(sumCap(r.bags)), type: podShort(r.bags[0].type_name), has_inert: "yes", inert: percent(inertShare(lines)) })}</span>
          {/if}
        </button>
        {#if open[key]}
          <div class="items" transition:fold>
            {#each r.bags as b (b.id)}{@render bagButton(b)}{/each}
          </div>
        {/if}
      {/if}
    {/each}
    {#if ship.refined?.length}
      <div class="own">
        <span class="label">{t("quarry.ship.refined")}</span>
        {#each ship.refined as l, i (i)}
          <span class="small">{whatName(l)} <span class="muted num">{qualityLabel(l.quality)}</span> · <span class="num">{scu(l.amount)}</span></span>
        {/each}
      </div>
    {/if}
    {#if ship.lines.length}
      <div class="own">
        <span class="label">{t("quarry.ship.hold")}</span>
        {#each ship.lines as l (l.what + l.quality)}
          <span class="small"><i class="sw" style:background={oreColour(l, slots)}></i>{whatName(l)}{#if l.kind !== "inert"} <span class="muted num">{qualityLabel(l.quality)}</span>{/if} · <span class="num">{scu(l.amount)}</span></span>
        {/each}
      </div>
    {:else if !bags.length && !ship.refined?.length}
      <p class="muted small">{t("quarry.ship.empty")}</p>
    {/if}
  </div>
  </div>
  {/if}
</article>

<style>
  .ship {
    container-type: inline-size; /* the carrier's two columns of bags measure the card */
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
    overflow: hidden;
    cursor: pointer;
    display: flex;
    flex-direction: column;
    transition:
      border-color var(--quick),
      box-shadow var(--quick);
  }
  @media (hover: hover) {
    .ship:hover:not(.on) {
      border-color: var(--text-3);
    }
  }
  .ship.on {
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
  }
  .band {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 7px 12px;
    background: var(--bg-2);
    border-bottom: 1px solid var(--line);
  }
  .name {
    all: unset;
    cursor: pointer;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  /* A phone: the arrow is a target of its own, and the name fills the band's height. */
  .opens {
    all: unset;
    cursor: pointer;
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    margin: -7px -10px -7px -12px;
  }
  .folds .band {
    gap: 6px;
  }
  .folds .name {
    min-height: 44px;
    margin: -7px 0;
    display: inline-flex;
    align-items: center;
  }
  .opens:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -3px;
  }
  .name:focus-visible,
  .bag:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .type {
    font-size: 0.66rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    border: 1px solid var(--line-2);
    border-radius: 999px;
    padding: 0 8px;
    color: var(--text-2);
  }
  .here .type {
    border-color: var(--data);
    color: var(--data);
  }
  .fill {
    margin-left: auto;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
  }
  .of {
    color: var(--text-3);
    font-size: 0.8rem;
    font-weight: 400;
  }
  .meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 4px 10px;
    padding: 6px 12px 2px;
    font-size: 0.8rem;
  }
  .mtext {
    min-width: 0;
  }
  .meta .nudge {
    flex-basis: 100%;
  }
  .nudge {
    color: var(--warn);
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
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  /* On the right on every card, beside the line about the ship or under it. */
  .meta .acts {
    margin-left: auto;
    justify-content: flex-end;
  }
  .unload {
    margin: 6px 12px;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .rm {
    padding: 0 12px;
  }
  .unload .acts {
    padding: 0;
  }
  .picks {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    margin-top: 4px;
  }
  .pickb {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .body {
    padding: 4px 8px 8px;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    column-gap: 18px;
  }
  /* A carrier's bags: two columns with room for them (an opened group spans both). */
  @container (min-width: 760px) {
    .body.cols {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  .body .items,
  .body .own,
  .body > p {
    grid-column: 1 / -1;
  }
  .bag {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(5.5em, 9em) minmax(40px, 1fr) auto;
    gap: 10px;
    align-items: center;
    padding: 4px 6px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    font-size: 0.82rem;
    transition: background-color var(--quick);
  }
  @media (hover: hover) {
    .bag:hover {
      background: var(--bg-2);
    }
  }
  .bag.on {
    background: var(--accent-dim);
    outline: 1px solid var(--accent);
  }
  @media (pointer: coarse) {
    .bag {
      min-height: 44px;
    }
  }
  .bn {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .caret {
    display: inline-block;
    width: 1em;
    color: var(--text-3);
    text-align: center;
    transition: transform var(--quick);
  }
  .caret.open {
    transform: rotate(90deg);
  }
  .count {
    color: var(--accent);
    font-size: 0.78rem;
  }
  /* A narrow card (a phone): the name and figures on one line, the bar under them. */
  @container (max-width: 520px) {
    .bag {
      grid-template-columns: auto minmax(0, 1fr);
      row-gap: 4px;
    }
    .bag .bn {
      overflow: visible;
    }
    .bag .bf {
      white-space: normal;
    }
    .bag > :global(.bar) {
      grid-column: 1 / -1;
      grid-row: 2;
    }
  }
  .whole {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .foldrow {
    display: grid;
    grid-template-columns: minmax(40px, 1fr) auto;
    gap: 10px;
    align-items: center;
    padding: 8px 12px 10px;
    min-height: 44px;
  }
  .foldnudge {
    padding: 0 12px 8px;
  }
  .grp.emptyrow {
    grid-template-columns: 1fr;
  }
  .sw {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 2px;
    margin-right: 6px;
  }
  .bf {
    text-align: right;
    color: var(--text-2);
    white-space: nowrap;
  }
  .items {
    padding-left: 14px;
    border-left: 2px solid var(--line-2);
    margin: 2px 0 4px 6px;
    display: flex;
    flex-direction: column;
  }
  .own {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 12px;
    align-items: baseline;
    padding: 6px 6px 0;
    border-top: 1px solid var(--line);
    margin-top: 4px;
  }
</style>
