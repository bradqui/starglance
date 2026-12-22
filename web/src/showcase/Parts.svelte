<script lang="ts">
  import { onMount, untrack } from "svelte";
  import Part from "../components/parts/Part.svelte";
  import type { PanelCtx } from "../lib/context";
  import { DemoLive, type DemoCockpitData } from "../lib/demo-live.svelte";
  import { DEFAULT_DESIGN, provideDesign } from "../lib/designs";
  import { DISPLAYS, displaysFor } from "../lib/parts/displays";
  import { GROUPS, READING_IDS, READINGS } from "../lib/parts/readings";
  import { defaultPrefs } from "../lib/prefs.svelte";
  import { applyTheme, forcedTheme, THEME_BY_ID } from "../lib/themes";
  import { Trends } from "../lib/trends.svelte";
  import type { Snapshot } from "../lib/types";

  // Every reading in every display that can draw it, at the size it starts at, on the
  // recorded session with what the recordings lack filled in (made up: samples()).
  //   ?at=430 seconds in, &pause; ?design=holo&theme=DRAK&scheme=light; ?group=flight;
  //   ?as=recorded: only what was recorded; ?as=foot: out of the ship; ?cell=40: pixels a cell;
  //   &least: at the smallest size each is offered at
  const q = new URLSearchParams(location.search);
  const forced = forcedTheme();
  const design = forced.design ?? DEFAULT_DESIGN;
  provideDesign(() => design);
  const prefs = defaultPrefs();
  const trends = new Trends();
  const cell = Number(q.get("cell")) || 40;
  const size = q.has("least") ? "least" : "size";
  const as = q.get("as") ?? "samples";
  const groups = GROUPS.filter((g) => !q.has("group") || q.get("group") === g.id);
  let live = $state.raw<DemoLive | null>(null);
  let now = $state(Date.now());

  $effect(() => {
    applyTheme(document.documentElement, forced.theme ?? THEME_BY_ID.SL, forced.scheme ?? "dark", design);
    document.documentElement.classList.add("fx");
  });

  onMount(() => {
    let stop = () => {};
    void (async () => {
      const data = (await (await fetch("./demo-cockpit.json")).json()) as DemoCockpitData;
      const at = Number(q.get("at") ?? 430);
      live = new DemoLive(data, { at, paused: q.has("pause"), live: true });
      stop = live.start();
    })();
    const t = setInterval(() => (now = Date.now()), 1000);
    return () => {
      clearInterval(t);
      stop();
    };
  });

  function samples(s: Snapshot): Snapshot {
    if (as === "foot") return { ...s, ship: null, weapons: null };
    if (as === "recorded" || !s.ship) return s;
    const f = s.ship.flight;
    return {
      ...s,
      ship: {
        ...s.ship,
        hull: s.ship.hull ?? 0.82,
        shields: { powered: true, level: null, faces: [0.9, 0.42, 0.75, 0.18] },
        exterior_lights: true,
        doors_open: false,
        flight: { ...f, qt_fuel: f.qt_fuel ?? 0.64, alt: f.alt ?? 7630, heading: f.heading ?? 94, qt_spool: 1 },
      },
      location: { ...s.location!, armistice: false, jurisdiction: "Hurston Dynamics", crime_stat: 0, monitored: true, comms: true, restricted: false, private: false, shard: "pub_use1b_00000000_150", system: "Stanton", landing: "Everus Harbor", route: { destination: "Everus Harbor", state: "plotted", since: 0 } },
      missions: [
        {
          id: null, title: "Deliver cargo to Everus Harbor", tags: [], state: "active", since: 0, shared: false, ends_at: now + 38 * 60_000,
          objectives: [
            { id: null, text: "Collect the cargo", state: "complete" },
            { id: null, text: "Deliver it to Everus Harbor", state: "active" },
          ],
        },
      ],
      session: { kills: 3, ships_lost: 0, deaths: 1, incaps: 0, contracts: 4, failed: 0, earned: 184_500, quantum_trips: 6, system_jumps: 0 },
      performance: { fps: 87, main_ms: 9.4, gpu_ms: 11.2, vram_used: 9100, vram_budget: 12288, ping: 46, loss: 0, server_fps: 24 },
    };
  }
  const ctx = $derived.by<PanelCtx | null>(() => {
    const raw = live?.snapshot;
    if (!raw) return null;
    const snap = samples(raw);
    return { snap, ship: snap.ship, events: live!.events, trends, prefs, compact: false, now };
  });
  $effect(() => {
    const snap = ctx?.snap ?? null;
    untrack(() => trends.push(snap));
  });
</script>

{#if ctx}
  <main style:--cell="{cell}px">
    {#each groups as g (g.id)}
      <h2 class="label">{g.name}</h2>
      <div class="wall">
        {#each READING_IDS.filter((id) => READINGS[id].group === g.id) as id (id)}
          {#each displaysFor(id) as d (d)}
            <section
              class="panel-frame"
              data-part="{id}/{d}"
              title="{READINGS[id].name}: {DISPLAYS[d].name}"
              style:width="calc(var(--cell) * {DISPLAYS[d][size][0]})"
              style:height="calc(var(--cell) * {DISPLAYS[d][size][1]})"
            >
              <Part {ctx} reading={id} display={d} />
            </section>
          {/each}
        {/each}
      </div>
    {/each}
  </main>
{:else}
  <p class="label">Loading the recording…</p>
{/if}

<style>
  main {
    padding: 14px;
  }
  h2 {
    margin: 14px 0 6px;
  }
  .wall {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: flex-start;
  }
  section {
    padding: 6px 8px;
    border: var(--border-w, 1px) solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    overflow: hidden;
  }
</style>
