<script lang="ts">
  // The job or the refined material picked (decision 309.1). A job: what went in, what's
  // expected, and collecting what came back, in cSCU as the terminal shows it. Before it's
  // ready that's Stop & Collect. Material: where it is, moving it, and taking it off the list.
  import Ask from "../../settings/Ask.svelte";
  import Chips from "./Chips.svelte";
  import { oreColour, qualityLabel, scu } from "../../../lib/mining";
  import { cameSaid, cscu, left, lineName, parseCscu, refineryCall, type PickForm, type RJob, type RShip, type RStock } from "../../../lib/refinery";
  import { parseAmount, runsLabel } from "../../../lib/sales";
  import { when } from "../../../lib/tools.svelte";

  let {
    job,
    stock,
    ships,
    here = null,
    form = $bindable(),
    now,
    writes,
    slots,
    dirty = $bindable(false),
    ondone,
  }: {
    job?: RJob;
    stock?: RStock;
    ships: RShip[];
    /** Where you are now, in the game. */
    here?: string | null;
    form: PickForm;
    now: number;
    writes: boolean;
    /** Each material's colour slot. */
    slots: Record<string, number>;
    dirty?: boolean;
    ondone: () => void;
  } = $props();

  const ready = $derived(!!job && job.ready_at <= now);
  // The terminal's own yield to start from, once it's done; stopped early it's anyone's guess.
  const shown = (id: string, exp: number | null) => form.back[id] ?? (ready && exp != null ? String(cscu(exp)) : "");
  const rows = $derived(
    (job?.lines ?? []).map((l) => {
      const got = parseCscu(shown(l.id, l.expected));
      return { l, got, bad: got != null && (Number.isNaN(got) || cscu(got) > cscu(l.amount)) };
    }),
  );
  const wrong = $derived(rows.find((x) => x.bad));
  const missing = $derived(rows.filter((x) => x.got == null));
  $effect(() => {
    dirty = Object.keys(form.back).length > 0 || !!form.got.trim() || form.amount != null;
  });

  let busy = $state(false);
  let error = $state("");
  async function call(body: Record<string, unknown>) {
    busy = true;
    error = "";
    try {
      await refineryCall(body);
      dirty = false;
      ondone();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  // Selling it (decision 327.1): all of it unless less is typed, for what was got in all.
  const all = $derived(!stock ? 0 : stock.amount < 0.005 ? stock.amount : Math.round(stock.amount * 100) / 100);
  const soldAmount = $derived(form.amount ?? String(all));
  const soldAt = $derived(form.at ?? here ?? "");
  const amount = $derived(parseAmount(soldAmount));
  const got = $derived(parseAmount(form.got));
  const sellWrong = $derived(
    amount == null || !(amount >= Math.min(0.005, all)) || amount > all + 0.006 ? `Up to ${scu(all)} SCU.` : got != null && Number.isNaN(got) ? "What you got is a number, 26000." : "",
  );
  const collect = () =>
    call({ action: "collect", id: job?.id, got: Object.fromEntries(rows.map((x) => [x.l.id, x.got])), to: form.to === "station" ? null : form.to });
</script>

{#if job}
  <p class="meta small">
    {[job.process, `from ${job.ship}`, job.cost == null ? "" : `${job.cost.toLocaleString()} aUEC`, runsLabel(job.runs)].filter(Boolean).join(" · ")}
  </p>
  <p class="big num" class:ready>{left(job.ready_at, now)}{#if !ready}<small>ready {when(job.ready_at, now)}</small>{/if}</p>
  <div class="lines" role="group" aria-label="What came back, in cSCU">
    <div class="ln head"><span>Material</span><span>In</span><span>Expected</span><span>{writes ? "Back, cSCU" : ""}</span></div>
    {#each rows as x (x.l.id)}
      <div class="ln">
        <span class="nm"><i class="sw" style:background={oreColour({ what: x.l.what, kind: "ore" }, slots)}></i>{x.l.what} <span class="muted num">{qualityLabel(x.l.quality)}</span></span>
        <span class="num r">{cscu(x.l.amount)}</span>
        <span class="num r">{x.l.expected == null ? "–" : cscu(x.l.expected)}</span>
        {#if writes}
          <input class="set-input num" inputmode="numeric" aria-label="{lineName(x.l)}: cSCU back" value={shown(x.l.id, x.l.expected)} placeholder="–" oninput={(e) => (form.back = { ...form.back, [x.l.id]: e.currentTarget.value })} />
        {:else}<span></span>{/if}
      </div>
    {/each}
  </div>
  {#if writes}
    <Chips label="Collect into" value={form.to} onpick={(id) => (form.to = id)} options={[{ id: "station", name: `${job.place}'s inventory` }, ...ships.map((s) => ({ id: s.id, name: `${s.name}'s hold` }))]} />
    <div class="foot">
      <span class="said small" class:warn={!!(error || wrong)} aria-live="polite">
        {error || (wrong ? `${lineName(wrong.l)}: at most ${cscu(wrong.l.amount)} cSCU, a whole number.` : missing.length ? `Still needs what came back of ${missing.map((x) => lineName(x.l)).join(", ")}.` : "")}
      </span>
      <span class="btns">
        <Ask class="set-btn" label="Entered wrong…" question="Take this job off? Its ore goes back in {job.ship}." yes="Put it back" no="Keep it" onyes={() => call({ action: "cancel", id: job.id })} />
        {#if ready}
          <button type="button" class="set-btn primary" disabled={busy || !!wrong || missing.length > 0} onclick={collect}>Collected</button>
        {:else}
          <Ask class="set-btn" label="Stopped early…" disabled={busy || !!wrong || missing.length > 0} question="Only what came back is kept, and the job ends." yes="Stopped and collected" no="Keep it running" onyes={collect} />
        {/if}
      </span>
    </div>
  {/if}
{:else if stock}
  <p class="big num">{scu(stock.amount)} <small>SCU refined</small></p>
  <p class="meta small">
    {[stock.ship ? `in ${stock.ship_name}'s hold` : stock.place ? `at ${stock.place}` : "Somewhere", cameSaid(stock, when(stock.since, now)), stock.bought ? "" : runsLabel(stock.runs)].filter(Boolean).join(" · ")}
  </p>
  {#if writes}
    <div class="fields" role="group" aria-label="Sell it">
      <label class="set-field">Sold, SCU<input class="set-input num" inputmode="decimal" value={soldAmount} oninput={(e) => (form.amount = e.currentTarget.value)} autocomplete="off" /></label>
      <label class="set-field">Got, aUEC in all<input class="set-input num" inputmode="numeric" bind:value={form.got} placeholder="26,000" autocomplete="off" /></label>
      <label class="set-field">Where<input class="set-input" value={soldAt} oninput={(e) => (form.at = e.currentTarget.value)} placeholder="Not entered" maxlength="80" /></label>
    </div>
    <div class="foot">
      <span class="said small" class:warn={!!(error || sellWrong)} aria-live="polite">{error || sellWrong || (got != null && amount ? `${Math.round(got / amount).toLocaleString()} aUEC an SCU` : "")}</span>
      <span class="btns">
        <button type="button" class="set-btn primary" disabled={busy || !!sellWrong || got == null} onclick={() => call({ action: "sell", id: stock.id, amount, price: got, place: soldAt })}>Sold</button>
      </span>
    </div>
    <div class="fields apart" role="group" aria-label="Move it">
      <label class="set-field">
        Move to
        <select class="set-select" bind:value={form.to}>
          <option value="station">A station's inventory</option>
          {#each ships.filter((s) => s.id !== stock.ship) as s (s.id)}<option value={s.id}>{s.name}'s hold</option>{/each}
        </select>
      </label>
      {#if form.to === "station"}<label class="set-field">Which station<input class="set-input" bind:value={form.place} placeholder="Area18" maxlength="80" /></label>{/if}
    </div>
    <div class="foot">
      <span class="btns">
        <Ask class="set-btn danger" label="Used" question="Take {scu(stock.amount)} SCU of {lineName(stock)} off your list, as used?" yes="It's used" no="Keep it" danger onyes={() => call({ action: "remove", id: stock.id, why: "used" })} />
        <Ask class="set-btn danger" label="Lost" question="Take {scu(stock.amount)} SCU of {lineName(stock)} off your list, as lost?" yes="It's lost" no="Keep it" danger onyes={() => call({ action: "remove", id: stock.id, why: "lost" })} />
        <button type="button" class="set-btn" disabled={busy || (form.to === "station" && !form.place.trim())} onclick={() => call({ action: "move", id: stock.id, to: form.to === "station" ? null : form.to, place: form.place })}>Move</button>
      </span>
    </div>
  {/if}
{/if}

<style>
  .apart {
    border-top: 1px solid var(--line);
    padding-top: 12px;
  }
  .meta {
    color: var(--text-2);
  }
  .big {
    margin: 0;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.5rem;
  }
  .big small {
    margin-left: 0.5em;
    font-size: 0.8rem;
    font-weight: 400;
    color: var(--text-3);
  }
  .big.ready {
    color: var(--good);
  }
  .lines {
    display: flex;
    flex-direction: column;
  }
  .ln {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 4em 5.5em 6.5em;
    gap: 8px;
    align-items: center;
    padding: 5px 0;
    border-bottom: 1px solid var(--line);
    font-size: 0.86rem;
  }
  .ln.head {
    font-size: 0.74rem;
    color: var(--text-3);
    padding-top: 0;
  }
  .ln.head span:not(:first-child),
  .r,
  .ln .set-input {
    text-align: right;
  }
  .nm {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .sw {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
    margin-right: 7px;
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 8px 10px;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
  }
  .said {
    flex: 1 1 12em;
    min-height: 2.4em;
    color: var(--text-2);
  }
  .said.warn {
    color: var(--warn);
  }
  .btns {
    margin-left: auto;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  @media (pointer: coarse) {
    .ln .set-input,
    .fields .set-input,
    .set-field .set-select,
    .btns :global(.set-btn) {
      min-height: 44px;
    }
  }
</style>
