<script lang="ts">
  // Where someone is, in game terms: zone chips, then labelled system / jurisdiction / server.
  // `bar`, the cockpit's top bar (decision PR_NUMBER.1): the place is never cut and carries the
  // system, the zone chips are the only chips, the jurisdiction is a plain name, and as the
  // bar narrows the system then the jurisdiction drop out whole (no fixed widths, nothing
  // measured). The server is there only where asked (a phone's line; the bar's is in Live).
  import { shardLabel } from "../lib/format";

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
  }: {
    loc: Where;
    server?: boolean;
    sameServer?: boolean;
    place?: string | null;
    /** The quantum route, where no Flight panel shows it (Game.log alone, decision 91). */
    route?: { destination: string | null; state: string } | null;
    /** The cockpit's top bar (decision PR_NUMBER.1). */
    bar?: boolean;
  } = $props();
  const ROUTE: Record<string, string> = { plotted: "plotted", en_route: "en route", arrived: "arrived", blocked: "obstructed" };
  const shard = $derived(shardLabel(loc.shard));
</script>

{#if bar}
  <div class="where bar" aria-label="Location">
    {#if place}<span class="place" title="Where you are, from the game's log">{place}</span>{/if}
    {#if loc.system}
      <span class="drop sys"><span title="Star system">{place ? "· " : ""}{loc.system}</span></span>
    {/if}
    {#if route}
      <span class="kv" title="Your quantum route, from the game's log"
        ><b>Route</b><span>{route.destination ?? "Not named"} · {ROUTE[route.state] ?? route.state}</span></span
      >
    {/if}
    {#if loc.armistice}<span class="z good" title="Weapons are disabled in this armistice zone">Armistice</span>{/if}
    {#if loc.crime_stat}<span class="z bad" title="Wanted{loc.jurisdiction ? ` by ${loc.jurisdiction}` : ''}">CrimeStat {loc.crime_stat}</span>{/if}
    {#if loc.restricted}<span class="z bad" title="Restricted area">Restricted</span>{/if}
    {#if loc.private}<span class="z warn" title="Private property">Private</span>{/if}
    {#if loc.comms === false}
      <span class="z warn" title="The local comm array is down, so crimes aren't reported">Comms down</span>
    {:else if loc.monitored === false}
      <span class="z warn" title="Outside monitored space">Unmonitored</span>
    {/if}
    {#if loc.jurisdiction}
      <span class="drop jur"
        ><span title="Jurisdiction: whose laws apply here"
          ><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.5v11 M5 13.5h6 M3 4.5h10 M3 4.5 1.2 9h3.6Z M13 4.5 11.2 9h3.6Z" /></svg
          >{loc.jurisdiction}</span
        ></span
      >
    {/if}
    {#if server && shard}
      <span class="kv srv" class:same={sameServer} title="Server {loc.shard}{sameServer ? ' (same as yours)' : ''}"
        ><b>Server</b><span class="mono">{shard}</span></span
      >
    {/if}
  </div>
{:else}
<div class="where" aria-label="Location">
  {#if place}<span class="place" title="Where you are, from the game's log">{place}</span>{/if}
  {#if route}
    <span class="kv" title="Your quantum route, from the game's log"
      ><b>Route</b><span>{route.destination ?? "Not named"} · {ROUTE[route.state] ?? route.state}</span></span
    >
  {/if}
  {#if loc.armistice}<span class="z good" title="Weapons are disabled in this armistice zone">Armistice</span>{/if}
  {#if loc.crime_stat}<span class="z bad" title="Wanted{loc.jurisdiction ? ` by ${loc.jurisdiction}` : ''}">CrimeStat {loc.crime_stat}</span>{/if}
  {#if loc.restricted}<span class="z bad" title="Restricted area">Restricted</span>{/if}
  {#if loc.private}<span class="z warn" title="Private property">Private</span>{/if}
  {#if loc.comms === false}
    <span class="z warn" title="The local comm array is down, so crimes aren't reported">Comms down</span>
  {:else if loc.monitored === false}
    <span class="z warn" title="Outside monitored space">Unmonitored</span>
  {/if}
  {#if loc.system}<span class="kv sys" title="Star system"><b>System</b><span>{loc.system}</span></span>{/if}
  {#if loc.jurisdiction}
    <span class="kv jur" title="Whose laws apply here"><b>Jurisdiction</b><span>{loc.jurisdiction}</span></span>
  {/if}
  {#if server && shard}
    <span class="kv srv" class:same={sameServer} title="Server {loc.shard}{sameServer ? ' (same as yours)' : ''}"
      ><b>Server</b><span class="mono">{shard}</span></span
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
  /* The top bar (PR_NUMBER.1): the place and the zones are never cut; what may go, goes whole. */
  .bar .place {
    flex: none;
    margin-right: 0;
  }
  /* A box that drops its item whole when there's no room: a zero-width first item, then the
     item, which wraps onto a second line the box doesn't show. The system gives way first. */
  .drop {
    display: flex;
    flex-wrap: wrap;
    align-content: flex-start;
    height: 20px;
    overflow: hidden;
    min-width: 0;
    flex: 0 1 auto;
  }
  .drop::before {
    content: "";
    width: 0;
    height: 20px;
  }
  .drop > span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 20px;
    white-space: nowrap;
    font-weight: 600;
  }
  .drop.sys {
    flex-shrink: 100;
  }
  /* A phone's location has a line of its own that scrolls sideways: nothing drops there. */
  :global(html.phone) .drop {
    flex: none;
  }
  .drop.sys > span {
    color: var(--text-3);
    font-size: 0.8rem;
    margin-right: 2px;
  }
  .drop.jur > span {
    color: var(--text-2);
    font-size: 0.78rem;
    margin-left: 2px;
  }
  .drop.jur svg {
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
    .jur {
      display: none;
    }
  }
</style>
