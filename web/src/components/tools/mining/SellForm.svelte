<script lang="ts">
  // Raw ore and inert sold from a ship, or handed in for a contract (decision 327.1). A line is
  // sold when what it got is typed: its amount starts as all of it.
  import { untrack } from "svelte";
  import { lineKey, miningCall, oreColour, qualityLabel, scu, type MLine, type MShip } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { parseAmount } from "../../../lib/sales";
  import Seg from "../../settings/Seg.svelte";

  let {
    ship,
    lines,
    slots,
    dirty = false,
    onclose,
    onresult,
  }: {
    ship: MShip;
    /** Everything aboard, bags and all. */
    lines: MLine[];
    slots: Record<string, number>;
    /** Update contents has changes not saved: they'd be of what's sold too. */
    dirty?: boolean;
    onclose: () => void;
    /** What went wrong, "" for nothing. */
    onresult: (error: string) => void;
  } = $props();

  let why = $state<"sold" | "handed in">("sold");
  let place = $state(untrack(() => (ship.aboard ? (ship.place ?? "") : "")));
  let typed = $state<Record<string, { amount?: string; got?: string }>>({});
  const set = (key: string, change: { amount?: string; got?: string }) => (typed = { ...typed, [key]: { ...typed[key], ...change } });

  const rows = $derived(
    lines
      .filter((l) => l.amount >= 0.005)
      .map((l) => {
        const key = lineKey(l);
        const amount = typed[key]?.amount ?? String(Math.round(l.amount * 100) / 100);
        const got = typed[key]?.got ?? "";
        const name = l.quality == null ? l.what : `${l.what} ${l.quality}`;
        const x = parseAmount(amount);
        const price = parseAmount(got);
        const bad =
          price == null
            ? ""
            : Number.isNaN(price)
              ? `${name}: what it got is a number, 26000.`
              : x == null || !(x >= 0.005) || x > l.amount + 0.006
                ? `${name}: up to ${scu(l.amount)} SCU.`
                : "";
        return { l, key, name, amount, got, x: x ?? 0, price, bad };
      }),
  );
  const going = $derived(rows.filter((r) => r.price != null));
  const wrong = $derived(rows.find((r) => r.bad)?.bad ?? "");
  const says = $derived.by(() => {
    if (dirty) return "Save or clear your changes in Update contents first.";
    if (wrong) return wrong;
    if (!going.length) return why === "sold" ? "Type what you got for each one you sold." : "Type what the contract paid for each one you handed in.";
    const n = going.reduce((a, r) => a + r.x, 0);
    const sum = going.reduce((a, r) => a + (r.price ?? 0), 0);
    return `${scu(n)} SCU for ${sum.toLocaleString()} aUEC, for the runs it came from.`;
  });

  let busy = $state(false);
  async function go() {
    busy = true;
    try {
      await miningCall({ action: "sell", ship: ship.id, why, place, lines: going.map((r) => ({ what: r.l.what, kind: r.l.kind, quality: r.l.quality, amount: r.x, price: r.price })) });
      onresult("");
      onclose();
    } catch (e) {
      onresult((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<div class="sell" transition:fold role="group" aria-label="Sell from {ship.name}">
  <div class="top">
    <div class="set-field how">What happened?<Seg options={[{ id: "sold", label: "Sold" }, { id: "handed in", label: "Handed in" }]} bind:value={why} label="What happened?" /></div>
    <label class="set-field">Where<input class="set-input" bind:value={place} placeholder="Not entered" maxlength="80" /></label>
  </div>
  <div class="ln head"><span>Aboard</span><span class="r">SCU</span><span class="r">{why === "sold" ? "Got, aUEC" : "Paid, aUEC"}</span></div>
  {#each rows as r (r.key)}
    <div class="ln">
      <span class="nm"><i class="sw" style:background={oreColour(r.l, slots)}></i><span>{r.l.what}{#if r.l.kind !== "inert"} <span class="muted num q">{qualityLabel(r.l.quality)}</span>{/if}</span></span>
      <input class="set-input num" inputmode="decimal" aria-label="{r.name}: SCU" value={r.amount} oninput={(e) => set(r.key, { amount: e.currentTarget.value })} />
      <input class="set-input num" inputmode="numeric" aria-label="{r.name}: aUEC" placeholder="–" value={r.got} oninput={(e) => set(r.key, { got: e.currentTarget.value })} />
    </div>
  {/each}
  <p class="small" class:warn={dirty || !!wrong} aria-live="polite">{says}</p>
  <span class="acts">
    <button type="button" class="set-btn small" onclick={onclose}>Cancel</button>
    <button type="button" class="set-btn small primary" disabled={busy || dirty || !!wrong || !going.length} onclick={go}>{why === "sold" ? "Sold" : "Handed in"}</button>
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
  .top > label {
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
