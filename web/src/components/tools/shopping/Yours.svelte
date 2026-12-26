<script lang="ts">
  // What you have for a line of a list, a material's too: what would do and counts for nothing
  // yet, and what's counted for it.
  import { age, price } from "../../../lib/finder.svelte";
  import { changeShopping, much, type Held, type Line } from "../../../lib/shopping.svelte";

  let { line, now, writes }: { line: Line; now: number; writes: boolean } = $props();
  const each = $derived(line.unit === "SCU" ? "an SCU" : "each");
  const at = (p: string | null) => (p ? `at ${p}` : "place not said");
  const some = (h: Held) => much(h.n, line.unit) + (h.quality != null ? `, quality ${h.quality},` : "");
</script>

{#if line.have.length && line.left}
  <section>
    <h3>Yours already</h3>
    {#each line.have as h (h.id)}
      <div class="held">
        <span>{some(h)} {at(h.place)} <span class="sub">· {age(h.t, now)}</span></span>
        {#if writes}
          <span class="btns">
            <button type="button" class="set-btn small" onclick={() => changeShopping({ action: "use", need: line.id, holding: h.id })}>Use {h.n > 1 && line.unit !== "SCU" ? "them" : "it"}</button>
            {#if h.entered}<button type="button" class="set-btn small" title="Entered by mistake: it's no longer recorded as yours" onclick={() => changeShopping({ action: "forget", holding: h.id })}>Remove</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
  </section>
{/if}

{#if line.got.length}
  <section>
    <h3>Counted for this list</h3>
    {#each line.got as h (h.id)}
      <div class="held">
        <span>{some(h)} {h.gone ? `${h.gone} since` : at(h.place)} <span class="sub">{h.price != null ? `· ${price(h.price)} ${each} ` : ""}· {age(h.t, now)}</span></span>
        {#if writes && !h.gone}
          <span class="btns">
            <button type="button" class="set-btn small" title="It's still yours, and free for another list" onclick={() => changeShopping({ action: "release", need: line.id, holding: h.id })}>Not for this list</button>
            {#if h.entered}<button type="button" class="set-btn small" title="Entered by mistake: it's no longer recorded as yours" onclick={() => changeShopping({ action: "forget", holding: h.id })}>Remove</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
  </section>
{/if}

<style>
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.92rem;
  }
  .sub {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .held {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 10px;
    padding: 5px 0;
    font-size: 0.85rem;
  }
  .btns {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
</style>
