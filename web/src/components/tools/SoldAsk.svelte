<script lang="ts">
  // Did you sell it? At the top of the Ledger and of Refinery, one material at a time (decision
  // 410.1). Nothing is recorded until a press, and it never opens over anything.
  import { fold } from "../../lib/motion";
  import { some, type SaleSeen } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";

  let { seen, now, writes, busy, onsay }: { seen: SaleSeen[]; now: number; writes: boolean; busy: boolean; /** The change that answers it. */ onsay: (body: Record<string, unknown>) => void } = $props();

  const s = $derived(seen[0]);
  let part = $state(false);
  let amount = $state("");
  let got = $state("");
  // Another sale, or another amount of it left: the question starts over.
  const about = $derived(`${s?.id} ${s?.have} ${s?.got}`);
  $effect(() => {
    void about;
    part = false;
  });
  const typed = $derived(s ? some(s, amount, got) : "");
  function openPart() {
    amount = String(s.have);
    got = String(s.got);
    part = true;
  }
</script>

{#if s}
  <section class="card panel-frame asked" aria-label="Did you sell it?" transition:fold>
    <div class="words">
      <b>Did you sell your {s.name}?</b>
      <p class="sub">The game's log shows a sale{s.place ? ` at ${s.place}` : ""}, {when(s.t, now)}, for about {s.got.toLocaleString("en-US")} aUEC. You have {s.have.toFixed(2)} SCU.{seen.length > 1 ? ` ${seen.length - 1} more to ask about after this.` : ""}</p>
    </div>
    {#if writes && part}
      <form
        onsubmit={(e) => {
          e.preventDefault();
          if (typeof typed !== "string") onsay({ action: "sale", id: s.id, ...typed });
        }}
      >
        <label class="set-field"><span>Sold, SCU</span><input class="set-input num" inputmode="decimal" maxlength="9" autocomplete="off" placeholder={s.have.toFixed(2)} bind:value={amount} /></label>
        <label class="set-field"><span>Got, aUEC in all</span><input class="set-input num" inputmode="numeric" maxlength="13" autocomplete="off" placeholder="Not said" bind:value={got} /></label>
        <div class="acts">
          <button type="button" class="set-btn" onclick={() => (part = false)}>Back</button>
          <button type="submit" class="set-btn primary" disabled={busy || typeof typed === "string"}>Sold these</button>
        </div>
        {#if amount.trim() && typeof typed === "string"}<p class="set-alert warn">{typed}</p>{/if}
      </form>
    {:else if writes}
      <div class="acts">
        <button type="button" class="set-btn primary" disabled={busy} onclick={() => onsay({ action: "sale", id: s.id })}>Yes, all of it</button>
        <button type="button" class="set-btn" disabled={busy} onclick={openPart}>Some of it…</button>
        <button type="button" class="set-btn" disabled={busy} onclick={() => onsay({ action: "not_sold", id: s.id })}>No, I still have it</button>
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
</style>
