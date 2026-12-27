<script lang="ts" module>
  /** The drawer's tabs. "dashboard" (from before the tabs) opens Look. */
  export type SettingsTab = "look" | "layout" | "display" | "alerts" | "agent";
  export function settingsTab(v: string | null | undefined): SettingsTab {
    return v === "layout" || v === "display" || v === "alerts" || v === "agent" ? v : "look";
  }
</script>

<script lang="ts">
  import { answer, chooseModels, modelsShown } from "../lib/fleetyardsyes";
  import { lists, switchMounts } from "../lib/lists.svelte";
  import { drawer, slides } from "../lib/motion";
  import { PANELS, PRESETS, SPANS, type Layout, type Span } from "../lib/panels";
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
  import { layoutStore } from "../lib/custom/store.svelte";
  import LayoutList from "./custom/LayoutList.svelte";
  import { themeStore } from "../lib/look/store.svelte";
  import ThemeList from "./look/ThemeList.svelte";
  import HeaderAlerts from "./HeaderAlerts.svelte";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Seg from "./settings/Seg.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import WhatsNewRow from "./WhatsNewRow.svelte";
  import { touch } from "../lib/touch.svelte";
  import { view } from "../lib/remote.svelte";

  let {
    store,
    onClose,
    agent = false,
    uplinks = {},
    updater = null,
    gameReason = null,
    tab: startTab = "look",
    at = null,
    selfAlerts = true,
    layouts = true,
    tools = true,
    editLayouts = false,
    editThemes = false,
    fleet = false,
    likePc = false,
    onWhatsNew,
  }: {
    store: PrefsStore;
    onClose: () => void;
    /** The cockpit page: also the Agent tab (this PC's fleet link, sharing, telemetry). */
    agent?: boolean;
    uplinks?: Record<string, UplinkStatus>;
    updater?: UpdaterStatus | null;
    /** Why the agent has no telemetry, if it knows (`AgentState.reason`). */
    gameReason?: string | null;
    tab?: SettingsTab | "dashboard";
    /** Opens at the player's own layouts, in Layout. */
    at?: { to: "layouts" } | null;
    /** Header alerts: your top bar's columns too (the cockpit view, not the hub's page). */
    selfAlerts?: boolean;
    /** The layout choice (the cockpit view; the fleet page's member panes are always Grid). */
    layouts?: boolean;
    /** The tools are here, so what they show is set here too (the cockpit, not the hub's page). */
    tools?: boolean;
    /** The player's own layouts can be changed here (the PC, or a device with Full control). */
    editLayouts?: boolean;
    /** And their themes. */
    editThemes?: boolean;
    /** There's a fleet, so its cards are here too. */
    fleet?: boolean;
    /** The hub's page, which can match the look on your PC (decision 307.2). */
    likePc?: boolean;
    /** Opens What's new (decision 274.1), shown under every tab. */
    onWhatsNew?: () => void;
  } = $props();
  const zoom = $derived(pageZoom.value);
  let tab = $state<SettingsTab>("look");
  $effect.pre(() => {
    const t = at ? "layout" : settingsTab(startTab);
    tab = t === "agent" && !agent ? "look" : t;
  });
  let yours = $state<HTMLElement>();
  let went: typeof at = null; // once each time it's asked for, not on every visit to the tab
  $effect(() => {
    if (!at || at === went || !yours) return;
    went = at;
    yours.scrollIntoView({ block: "start" });
  });
  const TABS = $derived<[SettingsTab, string][]>([
    ["look", "Look"],
    ["layout", "Layout"],
    ["display", "Display"],
    ["alerts", "Alerts"],
    ...(agent ? ([["agent", "Agent"]] as [SettingsTab, string][]) : []),
  ]);

  const prefs = $derived(store.value);
  /** The one being worn, when the player made it. */
  const yourTheme = $derived(themeStore.get(prefs.theme));
  const wake = wakeSupport();
  const FOCUS: { id: Focus; label: string; hint: string }[] = [
    { id: "off", label: "Off", hint: "Panels look the same no matter what you're doing." },
    {
      id: "spot",
      label: "Spotlight",
      hint: "Lights up the panels that matter for what you're doing and dims the rest.",
    },
    { id: "strip", label: "Focus strip", hint: "Adds a band at the top with the numbers that matter right now." },
    { id: "both", label: "Both", hint: "Lights up the panels that matter and adds the band of numbers." },
  ];
  const ICON_CREDITS = "https://github.com/bradqui/starglance/blob/main/web/src/assets/sections/CREDITS.md";
  const SHIP_MODELS: { id: "real" | "generic" | "outline"; label: string; hint: string }[] = [
    {
      id: "real",
      label: "Real",
      hint: "Shows each ship's real model, with FleetYards on.",
    },
    {
      id: "generic",
      label: "Generic",
      hint: "Shows every ship as the same hologram, the SF-1 White Ghost by ARTEL_3D_STUDIO (CC BY 4.0).",
    },
    { id: "outline", label: "Outline", hint: "Draws every ship as the White Ghost from above, which is easiest on an older PC." },
  ];
  const DESTROYED: { id: Destroyed; label: string; hint: string }[] = [
    { id: "none", label: "None", hint: "Leaves destroyed ships out of Activity." },
    { id: "fleet", label: "Fleet", hint: "Lists the ships your fleet destroys or loses." },
    { id: "players", label: "Players", hint: "Adds ships destroyed nearby when a player shot or lost one. Those are smaller and gray." },
    { id: "all", label: "All", hint: "Adds every ship destroyed nearby, including NPCs. Those are smaller and gray." },
  ];
  const BUTTONS = [
    { id: "auto" as const, label: "Auto" },
    { id: "touch" as const, label: "Touch" },
    { id: "mouse" as const, label: "Mouse" },
  ];
  const BUTTONS_HINT = {
    auto: "Buttons get bigger once you touch the screen.",
    touch: "Big enough for a finger, even with a mouse.",
    mouse: "Always the small ones.",
  };
  const SIZES = $derived([
    { id: "auto" as const, label: "Auto" },
    ...SCALES.map((z) => ({ id: z, label: String(Math.round(z * 100)) })),
  ]);
  const shipModel = $derived(modelsShown(prefs) === "ask" ? "generic" : (modelsShown(prefs) as "real" | "generic" | "outline"));
  // On the PC it's one switch for what the PC asks for too: the mounts of the ships picked.
  const onPc = $derived(tools && !view.remote);
  const FLEETYARDS_HINT = $derived(
    tools
      ? `Shows 3D ships, pictures of items${onPc ? ", and what fits the ships you pick" : ""}. FleetYards (fleetyards.net), a community site, then sees your IP address and which ships and items you open.${onPc ? " Off also deletes what this PC kept of it. Your loadouts stay." : ""}`
      : "Shows each ship's real 3D model. FleetYards (fleetyards.net), a community site, then sees your IP address and which ships are shown.",
  );
  let fyFailed = $state("");
  async function useFleetYards(on: boolean) {
    answer(prefs, on);
    fyFailed = "";
    if (on || !onPc) return;
    try {
      await switchMounts(false);
    } catch (e) {
      fyFailed = `What fits your ships is still kept on this PC: ${(e as Error).message}`;
    }
  }
  const layout = $derived<Layout>(prefs.full);
  const gridEditing = $derived(!layouts || prefs.layout === "grid");

  function applyPreset(l: Layout) {
    prefs.full = structuredClone(l);
  }
  function move(i: number, dir: -1 | 1) {
    const j = i + dir;
    if (j < 0 || j >= layout.length) return;
    [layout[i], layout[j]] = [layout[j], layout[i]];
  }
  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") onClose();
  }
  const wakeHint = $derived(
    wake === "insecure"
      ? "Only works on an https page, and this one isn't."
      : wake === "unsupported"
        ? "This browser can't do it. iPhones and iPads need iOS 18.4 or later."
        : awake.status === "refused"
          ? "The browser said no, maybe because of low power mode. Tap the page to try again."
          : "Keeps a phone or tablet's screen on while this page is open.",
  );
