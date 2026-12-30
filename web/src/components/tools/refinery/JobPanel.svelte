<script lang="ts">
  // The job or the refined material picked (decision 309.1). A job: what went in, what's
  // expected, and collecting what came back, in cSCU as the terminal shows it. Before it's
  // ready that's Stop & Collect. Material: where it is, moving it, and taking it off the list.
  import { onMe, placeSaid, samePlace } from "../../../lib/cargo";
  import Ask from "../../settings/Ask.svelte";
  import PlaceField from "../PlaceField.svelte";
  import Chips from "./Chips.svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { t, whole } from "../../../lib/lang/lang.svelte";
  import { oreColour, qualityLabel, scu } from "../../../lib/mining";
  import { cameSaid, cscu, left, lineName, parseCscu, refineryCall, type PickForm, type RJob, type RShip, type RStock } from "../../../lib/refinery";
  import { runsLabel } from "../../../lib/sales";
  import { exact, LEAST, slack } from "../../../lib/scu";
  import { when } from "../../../lib/tools.svelte";
  import { whatName } from "../../../lib/toolwords";
  import { parseAmount, typedAmount, typedExample } from "../../../lib/typed";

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
  // What the agent said went wrong, kept as what to say: it follows the language.
  let error = $state.raw<Said | null>(null);
  async function call(body: Record<string, unknown>) {
    busy = true;
    error = null;
    try {
      await refineryCall(body);
      dirty = false;
      ondone();
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
  // Selling it (decision 327.1): all of it unless less is typed, for what was got in all.
  const all = $derived(stock ? exact(stock.amount) : 0);
  const soldAmount = $derived(form.amount ?? typedAmount(all));
  const soldAt = $derived(form.at ?? here ?? "");
  const movedTo = $derived(form.place ?? (here && !samePlace(here, stock?.place) ? here : ""));
  const amount = $derived(parseAmount(soldAmount));
  const got = $derived(parseAmount(form.got));
  const sellWrong = $derived(
    amount == null || !(amount > LEAST) || amount > all + slack(all) ? t("refinery.stock.sell.bad.amount", { amount: scu(all) }) : got != null && Number.isNaN(got) ? t("refinery.stock.sell.bad.price") : "",
  );
  const collect = () =>
    call({ action: "collect", id: job?.id, got: Object.fromEntries(rows.map((x) => [x.l.id, x.got])), to: form.to === "station" ? null : form.to });
</script>

{#if job}
  <p class="meta small">
    {[job.process, t("refinery.job.from", { ship: job.ship }), job.cost == null ? "" : t("quarryform.amount.auec", { amount: whole(job.cost) }), runsLabel(job.runs)].filter(Boolean).join(" · ")}
  </p>
  <p class="big num" class:ready>{left(job.ready_at, now)}{#if !ready}<small>{t("refinery.job.ready_at", { when: when(job.ready_at, now) })}</small>{/if}</p>
  <div class="lines" role="group" aria-label={t("refinery.job.back.label")}>
    <div class="ln head"><span>{t("refinery.head.material")}</span><span>{t("refinery.job.head.in")}</span><span>{t("refinery.job.head.expected")}</span><span>{writes ? t("refinery.job.head.back") : ""}</span></div>
    {#each rows as x (x.l.id)}
      <div class="ln">
        <span class="nm"><i class="sw" style:background={oreColour({ what: x.l.what, kind: "ore" }, slots)}></i>{whatName(x.l)} <span class="muted num">{qualityLabel(x.l.quality)}</span></span>
        <span class="num r">{cscu(x.l.amount)}</span>
        <span class="num r">{x.l.expected == null ? "–" : cscu(x.l.expected)}</span>
        {#if writes}
          <input class="set-input num" inputmode="numeric" aria-label={t("refinery.job.back.line", { name: lineName(x.l) })} value={shown(x.l.id, x.l.expected)} placeholder="–" oninput={(e) => (form.back = { ...form.back, [x.l.id]: e.currentTarget.value })} />
        {:else}<span></span>{/if}
      </div>
    {/each}
  </div>
  {#if writes}
    <Chips
      label={t("refinery.job.into.label")}
      value={form.to}
      onpick={(id) => (form.to = id)}
      options={[{ id: "station", name: t("refinery.job.into.station", { place: job.place }) }, ...ships.map((s) => ({ id: s.id, name: t("refinery.hold_of", { ship: s.name }) }))]}
    />
    <div class="foot">
      <span class="said small" class:warn={!!(error || wrong)} aria-live="polite">
        {error?.() ||
          (wrong
            ? t("refinery.job.back.bad", { name: lineName(wrong.l), max: String(cscu(wrong.l.amount)) })
            : missing.length
              ? t("refinery.job.back.missing", { names: missing.map((x) => lineName(x.l)).join(", ") })
              : "")}
      </span>
      <span class="btns">
        <Ask class="set-btn" label={t("refinery.job.cancel.open")} question={t("refinery.job.cancel.ask", { ship: job.ship })} yes={t("refinery.job.cancel.yes")} no={t("refinery.keep")} onyes={() => call({ action: "cancel", id: job.id })} />
        {#if ready}
          <button type="button" class="set-btn primary" disabled={busy || !!wrong || missing.length > 0} onclick={collect}>{t("refinery.job.collected")}</button>
        {:else}
          <Ask class="set-btn" label={t("refinery.job.early.open")} disabled={busy || !!wrong || missing.length > 0} question={t("refinery.job.early.ask")} yes={t("refinery.job.early.yes")} no={t("refinery.job.early.no")} onyes={collect} />
        {/if}
      </span>
    </div>
  {/if}
{:else if stock}
  <p class="big num">{scu(stock.amount)} <small>{t("refinery.stock.refined")}</small></p>
  <p class="meta small">
    {[
      stock.ship ? t("refinery.stock.in_hold", { ship: stock.ship_name ?? t("refinery.place.a_ship") }) : onMe(stock.place) ? placeSaid(stock.place!) : stock.place ? t("refinery.stock.at", { place: stock.place }) : t("refinery.place.somewhere"),
      cameSaid(stock, when(stock.since, now)),
      stock.bought ? "" : runsLabel(stock.runs),
    ]
      .filter(Boolean)
      .join(" · ")}
  </p>
  {#if writes}
    <div class="fields" role="group" aria-label={t("refinery.stock.sell.label")}>
      <label class="set-field">{t("refinery.stock.sell.amount")}<input class="set-input num" inputmode="decimal" value={soldAmount} oninput={(e) => (form.amount = e.currentTarget.value)} autocomplete="off" /></label>
      <label class="set-field">{t("refinery.stock.sell.got")}<input class="set-input num" inputmode="numeric" bind:value={form.got} placeholder={typedExample(26000)} autocomplete="off" /></label>
      <PlaceField bind:value={() => soldAt, (v) => (form.at = v)} label={t("sell.where")} placeholder={t("sell.not_entered")} />
    </div>
    <div class="foot">
      <span class="said small" class:warn={!!(error || sellWrong)} aria-live="polite">{error?.() || sellWrong || (got != null && amount ? t("refinery.stock.sell.rate", { price: whole(Math.round(got / amount)) }) : "")}</span>
      <span class="btns">
        <button type="button" class="set-btn primary" disabled={busy || !!sellWrong || got == null} onclick={() => call({ action: "sell", id: stock.id, amount, price: got, place: soldAt })}>{t("sell.why.sold")}</button>
      </span>
    </div>
    <div class="fields apart" role="group" aria-label={t("refinery.stock.move.label")}>
      <label class="set-field">
        {t("refinery.stock.move.to")}
        <select class="set-select" bind:value={form.to}>
          <option value="station">{t("refinery.stock.move.station")}</option>
          {#each ships.filter((s) => s.id !== stock.ship) as s (s.id)}<option value={s.id}>{t("refinery.hold_of", { ship: s.name })}</option>{/each}
        </select>
      </label>
      {#if form.to === "station"}<PlaceField bind:value={() => movedTo, (v) => (form.place = v)} label={t("refinery.stock.move.which")} />{/if}
    </div>
    <div class="foot">
      <span class="btns">
        <button type="button" class="set-btn" disabled={busy || (form.to === "station" && !movedTo.trim())} onclick={() => call({ action: "move", id: stock.id, to: form.to === "station" ? null : form.to, place: movedTo })}>{t("refinery.stock.move.yes")}</button>
      </span>
    </div>
    <div class="marks" role="group" aria-labelledby="refinery-mark-as">
      <span class="label" id="refinery-mark-as">{t("ledger.change.mark")}</span>
      <span class="btns">
        <Ask class="set-btn danger" label={t("refinery.stock.used.open")} question={t("refinery.stock.used.ask", { amount: scu(stock.amount), name: lineName(stock) })} yes={t("refinery.stock.used.yes")} no={t("refinery.keep")} danger onyes={() => call({ action: "remove", id: stock.id, why: "used" })} />
        <Ask class="set-btn danger" label={t("refinery.stock.lost.open")} question={t("refinery.stock.lost.ask", { amount: scu(stock.amount), name: lineName(stock) })} yes={t("refinery.stock.lost.yes")} no={t("refinery.keep")} danger onyes={() => call({ action: "remove", id: stock.id, why: "lost" })} />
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
  /* Another language's choices are longer ("L'inventaire d'une station"): a phone gives the
     pick list the whole row. */
  :global(:root:not([lang="en"])) .fields.apart {
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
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
  /* A row of its own: Move isn't under its label. */
  .marks {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: flex-end;
    gap: 8px 12px;
  }
  .marks .btns {
    margin-left: 0;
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
