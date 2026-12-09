<script lang="ts">
  // Live, Replay, Log only, Connecting, Offline: the page's connection, in the top bar. A short word
  // in a box of its own width, so nothing beside it moves when it changes; the details are
  // in its title.
  let {
    state,
    label,
    title = "",
  }: { state: "live" | "replay" | "log" | "waiting" | "off"; label: string; title?: string } = $props();
</script>

<span class="conn {state}" {title} role="status"><span class="dot"></span>{label}</span>

<style>
  .conn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex: none;
    width: 6.6em; /* "Connecting" fits; Live doesn't shrink it */
    font-size: 0.8rem;
    font-weight: 600;
    white-space: nowrap;
    color: var(--warn);
  }
  .conn.off {
    color: var(--bad);
  }
  .live,
  .replay {
    color: var(--good);
  }
  .live .dot {
    box-shadow: 0 0 10px var(--good);
    animation: pulse 1.6s ease-in-out infinite;
  }
</style>
