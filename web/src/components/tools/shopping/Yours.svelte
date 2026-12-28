<script lang="ts">
  // What you have for a line of a list, a material's too: what would do and counts for nothing
  // yet, and what's counted for it.
  import { age, price } from "../../../lib/finder.svelte";
  import { changeShopping, much, parseScu, shopping, heldAt, type Held, type Line, type Loose } from "../../../lib/shopping.svelte";

  import { offered, type Purchase } from "../../../lib/justbought";

  let { line, loose = [], purchases, now, writes }: { line: Line; loose?: Loose[]; purchases: Purchase[]; now: number; writes: boolean } = $props();
  /** What a purchase is asked about already isn't offered a second time. */
  const inquired = $derived(new Set(offered(purchases, line.id).flatMap((p) => p.entries)));
  const have = $derived(line.have.filter((h) => !inquired.has(h.id)));
  const weighed = $derived(line.unit === "SCU");
  // How much of each to use, once it's typed; until then, as much as the list takes.
  let typed = $state<Record<string, string>>({});
  const most = (h: Held) => Math.min(h.n, line.left);
  const asked = (h: Held) => (typed[h.id]?.trim() ? parseScu(typed[h.id]) : most(h));
  const badly = (h: Held) => !(asked(h) <= most(h));
  async function use(h: Held) {
    if (weighed && badly(h)) return;
    if (await changeShopping({ action: "use", need: line.id, holding: h.id, ...(weighed ? { amount: asked(h) } : {}) })) delete typed[h.id];
  }
  const each = $derived(line.unit === "SCU" ? "an SCU" : "each");
  const some = (h: Held) => much(h.n, line.unit) + (h.quality != null ? `, quality ${h.quality},` : "");
</script>

{#if have.length && line.left}
  <section>
    <h3>{weighed ? "Use what I have" : "Yours already"}</h3>
    {#each have as h (h.id)}
      <div class="held">
        <span>{some(h)} {heldAt(h)} <span class="sub">· {age(h.t, now)}</span></span>
        {#if writes}
          <span class="btns">
            {#if weighed}<input class="set-input num part" inputmode="decimal" maxlength="9" aria-label="How much of it to use, in SCU" placeholder={String(most(h))} value={typed[h.id] ?? ""} oninput={(e) => (typed[h.id] = e.currentTarget.value)} /><span class="sub">SCU</span>{/if}
            <button type="button" class="set-btn small" disabled={shopping.busy || (weighed && badly(h))} title={weighed && badly(h) ? `Up to ${most(h)} SCU` : undefined} onclick={() => use(h)}>{weighed ? "Use" : h.n > 1 ? "Use them" : "Use it"}</button>
            {#if h.entered}<button type="button" class="set-btn small" title="Entered by mistake: it's no longer recorded as yours" onclick={() => changeShopping({ action: "forget", holding: h.id })}>Remove</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
  </section>
{/if}

{#if line.got.length || loose.length}
  <section>
    <h3>Counted for this list</h3>
    {#each line.got as h (h.id)}
      <div class="held">
        <span>{some(h)} {h.gone ? `${h.gone} since` : heldAt(h)} <span class="sub">{h.by ? `· ${h.by} ` : ""}{h.price != null ? `· ${price(h.price)} ${each} ` : ""}· {age(h.t, now)}</span></span>
        {#if writes && !h.gone}
          <span class="btns">
            <button type="button" class="set-btn small" title="It's still yours, and free for another list" onclick={() => changeShopping({ action: "release", need: line.id, holding: h.id })}>Not for this list</button>
            {#if h.entered}<button type="button" class="set-btn small" title="Entered by mistake: it's no longer recorded as yours" onclick={() => changeShopping({ action: "forget", holding: h.id })}>Remove</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
    {#each loose as x (x.id)}
      <div class="held">
        <span>{much(x.n, line.unit)}{x.quality != null ? `, quality ${x.quality}` : ""}{x.by ? `, ${x.by}` : ""}{x.place ? ` at ${x.place}` : ""} <span class="sub">· on this list only · {age(x.t, now)}</span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => changeShopping({ action: "drop", need: line.id, loose: x.id })}>Take it off</button>{/if}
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
  .part {
    width: 5.5em;
  }
  .btns {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
</style>
