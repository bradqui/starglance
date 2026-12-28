<script lang="ts">
  // Did you sell it? At the top of the Ledger and of Refinery, one thing at a time (decisions
  // 410.1, 410.3). Nothing is recorded until a press, and it never opens over anything.
  import type { Thing } from "../../lib/cargo";
  import { fold } from "../../lib/motion";
  import { some, spots, whyAsked, type SaleSeen } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";

  let { seen, now, writes, busy, all = [], auto = false, onsay }: { seen: SaleSeen[]; now: number; writes: boolean; busy: boolean; /** What you have, to say which one it was. */ all?: Thing[]; /** Items' sales are recorded by themselves. */ auto?: boolean; /** The change that answers it. */ onsay: (body: Record<string, unknown>) => void } = $props();

  const s = $derived(seen[0]);
  /** Items: how many were sold. 0: it's a material. */
  const n = $derived(s?.n ?? 0);
  const by = $derived(new Map(all.map((t) => [t.id, t])));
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
  const money = (x: number) => x.toLocaleString("en-US");
  const many = $derived(n > 1 ? `${n} × ${s?.name}` : `your ${s?.name}`);
  const more = $derived(seen.length > 1 ? ` ${seen.length - 1} more to ask about after this.` : "");
  const have = $derived(where.length === 1 ? `You have ${s.have > 1 ? `${s.have}: ` : "it: "}${where[0].label}.` : `You have ${s?.have}.`);
  /** What goes with a yes about items. */
  const how = $derived({ ...(where.length > 1 ? { from: from || where[0].id } : {}), ...(always ? { auto: true } : {}) });
  function openPart() {
    amount = String(n || s.have);
    got = String(s.got);
    part = true;
  }
</script>

{#if s}
  <section class="card panel-frame asked" aria-label="Did you sell it?" transition:fold>
    <div class="words">
      <b>Did you sell {many}?</b>
      {#if n}
        <p class="sub">The game's log shows {n > 1 ? `${n} sold` : "one sold"}{s.place ? ` at ${s.place}` : ""}, {when(s.t, now)}, for {money(s.got)} aUEC{where.length > 1 ? ", but not which" : ""}. {have}{auto ? ` ${whyAsked(s, by)}` : ""}{more}</p>
      {:else}
        <p class="sub">The game's log shows a sale{s.place ? ` at ${s.place}` : ""}, {when(s.t, now)}, for about {money(s.got)} aUEC. You have {s.have.toFixed(2)} SCU.{more}</p>
      {/if}
      {#if writes && n && !auto}
        <label class="always"><input class="set-switch" type="checkbox" role="switch" bind:checked={always} /><span>If yes, record the next ones without asking</span></label>
      {/if}
    </div>
    {#if writes && where.length > 1}
      <label class="set-field which">
        <span>{n > 1 ? "Taken first from" : "Which one?"}</span>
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
        {#if n !== 1}<label class="set-field"><span>{n ? `Sold, of ${n}` : "Sold, SCU"}</span><input class="set-input num" inputmode={n ? "numeric" : "decimal"} maxlength="9" autocomplete="off" placeholder={n ? String(n) : s.have.toFixed(2)} bind:value={amount} /></label>{/if}
        <label class="set-field"><span>Got, aUEC{n === 1 ? "" : " in all"}</span><input class="set-input num" inputmode="numeric" maxlength="13" autocomplete="off" placeholder="Not said" bind:value={got} /></label>
        <div class="acts">
          <button type="button" class="set-btn" onclick={() => (part = false)}>Back</button>
          <button type="submit" class="set-btn primary" disabled={busy || typeof typed === "string"}>{n === 1 ? "Sold" : "Sold these"}</button>
        </div>
        {#if (amount.trim() || n) && typeof typed === "string"}<p class="set-alert warn">{typed}</p>{/if}
      </form>
    {:else if writes}
      <div class="acts">
        <button type="button" class="set-btn primary" disabled={busy} onclick={() => onsay({ action: "sale", id: s.id, ...how })}>{n === 1 ? "Yes, I sold it" : n ? `Yes, all ${n}` : "Yes, all of it"}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={openPart}>{n === 1 ? "Yes, for another price…" : n ? "Some of them…" : "Some of it…"}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={() => onsay({ action: "not_sold", id: s.id })}>No, I still have {n > 1 ? "them" : "it"}</button>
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
