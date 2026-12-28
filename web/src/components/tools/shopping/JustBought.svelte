<script lang="ts">
  // What the game's log says you bought, on the line that wants it (decision 407.2): counted at
  // a press where you're asked first; or, with `question`, what Got it asks when you bought some
  // just now, right under the button that was pressed.
  import { justBought, offered, type Purchase } from "../../../lib/justbought";
  import { changeShopping, heldAt, much, shopping } from "../../../lib/shopping.svelte";
  import { toolCall } from "../../../lib/tools.svelte";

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
      const out = await toolCall<{ said: string }>("cargo", { action: "not_for_list", id: p.id });
      // Its Undo is the Ledger's: here it's only said.
      shopping.said = { text: out.said, undo: null, error: false };
    } catch (e) {
      shopping.said = { text: (e as Error).message, undo: null, error: true };
    }
  }
  /** Its buttons can be under the edge of a low window. */
  const seen = (el: HTMLElement) => el.scrollIntoView({ block: "nearest" });
  function same() {
    asking = null;
    if (just?.asks) void count(just.last);
    else shopping.said = { text: "Nothing added: what you bought is counted already.", undo: null, error: false };
  }
</script>

{#if question}
  {#if asking !== null && just}
  <section class="ask under" {@attach seen} role="group" aria-label="Is this more than what you just bought?">
    <p>
      <b>{asking === 1 && unit === "count" ? "Is this one more" : `${unit === "count" ? "Are these" : "Is this"} ${much(asking, unit)} more`}, besides the {just.n === 1 && unit === "count" ? "one" : much(just.n, unit)} you just bought?</b>
      <span class="sub">Bought {heldAt(just.last)}. {just.asks ? "It isn't counted yet." : "That's counted already."}</span>
    </p>
    <div class="btns">
      <button type="button" class="set-btn primary" disabled={shopping.busy} onclick={() => ((asking = null), onmore?.())}>{asking === 1 && unit === "count" ? "Yes, one more" : `Yes, ${much(asking, unit)} more`}</button>
      <button type="button" class="set-btn" disabled={shopping.busy} onclick={same}>No, I meant {unit !== "count" ? "that" : just.n === 1 ? "that one" : "those"}</button>
    </div>
  </section>
  {/if}
{:else}
  {#each wants as p (p.id)}
    <section class="ask">
      <p><b>You bought {much(p.n, unit)} {heldAt(p)}.</b> {writes ? "Count it for this list?" : ""}</p>
      {#if writes}
        <div class="btns">
          <button type="button" class="set-btn primary" disabled={shopping.busy} onclick={() => count(p)}>Count it</button>
          <button type="button" class="set-btn" disabled={shopping.busy} onclick={() => not(p)}>Not for this list</button>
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
