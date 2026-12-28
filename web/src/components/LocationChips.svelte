<script lang="ts">
  // Where someone is, in game terms: zone chips, then labelled system / jurisdiction / server.
  // `bar`, the cockpit's top bar (decision 278.1): the place is never cut and carries the
  // system, the zone chips are the only chips, the jurisdiction is a plain name, and when the
  // bar has no room the system, then the jurisdiction, are left out whole (byPriority, as the
  // fleet's cards do: the row wraps onto a line it doesn't show, and the least important
  // leave until it doesn't). The server is there only where asked (the full bar's is in Live).
  import { destinationName, shardLabel } from "../lib/format";
  import { asItCame } from "../lib/gamenames.svelte";
  import { byPriority } from "../lib/priority";
  import { t } from "../lib/lang/lang.svelte";

  interface Where {
    armistice: boolean | null;
    restricted: boolean | null;
    private: boolean | null;
    monitored: boolean | null;
    comms: boolean | null;
    jurisdiction: string | null;
    crime_stat?: number | null;
    system: string | null;
    shard: string | null;
  }

  let {
    loc,
    server = true,
    sameServer = false,
    place = null,
    route = null,
    bar = false,
    named = asItCame,
  }: {
    loc: Where;
    server?: boolean;
    sameServer?: boolean;
    place?: string | null;
    /** The quantum route, where no Flight panel shows it (Game.log alone, decision 91). */
    route?: { destination: string | null; state: string } | null;
    /** The cockpit's top bar (decision 278.1). */
    bar?: boolean;
    /** How one of the game's own names is shown: your own game's in its language
     * (lib/gamenames.svelte.ts), anybody else's as it came. */
    named?: (name: string) => string;
  } = $props();
  // Where the route goes and how far along it is, as one phrase: "Lorville · en route".
  const routeText = (r: { destination: string | null; state: string }) =>
    r.destination == null ? t("place.route.unnamed", { state: r.state }) : t("place.route.named", { destination: destinationName(named(r.destination)), state: r.state });
  const wanted = $derived(loc.jurisdiction ? t("place.crimestat.wanted_by", { jurisdiction: named(loc.jurisdiction) }) : t("place.crimestat.wanted"));
  const serverTitle = $derived(sameServer ? t("place.server.title_same", { shard: String(loc.shard) }) : t("place.server.title", { shard: String(loc.shard) }));
  const shard = $derived(shardLabel(loc.shard));
</script>

