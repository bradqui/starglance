<script lang="ts">
  import { ICONS } from "../PhoneNav.svelte";
  // Cockpit | Fleet: the switch between your own dashboard and your fleet, in the same
  // place and the same look in both views' top bars (just after the logo). Only where both
  // views exist: the cockpit page of a PC in a fleet. The dot is the fleet link's state.
  let {
    view,
    onCockpit,
    onFleet,
    fleet = "connected",
    fleetTitle = "Your fleet",
    icons = false,
  }: {
    view: "cockpit" | "fleet";
    onCockpit?: () => void;
    onFleet?: () => void;
    /** The link to the fleet: green when connected, amber while connecting, red if refused. */
    fleet?: "connected" | "connecting" | "rejected";
    fleetTitle?: string;
    /** Icons only (Compact's narrow column); the words are still read out. */
    icons?: boolean;
  } = $props();
</script>

<div class="views" class:icons role="group" aria-label="View">
  <button
    type="button"
    class="tap"
    class:on={view === "cockpit"}
    aria-pressed={view === "cockpit"}
    title={view === "cockpit" ? "Your cockpit view" : "Back to your cockpit view (Esc)"}
    onclick={() => view !== "cockpit" && onCockpit?.()}
  >
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS.ship} /></svg><span>Cockpit</span>
  </button>
  <button
    type="button"
    class="tap"
    class:on={view === "fleet"}
    aria-pressed={view === "fleet"}
    title={fleetTitle}
    onclick={() => view !== "fleet" && onFleet?.()}
  >
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS.fleet} /></svg><span>Fleet</span><i class="link {fleet}" aria-hidden="true"></i>
  </button>
</div>

<style>
  /* The settings kit's Seg (settings.css), at the top bar's height. */
  .views {
    display: inline-flex;
    flex: none;
    height: 26px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    overflow: hidden;
  }
  button {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    border: 0;
    border-left: 1px solid var(--line);
    background: none;
    padding: 0 10px 0 8px;
    font: inherit;
    font-size: 0.76rem;
    font-weight: 600;
    color: var(--text-2);
    white-space: nowrap;
    cursor: pointer;
    --tap-x: 0px;
  }
  button:first-child {
    border-left: 0;
  }
  button.on {
    background: color-mix(in srgb, var(--accent) 22%, var(--bg-2));
    color: var(--text);
    cursor: default;
  }
  @media (hover: hover) {
    button:not(.on):hover {
      color: var(--text);
      background: color-mix(in srgb, var(--accent) 10%, var(--bg-2));
    }
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  svg {
    width: 13px;
    height: 13px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .icons button {
    padding: 0 7px;
  }
  .icons span {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .link {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    margin-left: 1px;
    background: var(--good);
  }
  .link.connecting {
    background: var(--warn);
  }
  .link.rejected {
    background: var(--bad);
  }
</style>
