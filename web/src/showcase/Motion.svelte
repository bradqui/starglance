<script lang="ts">
  import { onMount } from "svelte";
  import ActionItem from "../components/actions/ActionItem.svelte";
  import Bar from "../components/Bar.svelte";
  import Dial from "../components/gauges/Dial.svelte";
  import HeartTrace from "../components/gauges/HeartTrace.svelte";
  import Ring from "../components/gauges/Ring.svelte";
  import Tank from "../components/gauges/Tank.svelte";
  import PanelFrame from "../components/PanelFrame.svelte";
  import Seg from "../components/settings/Seg.svelte";
  import Toggle from "../components/settings/Toggle.svelte";
  import type { DeckItem } from "../lib/actions/model";
  import { actionsStore } from "../lib/actions/store.svelte";
  import { DEFAULT_DESIGN, DESIGNS, provideDesign, type DesignId } from "../lib/designs";
  import { calm, dialog, drawer, ease, fade, fold, LARGE, move, news, pop, QUICK, shift, USUAL } from "../lib/motion";
  import { applyTheme, forcedTheme, THEME_BY_ID, type Scheme } from "../lib/themes";
  import type { Snapshot } from "../lib/types";

  // Every motion the page has (docs/MOTION.md), drawn by the page's own code, each with a
  // button to play it and where it's used: `npm run motion`. ?design=, ?theme=, ?scheme=,
  // ?slow=10. Nothing here reaches a game: a button on this page only answers itself.
  const q = new URLSearchParams(location.search);
  const forced = forcedTheme();
  let design = $state<DesignId>(forced.design ?? DEFAULT_DESIGN);
  let scheme = $state<Scheme>(forced.scheme ?? "dark");
  provideDesign(() => design);
  $effect.pre(() => applyTheme(document.documentElement, forced.theme ?? THEME_BY_ID.SL, scheme, design));
  document.documentElement.classList.add("fx");

  const SPEEDS = [
    { id: 0.67, label: "Faster" },
    { id: 1, label: "As it is" },
    { id: 1.5, label: "Slower" },
    { id: 4, label: "4× slower" },
    { id: 10, label: "10× slower" },
  ];
  let slow = $state(Number(q.get("slow")) || 1);
  onMount(() => {
    // Whatever starts, from here or from a component, runs at the speed picked. (A dial's
    // needle and the heart trace keep their own: they're worked out on the beat, not played.)
    let frame = 0;
    const each = () => {
      for (const a of document.getAnimations()) if (a.playbackRate !== 1 / slow) a.updatePlaybackRate(1 / slow);
      frame = requestAnimationFrame(each);
    };
    each();
    return () => cancelAnimationFrame(frame);
  });

  let open = $state<Record<string, boolean>>({ menu: true, card: true, fold: true });
  const flip = (k: string) => (open[k] = !open[k]);
  const PAGES = ["Look", "Layout", "Display"].map((id) => ({ id, label: id }));
  let page = $state("Look");
  let on = $state(true);
  let list = $state(["Speed", "Altitude", "Hull", "Fuel", "Heading"]);
  let panels = $state(["Fuel", "Power", "Vitals"]);
  let error = $state(false);

  let events = $state([{ id: 0, text: "Landing gear down" }]);
  let contract = $state<HTMLElement>();
  const HAPPENED: [string, string][] = [["Contract accepted", "info"], ["Quantum travel complete", "good"], ["Hydrogen is low", "warn"], ["Shields down", "bad"]];
  function happen() {
    const [text, tone] = HAPPENED[(events.length - 1) % HAPPENED.length];
    events = [{ id: events.length, text }, ...events];
    const panel = contract?.querySelector<HTMLElement>(".frame");
    if (panel) news(panel, tone);
  }
  let marks = $state(0);

  let level = $state(0.7);
  let bpm = $state(78);

  const SIGNALS = [
    ["alive", "pulse", "Connected, listening", "good", "The Live dot in the top bar"],
    ["going", "pulse", "Something you started is under way", "accent", "Quantum travel, in the top bar, the Flight panel, and the fleet page"],
    ["look", "pulse", "It's changing, or worth a look soon", "warn", "Gear moving, a tank in use, a badly damaged hull, the ship's chips"],
    ["alarm", "flash", "Act now", "bad", "The warning lights, the top bar's master warning, a member's major alarm on the fleet page"],
  ];

  // Actions buttons: their press answers here, and what they switch changes as it would.
  let ship = $state({ gear: "retracted", exterior_lights: false });
  const snap = $derived({ ship } as unknown as Snapshot);
  actionsStore.press = async (action, phase = "tap") => {
    if (phase !== "up" && /light/.test(action)) ship.exterior_lights = !ship.exterior_lights;
    if (phase !== "up" && /landing/.test(action) && !/ing$/.test(ship.gear)) {
      const down = ship.gear === "retracted";
      ship.gear = down ? "deploying" : "retracting";
      setTimeout(() => (ship.gear = down ? "deployed" : "retracted"), 3000);
    }
    return { ok: true, status: "sent", action, message: "" };
  };
  const item = (kind: DeckItem["kind"], action: string, more: Partial<DeckItem> = {}): DeckItem => ({ id: action + kind, kind, x: 0, y: 0, w: 1, h: 1, action, ...more });
  const KEYS: { name: string; item: DeckItem; w: number; h: number }[] = [
    { name: "Tap", item: item("button", "v_transit_request", { label: "Request landing", treatment: "tap" }), w: 120, h: 96 },
    { name: "Hold to arm", item: item("button", "v_power_toggle", { label: "Power", treatment: "arm" }), w: 120, h: 96 },
    { name: "Shows its state, and blinks while it moves", item: item("button", "v_toggle_landing_system", { label: "Landing gear", treatment: "tap" }), w: 120, h: 96 },
    { name: "Toggle switch", item: item("toggle", "v_lights", { label: "Lights" }), w: 220, h: 96 },
    { name: "Rocker", item: item("rocker", "v_shield_raise_level_forward", { label: "Shields", action2: "v_shield_raise_level_back" }), w: 96, h: 170 },
    { name: "Guarded switch: lift the cover, then hold", item: item("guarded", "v_eject", { label: "Eject" }), w: 120, h: 120 },
  ];
