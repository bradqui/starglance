<script lang="ts">
  // Raw ore and inert sold from a ship, or handed in for a contract (decision 327.1). A line is
  // sold when what it got is typed: its amount starts as all of it.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { whatAt, whatName } from "../../../lib/toolwords";
  import { t, whole } from "../../../lib/lang/lang.svelte";
  import { lineKey, miningCall, oreColour, qualityLabel, scu, type MLine, type MShip } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { parseAmount, typedAmount } from "../../../lib/typed";
  import Seg from "../../settings/Seg.svelte";
  import PlaceField from "../PlaceField.svelte";

  let {
    ship,
    lines,
    slots,
    dirty = false,
    at,
    onclose,
    onresult,
  }: {
    ship: MShip;
    /** Everything aboard, bags and all. */
    lines: MLine[];
    slots: Record<string, number>;
    /** Update contents has changes not saved: they'd be of what's sold too. */
    dirty?: boolean;
    /** Where it was sold, when the game's log says so. */
    at?: string | null;
    onclose: () => void;
    /** What went wrong, as what to say (it follows the language); null for nothing. */
    onresult: (error: Said | null) => void;
  } = $props();

  let why = $state<"sold" | "handed in">("sold");
  let place = $state(untrack(() => at ?? (ship.aboard ? (ship.place ?? "") : "")));
  let typed = $state<Record<string, { amount?: string; got?: string }>>({});
  const set = (key: string, change: { amount?: string; got?: string }) => (typed = { ...typed, [key]: { ...typed[key], ...change } });

  const rows = $derived(
    lines
      .filter((l) => l.amount >= 0.005)
      .map((l) => {
        const key = lineKey(l);
        const amount = typed[key]?.amount ?? typedAmount(Math.round(l.amount * 100) / 100);
        const got = typed[key]?.got ?? "";
        const name = whatAt(l);
        const x = parseAmount(amount);
        const price = parseAmount(got);
        const bad =
          price == null
            ? ""
            : Number.isNaN(price)
              ? t("sell.form.bad.price", { name })
              : x == null || !(x >= 0.005) || x > l.amount + 0.006
                ? t("sell.form.bad.amount", { name, amount: scu(l.amount) })
                : "";
        return { l, key, name, amount, got, x: x ?? 0, price, bad };
      }),
  );
  const going = $derived(rows.filter((r) => r.price != null));
  const wrong = $derived(rows.find((r) => r.bad)?.bad ?? "");
  const says = $derived.by(() => {
    if (dirty) return t("quarryform.save_first", { contents: t("quarry.contents.update") });
    if (wrong) return wrong;
    if (!going.length) return why === "sold" ? t("sell.form.hint.sold") : t("sell.form.hint.handed");
    const n = going.reduce((a, r) => a + r.x, 0);
    const sum = going.reduce((a, r) => a + (r.price ?? 0), 0);
    return t("sell.form.sum", { amount: scu(n), price: whole(sum) });
  });

  let busy = $state(false);
  async function go() {
    busy = true;
    try {
      await miningCall({ action: "sell", ship: ship.id, why, place, lines: going.map((r) => ({ what: r.l.what, kind: r.l.kind, quality: r.l.quality, amount: r.x, price: r.price })) });
      onresult(null);
      onclose();
    } catch (e) {
      onresult(sayOf(e));
    } finally {
      busy = false;
    }
  }
</script>

<div class="sell" transition:fold role="group" aria-label={t("sell.form.label", { name: ship.name })}>
  <div class="top">
    <div class="set-field how">{t("sell.form.why")}<Seg options={[{ id: "sold", label: t("sell.why.sold") }, { id: "handed in", label: t("sell.why.handed") }]} bind:value={why} label={t("sell.form.why")} /></div>
    <PlaceField bind:value={place} label={t("sell.where")} placeholder={t("sell.not_entered")} />
  </div>
  <div class="ln head"><span>{t("sell.form.head.aboard")}</span><span class="r">{t("quarryform.unit.scu")}</span><span class="r">{why === "sold" ? t("sell.form.head.got") : t("sell.form.head.paid")}</span></div>
  {#each rows as r (r.key)}
    <div class="ln">
      <span class="nm"><i class="sw" style:background={oreColour(r.l, slots)}></i><span>{whatName(r.l)}{#if r.l.kind !== "inert"} <span class="muted num q">{qualityLabel(r.l.quality)}</span>{/if}</span></span>
      <input class="set-input num" inputmode="decimal" aria-label={t("sell.form.line.scu", { name: r.name })} value={r.amount} oninput={(e) => set(r.key, { amount: e.currentTarget.value })} />
      <input class="set-input num" inputmode="numeric" aria-label={t("sell.form.line.auec", { name: r.name })} placeholder="–" value={r.got} oninput={(e) => set(r.key, { got: e.currentTarget.value })} />
    </div>
  {/each}
  <p class="small" class:warn={dirty || !!wrong} aria-live="polite">{says}</p>
  <span class="acts">
    <button type="button" class="set-btn small" onclick={onclose}>{t("kit.cancel")}</button>
    <button type="button" class="set-btn small primary" disabled={busy || dirty || !!wrong || !going.length} onclick={go}>{why === "sold" ? t("sell.why.sold") : t("sell.why.handed")}</button>
  </span>
</div>

<style>
  .sell {
    margin: 6px 0;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    display: flex;
    flex-direction: column;
    gap: 6px;
    container-type: inline-size;
  }
  .top {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 14px;
  }
  .top > :global(.suggest) {
    flex: 1 1 9em;
  }
  .how {
    justify-items: start;
    align-items: flex-start;
  }
  .ln {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 5em 7em;
    gap: 8px;
    align-items: center;
    font-size: 0.86rem;
  }
  .ln.head {
    font-size: 0.74rem; /* not a .label: its capitals would make aUEC AUEC */
    color: var(--text-3);
  }
  .r,
  .ln .set-input {
    text-align: right;
  }
  .nm {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .sw {
    width: 9px;
    height: 9px;
    border-radius: 2px;
    flex: none;
  }
  .q {
    margin-left: 0.35em;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  p.small {
    color: var(--text-2);
    min-height: 1.3em;
  }
  p.warn {
    color: var(--warn);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
  }
  /* A phone: the name has a line of its own, over its numbers. */
  @container (max-width: 320px) {
    .ln:not(.head) .nm {
      grid-column: 1 / -1;
    }
    .ln:not(.head) .nm + .set-input {
      grid-column: 2;
    }
  }
  @media (pointer: coarse) {
    .set-input,
    .acts .set-btn {
      min-height: 44px;
    }
  }
</style>
