<script lang="ts">
  // What you have for a line of a list, a material's too: what would do and counts for nothing
  // yet, and what's counted for it.
  import { age, price } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { changeShopping, goneSince, much, parseScu, shopping, heldAt, type Held, type Line, type Loose } from "../../../lib/shopping.svelte";

  import { offered, type Purchase } from "../../../lib/justbought";
  import { typedAmount } from "../../../lib/typed";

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
  /** How much, how good and where: "0.42 SCU, quality 560, in Mule, at ARC-L1". */
  const some = (h: Held, where: string) => t("req.held.row", { amount: much(h.n, line.unit), has_quality: h.quality != null ? "yes" : "no", quality: String(h.quality), where });
  /** How it came and what it cost, before its age. */
  const paid = (h: Held) => t("req.counted.sub", { by: h.by ?? "unknown", paid: h.price == null ? "unknown" : weighed ? "scu" : "count", price: price(h.price ?? 0), age: age(h.t, now) });
  /** Some that's on this list only. */
  const looseSaid = (x: Loose) =>
    t("req.loose.row", { amount: much(x.n, line.unit), has_quality: x.quality != null ? "yes" : "no", quality: String(x.quality), by: x.by ?? "unknown", has_place: x.place ? "yes" : "no", place: x.place ?? "" });
</script>

{#if have.length && line.left}
  <section>
    <h3>{weighed ? t("req.have.use") : t("req.yours.title")}</h3>
    {#each have as h (h.id)}
      <div class="held">
        <span>{some(h, heldAt(h))} <span class="sub">· {age(h.t, now)}</span></span>
        {#if writes}
          <span class="btns">
            {#if weighed}<input class="set-input num part" inputmode="decimal" maxlength="9" aria-label={t("req.have.part")} placeholder={typedAmount(most(h))} value={typed[h.id] ?? ""} oninput={(e) => (typed[h.id] = e.currentTarget.value)} /><span class="sub">{t("req.unit.scu")}</span>{/if}
            <button type="button" class="set-btn small" disabled={shopping.busy || (weighed && badly(h))} title={weighed && badly(h) ? t("req.have.up_to", { amount: much(most(h), "SCU") }) : undefined} onclick={() => use(h)}>{weighed ? t("req.use.some") : t("req.use.count", { n: h.n })}</button>
            {#if h.entered}<button type="button" class="set-btn small" title={t("req.forget.title")} onclick={() => changeShopping({ action: "forget", holding: h.id })}>{t("req.forget.button")}</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
  </section>
{/if}

{#if line.got.length || loose.length}
  <section>
    <h3>{t("req.counted.title")}</h3>
    {#each line.got as h (h.id)}
      <div class="held">
        <span>{some(h, h.gone ? goneSince(h.gone) : heldAt(h))} <span class="sub">{paid(h)}</span></span>
        {#if writes && !h.gone}
          <span class="btns">
            <button type="button" class="set-btn small" title={t("req.release.title")} onclick={() => changeShopping({ action: "release", need: line.id, holding: h.id })}>{t("req.release.button")}</button>
            {#if h.entered}<button type="button" class="set-btn small" title={t("req.forget.title")} onclick={() => changeShopping({ action: "forget", holding: h.id })}>{t("req.forget.button")}</button>{/if}
          </span>
        {/if}
      </div>
    {/each}
    {#each loose as x (x.id)}
      <div class="held">
        <span>{looseSaid(x)} <span class="sub">{t("req.loose.sub", { age: age(x.t, now) })}</span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => changeShopping({ action: "drop", need: line.id, loose: x.id })}>{t("req.loose.drop")}</button>{/if}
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
