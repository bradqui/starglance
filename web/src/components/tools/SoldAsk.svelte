<script lang="ts">
  // Did you sell it? At the top of the Ledger and of Refinery, one thing at a time (decisions
  // 410.1, 410.3). Nothing is recorded until a press, and it never opens over anything.
  import type { Thing } from "../../lib/cargo";
  import { t, whole } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import { scuText } from "../../lib/scu";
  import { some, spots, whyAsked, type SaleSeen } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";
  import { typedAmount } from "../../lib/typed";

  let { seen, now, writes, busy, all = [], auto = false, onsay }: { seen: SaleSeen[]; now: number; writes: boolean; busy: boolean; /** What you have, to say which one it was. */ all?: Thing[]; /** Items' sales are recorded by themselves. */ auto?: boolean; /** The change that answers it. */ onsay: (body: Record<string, unknown>) => void } = $props();

  const s = $derived(seen[0]);
  /** Items: how many were sold. 0: it's a material. */
  const n = $derived(s?.n ?? 0);
  const by = $derived(new Map(all.map((thing) => [thing.id, thing])));
  const where = $derived(s && n ? spots(s, by) : []);
  let part = $state(false);
  let amount = $state("");
  let got = $state("");
  let always = $state(false);
  let from = $state("");
  // Another sale, or another amount of it left: the question starts over.
  const about = $derived(`${s?.id} ${s?.have} ${s?.got}`);
  $effect(() => {
    void about;
    part = false;
    always = false;
    from = "";
  });
  const typed = $derived(s ? some(s, amount, got) : "");
  // What the paragraph under the question says, a sentence at a time: what the log shows, what
  // you have, why you're asked (items, while their sales are recorded by themselves) and how
  // many more there are to ask about.
  const placed = $derived(s?.place ? "yes" : "no");
  const shows = $derived(
    !s
      ? ""
      : n
        ? t("sell.after.log.items", { n, placed, place: s.place ?? "", when: when(s.t, now), got: whole(s.got), unsure: where.length > 1 ? "yes" : "no" })
        : t("sell.after.log.material", { placed, place: s.place ?? "", when: when(s.t, now), got: whole(s.got) }),
  );
  const have = $derived(
    !s
      ? ""
      : !n
        ? t("sell.after.have.scu", { amount: scuText(s.have) })
        : where.length === 1
          ? t("sell.after.have.at", { many: s.have > 1 ? "yes" : "no", n: String(s.have), where: where[0].label })
          : t("sell.after.have.count", { n: String(s.have) }),
  );
  const why = $derived(s && n && auto ? whyAsked(s, by) : "");
  const more = $derived(seen.length > 1 ? t("sell.after.more", { n: seen.length - 1 }) : "");
  /** What goes with a yes about items. */
  const how = $derived({ ...(where.length > 1 ? { from: from || where[0].id } : {}), ...(always ? { auto: true } : {}) });
  function openPart() {
    amount = n ? String(n) : typedAmount(s.have);
    got = String(s.got);
    part = true;
  }
</script>

{#if s}
  <section class="card panel-frame asked" aria-label={t("sell.after.label")} transition:fold>
    <div class="words">
      <b>{t("sell.after.ask", { many: n > 1 ? "yes" : "no", n: String(n), name: s.name })}</b>
      <p class="sub">{shows} {have}{#if why}{" "}{why}{/if}{#if more}{" "}{more}{/if}</p>
      {#if writes && n && !auto}
        <label class="always"><input class="set-switch" type="checkbox" role="switch" bind:checked={always} /><span>{t("sell.after.always")}</span></label>
      {/if}
    </div>
    {#if writes && where.length > 1}
      <label class="set-field which">
        <span>{n > 1 ? t("sell.after.which.first") : t("sell.after.which.one")}</span>
        <select class="set-select" value={from || where[0].id} onchange={(e) => (from = e.currentTarget.value)}>{#each where as x (x.id)}<option value={x.id}>{x.label}</option>{/each}</select>
      </label>
    {/if}
    {#if writes && part}
      <form
        onsubmit={(e) => {
          e.preventDefault();
          if (typeof typed !== "string") onsay({ action: "sale", id: s.id, ...typed, ...how });
        }}
      >
        {#if n !== 1}<label class="set-field"><span>{n ? t("sell.after.field.of", { n: String(n) }) : t("sell.after.field.scu")}</span><input class="set-input num" inputmode={n ? "numeric" : "decimal"} maxlength="9" autocomplete="off" placeholder={n ? String(n) : typedAmount(s.have)} bind:value={amount} /></label>{/if}
        <label class="set-field"><span>{n === 1 ? t("sell.after.field.got") : t("sell.after.field.got_all")}</span><input class="set-input num" inputmode="numeric" maxlength="13" autocomplete="off" placeholder={t("sell.after.field.unsaid")} bind:value={got} /></label>
        <div class="acts">
          <button type="button" class="set-btn" onclick={() => (part = false)}>{t("kit.back")}</button>
          <button type="submit" class="set-btn primary" disabled={busy || typeof typed === "string"}>{n === 1 ? t("sell.after.done.one") : t("sell.after.done.these")}</button>
        </div>
        {#if (amount.trim() || n) && typeof typed === "string"}<p class="set-alert warn">{typed}</p>{/if}
      </form>
    {:else if writes}
      <div class="acts">
        <button type="button" class="set-btn primary" disabled={busy} onclick={() => onsay({ action: "sale", id: s.id, ...how })}>{n === 1 ? t("sell.after.yes.one") : n ? t("sell.after.yes.count", { n: String(n) }) : t("sell.after.yes.all")}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={openPart}>{n === 1 ? t("sell.after.part.price") : n ? t("sell.after.part.them") : t("sell.after.part.it")}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={() => onsay({ action: "not_sold", id: s.id })}>{n > 1 ? t("sell.after.no.them") : t("sell.after.no.it")}</button>
      </div>
    {/if}
  </section>
{/if}

<style>
  .asked {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px 20px;
    flex: none;
    padding: 10px 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--panel);
    font-size: 0.9rem;
  }
  .words {
    flex: 1 1 320px;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  p {
    margin: 2px 0 0;
  }
  .sub {
    color: var(--text-2);
    font-size: 0.8rem;
  }
  .always {
    display: flex;
    align-items: center;
    gap: 8px;
    width: fit-content;
    margin-top: 8px;
    font-size: 0.8rem;
    cursor: pointer;
  }
  .which {
    flex: 0 1 260px;
    min-width: 0;
  }
  .which select {
    max-width: 100%;
  }
  .acts,
  form {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 8px;
  }
  form .set-field {
    flex: 1 1 110px;
    max-width: 180px;
  }
  form .set-alert {
    flex: 1 0 100%;
  }
  @media (pointer: coarse) {
    .always {
      min-height: 44px;
      margin-top: 0;
    }
  }
</style>
