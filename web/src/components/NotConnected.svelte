<script lang="ts">
  // This browser opened the cockpit's address by itself (typed, a bookmark from before, a
  // link that was already used). The agent answers only pages it opened, so that another
  // account on this PC can't read or use your cockpit (spec decision 101): say how to
  // open it. Connected once, a browser stays connected.
  import { usePageZoom } from "../lib/pagezoom.svelte";
  import { PrefsStore } from "../lib/prefs.svelte";
  import { applyTheme, DEFAULT_THEME, forcedTheme, THEME_BY_ID } from "../lib/themes";
  import Card from "./fleet/Card.svelte";

  // The house look, in your dark or light choice, as the hub's sign-in page wears.
  const store = new PrefsStore();
  usePageZoom(() => ({ scale: store.value.scale }));
  $effect(() => {
    const forced = forcedTheme();
    applyTheme(
      document.documentElement,
      forced.theme ?? THEME_BY_ID[DEFAULT_THEME],
      forced.scheme ?? store.value.scheme,
      forced.design ?? "precision",
    );
  });
</script>

<Card title="Starglance" subtitle="on this PC">
  <div class="intro">
    <h1>Open this from Starglance</h1>
    <p>
      This browser isn't connected to Starglance on this PC yet. Right-click Starglance's icon in the tray (by the clock) and choose
      <b>Open in browser</b>. After that, this address works here by itself.
    </p>
    <p class="set-note">
      From a terminal: <code>starglance cockpit</code>. Starglance only answers pages it opened itself, so nobody else using this PC
      can see or use your cockpit.
    </p>
  </div>
</Card>

<style>
  .intro {
    display: grid;
    gap: 10px;
  }
  h1 {
    margin: 0;
    font-size: 1.05rem;
  }
  p {
    margin: 0;
    line-height: 1.5;
  }
</style>
