<script lang="ts" module>
  import type { Needing } from "../lib/needs.svelte";

  /** One section of a phone page (spec decision 67). */
  export interface PhoneSection {
    id: string;
    label: string;
    /** An icon: SVG path data on a 16×16 grid, drawn as a line. */
    icon: string;
    /** A dot beside it (something live there), coloured by its kind. */
    dot?: "good" | "warn" | "bad" | null;
    /** How much is waiting there (decision 523.1), as a number on the icon. */
    needs?: Needing;
  }

  /** The sections' icons, shared by the cockpit and the fleet page. */
  export const ICONS = {
    ship: "M8 1.5 13 12l-5-2.2L3 12z M8 9.8V14",
    actions: "M2.5 2.5h4.5v4.5h-4.5z M9 2.5h4.5v4.5H9z M2.5 9h4.5v4.5h-4.5z M9 9h4.5v4.5H9z",
    fleet: "M5.5 6.5a2.2 2.2 0 1 0 0-.01 M1.5 13.5c.4-2.4 2-3.6 4-3.6s3.6 1.2 4 3.6 M11 7a1.8 1.8 0 1 0 0-.01 M10.6 9.9c1.9 0 3.3 1.1 3.9 3.1",
    roster: "M2 3.5h1.5 M5.5 3.5H14 M2 8h1.5 M5.5 8H14 M2 12.5h1.5 M5.5 12.5H14",
    overview: "M2 13.5h12 M3.5 11V7.5 M7 11V3.5 M10.5 11V6 M13 11V8.5",
    ops: "M3 2.5h10v11H3z M5.5 6h5 M5.5 8.5h5 M5.5 11h3",
    hangar: "M1.5 13.5V6.5L8 2.5l6.5 4v7 M4.5 13.5v-5h7v5",
    cards: "M2 3h5.5v4.5H2z M8.5 3H14v4.5H8.5z M2 8.5h5.5V13H2z M8.5 8.5H14V13H8.5z",
    // A palette: its board, and three paints.
    looks: "M8 2a6 6 0 1 0 0 12c1.1 0 1.5-.8 1.2-1.6-.4-1.1.3-1.9 1.4-1.9H12a2 2 0 0 0 2-2C14 4.6 11.3 2 8 2z M5 8h.01 M6.5 5h.01 M10 5.2h.01",
    more: "M3.5 8h.01 M8 8h.01 M12.5 8h.01",
    tools: "M12.08 2.08 9.55 4.61l1.84 1.84 2.53-2.53A3.9 3.9 0 0 1 8.87 9.19l-3.81 3.8a1.45 1.45 0 0 1-2.05-2.05l3.8-3.81a3.9 3.9 0 0 1 5.27-5.05z",
  } as const;
</script>

<script lang="ts">
  import { slides } from "../lib/motion";
  // The phone layout's sections (spec decision 67): a bar along the bottom of the screen,
  // or a rail down the left edge with the phone on its side. Each is a whole screen.
  import { phone } from "../lib/phone.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import NeedsN from "./NeedsN.svelte";

  let { sections, active, onPick }: { sections: PhoneSection[]; active: string; onPick: (id: string) => void } = $props();
</script>

<nav class="phone-nav topbar" class:side={phone.sideways} use:slides={active} aria-label={t("nav.sections")}>
  {#each sections as s (s.id)}
    <button
      type="button"
      class:on={s.id === active}
      aria-current={s.id === active ? "page" : undefined}
      onclick={() => onPick(s.id)}
    >
      <span class="ic">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d={s.icon} /></svg>
        {#if s.dot}<i class="dot {s.dot}"></i>{/if}
        {#if s.needs}<NeedsN needs={s.needs} />{/if}
      </span>
      <span class="nm">{s.label}</span>
    </button>
  {/each}
</nav>

<style>
  /* The bar: along the bottom, above the home indicator. Pages leave room for it with
     --phone-nav-h (html.phone in app.css). */
  .phone-nav {
    position: fixed;
    z-index: 25; /* under every dialog's scrim (30 and up) */
    left: 0;
    right: 0;
    bottom: 0;
    display: flex;
    justify-content: space-around;
    gap: 2px;
    padding: 4px max(6px, var(--safe-right)) calc(4px + var(--safe-bottom)) max(6px, var(--safe-left));
    background: color-mix(in srgb, var(--panel) 94%, transparent);
    border: 0;
    border-top: var(--border-w) solid var(--line);
    border-radius: 0;
    backdrop-filter: blur(10px);
  }
  button {
    position: relative;
    flex: 1 1 0;
    max-width: 96px;
    min-height: 50px;
    display: grid;
    justify-items: center;
    align-content: center;
    gap: 3px;
    padding: 4px 2px;
    border: 0;
    border-radius: var(--radius);
    background: none;
    color: var(--text-2);
    font: inherit;
    cursor: pointer;
  }
  button.on {
    color: var(--accent);
  }
  /* (slides over from the last section: lib/motion.ts, `slides`) */
  button.on::before {
    content: "";
    position: absolute;
    inset: 0;
    transform-origin: 0 0;
    border-radius: inherit;
    background: color-mix(in srgb, var(--accent) 12%, transparent);
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .ic {
    position: relative;
    width: 22px;
    height: 22px;
  }
  svg {
    width: 22px;
    height: 22px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .dot {
    position: absolute;
    top: -1px;
    right: -3px;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    border: 1.5px solid var(--panel);
    background: var(--good);
  }
  .ic :global(.needs-n) {
    position: absolute;
    top: -4px;
    left: 14px;
    box-shadow: 0 0 0 1.5px var(--panel);
  }
  .dot.warn {
    background: var(--warn);
  }
  .dot.bad {
    background: var(--bad);
  }
  .nm {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    white-space: nowrap;
  }

  /* On its side: a rail down the left edge, clear of the notch. */
  .side {
    top: 0;
    right: auto;
    width: calc(76px + var(--safe-left));
    flex-direction: column;
    justify-content: center;
    padding: calc(6px + var(--safe-top)) 4px calc(6px + var(--safe-bottom)) max(4px, var(--safe-left));
    border-top: 0;
    border-right: var(--border-w) solid var(--line);
  }
  .side button {
    flex: 0 0 auto;
    max-width: none;
    min-height: 52px;
  }
</style>
