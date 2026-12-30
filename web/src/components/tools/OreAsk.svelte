<script lang="ts">
  // Did you sell raw ore? At the top of Quarry, whose sales those are, and of the Ledger, which leads
  // there (decision 446.1). The game's log says no more than that some was sold, so the answer is
  // Quarry's own form for a sale: once one is recorded, the question is gone.
  import type { Snippet } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import type { OreSeen } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";

  let { seen, now, writes, busy, say, open = false, onsay, onno, form }: { seen: OreSeen; now: number; writes: boolean; busy: boolean; /** What the button that leads to the form says. */ say: string; /** The form is shown in place of the buttons. */ open?: boolean; onsay: () => void; onno: () => void; form?: Snippet } = $props();
</script>

<section class="card panel-frame asked" aria-label={t("sell.ore.ask")} transition:fold>
  <div class="words">
    <b>{t("sell.ore.ask")}</b>
    <p class="sub">{t("sell.ore.log", { placed: seen.place ? "yes" : "no", place: seen.place ?? "", when: when(seen.t, now) })}</p>
  </div>
  {#if writes && open && form}
    <div class="form">{@render form()}</div>
  {:else if writes}
    <div class="acts">
      <button type="button" class="set-btn primary" disabled={busy} onclick={onsay}>{say}</button>
      <button type="button" class="set-btn" disabled={busy} onclick={onno}>{t("sell.after.no.it")}</button>
    </div>
  {/if}
</section>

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
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .form {
    display: flex;
    flex: 1 0 100%;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .form > :global(*) {
    max-width: 640px;
  }
</style>
