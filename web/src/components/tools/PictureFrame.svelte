<script lang="ts">
  // The place an opened item's picture has (decision 354.1), always as tall: the section's
  // tile holds it until the picture is here (ItemPicture takes it away when there's none). The
  // credit is there exactly as long as a picture is. With a 3D model of it there's a switch to
  // that in the corner (389.1), and the model loads once it's picked.
  import { FLEETYARDS_URL } from "../../lib/fleetyards";
  import { t } from "../../lib/lang/lang.svelte";
  import { slides } from "../../lib/motion";
  import T from "../T.svelte";
  import ItemModel from "./ItemModel.svelte";
  import SectionTile from "./SectionTile.svelte";

  let {
    section,
    name,
    url,
    here,
    onload,
    onerror,
    model = null,
    ship = false,
    solid = false,
    onsolid,
    onunloaded = () => {},
    broken = false,
  }: {
    section: string;
    name: string;
    /** Its picture's address at FleetYards, once it's known. */
    url: string | null;
    /** And it has loaded. */
    here: boolean;
    onload?: () => void;
    onerror?: () => void;
    /** Its 3D model's address, if it has one. */
    model?: string | null;
    ship?: boolean;
    /** 3D is picked. */
    solid?: boolean;
    onsolid?: (on: boolean) => void;
    onunloaded?: () => void;
    /** Its model didn't load. */
    broken?: boolean;
  } = $props();
  const turning = $derived(!!url && here && !!model && solid);
</script>

<figure>
  <div class="at" class:here={url && here} class:turning>
    {#if url}
      <!-- No referrer, and not a CORS request: that would tell FleetYards this page's address. -->
      <img src={url} alt={name} loading="lazy" decoding="async" referrerpolicy="no-referrer" draggable="false" {onload} {onerror} />
    {/if}
    {#if !url || !here}<SectionTile {section} big />{/if}
    {#if turning}<ItemModel url={model!} {name} {ship} onfail={onunloaded} />{/if}
    {#if url && here && model}
      <span class="view-tabs small" use:slides={solid} role="radiogroup" aria-label={t("item.picture.as.label")}>
        <button type="button" class:on={!solid} role="radio" aria-checked={!solid} onclick={() => onsolid?.(false)}>{t("item.picture.as.picture")}</button>
        <button type="button" class:on={solid} role="radio" aria-checked={solid} onclick={() => onsolid?.(true)}>{t("item.picture.as.solid")}</button>
      </span>
    {/if}
  </div>
  {#if url && here}
    <figcaption>
      <span><T id={turning ? "item.model.credit" : "item.picture.credit"}>{#snippet a(words: string)}<a class="tap" href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T></span>
      <span>{t("item.picture.artwork")}</span>
      {#if broken}<span role="status">{t("item.model.failed")}</span>{/if}
    </figcaption>
  {/if}
</figure>

<style>
  figure {
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    height: 248px;
    margin: 0 0 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    overflow: hidden;
  }
  .at {
    flex: 1;
    min-height: 0;
    position: relative;
    display: grid;
    place-items: center;
  }
  /* The game's things are mostly dark, and cut out: a middle gray behind them shows both a
     black rifle on a dark page and a white helmet on a light one. */
  .at.here {
    background: radial-gradient(ellipse 75% 80% at center, color-mix(in srgb, var(--text) 38%, var(--panel-2)), color-mix(in srgb, var(--text) 16%, var(--panel-2)));
  }
  /* Not shown until it's all there. */
  img {
    position: absolute;
    inset: 0;
    box-sizing: border-box;
    width: 100%;
    height: 100%;
    padding: 8px;
    object-fit: contain;
    opacity: 0;
  }
  .here img {
    opacity: 1;
    transition: opacity var(--usual) var(--come);
  }
  /* The model glows, so it's on the page's own color. */
  .at.turning {
    background: none;
  }
  .turning img {
    opacity: 0;
  }
  .view-tabs {
    position: absolute;
    z-index: 1;
    top: 8px;
    right: 8px;
  }
  /* A finger's switch is big: the model goes under it, and the frame has room for both. */
  @media (pointer: coarse) {
    figure {
      height: 288px;
    }
    .turning > :global(.view) {
      top: 48px;
    }
  }
  figcaption {
    display: flex;
    flex-wrap: wrap;
    gap: 1px 10px;
    padding: 6px 10px;
    border-top: 1px solid var(--line);
    color: var(--text-2);
    font-size: 0.72rem;
    line-height: 1.35;
    text-wrap: balance;
  }
  a {
    --tap: 14px;
    color: var(--accent);
  }
</style>
