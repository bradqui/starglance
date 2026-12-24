<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { shadowCss, type Colors } from "../../lib/look/build";
  import { SHADOW_ON, SHADOWS, kindsFor, tidy, type Shadow, type ShadowKind, type ShadowOn } from "../../lib/look/model";
  import type { Scheme } from "../../lib/themes";
  import Group from "../settings/Group.svelte";
  import Slider from "../settings/Slider.svelte";
  import ColorField from "./ColorField.svelte";

  // The shadow panels, buttons, gauges or big numbers cast (or the glow around them).
  let {
    on,
    title,
    shadow,
    scheme,
    colors,
    light,
    onchange,
  }: {
    on: ShadowOn;
    title: string;
    /** None: as the style draws it. */
    shadow: Shadow | undefined;
    scheme: Scheme;
    colors: Colors;
    /** Where the light comes from, in degrees. */
    light: number;
    onchange: (s: Shadow | undefined, key: string) => void;
  } = $props();

  const kinds = $derived(kindsFor(on));
  const most = $derived(SHADOW_ON[on].most);
  const usual = $derived(shadow ? SHADOWS[shadow.kind] : null);
  const set = (patch: Partial<Shadow>, key = "") => shadow && onchange(tidy({ ...shadow, ...patch }), key && `${on}:${key}`);
  const css = (kind: ShadowKind) => shadowCss({ ...(shadow?.kind === kind ? shadow : {}), kind }, on, scheme, colors, light).css;
  const scale = $derived(on === "text" ? 0.35 : on === "panel" ? 1 : 0.7);
  const round = (n: number) => Math.round(n * 10) / 10;
  /** The color it has unless the player picks one, read back out of what it draws. */
  const own = $derived(shadow ? (shadowCss({ kind: shadow.kind }, on, scheme, colors, 0).css.match(/#[0-9a-f]{6,8}/)?.[0] ?? "#000000") : "#000000");
  let open = $state(false);
</script>

<Group {title} bare>
  <div class="set-picks" role="radiogroup" aria-label={title}>
    <button type="button" class="set-pick" class:on={!shadow} role="radio" aria-checked={!shadow} onclick={() => onchange(undefined, "")}><span class="pic"><span class="set-hint">{t("shadow.usual.auto")}</span></span>{t("shadow.usual.label")}</button>
    {#each kinds as kind (kind)}
      <button type="button" class="set-pick" class:on={shadow?.kind === kind} role="radio" aria-checked={shadow?.kind === kind} onclick={() => shadow?.kind !== kind && onchange({ kind }, "")}>
        <span class="pic">
          {#if on === "text"}<b class="n" style:text-shadow={css(kind)}>42</b>{:else}<i class:disc={on === "face"} style:box-shadow={css(kind)}></i>{/if}
        </span>{t(`shadow.kind.${kind}`)}
      </button>
    {/each}
  </div>
  {#if shadow && usual && shadow.kind !== "none"}
    <div class="set-card">
      <ColorField label={t("shadow.color")} value={shadow.color ?? own} clear set={!!shadow.color} {open} onopen={() => (open = !open)} onchange={(color) => set({ color }, "color")} onreset={() => set({ color: undefined })} />
      {#if shadow.kind !== "glow"}
        <Slider label={t("shadow.distance")} value={shadow.distance ?? round(usual.distance * scale)} min={0} max={most.distance} set={shadow.distance != null} onchange={(distance) => set({ distance }, "distance")} onreset={() => set({ distance: undefined })} />
      {/if}
      <Slider label={t("shadow.softness")} value={shadow.blur ?? round(usual.blur * scale)} min={0} max={most.blur} set={shadow.blur != null} onchange={(blur) => set({ blur }, "blur")} onreset={() => set({ blur: undefined })} />
      {#if most.spread}
        <Slider label={t("shadow.spread")} value={shadow.spread ?? usual.spread} min={-most.spread} max={most.spread} set={shadow.spread != null} onchange={(spread) => set({ spread }, "spread")} onreset={() => set({ spread: undefined })} />
      {/if}
    </div>
  {/if}
</Group>

<style>
  .set-pick .pic {
    background: var(--bg);
  }
  i {
    width: 34px;
    height: 22px;
    border-radius: 4px;
    background: var(--panel-2);
  }
  .disc {
    width: 26px;
    height: 26px;
    border-radius: 50%;
  }
  .n {
    font-family: var(--font-display);
    font-size: 1.3rem;
    color: var(--text);
  }
</style>
