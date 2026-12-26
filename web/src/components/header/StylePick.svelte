<script lang="ts">
  import { AUTO, SCREENS, type CustomLayout } from "../../lib/custom/model";
  import { DECKS, LAYOUT_MODES, type Deck, type LayoutMode } from "../../lib/layouts";
  import PickList, { type PickGroup } from "./PickList.svelte";
  // The Style pick list (decision 261.1): the layout, and in the Context deck which deck is up,
  // in place of the deck's rail. "Context deck · Ops auto" while the deck changes by itself,
  // "Ops kept" once you've picked one (for this session). Without `layout` (a member's
  // dashboard on the fleet page, which is in your layout) it picks the deck only. With `mine`,
  // the player's own layouts too (issue 249).
  let {
    layout,
    deck,
    pinned,
    onLayout,
    onPin,
    align = "left",
    mine,
  }: {
    layout?: LayoutMode;
    deck: Deck;
    pinned: Deck | null;
    onLayout?: (l: LayoutMode) => void;
    onPin: (d: Deck | null) => void;
    /** Which edge of the button the list lines up with (right: at a bar's right end). */
    align?: "left" | "right";
    /** Your own layouts for this screen: which is on show, whether they may switch by
     * themselves, and, where they can be changed, how. */
    mine?: {
      list: CustomLayout[];
      auto: boolean;
      picked: string;
      showing: CustomLayout | null;
      onPick: (id: string) => void;
      onEdit?: () => void;
      onNew?: () => void;
      /** Settings, at the list of them. */
      onManage?: () => void;
    };
  } = $props();

  const ICON: Record<LayoutMode, string> = {
    center: "M2.5 3.5h11v9h-11z M5.5 3.5v9 M10.5 3.5v9",
    grid: "M2.5 2.5h4.5v4.5h-4.5z M9 2.5h4.5v4.5H9z M2.5 9h4.5v4.5h-4.5z M9 9h4.5v4.5H9z",
    deck: "M2.5 2.5h11v6h-11z M2.5 10.5h3v3h-3z M6.5 10.5h3v3h-3z M10.5 10.5h3v3h-3z",
    custom: "M2.5 2.5h6v7h-6z M10.5 2.5h3v3h-3z M10.5 7.5h3v6h-3z M2.5 11.5h6v2h-6z",
  };
  const EDIT = "M10.5 3l2.5 2.5L6 12.5l-3 .5.5-3z M9 4.5L11.5 7";
  const NEW = "M8 3v10 M3 8h10";
  const MANAGE = "M2.5 4.5h2 M7 4.5h6.5 M2.5 8h2 M7 8h6.5 M2.5 11.5h2 M7 11.5h6.5";
  const AUTO_ICON = "M8 2.5a5.5 5.5 0 1 0 5.5 5.5 M13.5 2.5v3h-3";
  const showsDeck = $derived(!layout || layout === "deck");
  const deckName = $derived(DECKS.find((d) => d.id === deck)?.name ?? deck);
  const layoutName = $derived((layout === "custom" && mine?.showing?.name) || (LAYOUT_MODES.find((l) => l.id === layout)?.name ?? ""));
  const onAuto = $derived(!!mine?.auto && mine.picked === AUTO);

  const groups = $derived.by<PickGroup[]>(() => {
    const out: PickGroup[] = [];
    if (layout)
      out.push({
        title: "Layout",
        options: LAYOUT_MODES.filter((l) => l.id !== "custom").map((l) => ({ id: `layout:${l.id}`, name: l.name, sub: l.blurb, icon: ICON[l.id], on: layout === l.id })),
      });
    if (mine && (mine.list.length || mine.onNew)) {
      const here = layout === "custom";
      out.push({
        title: "Your layouts",
        options: [
          ...(mine.auto ? [{ id: `mine:${AUTO}`, name: "Auto", sub: `Matches what you're doing${mine.showing ? ` (${mine.showing.name} right now)` : ""}`, icon: AUTO_ICON, on: here && onAuto }] : []),
          ...mine.list.map((l) => ({
            id: `mine:${l.id}`,
            name: l.name,
            sub: `Made for ${SCREENS[l.screen].name.toLowerCase()}`,
            icon: ICON.custom,
            on: here && !onAuto && mine.showing?.id === l.id,
            tag: here && onAuto && mine.showing?.id === l.id ? "auto" : undefined,
          })),
          ...(mine.onEdit && here && mine.showing ? [{ id: "do:edit", name: `Edit ${mine.showing.name}`, sub: "Move, resize, add, and remove its parts", icon: EDIT, on: false, does: true }] : []),
          ...(mine.onNew ? [{ id: "do:new", name: "New layout", sub: "Start from a ready-made one or an empty screen", icon: NEW, on: false, does: true }] : []),
          ...(mine.onManage ? [{ id: "do:manage", name: "Manage layouts", sub: "Rename, reorder, copy, or delete them", icon: MANAGE, on: false, does: true }] : []),
        ],
      });
    }
    if (showsDeck)
      out.push({
        title: "Deck",
        options: [
          { id: "deck:auto", name: "Auto", sub: `Changes with what you're doing: now ${deckName}`, icon: AUTO_ICON, on: !pinned },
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
    else if (layout !== "custom") out.push({ title: "Deck", options: [], note: "The Context deck changes with what you're doing: Flight, Combat, On foot, Ops." });
    return out;
  });

  function pick(id: string) {
    const [kind, v] = id.split(":");
    if (kind === "layout") onLayout?.(v as LayoutMode);
    else if (kind === "mine") mine?.onPick(v);
    else if (id === "do:edit") mine?.onEdit?.();
    else if (id === "do:new") mine?.onNew?.();
    else if (id === "do:manage") mine?.onManage?.();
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
      <span class="own">{layoutName}</span>
      {#if layout === "custom" && onAuto}<span class="auto">auto</span>{/if}
    {/if}
  {/snippet}
</PickList>

<style>
  .own {
    max-width: 18ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* A narrow page: the deck alone on the button. */
  @container page (max-width: 1300px) {
    .long {
      display: none;
    }
  }
</style>
