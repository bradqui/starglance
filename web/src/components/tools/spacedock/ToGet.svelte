<script lang="ts">
  // What a loadout still takes, onto a list (decision 393.1): all of it, or what's at one mount and on
  // that. What's still to get is ticked; what you have, or have listed for this ship, is there too
  // and isn't.
  import { price } from "../../../lib/finder.svelte";
  import { addParts, shopping, target, type ForShip } from "../../../lib/shopping.svelte";
  import { wantedAt, type DockShip, type Wanted } from "../../../lib/spacedock";

  let {
    ship,
    loadout,
    name,
    of,
    at,
    back,
    onall,
    onclose,
  }: {
    ship: DockShip;
    /** Its name, for a new list's. */
    loadout: string;
    /** The ship's, as its owner calls it. */
    name: string;
    of: ForShip;
    /** Only these places and what's on them; none: the whole loadout. */
    at: string[];
    back: boolean;
    onall: () => void;
    onclose: () => void;
  } = $props();

  const NEW = "new";
  const rows = $derived(wantedAt(ship.wants, at));
  const key = (p: Wanted) => p.cls || p.id;
  /** What's ticked by hand, over what's ticked by itself. */
  let picked = $state<Record<string, boolean>>({});
  const ticked = (p: Wanted) => picked[key(p)] ?? p.get > 0;
  /** So many of it: what's to get, or all there are of it when somebody wants more than that. */
  const many = (p: Wanted) => p.get || p.have + p.listed;
  const some = $derived(rows.filter(ticked));
  const n = $derived(some.reduce((a, p) => a + many(p), 0));
  const cost = $derived(some.reduce((a, p) => a + (p.low ?? 0) * many(p), 0));

  const open = $derived((shopping.part?.lists ?? []).filter((l) => !l.done));
  let to = $state("");
  const onto = $derived(to === NEW || !open.length ? NEW : open.some((l) => l.id === to) ? to : (target(shopping.part, shopping.list)?.id ?? NEW));
  const fresh = $derived(`${name}, ${loadout}`.slice(0, 60));
  async function add() {
    const parts = some.map((p) => ({ ...(p.cls ? { cls: p.cls } : { item: p.id }), n: many(p) }));
    if (await addParts(parts, of, onto === NEW ? null : onto, fresh)) picked = {};
  }
  const where = (p: Wanted): string =>
    [
      p.size ? `S${p.size}` : "",
      p.have ? `You have ${p.have > 1 || p.get || p.listed ? p.have : "it"}${p.at.length ? `, ${p.at.join(" and ")}` : ""}` : "",
      p.listed ? `${p.listed > 1 || p.get || p.have ? p.listed : "It's"} on ${p.lists.join(" and ")}` : "",
      p.low === null && ship.wants?.priced ? "Sold in no shop UEX knows" : "",
    ]
      .filter(Boolean)
      .join(" · ");
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back to the ship" : "Close"}</button></div>
<p class="sub">{ship.name}, {loadout}</p>
<h2 class="display">Add to a list</h2>
{#if at.length}<p class="sub">Only what's at that mount. <button type="button" class="set-btn small" onclick={onall}>The whole loadout</button></p>{/if}
{#if !rows.length}
  <p class="none">Everything for it is on the ship already.</p>
{:else}
  <label class="to">
    <span class="label">List</span>
    <select class="set-select" value={onto} onchange={(e) => (to = e.currentTarget.value)}>
      {#each open as l (l.id)}<option value={l.id}>{l.name} ({l.lines.length})</option>{/each}
      <option value={NEW}>A new one: {fresh}</option>
    </select>
  </label>
  <ul>
    {#each rows as p (key(p))}
      <li>
        <label>
          <input class="set-check" type="checkbox" checked={ticked(p)} onchange={(e) => (picked = { ...picked, [key(p)]: e.currentTarget.checked })} />
          <span class="what"><span class="name">{many(p) > 1 ? `${many(p)} × ` : ""}{p.name}</span><span class="sub">{where(p)}</span></span>
          {#if p.low !== null}<span class="cost"><span class="price num">{price(p.low * many(p))}</span>{#if many(p) > 1}<span class="sub num">{price(p.low)} each</span>{/if}</span>{/if}
        </label>
      </li>
    {/each}
  </ul>
  <div class="foot">
    <button type="button" class="set-btn primary" disabled={!n || shopping.busy} onclick={add}>{n ? `Add ${n} part${n === 1 ? "" : "s"}` : "Nothing is ticked"}</button>
    {#if cost}<span class="sub num">{price(cost)} aUEC at the least</span>{/if}
  </div>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 2px 0 8px;
    font-size: 1.2rem;
  }
  p {
    margin: 0 0 8px;
  }
  .to {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }
  .to select {
    flex: 1;
    max-width: 380px;
  }
  ul {
    list-style: none;
    margin: 0 0 12px;
    padding: 0;
    border-top: 1px solid var(--line);
  }
  li {
    border-bottom: 1px solid var(--line);
  }
  li label {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    padding: 8px 6px;
    cursor: pointer;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
  }
  @media (pointer: coarse) {
    li label {
      min-height: 44px;
    }
  }
</style>
