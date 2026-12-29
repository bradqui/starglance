<script lang="ts">
  // The field that offers matches, to try with a keyboard, a finger and a screen reader before any
  // form has it: `npm run suggest`. Every name is made up, and nothing is asked of a PC.
  import Dialog from "../components/fleet/Dialog.svelte";
  import Suggest from "../components/settings/Suggest.svelte";
  import { DEFAULT_DESIGN, provideDesign, type DesignId } from "../lib/designs";
  import { findPlaces, type Choice, type KnownPlaces } from "../lib/suggest.svelte";
  import { applyTheme, forcedTheme, THEME_BY_ID } from "../lib/themes";

  const forced = forcedTheme();
  const design: DesignId = forced.design ?? DEFAULT_DESIGN;
  provideDesign(() => design);
  applyTheme(document.documentElement, forced.theme ?? THEME_BY_ID.SL, forced.scheme ?? "dark", design);

  const at = (label: string, body: string | null, system: string | null) => ({ label, body, system });
  const PLACES: KnownPlaces = {
    yours: [at("Big Town", "Alpha", "First"), at("My rock", null, null), at("ALP-L3 Quiet Meadow Station", "Alpha", "First")],
    rest: [
      at("Alpha", "Alpha", "First"),
      at("ALP-L1 Loud Harbor Station", "Alpha", "First"),
      at("ALP-L2 Long Meadow Station", "Alpha", "First"),
      at("Big Pit Mining Outpost", "Alpha Minor", "First"),
      at("Far Gateway (First)", null, "First"),
      at("Far Gateway (Second)", null, "Second"),
      ...Array.from({ length: 12 }, (_, i) => at(`Quiet Camp ${i + 1}`, "Beta", "Second")),
    ],
  };
  const HERE = "ALP-L3 Quiet Meadow Station|Alpha|First";
  const THINGS: Choice[] = ["Shield, small", "Shield, medium", "Shovel"].map((label, i) => ({ label, sub: "Example things", id: `t${i}` }));

  let place = $state("");
  let bare = $state("");
  let slow = $state("");
  let one = $state<Choice | null>(null);
  let inside = $state("");
  let asking = $state(false);
  let log = $state<string[]>([]);
  const say = (x: string) => (log = [x, ...log].slice(0, 6));
  const later = (q: string) => new Promise<Choice[]>((r) => setTimeout(() => r(q.length < 2 ? [] : THINGS.filter((t) => t.label.toLowerCase().includes(q.toLowerCase()))), 400));
</script>

<main>
  <h1>Fields that offer matches</h1>
  <form class="card" onsubmit={(e) => (e.preventDefault(), say(`Sent: ${place}`))}>
    <Suggest bind:value={place} label="Which station" placeholder="Station or city" find={(q) => findPlaces(PLACES, q, HERE)} onsave={(v) => say(`Saved: ${v}`)} />
    <button type="submit" class="set-btn primary">Send</button>
  </form>
  <div class="card"><Suggest bind:value={slow} label="What is it? (answers slowly)" wait={150} find={later} onpick={(c) => (one = c)} /><p class="sub">Its id: {one?.id ?? "none"}</p></div>
  <div class="card"><Suggest bind:value={bare} bare label="A place, with no list" find={() => Promise.reject(new Error("no PC"))} /></div>
  <div class="card"><Suggest value="Big Town" label="Can't be changed" disabled find={() => []} /></div>
  <button type="button" class="set-btn" onclick={() => (asking = true)}>In a dialog</button>
  {#if asking}<Dialog title="In a dialog" onClose={() => (asking = false)}><Suggest bind:value={inside} label="Where" find={(q) => findPlaces(PLACES, q, HERE)} /></Dialog>{/if}
  <ol aria-label="What it did">{#each log as x, i (i)}<li>{x}</li>{/each}</ol>
</main>

<style>
  main {
    display: grid;
    gap: 14px;
    max-width: 420px;
    margin: 0 auto;
    padding: 16px;
  }
  .card {
    padding: 12px;
  }
  h1 {
    margin: 0;
    font-size: 1.1rem;
  }
  form .set-btn {
    margin-top: 10px;
  }
</style>
