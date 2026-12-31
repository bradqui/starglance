<script lang="ts">
  // Best refinery (decision 469.1): where the ore in a ship gives the most, how much more than the
  // closest one, how far it is, and how old what players reported of it is. All of the system's
  // are under it, to compare. The figures are UEX's, with the player's one yes to its lists.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { best, loadOf, readBy, yieldOf, type Ranked } from "../../../lib/bestrefinery";
  import { days, trust } from "../../../lib/finder.svelte";
  import { listed, t, whole } from "../../../lib/lang/lang.svelte";
  import { lists, switchUex, UEX_URL } from "../../../lib/lists.svelte";
  import { oreColour, scu } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { refinable, type RefineryState } from "../../../lib/refinery";
  import { works } from "../../../lib/refineries.svelte";
  import { view } from "../../../lib/remote.svelte";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import { beside } from "../../../lib/told";
  import { isUnknown, whatName } from "../../../lib/toolwords";
  import Row from "../../settings/Row.svelte";
  import Seg from "../../settings/Seg.svelte";
  import T from "../../T.svelte";
  import PlaceField from "../PlaceField.svelte";
  import Chips from "./Chips.svelte";

  let { r, host, slots }: { r: RefineryState; host: ToolHostInfo; /** Each material's colour slot. */ slots: Record<string, number> } = $props();
  const now = $derived(host.now);
  const uex = $derived(lists.state?.uex ?? null);
  const known = $derived(works.known);

  // ---------------------------------------------------------------- for which ore
  const ships = $derived(refinable(r));
  let ship = $state("");
  const from = $derived(ships.find((s) => s.ship.id === ship) ?? ships.find((s) => s.ship.aboard) ?? ships[0]);
  // With none aboard, one ore to compare for: the last one refined, till another is picked.
  const ores = $derived([...new Set((known?.refineries ?? []).flatMap((w) => Object.keys(w.bonus)))].sort((a, b) => a.localeCompare(b)));
  let ore = $state(untrack(() => [...r.jobs, ...r.done].sort((a, b) => b.started - a.started)[0]?.lines[0]?.what ?? ""));
  const one = $derived(ores.includes(ore) ? ore : "");
  /** (One Capture Cargo couldn't name is no ore anybody has reported.) */
  const load = $derived(from ? loadOf(from.ore.filter((l) => !isUnknown(l))) : one ? [{ what: one, amount: 1 }] : []);
  const b = $derived(known ? best(known, load) : null);

  // ---------------------------------------------------------------- in words
  const rounded = (x: number) => Math.round(x * 100);
  /** "+9%", "−3%", "0%". */
  const signed = (n: number) => t("amount.percent", { n: n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0" });
  const share = $derived(known && from && b && b.unpriced.length < load.length ? yieldOf(r, known) : null);
  const auec = $derived(share !== null && b?.closest ? Math.round(((b.pick.value - b.closest.value) * share) / 100) * 100 : 0);
  const gm = (w: Ranked) => (w.here ? t("refinery.best.away.here") : w.away ? t("refinery.best.away.far", { away: whole(w.away) }) : t("refinery.best.away.near"));
  const why = $derived.by(() => {
    if (!b || !known) return "";
    const { pick, closest } = b;
    const system = known.system!;
    if (!closest) return t("refinery.best.nowhere", { system });
    if (b.same) return [t("refinery.best.same", { n: b.all.length, system }), gm(pick)].join(" ");
    if (pick === closest) return [gm(pick), t("refinery.best.none_better", { system })].join(" ");
    const more = closest.here
      ? auec ? t("refinery.best.more.auec_here", { auec: whole(auec) }) : t("refinery.best.more.here")
      : auec ? t("refinery.best.more.auec", { auec: whole(auec), place: closest.name }) : t("refinery.best.more.plain", { place: closest.name });
    const far = pick.away === null ? "" : closest.away ? t("refinery.best.away.instead", { away: whole(pick.away), near: whole(closest.away) }) : gm(pick);
    return [more, far].filter(Boolean).join(" ");
  });
  const reported = (w: Ranked) => {
    const n = days(w.t, now);
    if (w.old && known?.patch) return t("refinery.best.age.old", { n, patch: known.patch });
    return n < 1 ? t("refinery.best.age.today") : t("refinery.best.age.ago", { n });
  };
  /** What you read there yourself, of the ore this is for. */
  const own = (w: Ranked) => {
    const mine = readBy(w, load);
    return mine && { ...mine, old: mine.t < (known?.since ?? 0) };
  };
  const mine = $derived(b && own(b.pick));
  /** The same in a few characters, as the Market says a price's age. */
  const old = (w: Ranked) => (own(w)?.all ? own(w)!.old : w.old);
  const brief = (w: Ranked) => trust({ t: own(w)?.all ? own(w)!.t : w.t, old: false, before: old(w) }, known?.patch, now);

  let width = $state(0);
  type Order = "yield" | "near";
  let order = $state<Order>("yield");
  const rows = $derived(b ? (order === "near" && b.closest ? [...b.all].sort((x, y) => (x.away ?? Infinity) - (y.away ?? Infinity)) : b.all) : []);

  // ---------------------------------------------------------------- UEX's lists
  let asking = $state(false);
  let busy = $state(false);
  let failed = $state.raw<Said | null>(null);
  async function on() {
    busy = true;
    failed = null;
    try {
      await switchUex(true, "refinery");
      asking = false;
    } catch (e) {
      failed = sayOf(e);
    } finally {
      busy = false;
    }
  }
  /** Why the lists aren't here, as the start of a sentence. */
  const why_not = $derived((beside(uex, "error")?.() ?? works.failed?.() ?? "").trim().replace(/[.。]$/u, ""));
</script>

{#snippet credit(words: string)}<a href={UEX_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}
{#snippet dot(what: string)}<i class="sw" style:background={oreColour({ what, kind: "ore" }, slots)}></i>{/snippet}
{#snippet figure(n: number)}<span class:good={n > 0} class:bad={n < 0} class:zero={!n}>{signed(n)}</span>{/snippet}

{#if uex}
  <section class="card panel-frame best" aria-label={t("refinery.best.title")}>
    <div class="row">
      <span class="label">{t("refinery.best.title")}</span>
      {#if uex.on && known?.located && known.from && !works.place.trim()}<span class="small muted">{t("refinery.best.from", { place: known.from })}</span>{/if}
    </div>
    {#if !uex.on}
      <div class="row">
        <span class="small muted">{t("refinery.best.off")}</span>
        {#if !asking && !view.remote}<button type="button" class="set-btn small" onclick={() => (asking = true)}>{t("refinery.best.use")}</button>{/if}
      </div>
      {#if view.remote}<p class="small muted">{t("market.uex.at_pc")}</p>
      {:else if asking}
        <div transition:fold>
          <Row label={t("market.uex.label")} hint={t("market.uex.hint")}>
            <button type="button" class="set-btn primary" disabled={busy} onclick={on}>{t("market.uex.on")}</button>
            {#snippet more()}{#if failed}<p class="set-alert warn">{failed()}</p>{/if}{/snippet}
          </Row>
        </div>
      {/if}
    {:else if !known}
      <p class="small muted" aria-live="polite">{uex.fetching || (lists.state?.refineries && !works.failed) ? t("refinery.best.loading") : why_not ? t("refinery.best.failed", { error: why_not }) : t("refinery.best.none")}</p>
    {:else}
      {#if !known.located || works.place.trim()}
        <div class="where"><PlaceField bind:value={works.place} label={t("refinery.best.location")} /></div>
      {/if}
      {#if ships.length > 1}
        <Chips label={t("refinery.new.from")} value={from.ship.id} onpick={(id) => (ship = id)} options={ships.map((s) => ({ id: s.ship.id, name: s.ship.name, more: t("quarryform.amount.scu", { amount: scu(s.ore.reduce((x, l) => x + l.amount, 0)) }) }))} />
      {:else if !from}
        <label class="set-field pickore">
          {t("refinery.best.ore")}
          <select class="set-select" value={one} onchange={(e) => (ore = e.currentTarget.value)}>
            <option value="" disabled>{t("refinery.best.pick_ore")}</option>
            {#each ores as o (o)}<option value={o}>{o}</option>{/each}
          </select>
        </label>
      {/if}
      {#if !known.system}
        <p class="small muted">{t("refinery.best.no_system")}</p>
      {:else if b}
        <div class="head" aria-live="polite">
          <span class="nm">{b.pick.name}</span>
          <span class="pc num" class:good={rounded(b.closest ? b.gain : b.pick.more) > 0}>{b.closest && b.pick === b.closest ? (b.same ? t("refinery.best.closest") : t("refinery.best.both")) : signed(rounded(b.closest ? b.gain : b.pick.more))}</span>
          <span class="why">{why}</span>
        </div>
        <div class="ores num">
          {#each load as l (l.what)}<span>{@render dot(l.what)}{whatName(l)}{#if from}{" "}<span class="muted">{t("quarryform.amount.scu", { amount: scu(l.amount) })}</span>{/if} {@render figure(b.pick.bonus[l.what] ?? 0)}</span>{/each}
        </div>
        <p class="small muted">{#if !mine?.all}<span class:late={b.pick.old}>{reported(b.pick)}</span>{" "}{/if}{#if mine}<span class:late={mine.old}>{t("refinery.best.yours", { n: Math.floor(days(mine.t, now)), ores: listed(mine.ores) })}</span>{/if}{#if b.unlisted.length}{" "}{t("refinery.best.unlisted", { ores: listed(b.unlisted) })}{/if}{#if b.unpriced.length && b.unpriced.length < load.length}{" "}{t("refinery.best.unpriced", { ores: listed(b.unpriced) })}{/if}</p>
        <details>
          <summary>{t("refinery.best.compare", { n: b.all.length })}</summary>
          <div class="in">
            {#if b.closest}<Seg label={t("spacedock.sort.label")} options={[{ id: "yield", label: t("refinery.best.order.yield") }, { id: "near", label: t("refinery.best.order.near") }]} bind:value={order} />{/if}
            <!-- (On a phone each one is two lines, not a row of a table.) -->
            <div class="table num" bind:clientWidth={width} class:lines={width > 0 && width < 260 + load.length * 105} role="table" aria-label={t("refinery.best.title")} style:--n={load.length}>
              <div class="tr th" role="row">
                <span role="columnheader">{t("refinery.new.place.label")}</span>
                <span role="columnheader">{t("refinery.best.head.away")}</span>
                {#each load as l (l.what)}<span role="columnheader">{@render dot(l.what)}{l.what}</span>{/each}
                <span role="columnheader">{b.closest ? t("refinery.best.head.vs") : t("refinery.best.head.all")}</span>
              </div>
              {#each rows as w (w.system + w.name)}
                <div class="tr" class:top={w === b.pick} role="row">
                  <span class="who" role="cell">{w.name}<span class="sub" class:late={old(w)}>{brief(w)}</span></span>
                  <span class="gm" role="cell">{w.away === null ? "–" : whole(w.away)}<span class="unit gap">{t("refinery.best.head.away")}</span></span>
                  {#each load as l (l.what)}<span class="ore" role="cell"><span class="unit">{@render dot(l.what)}</span>{@render figure(w.bonus[l.what] ?? 0)}</span>{/each}
                  <span class="vs" role="cell">{#if w === b.closest}<span class="zero">{t("refinery.best.row.closest")}</span>{:else}{@render figure(rounded(w.more))}{/if}</span>
                </div>
              {/each}
            </div>
            {#if b.elsewhere}<p class="small">{t("refinery.best.elsewhere", { place: b.elsewhere.works.name, system: b.elsewhere.works.system, percent: t("amount.percent", { n: String(rounded(b.elsewhere.more)) }), best: b.pick.name })}</p>{/if}
            <p class="small muted">{t("refinery.best.rule")}{" "}{#if auec}{t("refinery.best.estimate")}{" "}{/if}<T id="refinery.best.credit" a={credit} /></p>
          </div>
        </details>
      {/if}
    {/if}
  </section>
{/if}

<style>
  .best {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px 12px;
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  .muted,
  .zero {
    color: var(--text-3);
  }
  .good {
    color: var(--good);
  }
  .bad,
  .late {
    color: var(--warn);
  }
  a {
    color: var(--accent);
  }
  .where,
  .pickore {
    max-width: 320px;
  }
  .head {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: baseline;
    gap: 2px 14px;
  }
  .nm,
  .pc {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.25rem;
    line-height: 1.2;
    overflow-wrap: anywhere;
  }
  .pc {
    color: var(--text-2);
    text-align: right;
    font-size: 1.1rem;
  }
  .pc.good {
    color: var(--good);
    font-size: 1.45rem;
  }
  .why {
    grid-column: 1 / -1;
    font-size: 0.88rem;
    color: var(--text-2);
  }
  .ores {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 16px;
    font-size: 0.84rem;
  }
  .sw {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
    margin-right: 6px;
  }
  details {
    border-top: 1px solid var(--line);
    margin: 0 -14px -12px;
  }
  summary {
    padding: 9px 14px;
    cursor: pointer;
    font-size: 0.84rem;
    color: var(--text-2);
  }
  @media (pointer: coarse) {
    summary {
      padding-block: 13px;
    }
  }
  .in {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
    padding: 0 14px 12px;
  }
  .table {
    width: 100%;
    font-size: 0.84rem;
  }
  .tr {
    display: grid;
    grid-template-columns: minmax(9em, 1fr) 3.4em repeat(var(--n), 6.4em) 6em;
    gap: 2px 12px;
    align-items: baseline;
    padding: 6px 0;
    border-bottom: 1px solid var(--line);
  }
  .tr > span:not(:first-child) {
    text-align: right;
  }
  .th {
    color: var(--text-3);
    font-size: 0.74rem;
  }
  .top .who {
    font-weight: 600;
    color: var(--accent);
  }
  .who {
    overflow-wrap: anywhere;
  }
  .sub {
    display: block;
    font-weight: 400;
    font-size: 0.74rem;
  }
  .sub:not(.late) {
    color: var(--text-3);
  }
  .vs {
    font-weight: 600;
  }
  .unit {
    display: none;
  }
  .gap {
    margin-left: 0.3em;
  }
  /* A phone, or too many ores for a row: the name and the sum, and what they come of under them. */
  .lines .th.th {
    display: none;
  }
  .lines .tr {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 14px;
  }
  .lines .tr > .who {
    flex: 1 1 60%;
  }
  .lines .tr > .vs {
    order: 1;
    flex: none;
  }
  .lines .tr > .gm {
    order: 2;
    flex-basis: auto;
    text-align: left;
  }
  .lines .tr > .ore {
    order: 3;
  }
  .lines .unit {
    display: inline;
    color: var(--text-3);
  }
</style>
