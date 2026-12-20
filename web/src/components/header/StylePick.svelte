<script lang="ts">
  import { DECKS, LAYOUT_MODES, type Deck, type LayoutMode } from "../../lib/layouts";
  import PickList, { type PickGroup } from "./PickList.svelte";
  // The Style pick list (decision 261.1): the layout, and in the Context deck which deck is up,
  // in place of the deck's rail. "Context deck · Ops auto" while the deck changes by itself,
  // "Ops kept" once you've picked one (for this session). Without `layout` (a member's
  // dashboard on the fleet page, which is in your layout) it picks the deck only.
  let {
    layout,
    deck,
    pinned,
    onLayout,
    onPin,
    align = "left",
  }: {
    layout?: LayoutMode;
    deck: Deck;
    pinned: Deck | null;
    onLayout?: (l: LayoutMode) => void;
    onPin: (d: Deck | null) => void;
    /** Which edge of the button the list lines up with (right: at a bar's right end). */
    align?: "left" | "right";
  } = $props();

  const ICON: Record<LayoutMode, string> = {
    center: "M2.5 3.5h11v9h-11z M5.5 3.5v9 M10.5 3.5v9",
    grid: "M2.5 2.5h4.5v4.5h-4.5z M9 2.5h4.5v4.5H9z M2.5 9h4.5v4.5h-4.5z M9 9h4.5v4.5H9z",
    deck: "M2.5 2.5h11v6h-11z M2.5 10.5h3v3h-3z M6.5 10.5h3v3h-3z M10.5 10.5h3v3h-3z",
  };
  const AUTO = "M8 2.5a5.5 5.5 0 1 0 5.5 5.5 M13.5 2.5v3h-3";
  const showsDeck = $derived(!layout || layout === "deck");
  const deckName = $derived(DECKS.find((d) => d.id === deck)?.name ?? deck);
  const layoutName = $derived(LAYOUT_MODES.find((l) => l.id === layout)?.name ?? "");

  const groups = $derived.by<PickGroup[]>(() => {
    const out: PickGroup[] = [];
    if (layout)
      out.push({
        title: "Layout",
        options: LAYOUT_MODES.map((l) => ({ id: `layout:${l.id}`, name: l.name, sub: l.blurb, icon: ICON[l.id], on: layout === l.id })),
      });
    if (showsDeck)
      out.push({
        title: "Deck",
        options: [
          { id: "deck:auto", name: "Auto", sub: `Changes with what you're doing: now ${deckName}`, icon: AUTO, on: !pinned },
          ...DECKS.map((d) => ({
            id: `deck:${d.id}`,
            name: d.name,
            sub: d.blurb,
            icon: ICON.deck,
            on: pinned === d.id,
            tag: !pinned && deck === d.id ? "auto" : undefined,
          })),
        ],
      });
    else out.push({ title: "Deck", options: [], note: "The Context deck changes with what you're doing: Flight, Combat, On foot, Ops." });
    return out;
  });

  function pick(id: string) {
    const [kind, v] = id.split(":");
    if (kind === "layout") onLayout?.(v as LayoutMode);
    else onPin(v === "auto" ? null : (v as Deck));
  }
</script>

<PickList
  label={layout ? "Style" : "Deck"}
  icon={showsDeck ? ICON.deck : ICON[layout!]}
  title={layout ? "Pick a layout, and in the Context deck a deck" : "Pick a deck"}
  {groups}
  {align}
  footer={layout ? "Arrange Grid and more in Settings → Layout" : undefined}
  onPick={pick}
>
  {#snippet face()}
    {#if showsDeck}
      {#if layout}<span class="long">Context deck <span class="sub">·</span></span>{/if}
      {deckName}
      {#if pinned}<span class="sub">kept</span>{:else}<span class="auto">auto</span>{/if}
    {:else}
      {layoutName}
    {/if}
  {/snippet}
</PickList>

<style>
  /* A narrow page: the deck alone on the button. */
  @container page (max-width: 1300px) {
    .long {
      display: none;
    }
  }
</style>
