<script lang="ts">
  import { onDestroy, untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import type { PanelCtx } from "../../lib/context";
  import { madeUp } from "../../lib/custom/preview";
  import { SAMPLES, type SampleId } from "../../lib/custom/sample";
  import { DESIGNS, type DesignId } from "../../lib/designs";
  import { t } from "../../lib/lang/lang.svelte";
  import { baseOf, buildTheme, colorsOf, notesFor } from "../../lib/look/build";
  import { fontName, fontsFor, type FontUse } from "../../lib/look/fonts";
  import {
    COLOR_GROUPS, COLOR_KEYS, COLORS, DETAIL_IDS, LIMITS, MAX_THEMES, NAME_LEN, some, tidy,
    type ColorKey, type CustomTheme, type DetailId, type Shadow, type ShadowOn, type Side,
  } from "../../lib/look/model";
  import { themeStore } from "../../lib/look/store.svelte";
  import { cleanText } from "../../lib/custom/model";
  import { ease, slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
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

  // Why the last thing asked for couldn't be done: its words are looked up where it's drawn,
  // so it's kept as how to say it.
  let said = $state.raw<(() => string) | null>(null);
  const steps = new Undo<CustomTheme>(() => kept, (next) => themeStore.put(next));
  /** Change some of it. An `undefined` puts that back to the usual. */
  function set(patch: Partial<CustomTheme>, key = "") {
    if (kept && steps.commit(tidy({ ...kept, ...patch }), key)) said = null;
  }
  function open(next: string) {
    steps.clear();
    said = null;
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
  const shows = $derived([...(ctx ? [{ id: "live" as const, label: t("custom.preview.now"), title: t("custom.preview.now_title") }] : []), ...SAMPLES.map((s) => ({ id: s.id, label: t(`custom.preview.${s.id}`) }))]);
  const which = $derived<SampleId>(doing === "live" ? (ctx?.ship ? "flight" : "foot") : doing);
  const started = Date.now();
  const made = $derived(madeUp(which, started));
  const drawn = $derived<PanelCtx>(doing === "live" && ctx ? ctx : { ...made, prefs, compact: false, now: started, wing: ctx?.wing ?? null });

  // -- the controls

  type Tab = "colors" | "page" | "panels" | "gauges" | "text" | "more";
  const TABS: Tab[] = ["colors", "page", "panels", "gauges", "text", "more"];
  let tab = $state<Tab>("colors");
  let panel = $state<HTMLElement>();
  function goTab(to: Tab) {
    tab = to;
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
  /** What each typeface is for (`font.display.label`, `font.display.hint`). */
  const TEXTS: FontUse[] = ["display", "body", "mono"];
  /** A typeface's family as its picker names it. */
  const plainFamily = (family: string) => family.replace(" Variable", "");
  const directional = $derived(Object.values(kept?.shadows ?? {}).some((s) => s.kind !== "none" && s.kind !== "glow"));

  function another() {
    if (!kept) return;
    const copy = themeStore.duplicate(kept.id);
    if (copy) open(copy.id);
    else said = () => t("lookedit.full", { n: MAX_THEMES });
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
      <button type="button" class="set-pick" class:on={!value} role="radio" aria-checked={!value} onclick={() => pick(undefined)}><span class="pic"><span class="set-hint">{t("lookedit.style.same")}</span></span>{t("lookedit.style.like_panels")}</button>
    {/if}
    {#each DESIGNS as d (d.id)}
      <button type="button" class="set-pick" class:on={value === d.id} role="radio" aria-checked={value === d.id} title={t(`design.${d.id}.blurb`)} onclick={() => pick(d.id)}>
        <span class="pic" aria-hidden="true"><span class="dial"><DesignPreview design={d.id} /></span></span>{t(`design.${d.id}.name`)}
      </button>
    {/each}
  </div>
{/snippet}

{#if kept && theme && colors && usual}
  {@const th = kept}
  <div class="editor" in:ease|global aria-label={t("lookedit.title")} role="region">
    <header class="topbar pywebview-drag-region">
      <h1>{t("lookedit.title")}</h1>
      <select class="set-select which" aria-label={t("lookedit.theme.title")} value={id} onchange={(e) => (e.currentTarget.value === "+" ? ((e.currentTarget.value = id), onNew()) : open(e.currentTarget.value))}>
        {#each themeStore.all as o (o.id)}<option value={o.id}>{o.name}</option>{/each}
        {#if themeStore.room}<option value="+">{t("lookedit.new_option")}</option>{/if}
      </select>
      <div class="show">
        <span class="label">{t("custom.preview.label")}</span>
        {#if phone.on}
          <select class="set-select" aria-label={t("custom.preview.with")} bind:value={doing}>
            {#each shows as s (s.id)}<option value={s.id}>{s.label}</option>{/each}
          </select>
        {:else}
          <Seg label={t("custom.preview.with")} options={shows} bind:value={doing} />
        {/if}
      </div>
      <Seg label={t("lookedit.side.label")} options={[{ id: "dark", label: t("look.scheme.dark") }, { id: "light", label: t("look.scheme.light") }]} bind:value={scheme} />
      <span class="gap"></span>
      <button type="button" class="set-btn" disabled={!steps.canUndo} onclick={() => steps.undo()} title={t("custom.editor.undo.title")}>{t("custom.editor.undo.label")}</button>
      <button type="button" class="set-btn" disabled={!steps.canRedo} onclick={() => steps.redo()} title={t("custom.editor.redo.title")}>{t("custom.editor.redo.label")}</button>
      <button type="button" class="set-btn primary" onclick={onClose}>{t("kit.done")}</button>
      <WindowButtons />
    </header>

    <section class="stage" aria-label={t("custom.preview.label")}>
      <ThemeStage {theme} {scheme} {which} ctx={drawn} effects={prefs.effects} />
      {#if notes.length}
        <div class="notes" role="status">
          {#each notes.slice(0, 3) as n (n.key)}<p class="set-alert warn">{n.say}</p>{/each}
        </div>
      {/if}
    </section>

    <aside class="side" aria-label={t("lookedit.theme.title")}>
      {#if prefs.matchShip}
        <div class="follow">
          <p class="set-note">{t("lookedit.follow.note", { follow: t("look.follow_ship.label") })}</p>
          <button type="button" class="set-btn small" onclick={() => (prefs.matchShip = false)}>{t("lookedit.follow.off")}</button>
        </div>
      {/if}
      <div class="set-tabs" use:slides={tab} use:snug role="tablist" aria-label={t("lookedit.tabs")}>
        {#each TABS as tid (tid)}
          <button type="button" role="tab" aria-selected={tab === tid} class:on={tab === tid} onclick={() => goTab(tid)}>{t(`lookedit.tab.${tid}`)}</button>
        {/each}
      </div>
      <div class="controls set-page" bind:this={panel}>
        {#if tab === "colors"}
          <p class="set-note">{t("lookedit.colors.note", { scheme })}</p>
          {#each COLOR_GROUPS as g (g.id)}
            <Group title={t(`color.group.${g.id}`)}>
              {#each COLOR_KEYS.filter((k) => COLORS[k].group === g.id) as k (k)}
                <ColorField
                  label={t(`color.${k}.name`)}
                  hint={t(`color.${k}.hint`)}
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
          <p class="set-note">{t("lookedit.page.note", { scheme })}</p>
          <BackFields of="page" back={side.page} flat={colors.bg} accent={colors.accent} onchange={(b, key) => setSide({ page: b }, key)} />
        {:else if tab === "panels"}
          <Group title={t("lookedit.panel.style")} bare>{@render styles(t("lookedit.panel.style"), th.design, (d) => d && set({ design: d }), false)}</Group>
          <BackFields of="panel" back={side.panel} flat={colors.panel} accent={colors.accent} onchange={(b, key) => setSide({ panel: b }, key)} />
          <Group title={t("lookedit.shape.title")}>
            <Slider label={t("lookedit.shape.corners")} value={th.radius ?? px(usual.radius, LIMITS.radius[1])} min={LIMITS.radius[0]} max={LIMITS.radius[1]} set={th.radius != null} onchange={(radius) => set({ radius }, "radius")} onreset={() => set({ radius: undefined })} />
            <Slider label={t("lookedit.shape.chips")} value={th.chip ?? px(usual.radiusChip, LIMITS.chip[1])} min={LIMITS.chip[0]} max={LIMITS.chip[1]} set={th.chip != null} onchange={(chip) => set({ chip }, "chip")} onreset={() => set({ chip: undefined })} />
            <Slider label={t("lookedit.shape.border")} value={th.border ?? px(usual.border, LIMITS.border[1])} min={LIMITS.border[0]} max={LIMITS.border[1]} step={0.5} set={th.border != null} onchange={(border) => set({ border }, "border")} onreset={() => set({ border: undefined })} />
            <Row label={t("lookedit.detail.label")} hint={t("lookedit.detail.hint")} stack>
              <select class="set-select" aria-label={t("lookedit.detail.label")} value={th.detail ?? ""} onchange={(e) => set({ detail: (e.currentTarget.value || undefined) as DetailId | "none" | undefined })}>
                <option value="">{t("lookedit.detail.usual", { theme: baseOf(th).short })}</option>
                <option value="none">{t("lookedit.detail.none")}</option>
                {#each DETAIL_IDS as d (d)}<option value={d}>{t(`detail.${d}`)}</option>{/each}
              </select>
            </Row>
          </Group>
          <ShadowFields on="panel" title={t("shadow.on.panel")} shadow={th.shadows?.panel} {scheme} {colors} light={th.light_from ?? 0} onchange={setShadow("panel")} />
          {#if directional}{@render light()}{/if}
        {:else if tab === "gauges"}
          <Group title={t("lookedit.gauge.style")} note={t("lookedit.gauge.note")} bare>{@render styles(t("lookedit.gauge.style"), th.gauge, (gauge) => set({ gauge }), true)}</Group>
          <ShadowFields on="face" title={t("shadow.on.face")} shadow={th.shadows?.face} {scheme} {colors} light={th.light_from ?? 0} onchange={setShadow("face")} />
          <ShadowFields on="button" title={t("shadow.on.button")} shadow={th.shadows?.button} {scheme} {colors} light={th.light_from ?? 0} onchange={setShadow("button")} />
          {#if directional}{@render light()}{/if}
        {:else if tab === "text"}
          <Group title={t("lookedit.text.typefaces")}>
            {#each TEXTS as use (use)}
              <Row label={t(`font.${use}.label`)} hint={t(`font.${use}.hint`)} stack>
                <select class="set-select" aria-label={t(`font.${use}.label`)} value={th.fonts?.[use] ?? ""} onchange={(e) => set({ fonts: some(tidy({ ...th.fonts, [use]: e.currentTarget.value || undefined })) })}>
                  <option value="">{t("lookedit.text.usual", { font: plainFamily(usual.fonts[use]) })}</option>
                  {#each fontsFor(use) as o (o)}<option value={o}>{fontName(o)}</option>{/each}
                </select>
              </Row>
            {/each}
          </Group>
          <Group title={t("lookedit.labels.title")}>
            <Toggle label={t("lookedit.labels.caps.label")} hint={t("lookedit.labels.caps.hint")} checked={th.caps ?? usual.labelCase === "uppercase"} onchange={(caps) => set({ caps })} />
            <Slider label={t("lookedit.labels.spacing")} value={th.spacing ?? Math.round(px(usual.labelSpacing, 1) * 100)} min={LIMITS.spacing[0]} max={LIMITS.spacing[1]} set={th.spacing != null} onchange={(spacing) => set({ spacing }, "spacing")} onreset={() => set({ spacing: undefined })} />
          </Group>
          <ShadowFields on="text" title={t("shadow.on.text")} shadow={th.shadows?.text} {scheme} {colors} light={th.light_from ?? 0} onchange={setShadow("text")} />
          {#if directional}{@render light()}{/if}
        {:else}
          <Group title={t("lookedit.theme.title")} note={t("lookedit.theme.note", { theme: baseOf(th).name, design: t(`design.${th.design}.name`) })}>
            <Row label={t("lookedit.name")} stack>
              <input class="set-input" aria-label={t("lookedit.name")} maxlength={NAME_LEN} value={th.name} onchange={(e) => set({ name: cleanText(e.currentTarget.value) || th.name })} />
            </Row>
            <Toggle label={t("look.follow_ship.label")} hint={t("lookedit.follow.hint")} bind:checked={prefs.matchShip} />
            <Row label={t("lookedit.reset.label")} hint={t("lookedit.reset.hint", { scheme })}>
              <button type="button" class="set-btn" disabled={!Object.keys(side.colors).length && !side.page && !side.panel} onclick={() => set({ [scheme]: { colors: {} } })}>{t("lookedit.reset.button")}</button>
            </Row>
          </Group>
          <div class="set-inline">
            <button type="button" class="set-btn" onclick={another}>{t("lookedit.duplicate")}</button>
            <button type="button" class="set-btn" onclick={() => share({ theme: th })}>{t("lookedit.list.share")}</button>
            <Ask label={t("lookedit.delete")} class="set-btn danger" danger question={t("lookedit.list.delete_ask", { name: th.name })} yes={t("lookedit.list.delete_yes")} onyes={deleteTheme} />
          </div>
        {/if}
      </div>
    </aside>

    <p class="said" role="status">{themeStore.error?.() ?? said?.() ?? ""}</p>
  </div>
{/if}

{#snippet light()}
  <Group title={t("lookedit.light.title")}>
    <Slider label={t("lookedit.light.from")} value={kept?.light_from ?? 0} min={0} max={LIMITS.light_from[1]} step={5} unit="°" onchange={(light_from) => set({ light_from: light_from || undefined }, "light")} />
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
  /* Longer words than English's (lib/snug.svelte.ts, spec decision 343.1): no space between
     the letters, then none either side, before the row scrolls. */
  .side .set-tabs:global([data-snug]) {
    letter-spacing: 0;
  }
  .side .set-tabs:global(:is([data-snug="2"], [data-snug="3"])) button {
    padding-inline: 0;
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
