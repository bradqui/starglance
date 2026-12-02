<script lang="ts">
  import { fly } from "svelte/transition";
  import { COMPACT_PRESETS, PANELS, PRESETS, SPANS, type Layout, type Span } from "../lib/panels";
  import type { PrefsStore } from "../lib/prefs.svelte";
  import { DESIGNS } from "../lib/designs";
  import { LAYOUT_MODES } from "../lib/layouts";
  import { palette, THEMES } from "../lib/themes";
  import DesignPreview from "./DesignPreview.svelte";
  import type { Destroyed } from "../lib/format";
  import type { Focus } from "../lib/phase";
  import type { UpdaterStatus, UplinkStatus } from "../lib/types";
  import { pageZoom } from "../lib/pagezoom.svelte";
  import { SCALES } from "../lib/scale";
  import { awake, wakeSupport } from "../lib/wakelock.svelte";
  import AgentSettings from "./AgentSettings.svelte";
  import HeaderAlerts from "./HeaderAlerts.svelte";

  let {
    store,
    compact,
    onClose,
    agent = false,
    uplinks = {},
    updater = null,
    tab: startTab = "dashboard",
    selfAlerts = true,
    layouts = true,
  }: {
    store: PrefsStore;
    compact: boolean;
    onClose: () => void;
    /** The cockpit page: also the Agent tab (this PC's fleet link, sharing, telemetry). */
    agent?: boolean;
    uplinks?: Record<string, UplinkStatus>;
    updater?: UpdaterStatus | null;
    tab?: "dashboard" | "agent";
    /** Header alerts: your top bar's columns too (the cockpit view, not the hub's page). */
    selfAlerts?: boolean;
    /** The layout choice (the cockpit view; the fleet page's member panes are always Grid). */
    layouts?: boolean;
  } = $props();
  const zoom = $derived(pageZoom.value);
  let tab = $state<"dashboard" | "agent">("dashboard");
  $effect.pre(() => {
    tab = agent ? startTab : "dashboard";
  });

  const prefs = $derived(store.value);
  const wake = wakeSupport();
  const FOCUS: { id: Focus; label: string }[] = [
    { id: "off", label: "Off" },
    { id: "spot", label: "Spotlight" },
    { id: "strip", label: "Focus strip" },
    { id: "both", label: "Both" },
  ];
  const SHIP_MODELS: { id: "real" | "generic" | "outline"; label: string; blurb: string }[] = [
    { id: "real", label: "Real", blurb: "Holograms of the real models, from FleetYards" },
    { id: "generic", label: "Generic", blurb: "A hologram of our own ship" },
    { id: "outline", label: "Outline", blurb: "The drawn outline" },
  ];
  const DESTROYED: { id: Destroyed; label: string }[] = [
    { id: "none", label: "None" },
    { id: "fleet", label: "Fleet" },
    { id: "players", label: "Players" },
    { id: "all", label: "All" },
  ];
  const layout = $derived<Layout>(compact ? prefs.compact : prefs.full);
  const presets = $derived(compact ? COMPACT_PRESETS : PRESETS);

  function applyPreset(l: Layout) {
    if (compact) prefs.compact = structuredClone(l);
    else prefs.full = structuredClone(l);
  }
  function move(i: number, dir: -1 | 1) {
    const j = i + dir;
    if (j < 0 || j >= layout.length) return;
    [layout[i], layout[j]] = [layout[j], layout[i]];
  }
  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") onClose();
  }
</script>

<svelte:window onkeydown={onKey} />

