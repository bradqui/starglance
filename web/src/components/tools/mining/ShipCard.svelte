<script lang="ts">
  // One ship in By ship and bag (decision 272.3; spaceport product/tools.md, "A tool's
  // page"): a header band with its name, role and fill; where it was last known; its
  // actions; then its bags (those sharing an assumed split as one row ×N, empties folded by
  // type) and its own hold.
  import { duration, when } from "../../../lib/tools.svelte";
  import {
    bagNames,
    bagRows,
    qualityLabel,
    miningCall,
    scu,
    sumCap,
    sumFill,
    type MBag,
    type MiningState,
    type MShip,
  } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import Ask from "../../settings/Ask.svelte";

  let {
    m,
    ship,
    now,
    pick,
    writes,
    onpick,
    onaddbags,
    onresult,
  }: {
    m: MiningState;
    ship: MShip;
    now: number;
    pick: { kind: "ship" | "bag"; id: string } | null;
    writes: boolean;
    onpick: (p: { kind: "ship" | "bag"; id: string }) => void;
    onaddbags: (shipId: string) => void;
    onresult: (error: string) => void;
  } = $props();

  const bags = $derived(m.bags.filter((b) => b.in === ship.id));
  const attached = $derived(bags.filter((b) => b.how === "attached"));
  const stowed = $derived(bags.filter((b) => b.how === "stowed"));
  const picked = (kind: "ship" | "bag", id: string) => pick?.kind === kind && pick.id === id;
  const onCard = $derived(picked("ship", ship.id) || (pick?.kind === "bag" && bags.some((b) => b.id === pick.id)));
  const carriers = $derived(m.ships.filter((s) => s.id !== ship.id && s.role === "carrier"));
  const empty = $derived(ship.fill < 0.0005 && bags.length === 0);

  let open = $state<Record<string, boolean>>({});

  function where(): string {
    if (ship.aboard) return ship.place ? `Here · ${ship.place}` : "Here";
    if (ship.place) return `${ship.place} · last known ${ship.last_known ? when(ship.last_known, now) : ""}`;
    return ship.last_known ? `Last known ${when(ship.last_known, now)}` : "Not seen yet";
  }

  // Unload: the full bags go to a carrier; the empties picked go on the rack.
  let unloading = $state(false);
  let carrier = $state("");
  let chosen = $state<string[]>([]);
  const full = $derived(attached.filter((b) => b.fill >= 0.0005));
  const empties = $derived(m.bags.filter((b) => b.in === carrier && b.how === "stowed" && b.fill < 0.0005));
  // A ship a session added has no slots set (rack null): no limit until the player sets one.
  const room = $derived(ship.rack == null ? Infinity : ship.rack - (attached.length - full.length));
  function openUnload() {
    carrier = carriers[0]?.id ?? "";
    suggest();
    unloading = true;
  }
  function suggest() {
    const pool = m.bags.filter((b) => b.in === carrier && b.how === "stowed" && b.fill < 0.0005);
    const want = pool.filter((b) => b.type === ship.bag_type);
    chosen = [...want, ...pool.filter((b) => b.type !== ship.bag_type)].slice(0, Math.max(0, room)).map((b) => b.id);
  }
  function toggle(id: string) {
    chosen = chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id];
  }
  let busy = $state(false);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    try {
      await miningCall(body);
      onresult("");
      return true;
    } catch (e) {
      onresult((e as Error).message);
      return false;
    } finally {
      busy = false;
    }
  }
  async function unload() {
    if (await call({ action: "unload", ship: ship.id, carrier, attach: chosen })) unloading = false;
  }
  const stale = $derived(ship.mined_since_ms >= 60000);
</script>

