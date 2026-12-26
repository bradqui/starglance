<script lang="ts">
  import { onMount, untrack } from "svelte";
  import Placed from "../components/custom/Placed.svelte";
  import Part from "../components/parts/Part.svelte";
  import type { PanelCtx } from "../lib/context";
  import { DemoLive, type DemoCockpitData } from "../lib/demo-live.svelte";
  import { DEFAULT_DESIGN, provideDesign } from "../lib/designs";
  import type { LayoutPart, NewPart } from "../lib/custom/model";
  import { sizeOf } from "../lib/custom/model";
  import { displayName, DISPLAYS, displaysFor, type DisplayId } from "../lib/parts/displays";
  import { groupName, GROUPS, READING_IDS, readingName, READINGS, type ReadingId } from "../lib/parts/readings";
  import { KINDS } from "../lib/actions/model";
  import { t } from "../lib/lang/lang.svelte";
  import { PANEL_IDS } from "../lib/panels";
  import { defaultPrefs } from "../lib/prefs.svelte";
  import { applyTheme, forcedTheme, THEME_BY_ID } from "../lib/themes";
  import { Trends } from "../lib/trends.svelte";
  import type { Snapshot } from "../lib/types";

  // Every reading in every display that can draw it, at the size it starts at, on the
  // recorded session with what the recordings lack filled in (made up: samples()).
  //   ?at=430 seconds in, &pause; ?design=holo&theme=DRAK&scheme=light; ?group=flight;
  //   ?as=recorded: only what was recorded; ?as=foot: out of the ship; ?cell=40: pixels a cell;
  //   &least: at the smallest size each is offered at;
  //   &sizes: each display at every sort of size, in the frame a layout gives it (&only=words, &only=events),
  //   with its border and background off (&bare) or its name off (&unnamed)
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
  /** What stands for each display in &sizes: the words, where they vary, in more than one. */
  const EACH: [ReadingId, DisplayId][] = [
    ["speed", "number"], ["climb", "number"], ["earned", "number"], ["clock", "number"], ["place", "words"], ["route", "words"], ["contract", "words"], ["mode", "words"], ["altitude", "counter"],
    ["speed", "dial"], ["hull", "dial"], ["hydrogen", "ring"], ["hydrogen", "bar"], ["hydrogen", "tank"], ["landed", "lamp"], ["gear", "lamp"], ["air", "lamp"],
    ["speed", "trend"], ["altitude", "altimeter"], ["altitude", "altitude-tape"], ["heading", "heading-tape"], ["heading", "compass"], ["heading", "compass-needle"],
    ["heart", "heart-trace"], ["shield-faces", "face-bars"], ["lights", "lamp-grid"], ["clock-utc", "clock-face"],
  ];
  // (And every other display, on the first reading that has it.)
  for (const d of Object.keys(DISPLAYS) as DisplayId[]) {
    const id = EACH.some(([, x]) => x === d) ? undefined : READING_IDS.find((r) => displaysFor(r).includes(d));
    if (id) EACH.push([id, d]);
  }
  const TRY: [number, number][] = [[3, 1], [5, 1], [8, 1], [14, 1], [2, 2], [3, 2], [5, 2], [8, 2], [14, 2], [3, 3], [5, 3], [8, 3], [14, 3], [2, 4], [4, 4], [8, 4], [14, 4], [2, 6], [3, 6], [6, 6], [12, 6], [3, 10], [8, 10], [14, 10]];
  const NOTE: NewPart = { kind: "note", title: "Mining run, stay off comms" };
  const only = q.get("only")?.split(",");
  const tries: { name: string; part: NewPart }[] = [
    ...EACH.map(([reading, display]) => ({ name: `${readingName(reading)}: ${displayName(display)}`, part: { kind: "reading", reading, display } as NewPart })),
    { name: "Text", part: NOTE },
    { name: "Text, in a panel", part: { ...NOTE, frame: true } as NewPart },
    ...PANEL_IDS.filter((p) => p !== "heading" && p !== "actions").map((panel) => ({ name: t(`panel.${panel}.title`), part: { kind: "panel", panel } as NewPart })),
    ...KINDS.map((k) => ({ name: `Actions: ${k.kind}`, part: { kind: "action", button: k.kind, action: "v_toggle_landing_system", action2: "v_lights", title: "Landing gear" } as NewPart })),
  ].filter((t) => !only || only.includes(t.part.kind === "reading" ? t.part.display : t.part.kind) || (t.part.kind === "panel" && only.includes(t.part.panel)));
  const sizesFor = (p: NewPart) => (p.kind === "panel" ? [...new Set([sizeOf(p).least, sizeOf(p).size, [7, 5], [9, 9], [16, 5], [16, 12]].map((x) => x.join(" ")))].map((x) => x.split(" ").map(Number) as [number, number]) : TRY).filter(([w, h]) => w >= sizeOf(p).least[0] && h >= sizeOf(p).least[1]);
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
    return { snap, ship: snap.ship, events: live!.events, trends, prefs, compact: false, now, fill: true, shown: new Set() };
  });
  $effect(() => {
    const snap = ctx?.snap ?? null;
    untrack(() => trends.push(snap));
  });
</script>

{#if ctx}
  <main style:--cell="{cell}px">
    {#if q.has("sizes")}
      {#each tries as one (one.name)}
        <h2 class="label">{one.name}</h2>
        <div class="wall">
          {#each sizesFor(one.part) as [w, h] (`${w}x${h}`)}
            <div class="try" title="{w} by {h}" style:width="calc(var(--cell) * {w} - var(--gap))" style:height="calc(var(--cell) * {h} - var(--gap))">
              <Placed part={{ ...one.part, ...(q.has("bare") ? { frame: false } : {}), ...(q.has("unnamed") ? { unnamed: true } : {}), id: "x", x: 0, y: 0, w, h } as LayoutPart} {ctx} />
            </div>
          {/each}
        </div>
      {/each}
    {:else}{#each groups as g (g.id)}
      <h2 class="label">{groupName(g.id)}</h2>
      <div class="wall">
        {#each READING_IDS.filter((id) => READINGS[id].group === g.id) as id (id)}
          {#each displaysFor(id) as d (d)}
            <section
              class="panel-frame"
              data-part="{id}/{d}"
              title="{readingName(id)}: {displayName(d)}"
              style:width="calc(var(--cell) * {DISPLAYS[d][size][0]})"
              style:height="calc(var(--cell) * {DISPLAYS[d][size][1]})"
            >
              <Part {ctx} reading={id} display={d} />
            </section>
          {/each}
        {/each}
      </div>
    {/each}{/if}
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
  .try {
    flex: none;
    min-width: 0;
    overflow: hidden;
  }
  section {
    padding: 6px 8px;
    border: var(--border-w, 1px) solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    overflow: hidden;
  }
</style>
