<script lang="ts">
  // A new refinery job (decision 309.1), copied from the terminal: one ship, one process,
  // each line on with all or part of it and the yield the terminal shows, in cSCU as it's
  // shown there; then the time and the cost. Inert can't be refined, so it isn't a choice.
  import { fold } from "../../../lib/motion";
  import CaptureButtons from "../CaptureButtons.svelte";
  import PlaceField from "../PlaceField.svelte";
  import Chips from "./Chips.svelte";
  import ShipDiffers from "./ShipDiffers.svelte";
  import T from "../../T.svelte";
  import { best, loadOf, WORTH, worksAt } from "../../../lib/bestrefinery";
  import { works } from "../../../lib/refineries.svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { Capturing, COUNTDOWN_S, type How } from "../../../lib/capture.svelte";
  import { didSayAll } from "../../../lib/didsay";
  import { listed, t, when, whole } from "../../../lib/lang/lang.svelte";
  import { lineKey, oreColour, qualityLabel, scu } from "../../../lib/mining";
  import { cscu, lineName, parseCscu, parseTime, refineryCall, startable, withLines, withSetup, type NewJobForm, type RefineryState, type SetupRead } from "../../../lib/refinery";
  import { whatName } from "../../../lib/toolwords";
  import { parseAmount } from "../../../lib/typed";

  let {
    r,
    form = $bindable(),
    slots,
    dirty = $bindable(false),
    ondone,
  }: {
    r: RefineryState;
    form: NewJobForm;
    /** Each material's colour slot. */
    slots: Record<string, number>;
    dirty?: boolean;
    ondone: () => void;
  } = $props();

  const ships = $derived(startable(r));
  const from = $derived(ships.find((s) => s.ship.id === form.ship) ?? ships[0]);

  const at = $derived(form.place ?? r.here ?? "");
  function set(key: string, change: { on?: boolean; amount?: string; out?: string }) {
    form.lines = { ...form.lines, [key]: { ...form.lines[key], ...change } };
  }

  const rows = $derived(
    (from?.ore ?? []).map((l) => {
      const key = lineKey(l);
      const d = form.lines[key] ?? {};
      const on = d.on ?? true;
      const amount = parseCscu(d.amount ?? String(cscu(l.amount)));
      const out = parseCscu(d.out ?? "");
      const bad = !on
        ? ""
        : amount == null || Number.isNaN(amount) || cscu(amount) > cscu(l.amount)
          ? t("refinery.new.bad.amount", { name: lineName(l), max: String(cscu(l.amount)) })
          : out != null && (Number.isNaN(out) || out > amount)
            ? t("refinery.new.bad.yield", { name: lineName(l) })
            : "";
      return { l, key, on, typed: d.amount ?? String(cscu(l.amount)), out: d.out ?? "", amount: amount ?? 0, yields: out, bad };
    }),
  );
  const going = $derived(rows.filter((x) => x.on && x.amount > 0));
  /** Another refinery that gives more for what's going in than the one that's typed. */
  const better = $derived.by(() => {
    const b = works.known ? best(works.known, loadOf(going.map((x) => ({ what: x.l.what, amount: x.amount || 0 })))) : null;
    const typed = b ? worksAt(b, at) : undefined;
    if (!b || !typed || typed === b.pick) return null;
    const more = Math.round((b.pick.value / typed.value - 1) * 100);
    return more >= WORTH * 100 ? { name: b.pick.name, more, away: b.pick.away } : null;
  });
  const leftOut = $derived(rows.filter((x) => !x.on || (!x.bad && cscu(x.amount) < cscu(x.l.amount))));
  const minutes = $derived(parseTime(form.time));
  const paid = $derived(parseAmount(form.cost));
  const inSum = $derived(going.reduce((x, y) => x + (Number.isNaN(y.amount) ? 0 : y.amount), 0));
  const outSum = $derived(going.reduce((x, y) => x + (y.yields && !Number.isNaN(y.yields) ? y.yields : 0), 0));

  /** What's wrong with something typed; what's only missing is in `needs`. */
  const wrong = $derived(
    rows.find((x) => x.bad)?.bad ||
      (form.time.trim() && !(minutes > 0) ? t("refinery.new.bad.time", { example: t("refinery.new.time.example") }) : "") ||
      (paid != null && !(paid >= 0) ? t("refinery.new.bad.cost") : ""),
  );
  /** What's still missing, each said by `refinery.new.need.<what>`. */
  const needs = $derived([...(at.trim() ? [] : (["place"] as const)), ...(form.process ? [] : (["process"] as const)), ...(going.length ? [] : (["line"] as const)), ...(form.time.trim() ? [] : (["time"] as const))]);
  $effect(() => {
    dirty = !!form.time.trim() || !!form.cost.trim() || Object.keys(form.lines).length > 0;
  });

  /** Its lines are typed over: they'd be lost with another ship's. */
  let held = $state(false);
  function pickShip(id: string) {
    if (id === from?.ship.id) return;
    if (read) return void fit(id);
    held = Object.keys(form.lines).length > 0;
    if (!held) form.ship = id;
  }

  // The terminal's own screen, read into this form (decision 474.1). Nothing is saved: the player
  // checks it and starts the job.
  const capturing = new Capturing();
  const captureHelp = $derived({
    pc: t("refinery.capture.help.pc", { read: t("quarryform.capture.read"), timed: t("quarryform.capture.timed", { s: String(COUNTDOWN_S) }) }),
    device: t("refinery.capture.help.device"),
  });
  /** What the last capture read: a long list is scrolled and captured again, and adds up. With where
   * the ship's contents aren't the same (decision 503.1). */
  let read = $state.raw<SetupRead | null>(null);
  const forShip = (s: SetupRead) => r.ships.find((x) => x.id === s.ship);
  /** The same against a ship's contents as they are now: another one, or this one once it's updated. */
  async function fit(ship: string) {
    const was = read;
    if (!was) return;
    error = null;
    try {
      const s = (await refineryCall<{ suggestion: SetupRead }>({ action: "fit", ship, read: was.read })).suggestion;
      if (read !== was) return; // captured again, or cleared, meanwhile
      read = s;
      form = withLines(form, s, forShip(s));
      if (readNote) readNote = { ...readNote, complete: s.complete, notes: didSayAll(s.notes, s.notes_told) };
    } catch (e) {
      error = sayOf(e);
    }
  }
  let readNote = $state.raw<{ taken: number; complete: boolean; notes: Said[]; bonuses: Record<string, number> } | null>(null);
  async function readScreen(how: How) {
    error = null;
    try {
      const got = await capturing.run(how, (body) => refineryCall<{ suggestion: SetupRead }>({ ...body, ship: form.ship ?? "", before: read?.read ?? null }));
      if (!got) return;
      const s = got.suggestion;
      read = s;
      form = withSetup(form, s, forShip(s));
      held = false;
      readNote = { taken: s.taken, complete: s.complete, notes: didSayAll(s.notes, s.notes_told), bonuses: s.bonuses ?? {} };
    } catch (e) {
      error = sayOf(e);
    }
  }

  /** The station's own bonuses that were read with it: "Iron +8%, Gold −3%". */
  const bonuses = $derived(
    listed(
      Object.entries(readNote?.bonuses ?? {})
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([ore, n]) => `${ore} ${t("amount.percent", { n: n > 0 ? `+${n}` : `−${-n}` })}`),
    ),
  );

  let busy = $state(false);
  // What the agent said went wrong, kept as what to say: it follows the language.
  let error = $state.raw<Said | null>(null);
  async function start() {
    if (!from) return;
    busy = true;
    error = null;
    try {
      await refineryCall({
        action: "start",
        ship: from.ship.id,
        place: at,
        process: form.process,
        minutes,
        cost: paid,
        bonuses: readNote?.bonuses,
        lines: going.map((x) => ({ what: x.l.what, quality: x.l.quality, amount: x.amount, expected: x.yields })),
      });
      if (bonuses) works.again++;
      clear();
      dirty = false;
      ondone();
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
  function clear() {
    form.lines = {};
    form.time = form.cost = "";
    error = null;
    form.place = null;
    held = false;
    readNote = null;
    read = null;
  }
</script>

{#if !from}
  <p class="muted small">{t("refinery.new.no_ships", { tool: t("tool.mining.name") })}</p>
{:else}
  <Chips label={t("refinery.new.from")} value={from.ship.id} onpick={pickShip} options={ships.map((s) => ({ id: s.ship.id, name: s.ship.name, more: t("quarryform.amount.scu", { amount: scu(s.ore.reduce((x, l) => x + l.amount, 0)) }) }))} />
  <div class="capture">
    <CaptureButtons {capturing} label={t("refinery.capture.button")} help={captureHelp} onread={readScreen} />
  </div>
  {#if readNote}
    <div class="readnote" transition:fold class:partial={!readNote.complete || !!readNote.notes.length} role="status">
      <p>{t("refinery.capture.read_at", { complete: readNote.complete ? "yes" : "no", time: when(readNote.taken, { hour: "2-digit", minute: "2-digit" }) })}</p>
      {#each readNote.notes as n, i (i)}<p class="small">{n()}</p>{/each}
      {#if bonuses}<p class="small">{t("refinery.capture.bonuses", { bonuses })}</p>{/if}
    </div>
  {/if}
  {#if read}<ShipDiffers {read} ship={forShip(read)} onchanged={() => fit(from.ship.id)} />{/if}
  <div class="fields">
    <PlaceField bind:value={() => at, (v) => (form.place = v)} label={t("refinery.new.place.label")} first={r.places} />
    {#if better}<p class="better small"><T id={better.away ? "refinery.best.job" : "refinery.best.job_plain"} values={{ place: better.name, percent: t("amount.percent", { n: String(better.more) }), away: whole(better.away ?? 0) }} /></p>{/if}
    <label class="set-field">
      {t("refinery.new.process.label")}
      <select class="set-select" bind:value={form.process}>
        <option value="" disabled>{t("refinery.new.process.pick")}</option>
        {#each r.processes as p (p)}<option value={p}>{p}</option>{/each}
      </select>
    </label>
    <label class="set-field">{t("refinery.new.time.label")}<input class="set-input num" bind:value={form.time} placeholder={t("refinery.new.time.example")} autocomplete="off" /></label>
    <label class="set-field">{t("refinery.new.cost.label")}<input class="set-input num" inputmode="numeric" bind:value={form.cost} placeholder={t("refinery.new.cost.none")} autocomplete="off" /></label>
  </div>

  <div class="lines" role="group" aria-label={t("refinery.new.lines")}>
    <div class="ln head"><span>{t("refinery.head.material")}</span><span class="r two">{t("refinery.new.head.in")}</span><span class="r yh">{t("refinery.new.head.yield")}</span></div>
    {#each rows as x (x.key)}
      <div class="ln" class:off={!x.on}>
        <label class="nm">
          <input type="checkbox" role="switch" class="set-switch" checked={x.on} aria-label={t("refinery.new.line.on", { name: lineName(x.l) })} onchange={(e) => set(x.key, { on: e.currentTarget.checked })} />
          <i class="sw" style:background={oreColour(x.l, slots)}></i>
          <span>{whatName(x.l)} <span class="muted num">{qualityLabel(x.l.quality)}</span></span>
        </label>
        <input class="set-input num" inputmode="numeric" aria-label={t("refinery.new.line.in", { name: lineName(x.l) })} value={x.typed} disabled={!x.on} oninput={(e) => set(x.key, { amount: e.currentTarget.value })} />
        <span class="num of">/ {cscu(x.l.amount)}</span>
        <input class="set-input num" inputmode="numeric" aria-label={t("refinery.new.line.yield", { name: lineName(x.l) })} value={x.out} placeholder="–" disabled={!x.on} oninput={(e) => set(x.key, { out: e.currentTarget.value })} />
      </div>
    {/each}
    {#if from.inert > 0.005}
      <div class="ln off"><span class="nm inert"><i class="sw" style:background="var(--text-3)"></i>{t("tools.inert")}</span><span class="muted small two r">{t("refinery.new.inert")}</span><span class="num amt">{cscu(from.inert)}</span></div>
    {/if}
  </div>
  {#if !rows.length && !read}
    <p class="muted small">{t("refinery.new.ship_empty", { ship: from.ship.name, tool: t("tool.mining.name") })}</p>
  {/if}
  {#if leftOut.length}
    <p class="set-alert warn">{t("refinery.new.left_out", { names: leftOut.map((x) => lineName(x.l)).join(", "), ship: from.ship.name })}</p>
  {/if}

  <div class="foot">
    <span class="said small" class:warn={!!(error || wrong)} aria-live="polite">
      {#if capturing.countdown > 0}{t("quarryform.capture.countdown", { s: String(capturing.countdown) })}{:else if error || wrong}{error ? error() : wrong}{:else if held}{t("refinery.new.held")}{:else}{#if outSum > 0}<T id="refinery.new.sum.in_out" values={{ amount: scu(inSum), out: scu(outSum) }}>{#snippet n(words: string)}<span class="num">{words}</span>{/snippet}</T>{:else}<T id="refinery.new.sum.in" values={{ amount: scu(inSum) }}>{#snippet n(words: string)}<span class="num">{words}</span>{/snippet}</T>{/if}{#if needs.length}{" · "}{t("refinery.new.still_needs", { needs: needs.map((id) => t(`refinery.new.need.${id}`)).join(", ") })}{/if}{/if}
    </span>
    <span class="btns">
      <button type="button" class="set-btn" disabled={!dirty || busy} onclick={clear}>{t("quarryform.clear")}</button>
      <button type="button" class="set-btn primary" disabled={busy || !!wrong || needs.length > 0} onclick={start}>{t("refinery.new.start")}</button>
    </span>
  </div>
{/if}

<style>
  .capture {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .readnote {
    border-left: 3px solid var(--good);
    background: var(--bg-2);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    padding: 6px 10px;
    font-size: 0.84rem;
  }
  .readnote.partial {
    border-left-color: var(--warn);
  }
  .readnote p {
    margin: 0;
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 8px 10px;
  }
  .better {
    grid-column: 1 / -1;
    order: 1;
    color: var(--text-2);
  }
  .lines {
    container-type: inline-size;
    display: flex;
    flex-direction: column;
  }
  .ln {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 5em 3.4em 5.5em;
    gap: 8px;
    align-items: center;
    padding: 5px 0;
    border-bottom: 1px solid var(--line);
    font-size: 0.86rem;
  }
  .ln.head {
    font-size: 0.74rem; /* not a .label: its capitals would make cSCU CSCU */
    color: var(--text-3);
    padding-top: 0;
  }
  .ln.off .nm {
    color: var(--text-3);
  }
  .ln .set-input,
  .r,
  .amt {
    text-align: right;
  }
  .amt {
    padding-right: 9px;
    color: var(--text-3);
  }
  /* The switch and the name are one target. */
  .nm {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    overflow-wrap: anywhere;
    cursor: pointer;
  }
  .nm.inert {
    padding-left: 44px; /* under the names: past the switch */
    cursor: default;
  }
  .sw {
    width: 9px;
    height: 9px;
    border-radius: 2px;
    flex: none;
  }
  .two {
    grid-column: 2 / 4;
  }
  .ln.head .two {
    grid-column: 2;
    white-space: nowrap;
  }
  /* A phone: the name has a line of its own, over its numbers. */
  @container (max-width: 400px) {
    .ln:not(.head) .nm:not(.inert) {
      grid-column: 1 / -1;
    }
    .ln:not(.head) .nm:not(.inert) + .set-input {
      grid-column: 2;
    }
  }
  .yh {
    grid-column: 4;
    white-space: nowrap;
  }
  /* Another language's heads are longer than the numbers under them: each takes the room it
     needs, to the left, and its right edge stays over its column's. */
  :global(:root:not([lang="en"])) .ln.head {
    grid-template-columns: minmax(0, 1fr) minmax(5em, max-content) 3.4em 5.5em;
  }
  :global(:root:not([lang="en"])) .ln.head .yh {
    grid-column: 3 / 5;
    text-align: right;
  }
  .of {
    color: var(--text-3);
    font-size: 0.8rem;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
  }
  .said {
    flex: 1 1 14em;
    min-height: 2.4em; /* room for its second line: Start never moves */
    color: var(--text-2);
  }
  .btns {
    display: flex;
    gap: 8px;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  .warn.said {
    color: var(--warn);
  }
  @media (pointer: coarse) {
    .ln .set-input,
    .fields .set-input,
    .fields .set-select,
    .nm:not(.inert),
    .btns .set-btn {
      min-height: 44px;
    }
  }
</style>
