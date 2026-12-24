<script lang="ts">
  import { appWindow } from "../lib/appwin.svelte";
  import { TIP_URL } from "../lib/tip";
  import { t } from "../lib/lang/lang.svelte";

  // A small "Tip" link to the project's Ko-fi page, in the app's and the hub's headers. Only
  // a link: nothing is loaded from Ko-fi and nothing is tracked. In the Windows app it opens
  // in the browser.
  function open(e: MouseEvent) {
    const app = appWindow.api?.open_external;
    if (!app) return;
    e.preventDefault();
    void app(TIP_URL);
  }
</script>

<a class="tip tap" href={TIP_URL} target="_blank" rel="noopener noreferrer" onclick={open} title={t("tip.title")}>
  <svg viewBox="0 0 16 16" aria-hidden="true"
    ><path d="M2.5 5.5h8.5v4.25a3.25 3.25 0 0 1-3.25 3.25h-2a3.25 3.25 0 0 1-3.25-3.25z" /><path
      d="M11 6.5h1a1.75 1.75 0 0 1 0 3.5h-1.2"
    /><path class="heart" d="M6.75 8.9 5.4 7.6a.85.85 0 0 1 1.35-1.05.85.85 0 0 1 1.35 1.05z" /></svg
  ><span>{t("tip.label")}</span>
</a>

<style>
  .tip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 26px;
    padding: 0 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    color: var(--text-2);
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-decoration: none;
    white-space: nowrap;
  }
  @media (hover: hover) {
    .tip:hover {
      color: var(--text);
      border-color: var(--accent);
    }
  }
  svg {
    width: 15px;
    height: 15px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.3;
    stroke-linejoin: round;
  }
  .heart {
    fill: var(--accent);
    stroke: none;
  }
  @container page (max-width: 760px) {
    span {
      display: none;
    }
  }
</style>
