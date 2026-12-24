<script lang="ts">
  import { onDestroy, untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import type { PanelCtx } from "../../lib/context";
  import { madeUp } from "../../lib/custom/preview";
  import { SAMPLES, type SampleId } from "../../lib/custom/sample";
  import { DESIGN_BY_ID, DESIGNS, type DesignId } from "../../lib/designs";
  import { baseOf, buildTheme, colorsOf, notesFor } from "../../lib/look/build";
  import { fontName, fontsFor, type FontUse } from "../../lib/look/fonts";
  import {
    COLOR_GROUPS, COLOR_KEYS, COLORS, DETAIL_IDS, DETAILS, LIMITS, MAX_THEMES, NAME_LEN, some, tidy,
    type ColorKey, type CustomTheme, type DetailId, type Shadow, type ShadowOn, type Side,
  } from "../../lib/look/model";
  import { themeStore } from "../../lib/look/store.svelte";
  import { cleanText } from "../../lib/custom/model";
  import { ease, slides } from "../../lib/motion";
  import { phone } from "../../lib/phone.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { share } from "../../lib/share/ask";
  import type { Scheme } from "../../lib/themes";
  import { Undo } from "../../lib/undo.svelte";
  import DesignPreview from "../DesignPreview.svelte";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Slider from "../settings/Slider.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import WindowButtons from "../WindowButtons.svelte";
  import BackFields from "./BackFields.svelte";
  import ColorField from "./ColorField.svelte";
  import ShadowFields from "./ShadowFields.svelte";
  import ThemeStage from "./ThemeStage.svelte";

  // Making a theme (issue 252), in the whole window: a page wearing it on the left, what can
  // be changed on the right. Every change is kept at once; Undo takes it back.
  let {
    id,
    ctx,
    prefs,
    off = null,
    onOpen,
    onNew,
    onClose,
  }: {
    id: string;
    /** What's live now; null with no game. */
    ctx: PanelCtx | null;
    prefs: Prefs;
    /** Why Actions buttons don't work here. */
    off?: string | null;
    /** Another theme, to edit instead. */
    onOpen: (id: string) => void;
    onNew: () => void;
    onClose: () => void;
  } = $props();

  const kept = $derived(themeStore.get(id));
  // Deleted in another window: nothing to edit.
  $effect(() => {
    if (!kept) onClose();
  });
  onDestroy(() => void themeStore.flush());
  $effect(() => {
    untrack(() => !off && !actionsStore.catalog && void actionsStore.load());
  });

  let said = $state(""); // why the last thing asked for couldn't be done
  const steps = new Undo<CustomTheme>(() => kept, (t) => themeStore.put(t));
  /** Change some of it. An `undefined` puts that back to the usual. */
  function set(patch: Partial<CustomTheme>, key = "") {
    if (kept && steps.commit(tidy({ ...kept, ...patch }), key)) said = "";
  }
  function open(next: string) {
    steps.clear();
    said = "";
    onOpen(next);
  }

  /** The side being changed: each keeps its own colors and backgrounds. */
  let scheme = $state<Scheme>(untrack(() => prefs.scheme));
  const side = $derived<Side>(kept?.[scheme] ?? { colors: {} });
  const setSide = (patch: Partial<Side>, key = "") => set({ [scheme]: tidy({ ...side, ...patch }) }, key && `${scheme}:${key}`);
  const theme = $derived(kept ? buildTheme(kept) : null);
  const colors = $derived(kept ? colorsOf(kept, scheme) : null);
  const notes = $derived(kept ? notesFor(kept, scheme) : []);
  function setColor(k: ColorKey, hex: string | undefined) {
    setSide({ colors: tidy({ ...side.colors, [k]: hex }) }, hex && `color:${k}`);
  }
  const setShadow = (on: ShadowOn) => (s: Shadow | undefined, key: string) => set({ shadows: some(tidy({ ...kept?.shadows, [on]: s })) }, key);

  // -- what it's drawn with: the game now, or made-up readings

  let doing = $state<SampleId | "live">("flight");
  const shows = $derived([...(ctx ? [{ id: "live" as const, label: "Now", title: "What the game says now" }] : []), ...SAMPLES]);
  const which = $derived<SampleId>(doing === "live" ? (ctx?.ship ? "flight" : "foot") : doing);
  const started = Date.now();
  const made = $derived(madeUp(which, started));
  const drawn = $derived<PanelCtx>(doing === "live" && ctx ? ctx : { ...made, prefs, compact: false, now: started, wing: ctx?.wing ?? null });

  // -- the controls

  type Tab = "colors" | "page" | "panels" | "gauges" | "text" | "more";
  const TABS: [Tab, string][] = [["colors", "Colors"], ["page", "Page"], ["panels", "Panels"], ["gauges", "Gauges"], ["text", "Text"], ["more", "More"]];
  let tab = $state<Tab>("colors");
  let panel = $state<HTMLElement>();
  function goTab(t: Tab) {
    tab = t;
    panel?.scrollTo(0, 0);
  }
  let openColor = $state<ColorKey | null>(null);

  /** What it is with nothing set: the theme it started from, in its style. */
  const usual = $derived.by(() => {
    if (!kept) return null;
    const { radius: _r, chip: _c, border: _b, caps: _k, spacing: _s, detail: _d, fonts: _f, ...rest } = kept;
    return buildTheme(rest);
  });
  const px = (v: string | undefined, most: number) => Math.min(most, parseFloat(v ?? "0") || 0);
  const TEXTS: { use: FontUse; label: string; hint: string }[] = [
    { use: "display", label: "Numbers and names", hint: "The big ones, like your speed and your ship." },
    { use: "body", label: "Everything else", hint: "Labels, lists, and settings." },
    { use: "mono", label: "Small readouts", hint: "Units and scales, where the digits line up." },
  ];
  const directional = $derived(Object.values(kept?.shadows ?? {}).some((s) => s.kind !== "none" && s.kind !== "glow"));

  function another() {
    if (!kept) return;
    const t = themeStore.duplicate(kept.id);
    if (t) open(t.id);
    else said = `You already have ${MAX_THEMES} themes, which is the most Starglance keeps, so delete one first.`;
  }
  function deleteTheme() {
    themeStore.remove(id);
    onClose();
  }

  function onKey(e: KeyboardEvent) {
    if (document.querySelector('[role="dialog"][aria-modal="true"], [role="alertdialog"]')) return;
    const typing = (e.target instanceof HTMLInputElement && !["range", "color"].includes(e.target.type)) || e.target instanceof HTMLSelectElement;
    if (!(e.ctrlKey || e.metaKey) || typing) return;
    const key = e.key.toLowerCase();
    if (key === "z") (e.shiftKey ? steps.redo() : steps.undo());
    else if (key === "y") steps.redo();
    else return;
    e.preventDefault();
  }
</script>

<svelte:window onkeydown={onKey} />

{#snippet styles(label: string, value: DesignId | undefined, pick: (d: DesignId | undefined) => void, same: boolean)}
  <div class="set-picks styles" role="radiogroup" aria-label={label}>
    {#if same}
      <button type="button" class="set-pick" class:on={!value} role="radio" aria-checked={!value} onclick={() => pick(undefined)}><span class="pic"><span class="set-hint">Same</span></span>Like panels</button>
    {/if}
    {#each DESIGNS as d (d.id)}
      <button type="button" class="set-pick" class:on={value === d.id} role="radio" aria-checked={value === d.id} title={d.blurb} onclick={() => pick(d.id)}>
        <span class="pic" aria-hidden="true"><span class="dial"><DesignPreview design={d.id} /></span></span>{d.name}
      </button>
    {/each}
  </div>
{/snippet}

{#if kept && theme && colors && usual}
  {@const t = kept}
  <div class="editor" in:ease|global aria-label="Edit theme" role="region">
    <header class="topbar pywebview-drag-region">
      <h1>Edit theme</h1>
      <select class="set-select which" aria-label="Theme" value={id} onchange={(e) => (e.currentTarget.value === "+" ? ((e.currentTarget.value = id), onNew()) : open(e.currentTarget.value))}>
        {#each themeStore.all as o (o.id)}<option value={o.id}>{o.name}</option>{/each}
        {#if themeStore.room}<option value="+">New theme…</option>{/if}
      </select>
      <div class="show">
        <span class="label">Preview</span>
        {#if phone.on}
          <select class="set-select" aria-label="What it's drawn with" bind:value={doing}>
            {#each shows as s (s.id)}<option value={s.id}>{s.label}</option>{/each}
          </select>
        {:else}
          <Seg label="What it's drawn with" options={shows} bind:value={doing} />
        {/if}
      </div>
      <Seg label="Dark or light side" options={[{ id: "dark", label: "Dark" }, { id: "light", label: "Light" }]} bind:value={scheme} />
      <span class="gap"></span>
      <button type="button" class="set-btn" disabled={!steps.canUndo} onclick={() => steps.undo()} title="Undo (Ctrl+Z)">Undo</button>
      <button type="button" class="set-btn" disabled={!steps.canRedo} onclick={() => steps.redo()} title="Redo (Ctrl+Shift+Z)">Redo</button>
      <button type="button" class="set-btn primary" onclick={onClose}>Done</button>
      <WindowButtons />
    </header>

    <section class="stage" aria-label="Preview">
      <ThemeStage {theme} {scheme} {which} ctx={drawn} effects={prefs.effects} />
      {#if notes.length}
        <div class="notes" role="status">
          {#each notes.slice(0, 3) as n (n.key)}<p class="set-alert warn">{n.say}</p>{/each}
        </div>
      {/if}
    </section>

    <aside class="side" aria-label="Theme">
      {#if prefs.matchShip}
        <div class="follow">
          <p class="set-note">Follow the ship is on, so you'll only see your theme when you're not in a ship.</p>
          <button type="button" class="set-btn small" onclick={() => (prefs.matchShip = false)}>Turn it off</button>
        </div>
      {/if}
      <div class="set-tabs" use:slides={tab} role="tablist" aria-label="What to change">
        {#each TABS as [tid, label] (tid)}
          <button type="button" role="tab" aria-selected={tab === tid} class:on={tab === tid} onclick={() => goTab(tid)}>{label}</button>
        {/each}
      </div>
      <div class="controls set-page" bind:this={panel}>
        {#if tab === "colors"}
          <p class="set-note">These are the {scheme} side's colors. The other side has its own.</p>
          {#each COLOR_GROUPS as g (g.id)}
            <Group title={g.name}>
              {#each COLOR_KEYS.filter((k) => COLORS[k].group === g.id) as k (k)}
                <ColorField
                  label={COLORS[k].name}
                  hint={COLORS[k].hint}
                  value={colors[k]}
                  clear={COLORS[k].clear}
                  set={!!side.colors[k]}
                  open={openColor === k}
                  onopen={() => (openColor = openColor === k ? null : k)}
                  onchange={(hex) => setColor(k, hex)}
                  onreset={() => setColor(k, undefined)}
                />
              {/each}
            </Group>
          {/each}
        {:else if tab === "page"}
          <p class="set-note">This is what's behind everything on the {scheme} side. Settings and dialogs always stay solid.</p>
          <BackFields of="page" back={side.page} flat={colors.bg} accent={colors.accent} onchange={(b, key) => setSide({ page: b }, key)} />
        {:else if tab === "panels"}
          <Group title="Panel style" bare>{@render styles("Panel style", t.design, (d) => d && set({ design: d }), false)}</Group>
          <BackFields of="panel" back={side.panel} flat={colors.panel} accent={colors.accent} onchange={(b, key) => setSide({ panel: b }, key)} />
          <Group title="Shape">
            <Slider label="Corners" value={t.radius ?? px(usual.radius, LIMITS.radius[1])} min={LIMITS.radius[0]} max={LIMITS.radius[1]} set={t.radius != null} onchange={(radius) => set({ radius }, "radius")} onreset={() => set({ radius: undefined })} />
            <Slider label="Tile and chip corners" value={t.chip ?? px(usual.radiusChip, LIMITS.chip[1])} min={LIMITS.chip[0]} max={LIMITS.chip[1]} set={t.chip != null} onchange={(chip) => set({ chip }, "chip")} onreset={() => set({ chip: undefined })} />
            <Slider label="Border" value={t.border ?? px(usual.border, LIMITS.border[1])} min={LIMITS.border[0]} max={LIMITS.border[1]} step={0.5} set={t.border != null} onchange={(border) => set({ border }, "border")} onreset={() => set({ border: undefined })} />
            <Row label="Detail" hint="A ship maker's touch on the panels and their titles." stack>
              <select class="set-select" aria-label="Detail" value={t.detail ?? ""} onchange={(e) => set({ detail: (e.currentTarget.value || undefined) as DetailId | "none" | undefined })}>
                <option value="">The usual for {baseOf(t).short}</option>
                <option value="none">None</option>
                {#each DETAIL_IDS as d (d)}<option value={d}>{DETAILS[d]}</option>{/each}
              </select>
            </Row>
          </Group>
          <ShadowFields on="panel" title="Panel shadow" shadow={t.shadows?.panel} {scheme} {colors} light={t.light_from ?? 0} onchange={setShadow("panel")} />
          {#if directional}{@render light()}{/if}
        {:else if tab === "gauges"}
          <Group title="Gauge style" note="A gauge you've changed on one of your layouts keeps its own style." bare>{@render styles("Gauge style", t.gauge, (gauge) => set({ gauge }), true)}</Group>
          <ShadowFields on="face" title="Round gauge shadow" shadow={t.shadows?.face} {scheme} {colors} light={t.light_from ?? 0} onchange={setShadow("face")} />
          <ShadowFields on="button" title="Actions button shadow" shadow={t.shadows?.button} {scheme} {colors} light={t.light_from ?? 0} onchange={setShadow("button")} />
          {#if directional}{@render light()}{/if}
        {:else if tab === "text"}
          <Group title="Typefaces">
            {#each TEXTS as f (f.use)}
              <Row label={f.label} hint={f.hint} stack>
                <select class="set-select" aria-label={f.label} value={t.fonts?.[f.use] ?? ""} onchange={(e) => set({ fonts: some(tidy({ ...t.fonts, [f.use]: e.currentTarget.value || undefined })) })}>
                  <option value="">Usual ({usual.fonts[f.use].replace(" Variable", "")})</option>
                  {#each fontsFor(f.use) as o (o)}<option value={o}>{fontName(o)}</option>{/each}
                </select>
              </Row>
            {/each}
          </Group>
          <Group title="Labels">
            <Toggle label="All capitals" hint="For the small labels over readings and panels." checked={t.caps ?? usual.labelCase === "uppercase"} onchange={(caps) => set({ caps })} />
            <Slider label="Space between letters" value={t.spacing ?? Math.round(px(usual.labelSpacing, 1) * 100)} min={LIMITS.spacing[0]} max={LIMITS.spacing[1]} set={t.spacing != null} onchange={(spacing) => set({ spacing }, "spacing")} onreset={() => set({ spacing: undefined })} />
          </Group>
          <ShadowFields on="text" title="Big number shadow" shadow={t.shadows?.text} {scheme} {colors} light={t.light_from ?? 0} onchange={setShadow("text")} />
          {#if directional}{@render light()}{/if}
        {:else}
          <Group title="Theme" note="It started as {baseOf(t).name} in {DESIGN_BY_ID[t.design].name}. Anything you haven't changed stays the way that one has it.">
            <Row label="Name" stack>
              <input class="set-input" aria-label="Name" maxlength={NAME_LEN} value={t.name} onchange={(e) => set({ name: cleanText(e.currentTarget.value) || t.name })} />
            </Row>
            <Toggle label="Follow the ship" hint="While this is on, you get the maker's look when you're in a ship, and your own theme the rest of the time." bind:checked={prefs.matchShip} />
            <Row label="Start this side over" hint="Puts the {scheme} side's colors and backgrounds back to the usual.">
              <button type="button" class="set-btn" disabled={!Object.keys(side.colors).length && !side.page && !side.panel} onclick={() => set({ [scheme]: { colors: {} } })}>Reset</button>
            </Row>
          </Group>
          <div class="set-inline">
            <button type="button" class="set-btn" onclick={another}>Duplicate theme</button>
            <button type="button" class="set-btn" onclick={() => share({ theme: t })}>Share…</button>
            <Ask label="Delete theme" class="set-btn danger" danger question="Delete {t.name}?" yes="Delete it" onyes={deleteTheme} />
          </div>
        {/if}
      </div>
    </aside>

    <p class="said" role="status">{themeStore.error ?? said}</p>
  </div>
{/if}

{#snippet light()}
  <Group title="Light">
    <Slider label="Comes from (0° is straight above)" value={kept?.light_from ?? 0} min={0} max={LIMITS.light_from[1]} step={5} unit="°" onchange={(light_from) => set({ light_from: light_from || undefined }, "light")} />
  </Group>
{/snippet}

<style>
  .editor {
    position: fixed;
    inset: 0;
    z-index: 26; /* over a phone's sections, under every dialog (as the layout editor) */
    display: grid;
    grid-template: auto minmax(0, 1fr) auto / minmax(0, 1fr) 348px;
    grid-template-areas: "top top" "stage side" "said side";
    gap: 10px 12px;
    padding: calc(10px + var(--safe-top)) calc(12px + var(--safe-right)) calc(10px + var(--safe-bottom)) calc(12px + var(--safe-left));
    background: var(--bg);
  }
  header {
    grid-area: top;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 6px 10px 6px 12px;
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }
  h1 {
    margin: 0 4px 0 0;
    font-size: 1.05rem;
  }
  .which {
    max-width: 240px;
  }
  .show {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: 6px;
  }
  .gap {
    flex: 1;
  }
  .stage {
    grid-area: stage;
    position: relative;
    min-width: 0;
    min-height: 0;
  }
  /* What's hard to see, over the foot of the preview: it comes and goes without moving it. */
  .notes {
    position: absolute;
    inset: auto 12px 12px;
    display: grid;
    gap: 6px;
    justify-items: center;
    pointer-events: none;
  }
  .notes p {
    background: linear-gradient(var(--warn-dim) 0 0), var(--panel);
  }
  .side {
    grid-area: side;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 10px;
    min-width: 0;
    min-height: 0;
  }
  .side:has(.follow) {
    grid-template-rows: auto auto minmax(0, 1fr);
  }
  /* Six in this width, whatever the theme's letter spacing. */
  .side .set-tabs {
    justify-content: space-between;
    gap: 0;
    letter-spacing: 0.02em;
  }
  .side .set-tabs button {
    padding-inline: 5px;
    letter-spacing: inherit;
  }
  @media (pointer: coarse) {
    .side .set-tabs button {
      min-width: 44px;
      padding-inline: 2px;
    }
  }
  .follow {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .follow .set-btn {
    flex: none;
    margin-left: auto;
  }
  .controls {
    min-height: 0;
    padding-bottom: 12px;
    gap: 14px;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-gutter: stable;
  }
  .controls .set-select {
    flex: 1;
    width: 100%;
  }
  .styles {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .styles .pic {
    height: 64px;
  }
  .dial {
    width: 60px;
    height: 60px;
  }
  .said {
    grid-area: said;
    min-height: 1.4em;
    margin: 0;
    text-align: center;
    font-size: 0.82rem;
    color: var(--warn);
  }
  /* A narrow window, a tablet held upright, a phone: the page on top, the controls under it. */
  @container page (max-width: 1000px) {
    .editor {
      grid-template: auto minmax(0, 1fr) auto minmax(0, 1.1fr) / minmax(0, 1fr);
      grid-template-areas: "top" "stage" "said" "side";
      gap: 8px;
    }
    .show .label {
      display: none;
    }
    .said:empty {
      display: none;
    }
    .styles {
      grid-template-columns: repeat(auto-fill, minmax(84px, 1fr));
    }
  }
  :global(html.phone) .editor h1,
  :global(html.phone) .show .label,
  :global(html.phone) .gap {
    display: none;
  }
  /* Which theme and what it shows on one line, the rest under them. */
  :global(html.phone) .which {
    flex: 1 1 45%;
    max-width: none;
  }
  :global(html.phone) .show {
    flex: 1 1 40%;
    min-width: 0;
    margin: 0;
  }
  :global(html.phone) .show select {
    width: 100%;
    min-width: 0;
  }
  :global(html.phone) header .set-btn {
    padding-inline: 9px;
  }
  :global(html.phone) header .primary {
    margin-left: auto;
  }
  /* A phone on its side: side by side again. */
  :global(html.phone.sideways) .which,
  :global(html.phone.sideways) .show {
    flex: 1 1 0;
  }
  :global(html.phone.sideways) .editor {
    grid-template: auto minmax(0, 1fr) / minmax(0, 1fr) minmax(0, 1.1fr);
    grid-template-areas: "top top" "stage side";
  }
  :global(html.phone.sideways) .said {
    display: none;
  }
</style>
