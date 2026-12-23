<script lang="ts">
  // A new refinery job (decision 309.2), copied from the terminal: one ship, one process,
  // each line on with all or part of it and the yield the terminal shows, in cSCU as it's
  // shown there; then the time and the cost. Inert can't be refined, so it isn't a choice.
  import { untrack } from "svelte";
  import { lineKey, qualityLabel, scu, type MiningState } from "../../../lib/mining";
  import { cscu, lineName, parseCscu, parseTime, refinable, refineryCall, type RefineryState } from "../../../lib/refinery";

  let {
    r,
    m,
    ship = $bindable(),
    dirty = $bindable(false),
    ondone,
  }: {
    r: RefineryState;
    m: MiningState;
    /** The source ship's id. */
    ship: string | null;
    dirty?: boolean;
    ondone: () => void;
  } = $props();

  const ships = $derived(refinable(m));
  const from = $derived(ships.find((s) => s.ship.id === ship) ?? ships.find((s) => s.ship.aboard) ?? ships[0]);

  let place = $state(untrack(() => r.here ?? ""));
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
    [!place.trim() && "the refinery", !process && "the process", !going.length && "a line", !time.trim() && "the time"].filter(Boolean).join(", "),
  );
  $effect(() => {
    dirty = !!time.trim() || !!cost.trim() || Object.keys(draft).length > 0;
  });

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
        place,
        process,
        minutes,
        cost: paid,
        lines: going.map((x) => ({ what: x.l.what, quality: x.l.quality, amount: x.amount, expected: x.yields })),
      });
      draft = {};
      time = cost = "";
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
  }
</script>

{#if !from}
  <p class="muted small">No ore aboard your ships. It's entered in Mining.</p>
{:else}
  <div class="fields">
    <label class="set-field">
      From
      <select class="set-select" value={from.ship.id} disabled={dirty} title={dirty ? "Start this job or clear it first" : undefined} onchange={(e) => (ship = e.currentTarget.value)}>
        {#each ships as s (s.ship.id)}<option value={s.ship.id}>{s.ship.name} · {scu(s.ore.reduce((x, l) => x + l.amount, 0))} SCU of ore</option>{/each}
      </select>
    </label>
    <label class="set-field">
      Refinery
      <input class="set-input" list="refineries" bind:value={place} placeholder="HUR-L1" maxlength="80" />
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
    <div class="ln head"><span></span><span>Material</span><span class="r">In, cSCU</span><span class="r">Yield, cSCU</span></div>
    {#each rows as x (x.key)}
      <div class="ln" class:off={!x.on}>
        <input type="checkbox" class="set-check" checked={x.on} aria-label="Refine {lineName(x.l)}" onchange={(e) => set(x.key, { on: e.currentTarget.checked })} />
        <span class="nm">{x.l.what} <span class="muted num">{qualityLabel(x.l.quality)}</span></span>
        <input class="set-input num" inputmode="numeric" aria-label="{lineName(x.l)}: cSCU in" value={x.typed} disabled={!x.on} oninput={(e) => set(x.key, { amount: e.currentTarget.value })} />
        <input class="set-input num" inputmode="numeric" aria-label="{lineName(x.l)}: yield in cSCU" value={x.out} placeholder="–" disabled={!x.on} oninput={(e) => set(x.key, { out: e.currentTarget.value })} />
      </div>
    {/each}
    {#if from.inert > 0.005}
      <div class="ln off"><span></span><span class="nm">{m.inert}</span><span class="num amt">{cscu(from.inert)}</span><span class="muted small">stays aboard</span></div>
    {/if}
  </div>
  {#if leftOut.length}
    <p class="set-alert warn">Left out: {leftOut.map((x) => lineName(x.l)).join(", ")}. It stays in {from.ship.name} here, but the terminal may not give it back: check your ship after.</p>
  {/if}

  <div class="foot">
    <span class="said small" class:warn={!!(error || wrong)} aria-live="polite">
      {#if error || wrong}{error || wrong}{:else}<span class="num">{scu(inSum)}</span> SCU in{outSum > 0 ? `, ${scu(outSum)} out` : ""}{needs ? ` · still needs ${needs}` : ""}{/if}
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
    display: flex;
    flex-direction: column;
  }
  .ln {
    display: grid;
    grid-template-columns: 30px minmax(0, 1fr) 6.5em 6.5em;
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
  .nm {
    min-width: 0;
    overflow-wrap: anywhere;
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
    .btns .set-btn {
      min-height: 44px;
    }
  }
</style>
