<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { fillCss } from "../../lib/look/build";
  import { alphaOf, solidOf, withAlpha } from "../../lib/look/color";
  import { MAX_STOPS, tidy, some, type Back, type Fill } from "../../lib/look/model";
  import { FADE_IDS, PATTERN_IDS, patternInk, patternKind, patternLayers, type FadeId, type Pattern, type PatternId } from "../../lib/look/patterns";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Slider from "../settings/Slider.svelte";
  import ColorField from "./ColorField.svelte";

  // What's behind the page, or on the panels: the color or a blend of several, a pattern over
  // it, and for the page its edges and grain.
  let {
    of,
    back,
    flat,
    accent,
    onchange,
  }: {
    of: "page" | "panel";
    back: Back | undefined;
    /** Its plain color. */
    flat: string;
    accent: string;
    onchange: (b: Back | undefined, key: string) => void;
  } = $props();

  const page = $derived(of === "page");
  const b = $derived(back ?? {});
  const set = (patch: Partial<Back>, key = "") => onchange(some(tidy({ ...b, ...patch })), key && `${of}:${key}`);

  // -- the color

  const FILLS = $derived([
    { id: "usual" as const, label: t("backdrop.fill.usual.label"), title: t("backdrop.fill.usual.title") },
    { id: "flat" as const, label: t("backdrop.fill.flat.label"), title: page ? t("backdrop.fill.flat.title_page") : t("backdrop.fill.flat.title_panel") },
    { id: "linear" as const, label: t("backdrop.fill.linear.label"), title: t("backdrop.fill.linear.title") },
    { id: "radial" as const, label: t("backdrop.fill.radial.label"), title: t("backdrop.fill.radial.title") },
  ]);
  const fill = $derived(b.fill);
  const stops = $derived(fill && fill.kind !== "flat" ? fill.stops : []);
  function pick(kind: "usual" | Fill["kind"]) {
    if (kind === "usual") return set({ fill: undefined });
    if (kind === "flat") return set({ fill: { kind } });
    const from = stops.length ? stops : [flat, withAlpha(solidOf(accent), page ? 0.35 : alphaOf(flat))];
    set({ fill: kind === "linear" ? { kind, stops: from, angle: 180 } : { kind, stops: from, x: 50, y: 50 } });
  }
  const setStops = (next: string[], key = "") => fill && fill.kind !== "flat" && set({ fill: { ...fill, stops: next } }, key);

  // -- the pattern

  const pattern = $derived(b.pattern);
  const kind = $derived(pattern ? patternKind(pattern.id) : null);
  const setPattern = (patch: Partial<Pattern>, key = "") => pattern && set({ pattern: tidy({ ...pattern, ...patch }) }, key);
  const ids = $derived(PATTERN_IDS.filter((id) => page || !patternKind(id).page));
  /** A picture of a pattern: its own look, small and strong enough to see. */
  const picture = (id: PatternId) => {
    const k = patternKind(id);
    // (a material's own white shows on a dark tile and its shade on a light one)
    if (k.material) return patternLayers({ id, size: id === "carbon" ? 5 : id === "plate" ? 50 : 12, color: id === "carbon" ? "#ffffff" : "#ffffffb3" }, accent).join(", ");
    const small = { size: id === "nebula" ? undefined : id === "tunnel" ? 160 : id === "stars" ? k.size[1] : Math.max(k.size[1], Math.min(16, k.size[0])) , weight: id === "tunnel" ? 4 : undefined };
    return patternLayers({ id, color: withAlpha(solidOf(accent), Math.min(1, k.faint * 3.2)), ...small }, accent).join(", ");
  };

  let open = $state("");
  const toggle = (id: string) => (open = open === id ? "" : id);
</script>