{#if bar}
  <div class="where inbar" aria-label={t("place.label")} use:byPriority>
    {#if place}<span class="place" data-fit="cut" title={t("place.title")}>{place}</span>{/if}
    {#if loc.system}
      <span class="opt wsys" data-p="3" data-fit="cut" title={t("place.system.title")}>{place ? "· " : ""}{named(loc.system)}</span>
    {/if}
    {#if route}
      <span class="kv" title={t("place.route.title")}
        ><b>{t("place.route.label")}</b><span>{routeText(route)}</span></span
      >
    {/if}
    {#if loc.armistice}<span class="z good" data-fit="cut" title={t("place.armistice.title")}>{t("place.armistice.label")}</span>{/if}
    {#if loc.crime_stat}<span class="z bad" data-fit="cut" title={wanted}>{t("place.crimestat.label", { level: String(loc.crime_stat) })}</span>{/if}
    {#if loc.restricted}<span class="z bad" data-fit="cut" title={t("place.restricted.title")}>{t("place.restricted.label")}</span>{/if}
    {#if loc.private}<span class="z warn" data-fit="cut" title={t("place.private.title")}>{t("place.private.label")}</span>{/if}
    {#if loc.comms === false}
      <span class="z warn" data-fit="cut" title={t("place.comms.title")}>{t("place.comms.label")}</span>
    {:else if loc.monitored === false}
      <span class="z warn" data-fit="cut" title={t("place.unmonitored.title")}>{t("place.unmonitored.label")}</span>
    {/if}
    {#if loc.jurisdiction}
      <span class="opt wjur" data-p="2" data-fit="cut" title={t("place.jurisdiction.title_bar")}
        ><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.5v11 M5 13.5h6 M3 4.5h10 M3 4.5 1.2 9h3.6Z M13 4.5 11.2 9h3.6Z" /></svg
        >{named(loc.jurisdiction)}</span
      >
    {/if}
    {#if server && shard}
      <span class="kv srv" class:same={sameServer} title={serverTitle}
        ><b>{t("conn.server")}</b><span class="mono">{shard}</span></span
      >
    {/if}
  </div>
{:else}
<div class="where" aria-label={t("place.label")}>
  {#if place}<span class="place" data-fit="cut" title={t("place.title")}>{place}</span>{/if}
  {#if route}
    <span class="kv" title={t("place.route.title")}
      ><b>{t("place.route.label")}</b><span>{routeText(route)}</span></span
    >
  {/if}
  {#if loc.armistice}<span class="z good" data-fit="cut" title={t("place.armistice.title")}>{t("place.armistice.label")}</span>{/if}
  {#if loc.crime_stat}<span class="z bad" data-fit="cut" title={wanted}>{t("place.crimestat.label", { level: String(loc.crime_stat) })}</span>{/if}
  {#if loc.restricted}<span class="z bad" data-fit="cut" title={t("place.restricted.title")}>{t("place.restricted.label")}</span>{/if}
  {#if loc.private}<span class="z warn" data-fit="cut" title={t("place.private.title")}>{t("place.private.label")}</span>{/if}
  {#if loc.comms === false}
    <span class="z warn" data-fit="cut" title={t("place.comms.title")}>{t("place.comms.label")}</span>
  {:else if loc.monitored === false}
    <span class="z warn" data-fit="cut" title={t("place.unmonitored.title")}>{t("place.unmonitored.label")}</span>
  {/if}
  {#if loc.system}<span class="kv sys" title={t("place.system.title")}><b>{t("place.system.label")}</b><span>{named(loc.system)}</span></span>{/if}
  {#if loc.jurisdiction}
    <span class="kv jur" title={t("place.jurisdiction.title")}><b>{t("place.jurisdiction.label")}</b><span>{named(loc.jurisdiction)}</span></span>
  {/if}
  {#if server && shard}
    <span class="kv srv" class:same={sameServer} title={serverTitle}
      ><b>{t("conn.server")}</b><span class="mono">{shard}</span></span
    >
  {/if}
</div>
{/if}

<style>
  .where {
    display: flex;
    align-items: center;
    gap: 4px;
    min-width: 0;
    flex: 0 10 auto; /* in the top bar: gives way before the ship's name and the alarm */
    overflow: hidden;
    white-space: nowrap;
  }
  /* The top bar (278.1): one line that wraps onto a second it doesn't show, so byPriority
     can tell when it's too full; the place and the zones are never cut, and what may go
     (the system, then the jurisdiction) goes whole. A phone's line scrolls instead. */
  :global(html:not(.phone)) .where.inbar {
    flex-wrap: wrap;
    align-content: flex-start;
    height: 20px;
  }
  .inbar .place {
    flex: none;
    margin-right: 0;
    line-height: 20px; /* the line's height, or the row never looks like it fits */
  }
  .inbar > :global(.p-off) {
    display: none;
  }
  .opt {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 20px;
    flex: none;
    white-space: nowrap;
    font-weight: 600;
  }
  .opt.wsys {
    color: var(--text-3);
    font-size: 0.8rem;
    margin-right: 2px;
  }
  .opt.wjur {
    color: var(--text-2);
    font-size: 0.78rem;
    margin-left: 2px;
  }
  .opt.wjur svg {
    flex: none;
    width: 13px;
    height: 13px;
    fill: none;
    stroke: var(--text-3);
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .place {
    font-weight: 700;
    color: var(--text);
    margin-right: 4px;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
  }
  .z,
  .kv {
    display: inline-flex;
    align-items: center;
    height: 20px;
    box-sizing: border-box;
    line-height: 1;
    border-radius: var(--radius-chip);
    flex: none;
  }
  .z {
    font-size: 0.64rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    padding: 0 6px;
    border: 1px solid currentColor;
  }
  .z.good {
    color: var(--good);
    background: color-mix(in srgb, var(--good) 12%, transparent);
  }
  .z.warn {
    color: var(--warn);
    background: color-mix(in srgb, var(--warn) 12%, transparent);
  }
  .z.bad {
    color: var(--bad);
    background: color-mix(in srgb, var(--bad) 14%, transparent);
  }
  .kv {
    border: 1px solid var(--line-2);
    overflow: hidden;
    min-width: 0;
    flex: 0 1 auto;
  }
  .kv > b,
  .kv > span {
    display: flex;
    align-items: center;
    height: 100%;
    padding: 0 6px;
  }
  .kv > b {
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
    background: var(--bg-2);
    border-right: 1px solid var(--line-2);
    flex: none;
  }
  .kv > span {
    font-size: 0.72rem;
    font-weight: 650;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
    display: block;
    line-height: 18px;
  }
  .kv > span.mono {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-2);
  }
  .kv.same {
    border-color: color-mix(in srgb, var(--good) 55%, transparent);
  }
  .kv.same > b {
    color: var(--good);
  }
  @container page (max-width: 1100px) {
    .srv {
      display: none;
    }
  }
  @container page (max-width: 760px) {
    .sys,
    .jur,
    .wsys,
    .wjur {
      display: none;
    }
  }
</style>
