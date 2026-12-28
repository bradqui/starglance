<script lang="ts">
  import { CATEGORIES, clock, eventCategory, eventText, eventTone, since, type EventCategory } from "../lib/format";
  import type { TelemetryEvent } from "../lib/types";
  import { portal } from "../lib/portal";
  import EventIcon from "./EventIcon.svelte";
  import { keyedEvents } from "../lib/keys";
  import Dialog from "./fleet/Dialog.svelte";
  import { t } from "../lib/lang/lang.svelte";

  // Everything in Activity's history, newest first, whatever room the panel has: a pop-up
  // over the dashboard (the one list there that scrolls), with the panel's filters.
  let {
    events,
    now,
    label,
    named,
    filter = $bindable("all"),
    onClose,
  }: {
    events: TelemetryEvent[];
    now: number;
    label: (id: EventCategory) => string;
    /** How one of the game's own names in an event is shown (lib/gamenames.svelte.ts). */
    named?: (name: string) => string;
    filter?: EventCategory | "all";
    onClose: () => void;
  } = $props();

  const counts = $derived.by(() => {
    const c: Record<string, number> = {};
    for (const e of events) c[eventCategory(e.kind)] = (c[eventCategory(e.kind)] ?? 0) + 1;
    return c;
  });
  const shown = $derived(filter === "all" ? events : events.filter((e) => eventCategory(e.kind) === filter));
</script>

<div use:portal>
  <Dialog title={t("activity.history.title")} wide {onClose}>
    <div class="history">
      <div class="filters" role="tablist" aria-label={t("activity.filter.label")}>
        <button class:on={filter === "all"} onclick={() => (filter = "all")} role="tab" aria-selected={filter === "all"}>
          {t("activity.filter.all")}<b class="num">{events.length}</b>
        </button>
        {#each CATEGORIES as c (c.id)}
          <button
            class:on={filter === c.id}
            disabled={!counts[c.id]}
            onclick={() => (filter = filter === c.id ? "all" : c.id)}
            role="tab"
            aria-selected={filter === c.id}
          >
            {label(c.id)}{#if counts[c.id]}<b class="num">{counts[c.id]}</b>{/if}
          </button>
        {/each}
      </div>
      <ol>
        {#each keyedEvents(shown) as { e, key } (key)}
          <li class="c-{eventCategory(e.kind)} {eventTone(e.kind, e.data)}" class:nearby={e.kind === "vehicle_destroyed"}>
            <span class="icon"><EventIcon kind={e.kind} size={13} /></span>
            <span class="text">{eventText(e.kind, e.data, named)}</span>
            <span class="cat">{label(eventCategory(e.kind))}</span>
            <time class="num" title={clock(e.t)}>{clock(e.t)} · {since(e.t, now)}</time>
          </li>
        {:else}
          <li class="none">{t(filter === "all" ? "activity.history.none" : "activity.history.none_here")}</li>
        {/each}
      </ol>
    </div>
  </Dialog>
</div>

<style>
  .history {
    display: grid;
    gap: 10px;
    --flight: var(--accent);
    --combat: var(--bad);
    --mission: var(--warn);
    --location: var(--nav);
    --you: var(--good);
  }
  .filters {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .filters button {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 9px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-3);
    font: inherit;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    cursor: pointer;
  }
  .filters button b {
    font-weight: 600;
    color: var(--text-2);
  }
  .filters button.on {
    color: var(--text);
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 18%, var(--bg-2));
  }
  .filters button:disabled {
    opacity: 0.4;
    cursor: default;
  }
  ol {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 2px;
  }
  li {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 8px 4px 6px;
    border-left: 2px solid var(--cat);
    background: color-mix(in srgb, var(--cat) 5%, transparent);
    font-size: 0.84rem;
    --cat: var(--flight);
  }
  .c-combat {
    --cat: var(--combat);
  }
  .c-mission {
    --cat: var(--mission);
  }
  .c-location {
    --cat: var(--location);
  }
  .c-you {
    --cat: var(--you);
  }
  .icon {
    color: var(--cat);
    display: grid;
    place-items: center;
  }
  .text {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  li.bad .text {
    color: color-mix(in srgb, var(--bad) 35%, var(--text));
  }
  .cat {
    color: var(--text-3);
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    white-space: nowrap;
  }
  time {
    color: var(--text-3);
    font-size: 0.72rem;
    white-space: nowrap;
  }
  li.nearby {
    opacity: 0.75;
    --cat: var(--line-2);
  }
  li.none {
    border-left-color: var(--line);
    color: var(--text-3);
    background: none;
  }
  @media (max-width: 560px) {
    .cat {
      display: none;
    }
  }
  /* Touch screens: the filter chips get a finger-sized touch area (as .tap does). */
  @media (pointer: coarse) {
    .filters button {
      position: relative;
    }
    .filters button::after {
      content: "";
      position: absolute;
      inset: -6px 0;
    }
  }
  :global(html.phone) .filters button {
    min-width: 44px;
    justify-content: center;
  }
</style>
