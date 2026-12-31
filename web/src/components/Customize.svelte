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
  import { snug } from "../lib/snug.svelte";
  import { presetKey, PRESETS, SPANS, type Layout, type Span } from "../lib/panels";
  import type { PrefsStore } from "../lib/prefs.svelte";
  import { DESIGNS } from "../lib/designs";
  import { LAYOUT_MODES } from "../lib/layouts";
  import { palette, THEMES } from "../lib/themes";
  import DesignPreview from "./DesignPreview.svelte";
  import type { Destroyed } from "../lib/format";
  import type { Focus } from "../lib/phase";
  import type { ToolsState } from "../lib/tools.svelte";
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
  import LanguageRow from "./LanguageRow.svelte";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Seg from "./settings/Seg.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import WhatsNewRow from "./WhatsNewRow.svelte";
  import { touch } from "../lib/touch.svelte";
  import { listed, maybe, t, type Key } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";
  import { view } from "../lib/remote.svelte";
  import { sayOf } from "../lib/actions/said";

  let {
    store,
    onClose,
    agent = false,
    uplinks = {},
    updater = null,
    gameReason = null,
    records = null,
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
    /** The tools' state, for what of it is set in Agent. */
    records?: ToolsState | null;
    tab?: SettingsTab | "dashboard";
    /** Opens at the player's own layouts, in Layout, or at the screenshots, in Agent. */
    at?: { to: "layouts" | "shots" } | null;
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
    const t = at ? (at.to === "shots" ? "agent" : "layout") : settingsTab(startTab);
    tab = t === "agent" && !agent ? "look" : t;
  });
  let yours = $state<HTMLElement>();
  let went: typeof at = null; // once each time it's asked for, not on every visit to the tab
  $effect(() => {
    if (at?.to !== "layouts" || at === went || !yours) return;
    went = at;
    yours.scrollIntoView({ block: "start" });
  });
  const TABS = $derived<SettingsTab[]>(["look", "layout", "display", "alerts", ...(agent ? (["agent"] as const) : [])]);

  const prefs = $derived(store.value);
  /** The one being worn, when the player made it. */
  const yourTheme = $derived(themeStore.get(prefs.theme));
  const wake = wakeSupport();
  // A choice's words are keys (`focus.spot.label`, `focus.spot.hint`), read when it's drawn.
  const FOCUS = $derived((["off", "spot", "strip", "both"] as Focus[]).map((id) => ({ id, label: t(`focus.${id}.label`) })));
  const ICON_CREDITS = "https://github.com/bradqui/starglance/blob/main/web/src/assets/sections/CREDITS.md";
  /** Who drew them: names, so no language file can leave one out (`sections.test.ts` holds them to the credits). */
  const ICON_AUTHORS = ["Delapouite", "Lorc", "sbed"];
  const SHIP_MODELS = $derived((["real", "generic", "outline"] as const).map((id) => ({ id, label: t(`display.models.${id}.label`) })));
  const DESTROYED = $derived((["none", "fleet", "players", "all"] as Destroyed[]).map((id) => ({ id, label: t(`display.destroyed.${id}.label`) })));
  const BUTTONS = $derived((["auto", "touch", "mouse"] as const).map((id) => ({ id, label: t(`display.buttons.${id}.label`) })));
  const SIZES = $derived([
    { id: "auto" as const, label: t("display.size.option_auto") },
    ...SCALES.map((z) => ({ id: z, label: String(Math.round(z * 100)) })),
  ]);
  /** A built-in theme's one line. */
  const tagline = (theme: { id: string }) => maybe(`theme.${theme.id.toLowerCase()}.tagline`) ?? "";
  const shipModel = $derived(modelsShown(prefs) === "ask" ? "generic" : (modelsShown(prefs) as "real" | "generic" | "outline"));
  // On the PC it's one switch for what the PC asks for too: the mounts of the ships picked.
  const onPc = $derived(tools && !view.remote);
  /** Which of the switch's lines: this PC's page, a device's, or a page with no Tools. */
  const fyHint = $derived(tools ? (onPc ? "pc" : "device") : "models");
  // (Kept as what to say, so it follows the language.)
  let fyFailed = $state.raw<(() => string) | null>(null);
  async function useFleetYards(on: boolean) {
    answer(prefs, on);
    fyFailed = null;
    if (on || !onPc) return;
    try {
      await switchMounts(false);
    } catch (e) {
      // (Why, by its code where the PC gave one: decision 341.1.)
      const why = sayOf(e);
      fyFailed = () => t("display.fleetyards.kept", { error: why() });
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
    t(
      wake === "insecure"
        ? "display.awake.insecure"
        : wake === "unsupported"
          ? "display.awake.unsupported"
          : awake.status === "refused"
            ? "display.awake.refused"
            : "display.awake.hint",
    ),
  );
  const followHint = $derived.by(() => {
    const hint = t(`focus.${prefs.focus}.hint`);
    const dims = prefs.focus === "spot" || prefs.focus === "both";
    return layouts && prefs.layout === "custom" && dims ? t("layoutset.follow.with_custom", { hint }) : hint;
  });
  const sizeHint = $derived(
    prefs.scale !== "auto"
      ? t("display.size.set", { percent: Math.round(prefs.scale * 100) })
      : zoom !== 1
        ? t("display.size.auto_at", { percent: Math.round(zoom * 100) })
        : t("display.size.auto"),
  );
  const aboutLayout = $derived<Key>(`layout.${prefs.layout}.about`);
</script>

<svelte:window onkeydown={onKey} />

<aside class="drawer" transition:drawer aria-label={t("settings.title")}>
  <div class="top">
    <header>
      <div>
        <h2>{t("settings.title")}</h2>
        <p>
          {tab === "agent" ? t("settings.saved.pc") : t("settings.saved.browser")}
        </p>
      </div>
      <button class="done tap" onclick={onClose}>{t("kit.done")}</button>
    </header>
    <div class="set-tabs" use:slides={tab} use:snug role="tablist" aria-label={t("settings.title")}>
      {#each TABS as id (id)}
        <button role="tab" aria-selected={tab === id} class:on={tab === id} onclick={() => (tab = id)}>{t(`settings.tab.${id}`)}</button>
      {/each}
    </div>
  </div>

  <div class="set-page body">
    {#if tab === "agent"}
      <AgentSettings {store} {uplinks} {updater} {gameReason} tools={records} at={at?.to === "shots" ? at : null} />
    {:else if tab === "look"}
      <Group>
        {#if likePc}
          <Toggle
            label={t("look.match_pc.label")}
            hint={t("look.match_pc.hint")}
            bind:checked={prefs.likePc}
          />
        {/if}
        <Toggle
          label={t("look.follow_ship.label")}
          hint={t("look.follow_ship.hint")}
          bind:checked={prefs.matchShip}
        />
      </Group>

      {#if editThemes || themeStore.all.length}<ThemeList {prefs} canEdit={editThemes} />{/if}

      <Group title={t("look.design.title")} note={yourTheme ? t("look.design.note_yours", { theme: yourTheme.name }) : prefs.matchShip ? t("look.design.note_ship") : undefined} bare>
        <div class="designs" role="radiogroup" aria-label={t("look.design.title")}>
          {#each DESIGNS as d (d.id)}
            <button
              class="design"
              class:on={!yourTheme && prefs.design === d.id}
              onclick={() => (prefs.design = d.id)}
              role="radio"
              aria-checked={!yourTheme && prefs.design === d.id}
              title={t(`design.${d.id}.blurb`)}
            >
              <span class="pv" aria-hidden="true"><DesignPreview design={d.id} /></span>
              <b>{t(`design.${d.id}.name`)}</b>
            </button>
          {/each}
        </div>
      </Group>

      <Group title={t(themeStore.all.length ? "look.themes.title_builtin" : "look.themes.title")} bare>
        <div class="themes" role="radiogroup" aria-label={t("look.themes.title")}>
          {#each THEMES as theme (theme.id)}
            {@const p = palette(theme, prefs.scheme)}
            <button
              class="theme"
              class:on={prefs.theme === theme.id}
              onclick={() => (prefs.theme = theme.id)}
              role="radio"
              aria-checked={prefs.theme === theme.id}
              title={theme.name}
            >
              <span class="sw" style:background="linear-gradient(135deg, {p.panel} 0 50%, {p.accent} 50%)"></span>
              <b>{theme.short}</b>
              <small>{tagline(theme)}</small>
            </button>
          {/each}
        </div>
      </Group>

      <Group>
        <Row label={t("look.scheme.label")}>
          <Seg
            label={t("look.scheme.label")}
            options={[
              { id: "dark", label: t("look.scheme.dark") },
              { id: "light", label: t("look.scheme.light") },
            ]}
            bind:value={prefs.scheme}
          />
        </Row>
        <LanguageRow {prefs} />
      </Group>

      {#if fleet}
        <Group title={t("look.fleet.title")}>
          <Toggle
            label={t("look.their_cards.label")}
            hint={t("look.their_cards.hint")}
            bind:checked={prefs.theirCards}
          />
        </Group>
      {/if}
    {:else if tab === "layout"}
      {#if layouts}
        <Group title={t("layoutset.title")} bare>
          <div class="modes" role="radiogroup" aria-label={t("layoutset.title")}>
            {#each LAYOUT_MODES as m (m.id)}
              <button
                class="preset mode"
                class:on={prefs.layout === m.id}
                role="radio"
                aria-checked={prefs.layout === m.id}
                onclick={() => (prefs.layout = m.id)}
              >
                <span class="mini {m.id}" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>
                <b>{t(`layout.${m.id}.name`)}</b>
              </button>
            {/each}
          </div>
          <p class="set-note after"><T id={aboutLayout} values={{ name: t(`layout.${prefs.layout}.name`) }} /></p>
        </Group>
        {#if prefs.layout === "custom" || layoutStore.all.length}
          <div class="yours" bind:this={yours}><LayoutList {prefs} canEdit={editLayouts} /></div>
        {/if}
      {/if}

      {#if gridEditing}
        <Group title={t(layouts ? "layoutset.presets.title_grid" : "layoutset.presets.title")} bare>
          <div class="presets">
            {#each PRESETS as p (p.id)}
              <button class="preset" onclick={() => applyPreset(p.layout)}>
                <b>{maybe(`preset.${presetKey(p.id)}.title`)}</b><span>{maybe(`preset.${presetKey(p.id)}.blurb`)}</span>
              </button>
            {/each}
          </div>
        </Group>

        <Group title={t("layoutset.panels.title")} note={t("layoutset.panels.note")}>
          {#each layout as slot, i (slot.id)}
            {@const panel = t(`panel.${slot.id}.title`)}
            <!-- A shown panel's width and place, under its switch; a hidden one is one line. -->
            {#snippet size()}
              <div class="size">
                <Seg
                  label={t("layoutset.panel.width", { panel })}
                  options={SPANS.map((s) => ({ id: s.span as Span, label: t(`span.${s.span}`) }))}
                  value={slot.span}
                  onchange={(v) => (slot.span = v)}
                />
                <button class="set-btn arrow" onclick={() => move(i, -1)} disabled={i === 0} aria-label={t("layoutset.panel.up", { panel })}
                  >↑</button
                >
                <button
                  class="set-btn arrow"
                  onclick={() => move(i, 1)}
                  disabled={i === layout.length - 1}
                  aria-label={t("layoutset.panel.down", { panel })}>↓</button
                >
              </div>
            {/snippet}
            <Toggle
              label={panel}
              hint={t(`panel.${slot.id}.blurb`)}
              checked={!slot.hidden}
              onchange={(on) => (slot.hidden = !on)}
              more={slot.hidden ? undefined : size}
            />
          {/each}
        </Group>
      {/if}

      <Group title={t("layoutset.phases.title")}>
        <Row label={t("layoutset.follow.label")} hint={followHint} stack>
          <Seg label={t("layoutset.follow.label")} options={FOCUS} bind:value={prefs.focus} fill />
        </Row>
      </Group>
    {:else if tab === "display"}
      <Group title={t("display.screen.title")}>
        <Row label={t("display.size.label")} hint={sizeHint} stack>
          <Seg label={t("display.size.label")} options={SIZES} bind:value={prefs.scale} fill />
        </Row>
        <Row label={t("display.buttons.label")} hint={t(`display.buttons.${prefs.buttonsFor}.hint`)} stack>
          <Seg label={t("display.buttons.label")} options={BUTTONS} bind:value={prefs.buttonsFor} fill />
        </Row>
        <Toggle label={t("display.effects.label")} hint={t("display.effects.hint")} bind:checked={prefs.effects} />
        <Toggle
          label={t("display.awake.label")}
          hint={wakeHint}
          bind:checked={prefs.awake}
          disabled={wake !== "ok" && !prefs.awake}
        />
        <Row label={t("display.speed.label")}>
          <Seg
            label={t("display.speed.label")}
            options={[
              { id: "ms", label: t("unit.ms") },
              { id: "kmh", label: t("unit.kmh") },
            ]}
            bind:value={prefs.speedUnit}
          />
        </Row>
      </Group>

      <Group title={t("display.ships.title")}>
        <Toggle label={t("display.fleetyards.label")} hint={t(`display.fleetyards.hint.${fyHint}`)} checked={prefs.fleetyards === "on" || (onPc && !!lists.state?.mounts?.on)} onchange={useFleetYards} />
        {#if fyFailed}<p class="set-alert warn">{fyFailed()}</p>{/if}
        <Row label={t("display.models.label")} hint={t(`display.models.${shipModel}.hint`)} stack>
          <Seg label={t("display.models.label")} options={SHIP_MODELS} value={shipModel} onchange={(v) => chooseModels(prefs, v)} fill />
        </Row>
        {#if tools && prefs.fleetyards === "on"}
          <Toggle
            label={t("display.pictures.label")}
            hint={t("display.pictures.hint")}
            checked={prefs.itemPictures !== "off"}
            onchange={(on) => (prefs.itemPictures = on ? "on" : "off")}
          />
        {/if}
        <Toggle
          label={t("display.still.label")}
          hint={prefs.still === "all" ? t("display.still.hint_all") : t("display.still.hint", { touch: touch.on ? "yes" : "no" })}
          checked={prefs.still !== "none"}
          disabled={prefs.still === "all"}
          onchange={(on) => (prefs.still = on ? "ship" : "none")}
        />
        <Toggle
          label={t("display.still_all.label")}
          hint={t("display.still_all.hint")}
          checked={prefs.still === "all"}
          onchange={(on) => (prefs.still = on ? "all" : "ship")}
        />
        <Toggle label={t("display.autohide.label")} hint={t("display.autohide.hint")} bind:checked={prefs.autoHide} />
      </Group>

      <Group title={t("display.activity.title")}>
        <Row label={t("display.destroyed.label")} hint={t(`display.destroyed.${prefs.destroyed}.hint`)} stack>
          <Seg label={t("display.destroyed.label")} options={DESTROYED} bind:value={prefs.destroyed} fill />
        </Row>
      </Group>

      <Group>
        <Row label={t("display.reset.label")} hint={t("display.reset.hint")}>
          <button class="set-btn danger" onclick={() => store.reset()}>{t("display.reset.button")}</button>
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
        ><T id="settings.credit.icons" values={{ authors: listed(ICON_AUTHORS) }}
          >{#snippet a(words: string)}<a class="tap" href={ICON_CREDITS} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
        ></span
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
    width: min(400px, var(--page-w));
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
    grid-template-columns: minmax(0, 1fr); /* (the tabs' words never widen it: they close up, lib/snug) */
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
  /* A name longer than its card (another language's, spec decision 343.1) takes a second
     line, breaking inside the word if it's one word, before it runs over the next card. */
  .design b,
  .preset b {
    min-width: 0;
    max-width: 100%;
    overflow-wrap: anywhere;
  }
  .design b {
    text-align: center;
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
