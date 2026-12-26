<script lang="ts">
  import { webUrl } from "../../lib/safe";
  import Logo from "../Logo.svelte";
  import type { Snippet } from "svelte";
  import type { HubHost } from "../../lib/types";
  import { t } from "../../lib/lang/lang.svelte";

  // A centered card for the pages before the fleet (sign in, join, link).
  let {
    title,
    subtitle,
    host = null,
    children,
  }: { title: string; subtitle?: string; host?: HubHost | null; children: Snippet } = $props();
</script>

<main>
  <section class="card panel-frame">
    <div class="brand">
      <Logo />
      <span class="display">{title}</span>
      {#if subtitle}<small>{subtitle}</small>{/if}
    </div>
    <div class="body">{@render children()}</div>
  </section>
  {#if host}
    <p class="host">
      {t("card.hosted", { name: host.name })}{#if webUrl(host.url)}{" · "}<a href={webUrl(host.url)} target="_blank" rel="noopener noreferrer"
          >{t("card.privacy")}</a
        >{/if}
    </p>
  {/if}
</main>

<style>
  main {
    min-height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    display: grid;
    place-items: center;
    align-content: center;
    gap: 10px;
    padding: 16px;
  }
  .host {
    margin: 0;
    font-size: 0.75rem;
    color: var(--text-3);
    text-align: center;
  }
  .host a {
    color: var(--text-2);
  }
  .card {
    width: min(440px, 100%);
    padding: 20px 22px 22px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 9px;
    font-weight: 700;
  }
  .brand small {
    margin-left: auto;
    color: var(--text-3);
    font-weight: 600;
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  /* The pages are built from the settings kit (settings.css: groups of rows, set-input,
     set-btn, set-alert); the card only lays them out, under the heading and a line about it. */
  .body {
    display: grid;
    gap: 18px;
    margin-top: 16px;
    min-width: 0;
  }
  .card :global(.intro) {
    display: grid;
    gap: 6px;
  }
  .card :global(h1) {
    font-size: 1.2rem;
    margin: 0;
    font-weight: 650;
  }
  .card :global(p:where(:not(.set-note, .set-alert))) {
    color: var(--text-2);
    font-size: 0.86rem;
    margin: 0;
  }
  .card :global(code) {
    font-family: var(--mono);
    font-size: 0.82em;
    background: var(--bg-2);
    border: 1px solid var(--line);
    padding: 0 4px;
    border-radius: var(--radius-sm);
    overflow-wrap: anywhere;
  }
  /* The page's own buttons, under its groups */
  .card :global(.actions) {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .card :global(.discord) {
    display: block;
    text-align: center;
    padding: 9px;
    border-radius: var(--radius-sm);
    background: var(--discord);
    color: var(--on-discord);
    font-weight: 700;
    text-decoration: none;
  }
  .card :global(a:not(.set-btn, .discord)) {
    color: var(--accent);
  }
</style>