</script>

<svelte:window onkeydown={onKey} />

<aside class="drawer" transition:drawer aria-label="Settings">
  <div class="top">
    <header>
      <div>
        <h2>Settings</h2>
        <p>
          {tab === "agent" ? "Saved on the PC" : "Saved in this browser"}
        </p>
      </div>
      <button class="done tap" onclick={onClose}>Done</button>
    </header>
    <div class="set-tabs" use:slides={tab} role="tablist" aria-label="Settings">
      {#each TABS as [id, label] (id)}
        <button role="tab" aria-selected={tab === id} class:on={tab === id} onclick={() => (tab = id)}>{label}</button>
      {/each}
    </div>
  </div>

  <div class="set-page body">
    {#if tab === "agent"}
      <AgentSettings {store} {uplinks} {updater} {gameReason} />
    {:else if tab === "look"}
      <Group>
        {#if likePc}
          <Toggle
            label="Match your PC"
            hint="This page wears whatever Starglance is wearing on your PC. Pick something else below and it stops."
            bind:checked={prefs.likePc}
          />
        {/if}
        <Toggle
          label="Follow the ship"
          hint="In a ship, you get its maker's theme and design instead of yours."
          bind:checked={prefs.matchShip}
        />
      </Group>

      {#if editThemes || themeStore.all.length}<ThemeList {prefs} canEdit={editThemes} />{/if}

      <Group title="Design" note={yourTheme ? `${yourTheme.name} has its own style, so this is for the themes below.` : prefs.matchShip ? "You get this one when you're not in a ship." : undefined} bare>
        <div class="designs" role="radiogroup" aria-label="Design">
          {#each DESIGNS as d (d.id)}
            <button
              class="design"
              class:on={!yourTheme && prefs.design === d.id}
              onclick={() => (prefs.design = d.id)}
              role="radio"
              aria-checked={!yourTheme && prefs.design === d.id}
              title={d.blurb}
            >
              <span class="pv" aria-hidden="true"><DesignPreview design={d.id} /></span>
              <b>{d.name}</b>
            </button>
          {/each}
        </div>
      </Group>

      <Group title={themeStore.all.length ? "Built-in themes" : "Theme"} bare>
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
      </Group>

      <Group>
        <Row label="Scheme">
          <Seg
            label="Scheme"
            options={[
              { id: "dark", label: "Dark" },
              { id: "light", label: "Light" },
            ]}
            bind:value={prefs.scheme}
          />
        </Row>
      </Group>

      {#if fleet}
        <Group title="The fleet">
          <Toggle
            label="Everyone's own look on Cards"
            hint="Each card wears the theme and gauges its member picked, if they share them. If this is off, every card looks the usual way."
            bind:checked={prefs.theirCards}
          />
        </Group>
      {/if}
    {:else if tab === "layout"}
      {#if layouts}
        {@const mode = LAYOUT_MODES.find((m) => m.id === prefs.layout)}
        <Group title="Layout" bare>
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
                <b>{m.name}</b>
              </button>
            {/each}
          </div>
          <p class="set-note after">
            {#if prefs.layout === "center"}
              <b>{mode?.name}</b> puts Flight large in the middle and fills the screen. Panels with nothing to show give their
              space to the others.
            {:else if prefs.layout === "deck"}
              <b>{mode?.name}</b> switches the deck under Flight and Ship to match what you're doing, whether that's combat, a live op,
              being on foot, or just flying. Click a deck to keep it there, and click it again to let it switch.
            {:else if prefs.layout === "custom"}
              <b>{mode?.name}</b> shows a layout you made yourself. You decide which gauges, panels, and Actions buttons are on it, where
              they go, how big they are, and what they look like.
            {:else}
              <b>{mode?.name}</b> lets you arrange the panels yourself. Start with a preset, then change it below or drag panels on the
              page.
            {/if}
          </p>
        </Group>
        {#if prefs.layout === "custom" || layoutStore.all.length}
          <div class="yours" bind:this={yours}><LayoutList {prefs} canEdit={editLayouts} /></div>
        {/if}
      {/if}

      {#if gridEditing}
        <Group title={layouts ? "Grid presets" : "Layouts"} bare>
          <div class="presets">
            {#each PRESETS as p (p.id)}
              <button class="preset" onclick={() => applyPreset(p.layout)}>
                <b>{p.title}</b><span>{p.blurb}</span>
              </button>
            {/each}
          </div>
        </Group>

        <Group title="Panels" note="Drag panels on the page, or move them with the arrows here.">
          {#each layout as slot, i (slot.id)}
            <!-- A shown panel's width and place, under its switch; a hidden one is one line. -->
            {#snippet size()}
              <div class="size">
                <Seg
                  label="Width of {PANELS[slot.id].title}"
                  options={SPANS.map((s) => ({ id: s.span as Span, label: s.label }))}
                  value={slot.span}
                  onchange={(v) => (slot.span = v)}
                />
                <button class="set-btn arrow" onclick={() => move(i, -1)} disabled={i === 0} aria-label="Move {PANELS[slot.id].title} up"
                  >↑</button
                >
                <button
                  class="set-btn arrow"
                  onclick={() => move(i, 1)}
                  disabled={i === layout.length - 1}
                  aria-label="Move {PANELS[slot.id].title} down">↓</button
                >
              </div>
            {/snippet}
            <Toggle
              label={PANELS[slot.id].title}
              hint={PANELS[slot.id].blurb}
              checked={!slot.hidden}
              onchange={(on) => (slot.hidden = !on)}
              more={slot.hidden ? undefined : size}
            />
          {/each}
        </Group>
      {/if}

      <Group title="Flight phases">
        <Row
          label="Follow the flight"
          hint="{FOCUS.find((f) => f.id === prefs.focus)?.hint}{layouts && prefs.layout === 'custom' && (prefs.focus === 'spot' || prefs.focus === 'both') ? ' It never dims the layouts you made yourself.' : ''}"
          stack
        >
          <Seg label="Follow the flight" options={FOCUS} bind:value={prefs.focus} fill />
        </Row>
      </Group>
    {:else if tab === "display"}
      <Group title="Screen">
        <Row
          label="Size"
          hint={prefs.scale === "auto"
            ? `Fits the dashboard to big screens like 1440p and 4K${zoom !== 1 ? `. It's at ${Math.round(zoom * 100)}% here` : ""}.`
            : `Everything is at ${Math.round(prefs.scale * 100)}%. Auto fits it to the screen.`}
          stack
        >
          <Seg label="Size" options={SIZES} bind:value={prefs.scale} fill />
        </Row>
        <Row label="Buttons for" hint={BUTTONS_HINT[prefs.buttonsFor]} stack>
          <Seg label="Buttons for" options={BUTTONS} bind:value={prefs.buttonsFor} fill />
        </Row>
        <Toggle label="Effects" hint="Glows, Holo's backdrop, and Glass's blur. Turn them off on an older PC." bind:checked={prefs.effects} />
        <Toggle
          label="Keep the screen awake"
          hint={wakeHint}
          bind:checked={prefs.awake}
          disabled={wake !== "ok" && !prefs.awake}
        />
        <Row label="Speed in">
          <Seg
            label="Speed in"
            options={[
              { id: "ms", label: "m/s" },
              { id: "kmh", label: "km/h" },
            ]}
            bind:value={prefs.speedUnit}
          />
        </Row>
      </Group>

      <Group title="Ships and pictures">
        <Toggle label="Use FleetYards" hint={FLEETYARDS_HINT} checked={prefs.fleetyards === "on" || (onPc && !!lists.state?.mounts?.on)} onchange={useFleetYards} />
        {#if fyFailed}<p class="set-alert warn">{fyFailed}</p>{/if}
        <Row label="Ship models" hint={SHIP_MODELS.find((o) => o.id === shipModel)?.hint} stack>
          <Seg label="Ship models" options={SHIP_MODELS} value={shipModel} onchange={(v) => chooseModels(prefs, v)} fill />
        </Row>
        {#if tools && prefs.fleetyards === "on"}
          <Toggle
            label="Pictures of items and ships"
            hint="Shows a picture of each item or ship you open in the Market, on a list in Requisitions or in the Ledger, and of a ship's liveries."
            checked={prefs.itemPictures !== "off"}
            onchange={(on) => (prefs.itemPictures = on ? "on" : "off")}
          />
        {/if}
        <Toggle
          label="Disable cockpit 3D ship rotation"
          hint={prefs.still === "all"
            ? "On while all 3D ship rotation is disabled."
            : `The Ship panel's model stops turning. Drag it to the angle you want, or ${touch.on ? "double-tap" : "double-click"} it to start over.`}
          checked={prefs.still !== "none"}
          disabled={prefs.still === "all"}
          onchange={(on) => (prefs.still = on ? "ship" : "none")}
        />
        <Toggle
          label="Disable all 3D ship rotation"
          hint="Your wingmates' and the fleet's ships too, all at the Ship panel's angle."
          checked={prefs.still === "all"}
          onchange={(on) => (prefs.still = on ? "all" : "ship")}
        />
        <Toggle label="Hide ship panels on foot" hint="Otherwise they stay on the page in standby." bind:checked={prefs.autoHide} />
      </Group>

      <Group title="Activity">
        <Row label="Ships destroyed" hint={DESTROYED.find((n) => n.id === prefs.destroyed)?.hint} stack>
          <Seg label="Ships destroyed" options={DESTROYED} bind:value={prefs.destroyed} fill />
        </Row>
      </Group>

      <Group>
        <Row label="Reset everything" hint="Puts the settings in this browser back to how they started.">
          <button class="set-btn danger" onclick={() => store.reset()}>Reset</button>
        </Row>
      </Group>
    {:else if tab === "alerts"}
      <HeaderAlerts alerts={prefs.alerts} self={selfAlerts} />
    {/if}

    {#if onWhatsNew}
      <div class="about"><Group><WhatsNewRow onOpen={onWhatsNew} /></Group></div>
    {/if}

    <p class="fan">
      <img src="/made-by-the-community.png" alt="Made by the Community" width="48" height="48" />
      <span
        >This is an unofficial Star Citizen fan site, not affiliated with the Cloud Imperium group of companies. All content on this
        site not authored by its host or users are property of their respective owners. Star Citizen is a trademark of Cloud
        Imperium Rights LLC. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud
        Imperium Games.</span
      >
    </p>
    <!-- CC BY 3.0 asks for it (assets/sections/CREDITS.md has each title). -->
    <p class="fan">
      <span
        ><a class="tap" href={ICON_CREDITS} target="_blank" rel="noopener noreferrer">Item icons</a> by Delapouite, Lorc, and sbed, from
        game-icons.net (CC&nbsp;BY&nbsp;3.0), recolored.</span
      >
    </p>
  </div>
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
  }
  /* The phone layout (spec decision 67): the whole screen. */
  :global(html.phone) .drawer {
    width: 100%;
    border-left: 0;
    padding-bottom: var(--safe-bottom);
  }
  /* The title and the tabs stay put while the settings scroll under them. */
  .top {
    position: sticky;
    top: 0;
    z-index: 2; /* over the switches and choices that scroll under it */
    display: grid;
    gap: 12px;
    padding: calc(16px + var(--safe-top)) calc(18px + var(--safe-right)) 0 18px;
    background: color-mix(in srgb, var(--bg) 97%, transparent);
  }
  .yours {
    display: grid;
    gap: 20px;
    scroll-margin-top: calc(118px + var(--safe-top)); /* clear of .top */
  }
  .body {
    padding: 18px calc(18px + var(--safe-right)) calc(28px + var(--safe-bottom)) 18px;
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
  header p {
    margin: 2px 0 0;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  button {
    cursor: pointer;
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .done {
    border: 0;
    border-radius: var(--radius-sm);
    padding: 7px 16px;
    font: inherit;
    font-weight: 700;
    background: var(--accent);
    color: var(--bg);
  }
  .about {
    margin-top: 18px;
  }
  .set-note.after {
    margin-top: 4px;
  }

  /* Pickers: designs, themes, layouts and presets, each with a picture or a swatch */
  .designs {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 4px;
  }
  .design {
    display: grid;
    justify-items: center;
    gap: 3px;
    padding: 6px 2px 5px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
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
  }
  @media (hover: hover) {
    .theme:hover,
    .design:hover,
    .preset:hover {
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
  .presets {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .preset {
    display: grid;
    align-content: start;
    gap: 2px;
    text-align: left;
    padding: 9px 11px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line-2);
    background: var(--panel);
    color: var(--text);
    font: inherit;
  }
  .preset b {
    font-size: 0.84rem;
  }
  .preset span {
    font-size: 0.74rem;
    color: var(--text-3);
  }
  .modes {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6px;
  }
  .mode {
    gap: 6px;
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
  .mini.custom {
    grid-template-columns: 1.4fr 0.8fr 0.6fr 1.2fr;
    grid-template-rows: 1fr 1.4fr;
    grid-template-areas: "a b b e" "a c d e";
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

  /* A panel's width and place, under its switch */
  .size {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .arrow {
    width: 28px;
    padding: 3px 0;
  }
  .arrow:first-of-type {
    margin-left: auto;
  }

  /* Cloud Imperium asks fan projects to say they're unofficial (their Fankit FAQ). */
  .fan {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 8px 0 0;
    padding-top: 14px;
    border-top: 1px solid var(--line);
    font-size: 0.66rem;
    line-height: 1.45;
    color: var(--text-3);
  }
  .fan + .fan {
    margin-top: 0;
    padding-top: 0;
    border-top: 0;
  }
  .fan a {
    --tap: 16px;
    color: var(--text-2);
  }
  .fan img {
    flex: none;
    width: 48px;
    height: 48px;
  }
</style>