<Group title={page ? t("backdrop.title.page") : t("backdrop.title.panel")}>
  <Row label={t("backdrop.color")} stack><Seg label={t("backdrop.color")} fill options={FILLS} value={fill?.kind ?? "usual"} onchange={pick} /></Row>
  {#if fill && fill.kind !== "flat"}
    <div class="blend" style:background="{fillCss(fill, flat)}, {solidOf(flat)}" aria-hidden="true"></div>
    {#each stops as c, i (i)}
      <ColorField label={t("backdrop.stop", { n: i + 1 })} value={c} clear open={open === `stop${i}`} onopen={() => toggle(`stop${i}`)} onchange={(v) => setStops(stops.map((s, j) => (j === i ? v : s)), `stop${i}`)} />
    {/each}
    <div class="set-row">
      <span class="set-hint">{stops.length < MAX_STOPS ? t("backdrop.stops.up_to", { n: MAX_STOPS }) : t("backdrop.stops.most")}</span>
      <span class="set-inline">
        <button type="button" class="set-btn" disabled={stops.length >= MAX_STOPS} onclick={() => setStops([...stops, stops[stops.length - 1]])}>{t("backdrop.stops.add")}</button>
        <button type="button" class="set-btn" disabled={stops.length <= 2} onclick={() => setStops(stops.slice(0, -1))}>{t("backdrop.stops.remove")}</button>
      </span>
    </div>
    {#if fill.kind === "linear"}
      <Slider label={t("backdrop.direction")} value={fill.angle} min={0} max={360} step={5} unit="°" onchange={(angle) => set({ fill: { ...fill, angle } }, "angle")} />
    {:else}
      <Slider label={t("backdrop.center.x")} value={fill.x} min={0} max={100} unit={t("unit.percent")} onchange={(x) => set({ fill: { ...fill, x } }, "x")} />
      <Slider label={t("backdrop.center.y")} value={fill.y} min={0} max={100} unit={t("unit.percent")} onchange={(y) => set({ fill: { ...fill, y } }, "y")} />
    {/if}
  {/if}
</Group>

<Group title={t("backdrop.patterns.title")} bare>
  <div class="set-picks" role="radiogroup" aria-label={t("backdrop.patterns.title")}>
    <button type="button" class="set-pick" class:on={!pattern} role="radio" aria-checked={!pattern} onclick={() => set({ pattern: undefined })}><span class="pic"></span>{t("backdrop.patterns.none")}</button>
    {#each ids as id (id)}
      <button type="button" class="set-pick" class:on={pattern?.id === id} role="radio" aria-checked={pattern?.id === id} onclick={() => pattern?.id !== id && set({ pattern: tidy({ id, color: pattern && !patternKind(id).material === !patternKind(pattern.id).material ? pattern.color : undefined, fade: pattern?.fade }) })}>
        <span class="pic" style:background={picture(id)}></span>{t(`backdrop.pattern.${id}`)}
      </button>
    {/each}
  </div>
  {#if pattern && kind}
    <div class="set-card">
      {#if pattern.id !== "nebula" && pattern.id !== "tunnel"}
        <!-- (the preview is drawn smaller than your screen: this isn't) -->
        <div class="blend real" title={t("backdrop.patterns.real")} style:background="{patternLayers(pattern, solidOf(accent), !page).join(', ')}, linear-gradient({solidOf(flat)} 0 0)" aria-hidden="true"></div>
      {/if}
      <ColorField
        label={t("backdrop.patterns.color.label")}
        hint={kind.material ? t("backdrop.patterns.color.tints") : t("backdrop.patterns.color.faint")}
        value={pattern.color ?? patternInk(pattern.id, solidOf(accent), !page)}
        clear
        set={!!pattern.color}
        open={open === "pattern"}
        onopen={() => toggle("pattern")}
        onchange={(color) => setPattern({ color }, "color")}
        onreset={() => setPattern({ color: undefined })}
      />
      {#if page || !kind.one}
        <Slider label={t("backdrop.patterns.size")} value={pattern.size ?? kind.size[0]} min={kind.size[1]} max={kind.size[2]} set={pattern.size != null} onchange={(size) => setPattern({ size }, "size")} onreset={() => setPattern({ size: undefined })} />
      {/if}
      {#if kind.weight}
        <Slider label={t("backdrop.patterns.thickness")} value={pattern.weight ?? kind.weight[0]} min={kind.weight[1]} max={kind.weight[2]} step={0.5} set={pattern.weight != null} onchange={(weight) => setPattern({ weight }, "weight")} onreset={() => setPattern({ weight: undefined })} />
      {/if}
      {#if kind.angle !== undefined}
        <Slider label={t("backdrop.direction")} value={pattern.angle ?? kind.angle} min={0} max={180} step={kind.turn ?? 5} unit="°" set={pattern.angle != null} onchange={(angle) => setPattern({ angle }, "turn")} onreset={() => setPattern({ angle: undefined })} />
      {/if}
      {#if page}
        <Row label={t("backdrop.patterns.fade")} stack>
          <Seg label={t("backdrop.patterns.fade")} fill options={FADE_IDS.map((id) => ({ id, label: t(`backdrop.fade.${id}`) }))} value={pattern.fade ?? "none"} onchange={(f: FadeId) => setPattern({ fade: f === "none" ? undefined : f })} />
        </Row>
      {/if}
    </div>
  {/if}
</Group>

{#if page}
  <Group title={t("backdrop.finish.title")}>
    <Slider label={t("backdrop.finish.edges")} value={b.edges ?? 0} min={0} max={100} step={5} unit={t("unit.percent")} onchange={(edges) => set({ edges: edges || undefined }, "edges")} />
    <Slider label={t("backdrop.finish.grain")} value={b.grain ?? 0} min={0} max={100} step={5} unit={t("unit.percent")} onchange={(grain) => set({ grain: grain || undefined }, "grain")} />
  </Group>
{/if}

<style>
  .blend {
    height: 34px;
    margin: 0 12px 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
  }
  .real {
    height: 72px;
    margin-top: 12px;
  }
  .set-pick .pic {
    background-color: var(--bg);
  }
</style>