<aside class="drawer" transition:fly={{ x: 420, duration: 220 }} aria-label="Settings">
  <header>
    <div>
      <h2>{agent ? "Settings" : "Customize"}</h2>
      <p>
        {tab === "agent" ? "This PC's agent · saved by the agent" : `${compact ? "Compact" : "Full"} view · saved in this browser`}
      </p>
    </div>
    <button class="done" onclick={onClose}>Done</button>
  </header>

  {#if agent}
    <div class="tabs" role="tablist">
      <button role="tab" aria-selected={tab === "dashboard"} class:on={tab === "dashboard"} onclick={() => (tab = "dashboard")}
        >Dashboard</button
      >
      <button role="tab" aria-selected={tab === "agent"} class:on={tab === "agent"} onclick={() => (tab = "agent")}>Agent</button>
    </div>
  {/if}

  {#if tab === "agent"}
    <AgentSettings {uplinks} {updater} />
  {:else}

  <section>
    <h3>Look</h3>
    <label class="toggle">
      <input type="checkbox" bind:checked={prefs.matchShip} />
      <span><b>Follow the ship</b><small>Each maker's own theme and design; yours when you're not in a ship</small></span>
    </label>
    {#if prefs.matchShip}<p class="hint">When you're not in a ship:</p>{/if}
    <span class="label">Design</span>
    <div class="designs" role="radiogroup" aria-label="Design">
      {#each DESIGNS as d (d.id)}
        <button
          class="design"
          class:on={prefs.design === d.id}
          onclick={() => (prefs.design = d.id)}
          role="radio"
          aria-checked={prefs.design === d.id}
          title={d.blurb}
        >
          <span class="pv" aria-hidden="true"><DesignPreview design={d.id} /></span>
          <b>{d.name}</b>
        </button>
      {/each}
    </div>
    <span class="label">Theme</span>
    <div class="themes" role="radiogroup" aria-label="Theme">
      {#each THEMES as t (t.id)}
        {@const p = palette(t, prefs.scheme)}
        <button
          class="theme"
          class:on={prefs.theme === t.id}
          onclick={() => (prefs.theme = t.id)}
          role="radio"
          aria-checked={prefs.theme === t.id}
          title={t.name}
        >
          <span class="sw" style:background="linear-gradient(135deg, {p.panel} 0 50%, {p.accent} 50%)"></span>
          <b>{t.short}</b>
          <small>{t.tagline}</small>
        </button>
      {/each}
    </div>
    <div class="units">
      <span class="label">Scheme</span>
      <div class="seg">
        <button class:on={prefs.scheme === "dark"} onclick={() => (prefs.scheme = "dark")} aria-pressed={prefs.scheme === "dark"}
          >Dark</button
        >
        <button class:on={prefs.scheme === "light"} onclick={() => (prefs.scheme = "light")} aria-pressed={prefs.scheme === "light"}
          >Light</button
        >
      </div>
    </div>
  </section>

  {#if layouts && !compact}
    <section>
      <h3>Layout</h3>
      <div class="modes" role="radiogroup" aria-label="Layout">
        {#each LAYOUT_MODES as m (m.id)}
          <button
            class="preset mode"
            class:on={prefs.layout === m.id}
            role="radio"
            aria-checked={prefs.layout === m.id}
            onclick={() => (prefs.layout = m.id)}
          >
            <span class="mini {m.id}" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>
            <b>{m.name}</b><span>{m.blurb}</span>
          </button>
        {/each}
      </div>
      {#if prefs.layout === "center"}
        <p class="hint">Fills the screen. Panels that have nothing to show (ship panels on foot, Wingmates without a fleet) make room for the others.</p>
      {:else if prefs.layout === "deck"}
        <p class="hint">
          The deck under Flight and Ship switches by itself: Combat when you're hit or under fire, Ops when you're on a live op,
          On foot, otherwise Flight. Click a deck on its rail to pin it there; click it again to let it switch.
        </p>
      {/if}
    </section>
  {/if}

  {#if !layouts || compact || prefs.layout === "grid"}
  <section>
    <h3>{layouts && !compact ? "Grid presets" : "Layouts"}</h3>
    <div class="presets">
      {#each presets as p (p.id)}
        <button class="preset" onclick={() => applyPreset(p.layout)}>
          <b>{p.title}</b><span>{p.blurb}</span>
        </button>
      {/each}
    </div>
  </section>

  <section>
    <h3>Panels</h3>
    <p class="hint">Drag panels on the page, or use the arrows here. Sizes shrink on narrow screens.</p>
    <ul class="panels">
      {#each layout as slot, i (slot.id)}
        <li class:hidden={slot.hidden}>
          <label class="vis">
            <input
              type="checkbox"
              checked={!slot.hidden}
              onchange={(e) => (slot.hidden = !e.currentTarget.checked)}
            />
            <span>
              <b>{PANELS[slot.id].title}</b>
              <small>{PANELS[slot.id].blurb}</small>
            </span>
          </label>
          <div class="row">
            <div class="seg" role="group" aria-label="Width of {PANELS[slot.id].title}">
              {#each SPANS as s (s.span)}
                <button
                  class:on={slot.span === s.span}
                  disabled={slot.hidden}
                  onclick={() => (slot.span = s.span as Span)}
                  aria-pressed={slot.span === s.span}>{s.label}</button
                >
              {/each}
            </div>
            <button class="arrow" onclick={() => move(i, -1)} disabled={i === 0} aria-label="Move up">↑</button>
            <button class="arrow" onclick={() => move(i, 1)} disabled={i === layout.length - 1} aria-label="Move down"
              >↓</button
            >
          </div>
        </li>
      {/each}
    </ul>
  </section>
  {/if}

  <section>
    <h3>Flight phases</h3>
    <div class="units">
      <span class="label">Follow the flight</span>
      <div class="seg" role="group" aria-label="Follow the flight">
        {#each FOCUS as f (f.id)}
          <button class:on={prefs.focus === f.id} onclick={() => (prefs.focus = f.id)} aria-pressed={prefs.focus === f.id}
            >{f.label}</button
          >
        {/each}
      </div>
    </div>
    <p class="hint">
      Panels never move. <b>Spotlight</b> lights the panels that matter in what you're doing (takeoff and landing,
      cruise, quantum, combat, on foot) and dims the rest. <b>Focus strip</b> adds one band at the top with that
      phase's numbers.
    </p>
  </section>
  <section>
    <h3>Display</h3>
    <label class="toggle">
      <input type="checkbox" bind:checked={prefs.effects} />
      <span><b>Effects</b><small>Glows, Holo's backdrop and Glass's blur; off for older PCs and VR overlays</small></span>
    </label>
    <div class="units">
      <span class="label">Ship models</span>
      <div class="seg" role="group" aria-label="Ship models">
        {#each SHIP_MODELS as o (o.id)}
          <button
            class:on={prefs.shipModels === o.id || (o.id === "generic" && prefs.shipModels === "ask")}
            onclick={() => (prefs.shipModels = o.id)}
            aria-pressed={prefs.shipModels === o.id}
            title={o.blurb}>{o.label}</button
          >
        {/each}
      </div>
    </div>
    <p class="hint">
      <b>Real</b>: each ship as a hologram of its real model, loaded by this browser from FleetYards (fleetyards.net), a
      community site; it's sent only the model's address. <b>Generic</b>: a hologram of our own ship. <b>Outline</b>: the
      drawn outline, for older PCs.
    </p>
    <label class="toggle">
      <input type="checkbox" bind:checked={prefs.autoHide} />
      <span><b>Hide ship panels on foot</b><small>Otherwise they wait on standby</small></span>
    </label>
    <label class="toggle">
      <input type="checkbox" bind:checked={prefs.awake} disabled={wake !== "ok" && !prefs.awake} />
      <span
        ><b>Keep the screen awake</b><small
          >{wake === "insecure"
            ? "Needs the hub's https page; not available over your home network"
            : wake === "unsupported"
              ? "This browser can't (on iPhone and iPad: iOS 18.4 or later)"
              : awake.status === "refused"
                ? "The browser said no for now (low power mode?); tap the page to retry"
                : "For a phone or tablet beside the game, while this page is open"}</small
        ></span
      >
    </label>
    <div class="units">
      <span class="label">Speed in</span>
      <div class="seg">
        <button class:on={prefs.speedUnit === "ms"} onclick={() => (prefs.speedUnit = "ms")}>m/s</button>
        <button class:on={prefs.speedUnit === "kmh"} onclick={() => (prefs.speedUnit = "kmh")}>km/h</button>
      </div>
    </div>
    <div class="units">
      <span class="label">Size</span>
      <div class="seg" role="group" aria-label="Size">
        <button class:on={prefs.scale === "auto"} onclick={() => (prefs.scale = "auto")} aria-pressed={prefs.scale === "auto"}
          >Auto</button
        >
        {#each SCALES as z (z)}
          <button class:on={prefs.scale === z} onclick={() => (prefs.scale = z)} aria-pressed={prefs.scale === z}
            >{Math.round(z * 100)}</button
          >
        {/each}
      </div>
    </div>
    <p class="hint">
      {#if prefs.scale === "auto"}
        <b>Auto</b> fits the dashboard to big screens (1440p, 4K), everything in proportion{zoom !== 1
          ? `: ${Math.round(zoom * 100)}% here`
          : ""}. Or pick a size, in percent.
      {:else}
        Everything at {Math.round(prefs.scale * 100)}%. <b>Auto</b> fits it to the screen.
      {/if}
    </p>
  </section>

  <section>
    <h3>Activity</h3>
    <div class="units">
      <span class="label">Ships destroyed</span>
      <div class="seg" role="group" aria-label="Ships destroyed">
        {#each DESTROYED as n (n.id)}
          <button class:on={prefs.destroyed === n.id} onclick={() => (prefs.destroyed = n.id)} aria-pressed={prefs.destroyed === n.id}
            >{n.label}</button
          >
        {/each}
      </div>
    </div>
    <p class="hint">
      <b>Fleet</b>: ships fleet members destroy, and members' own ships lost. <b>Players</b> adds ships destroyed near a
      member where a player shot or lost one; <b>All</b> every one the game logs nearby, NPCs too. Nearby ones show small and
      grey.
    </p>
  </section>

  <HeaderAlerts alerts={prefs.alerts} self={selfAlerts} />

  <footer>
    <button class="reset" onclick={() => store.reset()}>Reset everything</button>
  </footer>
  {/if}

  <p class="fan">
    <img src="/made-by-the-community.png" alt="Made by the Community" width="56" height="56" />
    <span>This is an unofficial Star Citizen fan site, not affiliated with the Cloud Imperium group of companies. All content on this site not authored by its host or users are property of their respective owners. Star Citizen is a trademark of Cloud Imperium Rights LLC.</span>
  </p>
</aside>

<style>
  .drawer {
    position: fixed;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(400px, calc(100vw / var(--z, 1)));
    z-index: 30;
    overflow-y: auto;
    background: color-mix(in srgb, var(--bg) 92%, transparent);
    backdrop-filter: blur(14px);
    border-left: 1px solid var(--line-2);
    box-shadow: -20px 0 60px #0009;
    padding: calc(18px + var(--safe-top)) calc(18px + var(--safe-right)) calc(28px + var(--safe-bottom)) 18px;
    display: grid;
    gap: 22px;
    align-content: start;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: start;
    gap: 12px;
  }
  h2 {
    margin: 0;
    font-size: 1.25rem;
  }
  header p,
  .hint {
    margin: 2px 0 0;
    color: var(--text-3);
    font-size: 0.8rem;
  }
  h3 {
    margin: 0 0 10px;
    font-size: 0.72rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .hint {
    margin: -4px 0 10px;
  }
  button {
    cursor: pointer;
  }
  button:focus-visible,
  input:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .tabs {
    display: flex;
    gap: 2px;
    margin-top: -8px;
  }
  .tabs button {
    flex: 1;
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-3);
    padding: 6px;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .tabs button:first-child {
    border-radius: var(--radius-sm) 0 0 var(--radius-sm);
  }
  .tabs button:last-child {
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  }
  .tabs button.on {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--bg);
  }
  .done {
    border: 0;
    border-radius: 8px;
    padding: 7px 16px;
    font-weight: 700;
    background: var(--accent);
    color: var(--bg);
  }
  .presets {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .preset {
    display: grid;
    gap: 2px;
    text-align: left;
    padding: 10px 12px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line-2);
    background: var(--panel);
  }
  @media (hover: hover) {
    .preset:hover {
      border-color: var(--accent);
    }
  }
  .preset span {
    font-size: 0.75rem;
    color: var(--text-3);
  }
  .panels {
    list-style: none;
    padding: 0;
    margin: 0;
    display: grid;
    gap: 6px;
  }
  .panels li {
    display: grid;
    gap: 8px;
    padding: 10px 12px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line);
    background: var(--panel);
  }
  .panels li.hidden {
    opacity: 0.55;
  }
  .vis,
  .toggle {
    display: flex;
    gap: 10px;
    align-items: start;
    cursor: pointer;
  }
  .vis span,
  .toggle span {
    display: grid;
  }
  small {
    color: var(--text-3);
    font-size: 0.74rem;
  }
  input[type="checkbox"] {
    accent-color: var(--accent);
    width: 16px;
    height: 16px;
    margin-top: 2px;
  }
  .row {
    display: flex;
    gap: 6px;
    align-items: center;
  }
  .seg {
    display: inline-flex;
    border: 1px solid var(--line-2);
    border-radius: 8px;
    overflow: hidden;
  }
  .seg button {
    border: 0;
    background: var(--bg-2);
    padding: 4px 10px;
    font-size: 0.8rem;
    color: var(--text-2);
    border-right: 1px solid var(--line);
  }
  .seg button:last-child {
    border-right: 0;
  }
  .seg button.on {
    background: color-mix(in srgb, var(--accent) 22%, var(--bg-2));
    color: var(--text);
  }
  .seg button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .arrow {
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    border-radius: 7px;
    width: 28px;
    height: 27px;
    color: var(--text-2);
  }
  .arrow:first-of-type {
    margin-left: auto;
  }
  .arrow:disabled {
    opacity: 0.35;
    cursor: default;
  }
  .modes {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }
  .mode {
    display: grid;
    align-content: start;
    gap: 3px;
  }
  .mode.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  /* A sketch of each layout: five blocks. */
  .mini {
    display: grid;
    gap: 2px;
    height: 34px;
    margin-bottom: 4px;
  }
  .mini i {
    background: var(--line-2);
    border-radius: 1px;
  }
  .mini.center {
    grid-template-columns: 1fr 2fr 1fr;
    grid-template-rows: 1fr 1fr;
    grid-template-areas: "a b c" "d b e";
  }
  .mini.grid {
    grid-template-columns: 2fr 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    grid-template-areas: "a a b" "c d e";
  }
  .mini.deck {
    grid-template-columns: 0.6fr 1fr 1fr 1fr;
    grid-template-rows: 1.3fr 1fr;
    grid-template-areas: "a a a b" "c d e e";
  }
  .mini i:nth-child(1) {
    grid-area: a;
  }
  .mini i:nth-child(2) {
    grid-area: b;
    background: var(--accent);
    opacity: 0.6;
  }
  .mini i:nth-child(3) {
    grid-area: c;
  }
  .mini i:nth-child(4) {
    grid-area: d;
  }
  .mini i:nth-child(5) {
    grid-area: e;
  }
  .mini.deck i:nth-child(3) {
    background: var(--accent);
    opacity: 0.6;
  }
  .mini.deck i:nth-child(2),
  .mini.grid i:nth-child(2) {
    background: var(--line-2);
    opacity: 1;
  }
  .mini.grid i:nth-child(1),
  .mini.deck i:nth-child(1) {
    background: var(--accent);
    opacity: 0.6;
  }
  .designs {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 4px;
    margin: 6px 0 10px;
  }
  .design {
    display: grid;
    justify-items: center;
    gap: 3px;
    padding: 6px 2px 5px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    cursor: pointer;
    min-width: 0;
  }
  .design b {
    font-size: 0.68rem;
  }
  .design .pv {
    width: 44px;
    height: 44px;
    pointer-events: none;
  }
  .design.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  .themes {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 4px;
    margin: 6px 0 4px;
  }
  .theme {
    display: grid;
    grid-template-columns: 20px minmax(0, 1fr);
    column-gap: 8px;
    align-items: center;
    text-align: left;
    padding: 5px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    cursor: pointer;
  }
  @media (hover: hover) {
    .theme:hover {
      border-color: var(--text-3);
    }
  }
  .theme.on {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .theme .sw {
    grid-row: span 2;
    width: 20px;
    height: 20px;
    border-radius: 3px;
    border: 1px solid var(--line-2);
  }
  .theme b {
    font-size: 0.8rem;
  }
  .theme small {
    font-size: 0.66rem;
    color: var(--text-3);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .toggle {
    margin-bottom: 12px;
  }
  .units {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  /* Cloud Imperium asks fan projects to say they're unofficial (their Fankit FAQ). */
  .fan {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 18px 0 4px;
    padding-top: 14px;
    border-top: 1px solid var(--line);
    font-size: 0.7rem;
    line-height: 1.45;
    color: var(--text-3);
  }
  .fan img {
    flex: none;
    width: 56px;
    height: 56px;
  }
  .reset {
    border: 1px solid color-mix(in srgb, var(--bad) 45%, transparent);
    color: var(--bad);
    background: transparent;
    border-radius: 8px;
    padding: 7px 14px;
  }
</style>
