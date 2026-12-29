<script lang="ts">
  // Minimize, maximize and close for the Windows app with its title bar hidden (the top
  // bar around these is the drag area). They do what the title bar's would: close hides to
  // the tray, or quits with no tray icon; minimize hides to the tray with no taskbar button.
  import { appWindow } from "../lib/appwin.svelte";
  import { t } from "../lib/lang/lang.svelte";

  const show = $derived(appWindow.inApp && !!appWindow.state?.frameless);
  const where = $derived(appWindow.state?.show_in ?? "both");
  /** A view's own window: its buttons are only about it. */
  const own = $derived((appWindow.state?.pane ?? "main") !== "main");
  const close = $derived(t(own ? "window.close" : where === "taskbar" ? "window.quit" : "window.close_tray"));
  const minimize = $derived(t(where === "tray" && !own ? "window.minimize_tray" : "window.minimize"));
  const maximize = $derived(t(appWindow.state?.maximized ? "window.restore" : "window.maximize"));
</script>

{#if show}
  <div class="winbtns">
    <button title={minimize} aria-label={minimize} onclick={appWindow.minimize}>
      <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 6.5h8" /></svg>
    </button>
    <button
      title={maximize}
      aria-label={maximize}
      onclick={() => appWindow.toggleMaximize()}
    >
      <svg viewBox="0 0 12 12" aria-hidden="true">
        {#if appWindow.state?.maximized}<path d="M3.5 4.5h5v5h-5z M5 4.5V3h4.5v4.5H8.5" />{:else}<path
            d="M2.5 2.5h7v7h-7z"
          />{/if}
      </svg>
    </button>
    <button class="close" title={close} aria-label={close} onclick={appWindow.hide}>
      <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M3 3l6 6M9 3l-6 6" /></svg>
    </button>
  </div>
{/if}

<style>
  .winbtns {
    display: flex;
    gap: 2px;
    margin-left: 4px;
    flex: none;
  }
  button {
    width: 30px;
    height: 26px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    cursor: pointer;
  }
  button:hover {
    background: var(--bg-2);
    color: var(--text);
  }
  button.close:hover {
    background: var(--bad);
    color: var(--on-bad);
  }
  svg {
    width: 12px;
    height: 12px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.3;
  }
</style>