</script>

<main>
  <header>
    <h1 class="display">Motion</h1>
    <div class="picks">
      <Seg options={DESIGNS.map((d) => ({ id: d.id, label: d.name }))} bind:value={design} label="Design" />
      <Seg options={[{ id: "dark", label: "Dark" }, { id: "light", label: "Light" }]} bind:value={scheme} label="Scheme" />
      <Seg options={SPEEDS} bind:value={slow} label="Speed" />
    </div>
    {#if calm()}<strong>This device asks for less motion, so nothing here moves.</strong>{/if}
  </header>

  <h2 class="label">Answers: somebody used the page</h2>
  <div class="all">
    <section>
      <h3>Pop, from an edge</h3>
      <p>A menu grows out of its button. {USUAL} ms, or {QUICK} for a small one.</p>
      <p class="where">The View and Style lists, the connection's panel, Actions docked to an edge</p>
      <button class="set-btn" onclick={() => flip("menu")}>Play</button>
      <div class="stage">{#if open.menu}<div class="box" transition:pop={{ from: "top" }}>Cockpit<br />Compact<br />Fleet</div>{/if}</div>
    </section>
    <section>
      <h3>Pop, from its middle</h3>
      <p>A small card, or a part put on a layout. {USUAL} ms.</p>
      <p class="where">The layout editor, and notices in the corner</p>
      <button class="set-btn" onclick={() => flip("card")}>Play</button>
      <div class="stage">{#if open.card}<div class="box" transition:pop={{ scale: 0.8, by: 0 }}>Everus Harbor</div>{/if}</div>
    </section>
    <section>
      <h3>Fold</h3>
      <p>Opens to its own height, and what's under it moves along. {USUAL} ms.</p>
      <p class="where">Settings' sections, a row's details, notices above the page</p>
      <button class="set-btn" onclick={() => flip("fold")}>Play</button>
      <div class="stage">{#if open.fold}<div class="box" transition:fold>Its details, at<br />their own height</div>{/if}<div class="box">What's under it</div></div>
    </section>
    <section>
      <h3>Dialog</h3>
      <p>Rises a little while the page behind it dims. {USUAL} ms. On a phone it comes up as a sheet.</p>
      <p class="where">Every dialog, on the cockpit and the fleet page</p>
      <button class="set-btn" onclick={() => flip("dialog")}>Play</button>
    </section>
    <section>
      <h3>Drawer</h3>
      <p>Slides in whole from the edge it's attached to. {LARGE} ms.</p>
      <p class="where">Settings, and a phone's dialogs, which come up from the bottom</p>
      <button class="set-btn" onclick={() => flip("drawer")}>Play</button>
    </section>
    <section>
      <h3>Slide, and ease</h3>
      <p>The mark slides to the new pick, and its page rises in. {USUAL} ms.</p>
      <p class="where">Tabs, choices in Settings, changing view or layout</p>
      <Seg options={PAGES} bind:value={page} label="Page" />
      <div class="stage">{#key page}<div class="box" in:ease>{page}</div>{/key}</div>
    </section>
    <section>
      <h3>Move</h3>
      <p>Things in a list or on a grid go to their new places. {USUAL} ms.</p>
      <p class="where">Layouts, Actions pages, lists you sort</p>
      <button class="set-btn" onclick={() => (list = [...list.slice(2), ...list.slice(0, 2)])}>Play</button>
      <div class="stage tiles">{#each list as t (t)}<div class="box" animate:move>{t}</div>{/each}</div>
    </section>
    <section>
      <h3>Shift</h3>
      <p>Whole panels go to their new places, without changing size on the way. {USUAL} ms.</p>
      <p class="where">The dashboard, when a panel comes or goes</p>
      <button class="set-btn" onclick={() => (panels = [panels[2], panels[0], panels[1]])}>Play</button>
      <div class="stage three">{#each panels as p (p)}<div class="box" class:big={p === "Fuel"} animate:shift>{p}</div>{/each}</div>
    </section>
    <section>
      <h3>Appear</h3>
      <p>A short answer drops in beside what it's about. {QUICK} ms.</p>
      <p class="where">Errors and hints in Settings and forms</p>
      <button class="set-btn" onclick={() => (error = !error)}>Play</button>
      <div class="stage">{#if error}<p class="set-alert">That name is taken.</p>{/if}</div>
    </section>
    <section>
      <h3>Hover, press, and switch</h3>
      <p>Colors ease over, and a pressed button gives a little. {QUICK} ms.</p>
      <p class="where">Every button, link, and switch</p>
      <button class="set-btn">Point at me, then click</button>
      <Toggle bind:checked={on} label="A switch" />
    </section>
  </div>

  <h2 class="label">Arrivals: something happened in the game</h2>
  <div class="all">
    <section>
      <h3>A new event</h3>
      <p>Drops in from the top. {LARGE} ms.</p>
      <p class="where">The Activity panel</p>
      <button class="set-btn" onclick={happen}>Play</button>
      <div class="stage">{#each events.slice(0, 3) as e, i (e.id)}<div class="box" in:pop={{ from: "top", by: 10, scale: 1, duration: i ? USUAL : LARGE }}>{e.text}</div>{/each}</div>
    </section>
    <section>
      <h3>News</h3>
      <p>The panel an event is about lights up in the event's color and fades. 1.4 seconds.</p>
      <p class="where">Every dashboard panel</p>
      <button class="set-btn" onclick={happen}>Play</button>
      <div class="stage" bind:this={contract}><PanelFrame title="Contract" span={4}><p>Deliver cargo to Everus Harbor</p></PanelFrame></div>
    </section>
    <section>
      <h3>Marked</h3>
      <p>Pulses three times, then stays. 2.4 seconds.</p>
      <p class="where">Mark this moment, in the top bar</p>
      <button class="set-btn" onclick={() => marks++}>Play</button>
      <div class="stage">{#key marks}<span class="box marked" class:fresh={marks}>Marked</span>{/key}</div>
    </section>
  </div>

  <h2 class="label">Readings: a value is changing</h2>
  <div class="all">
    <section class="wide">
      <h3>Gauges</h3>
      <p>Each instrument glides its own way, in 0.15 to 0.4 seconds. The number is right at once.</p>
      <p class="where">Every gauge, in the cockpit and on the fleet page</p>
      <button class="set-btn" onclick={() => (level = level > 0.5 ? 0.15 + Math.random() * 0.3 : 0.6 + Math.random() * 0.4)}>Play</button>
      <div class="gauges">
        <div class="dial"><Dial value={level * 1000} max={1000} labels={5} display={String(Math.round(level * 1000))} unit="m/s" label="Speed" /></div>
        <Ring value={level} label="Hull" />
        <div class="tank"><Tank value={level} label="Hydrogen" /></div>
        <div class="bar"><Bar value={level} label="Boost" /></div>
      </div>
    </section>
    <section>
      <h3>Heart trace</h3>
      <p>Beats at your real rate. Here it's {bpm}.</p>
      <p class="where">Vitals, and fleet cards</p>
      <button class="set-btn" onclick={() => (bpm = bpm > 100 ? 78 : 146)}>Play</button>
      <div class="stage heart"><HeartTrace {bpm} /></div>
    </section>
  </div>

  <h2 class="label">Signals: under way, or wrong</h2>
  <div class="all">
    {#each SIGNALS as [name, how, means, tone, where] (name)}
      <section>
        <h3>{name[0].toUpperCase() + name.slice(1)}</h3>
        <p>{means}. {how === "flash" ? "Flashes" : "Pulses"} every {{ alive: 1.6, going: 1.2 }[name] ?? 0.8} seconds.</p>
        <p class="where">{where}</p>
        <div class="light" style:--tone="var(--{tone})" style:animation="{how} var(--{name}) {how === 'flash' ? 'steps(1)' : 'ease-in-out'} infinite"></div>
      </section>
    {/each}
    <!-- Copies: each belongs to its component, named here. -->
    <section>
      <h3>Radar</h3>
      <p>Sweeps while it looks for the game. 2.4 seconds a turn.</p>
      <p class="where">The cockpit before the game is found (App)</p>
      <div class="radar"><span></span><i></i></div>
    </section>
    <section>
      <h3>Quantum glow</h3>
      <p>The speed dial glows while you travel. 1.6 seconds.</p>
      <p class="where">The Flight panel</p>
      <div class="dial small qt"><Dial value={820} max={1000} labels={5} display="QT" label="Speed" color="var(--nav)" /></div>
    </section>
    <section>
      <h3>Engines</h3>
      <p>A quick, small flicker while they burn. 0.18 seconds.</p>
      <p class="where">The Ship panel's drawing</p>
      <div class="engine"></div>
    </section>
    <section>
      <h3>Loading</h3>
      <p>A bar runs across while a ship's model comes in. 1.1 seconds.</p>
      <p class="where">The Ship panel's hologram (ShipHolo)</p>
      <div class="busy"><i></i></div>
    </section>
  </div>

  <h2 class="label">Actions buttons: each design's own</h2>
  <div class="all">
    <section class="wide">
      <h3>{DESIGNS.find((d) => d.id === design)?.name}'s buttons</h3>
      <p>Use these. How a key feels belongs to its design, so look at all five.</p>
      <p class="where">Actions pages, the drawer, and your own layouts</p>
      <div class="keys">
        {#each KEYS as k (k.name)}
          <figure><div style:width="{k.w}px" style:height="{k.h}px"><ActionItem item={k.item} {snap} room={{ w: k.w, h: k.h }} /></div><figcaption>{k.name}</figcaption></figure>
        {/each}
      </div>
    </section>
  </div>
</main>

{#if open.dialog}
  <button class="veil" transition:fade aria-label="Close" onclick={() => flip("dialog")}></button>
  <div class="dialog box" role="dialog" aria-label="A dialog" transition:dialog>
    <p>Leave this fleet?</p>
    <button class="set-btn" onclick={() => flip("dialog")}>Close</button>
  </div>
{/if}
{#if open.drawer}
  <div class="drawer box" transition:drawer={{ from: "right" }}>
    <p>Settings</p>
    <button class="set-btn" onclick={() => flip("drawer")}>Close</button>
  </div>
{/if}

<style>
  main {
    padding: 0 24px 60px;
    max-width: 1400px;
    margin: 0 auto;
  }
  header,
  .picks {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px 16px;
  }
  @media (min-width: 761px) {
    header {
      position: sticky;
      z-index: 2;
      top: 0;
      margin: 0 -24px;
      padding: 10px 24px;
      background: var(--bg);
      border-bottom: 1px solid var(--line);
    }
  }
  h1 {
    margin: 0;
    font-size: 1.6rem;
  }
  h2 {
    margin: 28px 0 10px;
  }
  h3 {
    margin: 0;
    font-size: 0.95rem;
  }
  p {
    margin: 2px 0 6px;
    color: var(--text-2);
  }
  .where {
    margin-bottom: 10px;
    font-size: 0.8rem;
    color: var(--text-3);
  }
  .all {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(290px, 100%), 1fr));
    gap: 12px;
  }
  section {
    min-height: 210px;
    min-width: 0;
    padding: 12px 14px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
  }
  .wide {
    grid-column: 1 / -1;
  }
  .stage {
    margin-top: 8px;
  }
  .box {
    padding: 8px 12px;
    margin-bottom: 6px;
    background: var(--panel-2);
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
  }
  .tiles,
  .three {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .three .big {
    grid-row: span 2;
  }
  .marked {
    display: inline-block;
    color: var(--good);
  }
  .marked.fresh {
    animation: pulse var(--look) ease-in-out 3;
  }
  .gauges,
  .keys {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 24px 40px;
  }
  .gauges > :global(*) {
    flex: none;
  }
  .dial {
    width: 220px;
  }
  .dial.small {
    width: 120px;
  }
  .qt {
    animation: qt 1.6s ease-in-out infinite;
  }
  @keyframes qt {
    50% {
      filter: drop-shadow(0 0 10px var(--nav));
    }
  }
  .tank {
    height: 150px;
    display: flex;
  }
  .bar {
    width: 260px;
  }
  .heart {
    height: 60px;
    display: flex;
  }
  .heart > :global(*) {
    flex: 1;
  }
  figure {
    margin: 0;
    max-width: 220px;
  }
  figure > div {
    display: grid;
  }
  figcaption {
    margin-top: 6px;
    font-size: 0.8rem;
    color: var(--text-3);
  }
  .light {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    background: var(--tone);
  }
  .radar {
    position: relative;
    width: 110px;
    height: 110px;
    border-radius: 50%;
    border: 1px solid var(--line-2);
    background: radial-gradient(circle, transparent 54%, var(--line) 55%, transparent 56%);
    overflow: hidden;
  }
  .radar span {
    position: absolute;
    inset: 0;
    background: conic-gradient(from 0deg, transparent 75%, var(--accent-dim));
    animation: spin 2.4s linear infinite;
  }
  .radar i {
    position: absolute;
    left: 66%;
    top: 30%;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent);
    animation: pulse 2.4s ease-in-out infinite;
  }
  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }
  .engine {
    width: 40px;
    height: 14px;
    border-radius: 50%;
    background: var(--accent);
    animation: flicker 0.18s steps(2) infinite;
  }
  @keyframes flicker {
    50% {
      opacity: 0.8;
    }
  }
  .busy {
    height: 3px;
    background: var(--line-2);
    overflow: hidden;
  }
  .busy i {
    display: block;
    width: 30%;
    height: 100%;
    background: var(--accent);
    animation: busy 1.1s ease-in-out infinite;
  }
  @keyframes busy {
    from {
      transform: translateX(-100%);
    }
    to {
      transform: translateX(330%);
    }
  }
  .veil {
    position: fixed;
    inset: 0;
    border: 0;
    background: var(--bg);
    opacity: 0.7;
  }
  .dialog {
    position: fixed;
    left: 50%;
    top: 40%;
    transform: translate(-50%, -50%);
    width: min(320px, 90vw);
    padding: 20px;
  }
  .drawer {
    position: fixed;
    inset: 0 0 0 auto;
    width: min(360px, 90vw);
    margin: 0;
    padding: 20px;
    border-radius: 0;
  }
</style>