{#snippet bagButton(b: MBag)}
  <button type="button" class="bag" class:on={picked("bag", b.id)} onclick={() => onpick({ kind: "bag", id: b.id })} aria-pressed={picked("bag", b.id)}>
    <span class="bn">{b.name}</span>
    <span class="bar" class:assumed={!b.entered && b.lines.some((l) => l.basis === "assumed")}><i style:width="{Math.min(100, (b.fill / (b.capacity || 1)) * 100)}%"></i></span>
    <span class="num bf">{scu(b.fill)} / {scu(b.capacity)}</span>
  </button>
{/snippet}

<article class="ship" class:on={onCard} class:here={ship.aboard} aria-label={ship.name}>
  <header class="band">
    <button type="button" class="name" onclick={() => onpick({ kind: "ship", id: ship.id })} aria-pressed={picked("ship", ship.id)}>{ship.name}</button>
    <span class="type">{ship.role === "mining" ? "Mining" : "Carrier"}</span>
    <span class="fill num">
      {scu(ship.fill)}{#if ship.role === "mining" && ship.capacity}<span class="of"> / {scu(ship.capacity)} SCU</span>{:else}<span class="of"> SCU</span>{/if}
    </span>
  </header>
  <div class="meta">
    <span class="muted">{[where(), ship.type, [attached.length ? `${attached.length} attached` : "", stowed.length ? `${stowed.length} stowed` : ""].filter(Boolean).join(", ")].filter(Boolean).join(" · ")}</span>
    {#if stale}<span class="nudge">You've mined for {duration(ship.mined_since_ms)} since your last update.</span>{/if}
  </div>
  {#if writes}
    <div class="acts">
      <button type="button" class="set-btn small" class:primary={stale} onclick={() => onpick({ kind: "ship", id: ship.id })}>Update contents</button>
      {#if ship.role === "mining" && carriers.length}
        <button type="button" class="set-btn small" disabled={busy} onclick={openUnload}>Unload…</button>
      {/if}
      <button type="button" class="set-btn small" onclick={() => onaddbags(ship.id)}>+ Bags</button>
      {#if empty}
        <Ask class="set-btn small danger" label="Remove" question="Remove {ship.name}?" yes="Remove it" no="Keep it" danger onyes={() => call({ action: "ship_remove", id: ship.id })} />
      {/if}
    </div>
  {/if}
  {#if unloading}
    <div class="unload" transition:fold>
      {#if stale}
        <p class="warn small">You've mined for {duration(ship.mined_since_ms)} since your last update: update first, so the bags move with what's in them.</p>
      {/if}
      <label class="set-field">
        Unload to
        <select class="set-select" bind:value={carrier} onchange={suggest}>
          {#each carriers as c (c.id)}<option value={c.id}>{c.name}</option>{/each}
        </select>
      </label>
      <p class="small">
        {#if full.length}{bagNames(full)} ({scu(sumFill(full))} SCU) go to {m.ships.find((s) => s.id === carrier)?.name}, stowed.{:else}No full bags on the rack.{/if}
      </p>
      <div class="small">
        Empties to put on the rack{#if Number.isFinite(room)} ({room} slot{room === 1 ? "" : "s"}){/if}:
        {#if empties.length}
          <span class="picks">
            {#each empties as b (b.id)}
              <label class="pickb"><input type="checkbox" class="set-check" checked={chosen.includes(b.id)} onchange={() => toggle(b.id)} /> {b.name} <span class="muted">{b.type_name}</span></label>
            {/each}
          </span>
        {:else}
          <span class="warn">none in that ship.</span>
        {/if}
        {#if chosen.length > room}<span class="warn"> More than the rack has room for.</span>{/if}
        {#if empties.length && Number.isFinite(room) && chosen.length < room}<span class="muted"> Fewer than the rack's {ship.rack}.</span>{/if}
      </div>
      <div class="acts">
        {#if stale}<button type="button" class="set-btn small" onclick={() => { unloading = false; onpick({ kind: "ship", id: ship.id }); }}>Update first</button>{/if}
        <button type="button" class="set-btn small" onclick={() => (unloading = false)}>Cancel</button>
        <button type="button" class="set-btn small primary" disabled={busy || !carrier || chosen.length > room || (!full.length && !chosen.length)} onclick={unload}>Unload</button>
      </div>
    </div>
  {/if}
  <div class="body">
    {#each bagRows(bags) as r (r.kind === "one" ? r.bag.id : r.key)}
      {#if r.kind === "one"}
        {@render bagButton(r.bag)}
      {:else}
        {@const key = r.key}
        <button type="button" class="bag grp" aria-expanded={!!open[key]} onclick={() => (open = { ...open, [key]: !open[key] })}>
          <span class="bn"><span class="caret" class:open={open[key]} aria-hidden="true">▸</span>{#if r.kind === "empty"}{r.bags.length} × {r.bags[0].type_name}{:else}{bagNames(r.bags)} <b class="count">×{r.bags.length}</b>{/if}</span>
          {#if r.kind === "empty"}
            <span class="muted small">empty, {r.bags[0].how}</span>
            <span></span>
          {:else}
            <span class="bar assumed"><i style:width="{Math.min(100, (sumFill(r.bags) / (sumCap(r.bags) || 1)) * 100)}%"></i></span>
            <span class="num bf">{scu(sumFill(r.bags))} / {scu(sumCap(r.bags))}</span>
          {/if}
        </button>
        {#if open[key]}
          <div class="items" transition:fold>
            {#each r.bags as b (b.id)}{@render bagButton(b)}{/each}
          </div>
        {/if}
      {/if}
    {/each}
    {#if ship.lines.length}
      <div class="own">
        <span class="label">Own hold</span>
        {#each ship.lines as l (l.what + l.quality)}
          <span class="small">{l.what}{#if l.kind !== "inert"} <span class="muted num">{qualityLabel(l.quality)}</span>{/if} · <span class="num">{scu(l.amount)}</span></span>
        {/each}
      </div>
    {:else if !bags.length}
      <p class="muted small">Nothing aboard{ship.role === "mining" ? ". No bags yet: what you mine counts in its own hold until + Bags puts them on the rack" : ""}.</p>
    {/if}
  </div>
</article>

<style>
  .ship {
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
    overflow: hidden;
    display: flex;
    flex-direction: column;
    transition:
      border-color var(--quick),
      box-shadow var(--quick);
  }
  .ship.on {
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
  }
  .band {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 7px 12px;
    background: var(--bg-2);
    border-bottom: 1px solid var(--line);
  }
  .name {
    all: unset;
    cursor: pointer;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .name:focus-visible,
  .bag:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .type {
    font-size: 0.66rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    border: 1px solid var(--line-2);
    border-radius: 999px;
    padding: 0 8px;
    color: var(--text-2);
  }
  .here .type {
    border-color: var(--data);
    color: var(--data);
  }
  .fill {
    margin-left: auto;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
  }
  .of {
    color: var(--text-3);
    font-size: 0.8rem;
    font-weight: 400;
  }
  .meta {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 6px 12px 0;
    font-size: 0.8rem;
  }
  .nudge {
    color: var(--warn);
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  .warn {
    color: var(--warn);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding: 6px 12px 2px;
  }
  .unload {
    margin: 6px 12px;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .unload .acts {
    padding: 0;
  }
  .picks {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    margin-top: 4px;
  }
  .pickb {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .body {
    padding: 4px 8px 8px;
    display: flex;
    flex-direction: column;
  }
  .bag {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(7em, 12em) minmax(40px, 1fr) 7.6em;
    gap: 10px;
    align-items: center;
    padding: 4px 6px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    font-size: 0.82rem;
    transition: background-color var(--quick);
  }
  @media (hover: hover) {
    .bag:hover {
      background: var(--bg-2);
    }
  }
  .bag.on {
    background: var(--accent-dim);
    outline: 1px solid var(--accent);
  }
  @media (pointer: coarse) {
    .bag {
      min-height: 44px;
    }
  }
  .bn {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .caret {
    display: inline-block;
    width: 1em;
    color: var(--text-3);
    text-align: center;
    transition: transform var(--quick);
  }
  .caret.open {
    transform: rotate(90deg);
  }
  .count {
    color: var(--accent);
    font-size: 0.78rem;
  }
  .bar {
    position: relative;
    height: 9px;
    border-radius: 3px;
    background: var(--bg-2);
    border: 1px solid var(--line);
    overflow: hidden;
  }
  .bar i {
    display: block;
    height: 100%;
    background: var(--accent);
  }
  /* Split by capacity, assumed: hatched. */
  .bar.assumed::after {
    content: "";
    position: absolute;
    inset: 0;
    background: repeating-linear-gradient(135deg, transparent 0 3px, var(--panel-2) 3px 5px);
    opacity: 0.7;
  }
  .bf {
    text-align: right;
    color: var(--text-2);
    white-space: nowrap;
  }
  .items {
    padding-left: 14px;
    border-left: 2px solid var(--line-2);
    margin: 2px 0 4px 6px;
    display: flex;
    flex-direction: column;
  }
  .own {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 12px;
    align-items: baseline;
    padding: 6px 6px 0;
    border-top: 1px solid var(--line);
    margin-top: 4px;
  }
</style>
