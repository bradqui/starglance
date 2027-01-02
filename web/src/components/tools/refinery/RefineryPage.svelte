<script lang="ts">
  // The Refinery page (decision 309.1; spaceport product/tools/refinery.md, "The page"): a
  // summary; a card for each refinery with its jobs, the soonest first, and what's been
  // collected there; by material and quality; and one editor on what's picked, beside them
  // where there's room, else a dialog (a sheet on a phone). A standing tool: no session.
  import { bar } from "../../../lib/bar";
  import { placeSaid } from "../../../lib/cargo";
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { didSayAll } from "../../../lib/didsay";
  import Dialog from "../../fleet/Dialog.svelte";
  import Group from "../../settings/Group.svelte";
  import Row from "../../settings/Row.svelte";
  import { t, whole } from "../../../lib/lang/lang.svelte";
  import { loadSlots, oreColour, qualityLabel, saveSlots, scu } from "../../../lib/mining";
  import { byPlace, cameSaid, expected, handoff, left, lineName, materialSlots, matrix, namedIn, names, pickForm, refineryCall, startable, type NewJobForm, type RefineryState, type RJob, type RStock } from "../../../lib/refinery";
  import { phone } from "../../../lib/phone.svelte";
  import { followWorks } from "../../../lib/refineries.svelte";
  import { runsLabel, type SalesPart } from "../../../lib/sales";
  import { unsaved, when, type ToolHostInfo } from "../../../lib/tools.svelte";
  import { bandName, whatName } from "../../../lib/toolwords";
  import Sales from "../Sales.svelte";
  import SoldAsk from "../SoldAsk.svelte";
  import BestRefinery from "./BestRefinery.svelte";
  import JobPanel from "./JobPanel.svelte";
  import NewJob from "./NewJob.svelte";

  let { state: r, host }: { state: RefineryState; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  const writes = $derived(host.writes);
  const framed = $derived(host.framed);
  const bands = $derived(host.materials.bands);
  followWorks("refinery", () => host);

  const groups = $derived(byPlace(r, now));
  const ready = $derived(r.jobs.filter((j) => j.ready_at <= now).length);
  const out = $derived(expected(r.jobs.flatMap((j) => j.lines)));
  const going = $derived(r.jobs.reduce((x, j) => x + j.lines.reduce((y, l) => y + l.amount, 0), 0));
  const waiting = $derived(r.stock.reduce((x, s) => x + s.amount, 0));
  const next = $derived(r.jobs.filter((j) => j.ready_at > now).sort((a, b) => a.ready_at - b.ready_at)[0]);
  const paid = $derived(r.jobs.reduce((x, j) => x + (j.cost ?? 0), 0));
  const unpaid = $derived(r.jobs.some((j) => j.cost == null));
  const rows = $derived(matrix(r, bands));
  const BANDS = $derived([...bands.map((b) => ({ id: b.id, label: bandName(b) })), { id: "na", label: t("refinery.matrix.not_entered") }]);
  const named = $derived(namedIn(r));
  /** What the last change wrote, each line by its codes where the page has the words. */
  const resultLines = $derived(r.result ? didSayAll(r.result.lines, r.result.lines_told) : []);
  const shownBands = $derived(BANDS.map((b, i) => ({ ...b, i })).filter((b) => rows.some((x) => x.cells[b.i] > 0.0005 || x.unknown[b.i])));

  // Each material in its ore's colour, the one Mining gave it (289.1), kept in this browser.
  let savedSlots = $state(loadSlots());
  const slots = $derived(materialSlots(r, savedSlots));
  $effect(() => {
    if (JSON.stringify(slots) === JSON.stringify(savedSlots)) return;
    saveSlots(slots);
    savedSlots = slots;
  });
  const colour = (what: string) => oreColour({ what, kind: "ore" }, slots);

  // ---------------------------------------------------------------- the editor's pick
  type Pick = { kind: "new" } | { kind: "job" | "stock"; id: string };
  let width = $state(0);
  const wide = $derived(!phone.on && width >= 900);
  /** There's something for the column of amounts and of what's over. */
  const over = $derived(rows.length > 0 || r.sales.length > 0 || r.done.length > 0);
  const more = $derived(!phone.on && width >= 1400 && over);
  // What's typed is the page's, not the form's: turning a tablet draws the form again, in the
  // column or in a dialog, and nothing typed may go with the old one.
  let form = $state<NewJobForm>(
    untrack(() => ({ ship: null, place: null, process: r.jobs[r.jobs.length - 1]?.process ?? r.done[0]?.process ?? "", time: "", cost: "", lines: {} })),
  );
  let picking = $state(pickForm());
  let chosen = $state<Pick>({ kind: "new" });
  let open = $state(false);
  let dirty = $state(false);
  let blocked = $state(false);
  const job = $derived(chosen.kind === "job" ? r.jobs.find((j) => j.id === (chosen as { id: string }).id) : undefined);
  const stock = $derived(chosen.kind === "stock" ? r.stock.find((s) => s.id === (chosen as { id: string }).id) : undefined);
  // What was picked is gone (collected, or changed on another device): back to a new job.
  $effect(() => {
    if (chosen.kind !== "new" && !job && !stock) untrack(back);
  });
  $effect(() => {
    if (!dirty) blocked = false;
    unsaved.what = dirty ? (chosen.kind === "new" ? t("refinery.unsaved.new") : t("refinery.unsaved.job")) : null;
    return () => void (unsaved.what = null);
  });
  // Without room for the column any more, what's typed stays in view, in the dialog.
  let was = false;
  $effect.pre(() => {
    if (wide === was) return;
    was = wide;
    untrack(() => (open = !wide && (dirty || open)));
  });
  function back() {
    chosen = { kind: "new" };
    picking = pickForm();
    dirty = false;
    open = false;
  }
  function choose(p: Pick) {
    const same = p.kind === chosen.kind && (p.kind === "new" || p.id === (chosen as { id: string }).id);
    if (!same && dirty) {
      blocked = true;
      open = !wide;
      return;
    }
    if (!same) picking = pickForm();
    chosen = p;
    open = !wide;
  }
  /** The dialog closed on a new job, its typing dropped if there was any (it asked). */
  function leaveNew() {
    if (dirty) form = { ...form, place: null, time: "", cost: "", lines: {} };
    dirty = open = false;
  }
  /** On the card where you are: a new job, its refinery filled in. */
  function newAt(name: string) {
    choose({ kind: "new" });
    if (chosen.kind === "new") form.place = name;
  }
  // Mining's Refine ›: a new job on that ship.
  untrack(() => {
    if (!handoff.ship) return;
    form.ship = handoff.ship;
    handoff.ship = null;
    open = true;
  });
  let answering = $state(false);
  async function answer(body: Record<string, unknown>) {
    answering = true;
    undoError = null;
    try {
      await refineryCall(body);
    } catch (e) {
      undoError = sayOf(e);
    } finally {
      answering = false;
    }
  }
  let undoError = $state.raw<Said | null>(null);
  async function undoSale(id: string) {
    undoError = null;
    try {
      await refineryCall({ action: "unsell", id });
    } catch (e) {
      undoError = sayOf(e);
    }
  }
  const title = $derived(job ? job.place : stock ? lineName(stock) : t("refinery.new.title"));
  const picked = (kind: string, id: string) => (wide || open) && chosen.kind === kind && (chosen as { id: string }).id === id;
  const canStart = $derived(writes && startable(r).length > 0);
  const progress = (j: RJob) => Math.min(100, Math.max(0, ((now - j.started) / Math.max(1, j.ready_at - j.started)) * 100));
</script>

{#snippet editor()}
  {#if blocked}<p class="set-alert warn">{t("refinery.blocked")}</p>{/if}
  {#key chosen.kind === "new" ? "new" : chosen.id}
    {#if job || stock}
      <JobPanel {job} {stock} ships={r.ships} here={r.here} bind:form={picking} {now} {writes} {slots} bind:dirty ondone={back} />
    {:else if writes}
      <NewJob {r} {slots} bind:form bind:dirty ondone={() => (open = false)} />
    {:else}
      <p class="muted small">{t("refinery.readonly")}</p>
    {/if}
  {/key}
{/snippet}

<!-- "?" or "+": something refining has no yield entered. -->
{#snippet cell(v: number, short: boolean, tot = false)}
  <td class:z={v < 0.0005 && !short} class:tot title={short ? t("refinery.matrix.short") : undefined}>{v < 0.0005 ? (short ? "?" : "·") : `${scu(v)}${short ? "+" : ""}`}</td>
{/snippet}

{#snippet stockRow(s: RStock)}
  <button type="button" class="item" class:on={picked("stock", s.id)} aria-pressed={picked("stock", s.id)} onclick={() => choose({ kind: "stock", id: s.id })}>
    <span class="nm"><i class="sw" style:background={colour(s.what)}></i>{whatName(s)} <span class="muted num">{qualityLabel(s.quality)}</span></span>
    <span class="num t">{t("quarryform.amount.scu", { amount: scu(s.amount) })}</span>
    <span class="muted small sub">{[cameSaid(s, when(s.since, now)), s.bought ? "" : runsLabel(s.runs)].filter(Boolean).join(" · ")}</span>
  </button>
{/snippet}

<div class="refinery panels" class:framed bind:clientWidth={width}>
  <SoldAsk seen={r.sold ?? []} {now} {writes} busy={answering} onsay={(body) => void answer(body)} />
  <section class="card panel-frame summary" aria-label={t("tool.refinery.name")}>
    <div class="row"><span class="label">{t("tool.refinery.name")}</span>{#if r.here}<span class="small at">{t("refinery.here", { place: r.here })}</span>{/if}</div>
    <div class="kpis num">
      <div>
        <span class="label">{t("refinery.kpi.jobs.label")}</span><span class="v" class:good={ready > 0}>{ready ? t("refinery.kpi.jobs.ready", { n: ready }) : r.jobs.length}</span><span class="sub"
          >{ready ? t("refinery.kpi.jobs.of", { n: String(r.jobs.length) }) : next ? t("refinery.kpi.jobs.next", { time: left(next.ready_at, now) }) : t("refinery.kpi.jobs.none")}</span
        >
      </div>
      <div>
        <span class="label">{t("refinery.kpi.refining.label")}</span><span class="v">{scu(going)} <small>{t("quarryform.unit.scu")}</small></span><span class="sub"
          >{out.scu > 0 ? t("refinery.kpi.refining.expected", { all: out.all ? "yes" : "no", amount: scu(out.scu) }) : r.jobs.length ? t("refinery.kpi.refining.no_yields") : t("refinery.kpi.refining.nothing")}</span
        >
      </div>
      <div><span class="label">{t("refinery.kpi.collected.label")}</span><span class="v">{scu(waiting)} <small>{t("quarryform.unit.scu")}</small></span><span class="sub">{t("refinery.kpi.collected.sub")}</span></div>
      <div><span class="label">{t("refinery.kpi.cost.label")}</span><span class="v">{whole(paid)}</span><span class="sub">{t("refinery.kpi.cost.sub", { unpaid: unpaid ? "yes" : "no" })}</span></div>
    </div>
  </section>

  <div class="split panels" class:open={wide} class:more>
    <div class="left panels" class:scrolls={framed && !more} use:bar>
      <div class="col panels" class:scrolls={framed && more} use:bar>
      <BestRefinery {r} {host} {slots} />
      <section class="card panel-frame" aria-label={t("refinery.places.title")}>
        <div class="row">
          <span class="label">{t("refinery.places.title")}</span>
          {#if writes}<button type="button" class="set-btn small" class:primary={!wide} disabled={!canStart} title={canStart ? undefined : t("refinery.new.no_ships", { tool: t("tool.mining.name") })} onclick={() => choose({ kind: "new" })}>{t("refinery.new.open")}</button>{/if}
        </div>
        {#if !r.jobs.length && !r.stock.length}<p class="muted small">{t("refinery.places.empty")}</p>{/if}
        {#each groups.places as p (p.name.trim().toLowerCase())}
          <article class="place" class:here={p.here} aria-label={placeSaid(p.name)}>
            <header class="band">
              <span class="pname">{placeSaid(p.name)}</span>
              {#if p.here}<span class="chip">{t("refinery.place.here")}</span>{/if}
              <span class="num cnt">{#if p.ready}<b class="good">{t("refinery.place.ready", { n: p.ready })}</b>{#if p.jobs.length > p.ready} · {/if}{/if}{#if p.jobs.length > p.ready}{t("refinery.place.running", { n: p.jobs.length - p.ready })}{/if}</span>
              {#if p.here && writes}<button type="button" class="set-btn small" disabled={!canStart} title={canStart ? undefined : t("refinery.new.no_ships", { tool: t("tool.mining.name") })} onclick={() => newAt(p.name)}>{t("refinery.new.here")}</button>{/if}
            </header>
            {#if !p.jobs.length && !p.stock.length}<p class="muted small none">{t("refinery.place.none")}</p>{/if}
            {#each p.jobs as j (j.id)}
              {@const e = expected(j.lines)}
              <button type="button" class="item job" class:on={picked("job", j.id)} aria-pressed={picked("job", j.id)} onclick={() => choose({ kind: "job", id: j.id })}>
                <span class="nm">{#each [...new Set(j.lines.map((l) => l.what))] as w (w)}<i class="sw" style:background={colour(w)}></i>{/each}{names(j.lines)}</span>
                <span class="num t" class:good={j.ready_at <= now}>{left(j.ready_at, now)}</span>
                <span class="prog" aria-hidden="true"><i class:done={j.ready_at <= now} style:width="{progress(j)}%"></i></span>
                <span class="muted small sub"
                  >{[t("refinery.job.from", { ship: j.ship }), t("refinery.job.in", { amount: scu(j.lines.reduce((x, l) => x + l.amount, 0)), known: e.all ? "yes" : "no", expected: scu(e.scu) }), runsLabel(j.runs)]
                    .filter(Boolean)
                    .join(" · ")}</span
                >
              </button>
            {/each}
            {#if p.stock.length}
              <span class="label kept">{t("refinery.place.collected")}</span>
              {#each p.stock as s (s.id)}{@render stockRow(s)}{/each}
            {/if}
          </article>
        {/each}
        {#each groups.ships as s (s.stock[0].ship)}
          <article class="place" aria-label={s.name}>
            <header class="band"><span class="pname">{s.name}</span><span class="chip">{t("refinery.place.hold")}</span></header>
            {#each s.stock as x (x.id)}{@render stockRow(x)}{/each}
          </article>
        {/each}
        <div class="result" aria-live="polite">{#each resultLines as l, i (i)}<p>{l()}</p>{/each}</div>
      </section>

      </div>
      {#if over}
      <div class="col panels" class:scrolls={framed && more} use:bar>
      {#if rows.length}
        <section class="card panel-frame" aria-label={t("refinery.matrix.label")}>
          <span class="label">{t("refinery.matrix.title")}</span>
          <!-- (It scrolls sideways when it holds more bands than fit, in English too.) -->
          <div class="mx" data-fit="scroll">
            <table>
              <thead><tr><th scope="col">{t("refinery.head.material")}</th>{#each shownBands as b (b.id)}<th scope="col">{b.label}</th>{/each}<th scope="col">{t("refinery.matrix.refining")}</th><th scope="col">{t("refinery.matrix.collected")}</th></tr></thead>
              <tbody>
                {#each rows as x (x.what)}
                  <tr>
                    <th scope="row"><i class="sw" style:background={colour(x.what)}></i>{whatName(named.get(x.what) ?? { what: x.what })}</th>
                    {#each shownBands as b (b.id)}{@render cell(x.cells[b.i], x.unknown[b.i])}{/each}
                    {@render cell(x.refining, x.short, true)}
                    {@render cell(x.collected, false, true)}
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </section>
      {/if}

      {#if r.sales.length}
        {#if undoError}<p class="set-alert warn">{undoError()}</p>{/if}
        <div class:card={!phone.on} class:panel-frame={!phone.on}><Sales sales={r.sales} count={r.sales_count} {now} {writes} onundo={undoSale} onolder={(most) => refineryCall<SalesPart>({ action: "sales", most })} /></div>
      {/if}

      {#if r.done.length}
        <div class:card={!phone.on} class:panel-frame={!phone.on}><Group title={t("refinery.done.title")}>
          {#each r.done as j (j.id)}
            {@const got = j.lines.reduce((x, l) => x + (l.got ?? 0), 0)}
            {@const e = expected(j.lines)}
            <Row
              label={t("refinery.done.row", { when: when(j.collected ?? j.started, now), place: j.place })}
              hint={[
                names(j.lines),
                t("refinery.done.amounts", { amount: scu(j.lines.reduce((x, l) => x + l.amount, 0)), back: scu(got), off: e.all && Math.abs(got - e.scu) >= 0.005 ? "yes" : "no", expected: scu(e.scu) }),
                j.process,
                j.cost == null ? "" : t("quarryform.amount.auec", { amount: whole(j.cost) }),
                runsLabel(j.runs),
              ]
                .filter(Boolean)
                .join(" · ")}
            >
              {#if j.early}<span class="chip">{t("refinery.done.early")}</span>{/if}
            </Row>
          {/each}
        </Group></div>
      {/if}
      </div>
      {/if}
    </div>

    {#if wide}
      <section class="card panel-frame ed" aria-label={title}>
        <span class="label">{title}</span>
        {@render editor()}
      </section>
    {/if}
  </div>
</div>

{#if open && !wide && width > 0}
  <Dialog {title} onClose={() => (chosen.kind === "new" ? leaveNew() : back())} unsaved={() => dirty}>
    <div class="indialog">{@render editor()}</div>
  </Dialog>
{/if}

<style>
  .refinery {
    display: flex;
    flex-direction: column;
  }
  .card {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px 12px;
  }
  .kpis {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 12px;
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
  .good {
    color: var(--good);
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  .split {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-items: start;
  }
  .split.open {
    grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  }
  /* On a big screen the amounts and what's over have a column of their own, as in Quarry. */
  .split.open.more {
    grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr) minmax(0, 1fr);
  }
  .left,
  .col {
    display: flex;
    flex-direction: column;
  }
  .split.more > .left,
  .split:not(.more) .col {
    display: contents;
  }
  /* Framed (decision 293.4): the summary stays, and each column scrolls by itself (panels.css). */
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
  .framed .ed {
    overflow-y: auto;
    overscroll-behavior: contain;
  }
  .framed .ed > :global(*) {
    flex: none;
  }
  .indialog {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .place {
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
    overflow: hidden;
    display: flex;
    flex-direction: column;
    flex: none;
    container-type: inline-size; /* its jobs measure the card */
  }
  /* Where you are, as Mining marks the ship you're in. */
  .place.here {
    border-color: var(--data);
  }
  .here .chip {
    border-color: var(--data);
    color: var(--data);
  }
  .at {
    color: var(--data);
  }
  .none {
    padding: 8px 12px;
  }
  .sw {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
    margin-right: 7px;
  }
  .nm .sw + .sw {
    margin-left: -3px;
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
  .pname {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    letter-spacing: 0.06em;
  }
  .cnt {
    margin-left: auto;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .item {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 3px 12px;
    padding: 7px 12px;
    cursor: pointer;
    font-size: 0.88rem;
    transition: background-color var(--quick);
  }
  .item + .item {
    border-top: 1px solid var(--line);
  }
  @media (hover: hover) {
    .item:hover {
      background: var(--bg-2);
    }
  }
  .item.on {
    background: var(--accent-dim);
  }
  .item:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (pointer: coarse) {
    .item {
      min-height: 44px;
    }
  }
  .item .t {
    text-align: right;
    font-weight: 600;
  }
  .item .prog,
  .item .sub {
    grid-column: 1 / -1;
  }
  /* Room for it: the bar is on the job's own line. */
  @container (min-width: 480px) {
    .item.job {
      grid-template-columns: minmax(0, 1fr) minmax(80px, 160px) 5em;
      align-items: center;
    }
    .item.job .t {
      grid-area: 1 / 3;
    }
    .item.job .prog {
      grid-area: 1 / 2;
    }
  }
  .prog {
    height: 5px;
    border-radius: 3px;
    background: var(--bg-2);
    border: 1px solid var(--line);
    overflow: hidden;
  }
  .prog i {
    display: block;
    height: 100%;
    background: var(--text-2);
  }
  .prog i.done {
    background: var(--good);
  }
  .kept {
    padding: 8px 12px 2px;
    border-top: 1px solid var(--line);
  }
  .result {
    min-height: 1.3em;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .result p {
    margin: 0;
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
  th:first-child {
    text-align: left;
  }
  /* Another language's heads are longer than the numbers under them: on a phone they take a
     second line before the table has to scroll sideways. */
  :global(:root:not([lang="en"])) thead th {
    white-space: normal;
    letter-spacing: 0.03em;
  }
  :global(:root:not([lang="en"])) th,
  :global(:root:not([lang="en"])) td {
    padding-inline: 5px;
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
</style>
