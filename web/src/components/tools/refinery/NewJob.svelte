<script lang="ts">
  // A new refinery job (decision 309.2), copied from the terminal: one ship, one process,
  // each line on with all or part of it and the yield the terminal shows, in cSCU as it's
  // shown there; then the time and the cost. Inert can't be refined, so it isn't a choice.
  import { untrack } from "svelte";
  import Chips from "./Chips.svelte";
  import { lineKey, oreColour, qualityLabel, scu, type MiningState } from "../../../lib/mining";
  import { cscu, lineName, parseCscu, parseTime, refinable, refineryCall, type RefineryState } from "../../../lib/refinery";

  let {
    r,
    m,
    ship = $bindable(),
    place = $bindable(null),
    slots,
    dirty = $bindable(false),
    ondone,
  }: {
    r: RefineryState;
    m: MiningState;
    /** The source ship's id. */
    ship: string | null;
    /** The refinery typed; null: nothing yet, so where the game says you are. */
    place?: string | null;
    /** Each material's colour slot. */
    slots: Record<string, number>;
    dirty?: boolean;
    ondone: () => void;
  } = $props();

  const ships = $derived(refinable(m));
  const from = $derived(ships.find((s) => s.ship.id === ship) ?? ships.find((s) => s.ship.aboard) ?? ships[0]);

  const at = $derived(place ?? r.here ?? "");
  let process = $state(untrack(() => r.jobs[r.jobs.length - 1]?.process ?? r.done[0]?.process ?? ""));
  let time = $state("");
  let cost = $state("");
  let draft = $state<Record<string, { on?: boolean; amount?: string; out?: string }>>({});
  function set(key: string, change: { on?: boolean; amount?: string; out?: string }) {
    draft = { ...draft, [key]: { ...draft[key], ...change } };
  }

  const rows = $derived(
    (from?.ore ?? []).map((l) => {
      const key = lineKey(l);
      const d = draft[key] ?? {};
      const on = d.on ?? true;
      const amount = parseCscu(d.amount ?? String(cscu(l.amount)));
      const out = parseCscu(d.out ?? "");
      const bad = !on
        ? ""
        : amount == null || Number.isNaN(amount) || cscu(amount) > cscu(l.amount)
          ? `${lineName(l)}: 1 to ${cscu(l.amount)} cSCU goes in.`
          : out != null && (Number.isNaN(out) || out > amount)
            ? `${lineName(l)}: the yield is a whole number of cSCU, less than what goes in.`
            : "";
      return { l, key, on, typed: d.amount ?? String(cscu(l.amount)), out: d.out ?? "", amount: amount ?? 0, yields: out, bad };
    }),
  );
  const going = $derived(rows.filter((x) => x.on && x.amount > 0));
  const leftOut = $derived(rows.filter((x) => !x.on || (!x.bad && cscu(x.amount) < cscu(x.l.amount))));
  const minutes = $derived(parseTime(time));
  const paid = $derived(cost.trim() ? Number(cost.replace(/[,\s]/g, "")) : null);
  const inSum = $derived(going.reduce((x, y) => x + (Number.isNaN(y.amount) ? 0 : y.amount), 0));
  const outSum = $derived(going.reduce((x, y) => x + (y.yields && !Number.isNaN(y.yields) ? y.yields : 0), 0));

  /** What's wrong with something typed; what's only missing is in `needs`. */
  const wrong = $derived(
    rows.find((x) => x.bad)?.bad ||
      (time.trim() && !(minutes > 0) ? "Time as the terminal shows it: 9h 20m." : "") ||
      (paid != null && !(paid >= 0) ? "The cost is a number." : ""),
  );
  const needs = $derived(
    [!at.trim() && "the refinery", !process && "the process", !going.length && "a line", !time.trim() && "the time"].filter(Boolean).join(", "),
  );
  $effect(() => {
    dirty = !!time.trim() || !!cost.trim() || Object.keys(draft).length > 0;
  });

  /** Its lines are typed over: they'd be lost with another ship's. */
  let held = $state(false);
  function pickShip(id: string) {
    if (id === from?.ship.id) return;
    held = Object.keys(draft).length > 0;
    if (!held) ship = id;
  }

  let busy = $state(false);
  let error = $state("");
  async function start() {
    if (!from) return;
    busy = true;
    error = "";
    try {
      await refineryCall({
        action: "start",
        ship: from.ship.id,
        place: at,
        process,
        minutes,
        cost: paid,
        lines: going.map((x) => ({ what: x.l.what, quality: x.l.quality, amount: x.amount, expected: x.yields })),
      });
      clear();
      dirty = false;
      ondone();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  function clear() {
    draft = {};
    time = cost = error = "";
    place = null;
    held = false;
  }
</script>

{#if !from}
  <p class="muted small">No ore aboard your ships. It's entered in Mining.</p>
{:else}
  <Chips label="From" value={from.ship.id} onpick={pickShip} options={ships.map((s) => ({ id: s.ship.id, name: s.ship.name, more: `${scu(s.ore.reduce((x, l) => x + l.amount, 0))} SCU` }))} />
  <div class="fields">
    <label class="set-field">
      Refinery
      <input class="set-input" list="refineries" value={at} oninput={(e) => (place = e.currentTarget.value)} placeholder="HUR-L1" maxlength="80" />
      <datalist id="refineries">{#each r.places as p (p)}<option value={p}></option>{/each}</datalist>
    </label>
    <label class="set-field">
      Process
      <select class="set-select" bind:value={process}>
        <option value="" disabled>Pick one</option>
        {#each r.processes as p (p)}<option value={p}>{p}</option>{/each}
      </select>
    </label>
    <label class="set-field">Time<input class="set-input num" bind:value={time} placeholder="9h 20m" autocomplete="off" /></label>
    <label class="set-field">Cost, aUEC<input class="set-input num" inputmode="numeric" bind:value={cost} placeholder="Not entered" autocomplete="off" /></label>
  </div>

  <div class="lines" role="group" aria-label="What goes in, in cSCU">
    <div class="ln head"><span>Material</span><span class="r two">In, cSCU</span><span class="r yh">Yield, cSCU</span></div>
    {#each rows as x (x.key)}
      <div class="ln" class:off={!x.on}>
        <label class="nm">
          <input type="checkbox" role="switch" class="set-switch" checked={x.on} aria-label="Refine {lineName(x.l)}" onchange={(e) => set(x.key, { on: e.currentTarget.checked })} />
          <i class="sw" style:background={oreColour(x.l, slots)}></i>
          <span>{x.l.what} <span class="muted num">{qualityLabel(x.l.quality)}</span></span>
        </label>
        <input class="set-input num" inputmode="numeric" aria-label="{lineName(x.l)}: cSCU in" value={x.typed} disabled={!x.on} oninput={(e) => set(x.key, { amount: e.currentTarget.value })} />
        <span class="num of">/ {cscu(x.l.amount)}</span>
        <input class="set-input num" inputmode="numeric" aria-label="{lineName(x.l)}: yield in cSCU" value={x.out} placeholder="–" disabled={!x.on} oninput={(e) => set(x.key, { out: e.currentTarget.value })} />
      </div>
    {/each}
    {#if from.inert > 0.005}
      <div class="ln off"><span class="nm inert"><i class="sw" style:background="var(--text-3)"></i>{m.inert}</span><span class="muted small two r">stays aboard</span><span class="num amt">{cscu(from.inert)}</span></div>
    {/if}
  </div>
  {#if leftOut.length}
    <p class="set-alert warn">Left out: {leftOut.map((x) => lineName(x.l)).join(", ")}. It stays in {from.ship.name} here, but the terminal may not give it back: check your ship after.</p>
  {/if}

  <div class="foot">
    <span class="said small" class:warn={!!(error || wrong)} aria-live="polite">
      {#if error || wrong}{error || wrong}{:else if held}Clear this first to change ship.{:else}<span class="num">{scu(inSum)}</span> SCU in{outSum > 0 ? `, ${scu(outSum)} out` : ""}{needs ? ` · still needs ${needs}` : ""}{/if}
    </span>
    <span class="btns">
      <button type="button" class="set-btn" disabled={!dirty || busy} onclick={clear}>Clear</button>
      <button type="button" class="set-btn primary" disabled={busy || !!wrong || !!needs} onclick={start}>Start job</button>
    </span>
  </div>
{/if}

<style>
  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 8px 10px;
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
    gap: 6px;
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
