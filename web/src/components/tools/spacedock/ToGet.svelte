<script lang="ts">
  // What a loadout still takes, onto a list (decision 393.1): all of it, or what's at one mount and on
  // that. What's still to get is ticked; what you have, or have listed for this ship, is there too
  // and isn't.
  import { didSay } from "../../../lib/didsay";
  import { price } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { andList } from "../../../lib/mining";
  import { addParts, shopping, target, type ForShip } from "../../../lib/shopping.svelte";
  import { timesName, wantedAt, type DockShip, type Wanted } from "../../../lib/spacedock";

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
  /** "a and b and c", two at a time. */
  const both = (names: string[]): string => names.slice(1).reduce((a, b) => andList([a, b]), names[0] ?? "");
  /** Where you have some, as the agent says each place: by its codes where the page has the
   * words (`at_told`), else as it came. */
  const places = (p: Wanted): string => both(p.at.map((at, i) => didSay(p.at_told?.[i], at)()));
  const where = (p: Wanted): string =>
    [
      p.size ? t("spacedock.size", { size: p.size }) : "",
      // (Alone, it's "it"; beside what's listed or still to get, how many.)
      p.have ? (p.at.length ? t("spacedock.toget.have_at", { it: p.have > 1 || p.get || p.listed ? "no" : "yes", n: p.have, at: places(p) }) : t("spacedock.toget.have", { it: p.have > 1 || p.get || p.listed ? "no" : "yes", n: p.have })) : "",
      p.listed ? t("spacedock.toget.listed", { it: p.listed > 1 || p.get || p.have ? "no" : "yes", n: p.listed, lists: both(p.lists) }) : "",
      p.low === null && ship.wants?.priced ? t("spacedock.toget.unsold") : "",
    ]
      .filter(Boolean)
      .join(" · ");
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("spacedock.fits.back") : t("kit.close")}</button></div>
<p class="sub">{ship.name}, {loadout}</p>
<h2 class="display">{t("spacedock.toget.title")}</h2>
{#if at.length}<p class="sub">{t("spacedock.toget.only")} <button type="button" class="set-btn small" onclick={onall}>{t("spacedock.toget.whole")}</button></p>{/if}
{#if !rows.length}
  <p class="none">{t("spacedock.toget.none")}</p>
{:else}
  <label class="to">
    <span class="label">{t("spacedock.toget.list")}</span>
    <select class="set-select" value={onto} onchange={(e) => (to = e.currentTarget.value)}>
      {#each open as l (l.id)}<option value={l.id}>{l.name} ({l.lines.length})</option>{/each}
      <option value={NEW}>{t("spacedock.toget.new", { name: fresh })}</option>
    </select>
  </label>
  <ul>
    {#each rows as p (key(p))}
      <li>
        <label>
          <input class="set-check" type="checkbox" checked={ticked(p)} onchange={(e) => (picked = { ...picked, [key(p)]: e.currentTarget.checked })} />
          <span class="what"><span class="name">{timesName(many(p), p.name)}</span><span class="sub">{where(p)}</span></span>
          {#if p.low !== null}<span class="cost"><span class="price num">{price(p.low * many(p))}</span>{#if many(p) > 1}<span class="sub num">{t("spacedock.toget.each", { price: price(p.low) })}</span>{/if}</span>{/if}
        </label>
      </li>
    {/each}
  </ul>
  <div class="foot">
    <button type="button" class="set-btn primary" disabled={!n || shopping.busy} onclick={add}>{n ? t("spacedock.toget.add", { n }) : t("spacedock.toget.nothing")}</button>
    {#if cost}<span class="sub num">{t("spacedock.toget.cost", { price: price(cost) })}</span>{/if}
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
