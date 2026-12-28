<script lang="ts">
  // What the game's log says you bought, on the line that wants it (decision 407.2): counted at
  // a press where you're asked first; or, with `question`, what Got it asks when you bought some
  // just now, right under the button that was pressed.
  import { justBought, offered, type Purchase } from "../../../lib/justbought";
  import { t } from "../../../lib/lang/lang.svelte";
  import { changeShopping, heldAt, much, shopping } from "../../../lib/shopping.svelte";
  import { changeFailed, changeSaid, toolCall, type Changed } from "../../../lib/tools.svelte";

  let {
    need,
    unit,
    rows,
    now,
    writes,
    question = false,
    asking = $bindable(null),
    onmore,
  }: {
    need: string;
    unit: string;
    /** The purchases in the Ledger. */
    rows: Purchase[];
    now: number;
    writes: boolean;
    question?: boolean;
    /** How much Got it was pressed for, while it asks; null: it doesn't. */
    asking?: number | null;
    /** They're more than what was bought. */
    onmore?: () => void;
  } = $props();

  const wants = $derived(offered(rows, need));
  const just = $derived(justBought(rows, need, now));
  const count = (p: Purchase) => changeShopping({ action: "count", need, purchase: p.id });
  async function not(p: Purchase) {
    try {
      const out = await toolCall<Changed>("cargo", { action: "not_for_list", id: p.id });
      // Its Undo is the Ledger's: here it's only said.
      shopping.said = { ...changeSaid(out), undo: null };
    } catch (e) {
      shopping.said = changeFailed(e);
    }
  }
  /** Its buttons can be under the edge of a low window. */
  const seen = (el: HTMLElement) => el.scrollIntoView({ block: "nearest" });
  function same() {
    asking = null;
    if (just?.asks) void count(just.last);
    else shopping.said = { say: () => t("req.bought.same"), undo: null, error: false };
  }
  const one = $derived(unit === "count");
  /** The question, by how many are asked about and how many were bought: one of each is said
   * in a word, and an amount (SCU) is never "these". */
  const how = $derived(!one ? "amount" : `${asking === 1 ? "one" : "many"}_${just?.n === 1 ? "one" : "many"}`);
</script>

{#if question}
  {#if asking !== null && just}
  <section class="ask under" {@attach seen} role="group" aria-label={t("req.bought.ask.label")}>
    <p>
      <b>{t("req.bought.ask.said", { how, amount: much(asking, unit), bought: much(just.n, unit) })}</b>
      <span class="sub">{t("req.bought.ask.where", { where: heldAt(just.last), counted: just.asks ? "no" : "yes" })}</span>
    </p>
    <div class="btns">
      <button type="button" class="set-btn primary" disabled={shopping.busy} onclick={() => ((asking = null), onmore?.())}>{t("req.bought.ask.yes", { one: asking === 1 && one ? "yes" : "no", amount: much(asking, unit) })}</button>
      <button type="button" class="set-btn" disabled={shopping.busy} onclick={same}>{t("req.bought.ask.no", { which: !one ? "amount" : just.n === 1 ? "one" : "many" })}</button>
    </div>
  </section>
  {/if}
{:else}
  {#each wants as p (p.id)}
    <section class="ask">
      <p><b>{t("req.bought.offer.said", { amount: much(p.n, unit), where: heldAt(p) })}</b>{#if writes}{" "}{t("req.bought.offer.ask")}{/if}</p>
      {#if writes}
        <div class="btns">
          <button type="button" class="set-btn primary" disabled={shopping.busy} onclick={() => count(p)}>{t("req.bought.offer.count")}</button>
          <button type="button" class="set-btn" disabled={shopping.busy} onclick={() => not(p)}>{t("req.bought.offer.not")}</button>
        </div>
      {/if}
    </section>
  {/each}
{/if}

<style>
  .ask {
    padding: 12px 0;
    border-top: 1px solid var(--line);
    font-size: 0.88rem;
  }
  .under {
    margin-top: 12px;
    padding-bottom: 0;
  }
  p {
    margin: 0 0 8px;
  }
  .sub {
    display: block;
    margin-top: 2px;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .btns {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
</style>
