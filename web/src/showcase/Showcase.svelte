<script lang="ts">
  import { onMount } from "svelte";
  import Board from "../components/fleet/Board.svelte";
  import { DemoFleet, type DemoData } from "../lib/demo-fleet.svelte";
  import { usePageZoom } from "../lib/pagezoom.svelte";
  import { PrefsStore } from "../lib/prefs.svelte";
  import { DESIGNS } from "../lib/designs";
  import { maybe, t } from "../lib/lang/lang.svelte";
  import { applyTheme, forcedTheme, palette, THEME_BY_ID, THEMES } from "../lib/themes";
  import type { Account, HubMode } from "../lib/types";
  // The write-up around a live demo: the real fleet page, on recorded telemetry
  // (demo-fleet.json beside the page: tools/demo_fleet.py).
  let data = $state.raw<DemoData | null>(null);
  let fleet = $state.raw<DemoFleet | null>(null);
  let loadError = $state("");
  const store = new PrefsStore();
  store.value.theme = "SL";
  store.value.design = "precision";
  store.value.scheme = "dark";
  store.value.matchShip = true;
  const prefs = $derived(store.value);
  usePageZoom(() => ({ scale: prefs.scale })); // big screens, like the real fleet page

  const me = $derived.by<Account | null>(() => {
    const row = data?.members.find((m) => m.id === data?.me);
    return row
      ? { id: row.id, name: row.name, avatar: null, role: "admin", active: true, discord: false, created_at: 0 }
      : null;
  });
  const mode = $derived<HubMode | null>(
    data && me
      ? { mode: "fleet", hub_version: "0.1.0", org: data.org, me, discord: false, dev_login: false, setup: false }
      : null,
  );

  // The page around the demo wears the house look, Starlight in Precision, as the hub's
  // own pages do, in the scheme picked below.
  $effect(() => {
    applyTheme(document.documentElement, THEME_BY_ID.SL, forcedTheme().scheme ?? prefs.scheme, "precision");
  });

  onMount(async () => {
    try {
      const r = await fetch("./demo-fleet.json");
      data = (await r.json()) as DemoData;
      fleet = new DemoFleet(data);
    } catch {
      loadError = "The demo data didn't load. Reload the page to try again.";
    }
    // #han, #leia...: open that pilot (a link straight to someone)
    const named = pilots.find((p) => `#${p.who.toLowerCase()}` === location.hash.toLowerCase());
    if (named) setTimeout(() => openPilot(named.id), 50);
  });

  const pilots = [
    { id: "m_leia", who: "Leia", what: "Aegis Gladius, in a dogfight with three kills and a contract" },
    { id: "m_han", who: "Han", what: "Drake Cutlass Black, quantum jumping to Bounty Beacon" },
    { id: "m_leeloo", who: "Leeloo", what: "RSI Constellation, moving between seats, with Nyota as co-pilot" },
    { id: "m_lando", who: "Lando", what: "Anvil Hornet, leaving an armistice zone" },
    { id: "m_chani", who: "Chani", what: "MISC Freelancer, landing and climbing out" },
    { id: "m_murph", who: "Murph", what: "on foot in a spaceport" },
  ];
  function openPilot(id: string) {
    fleet?.open(id);
    document.getElementById("demo")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
</script>

<div class="page">
  <header class="hero">
    <p class="eyebrow">Star Citizen · ship and crew status</p>
    <h1 class="display">Starglance</h1>
    <p class="lede">
      Starglance reads Star Citizen's own telemetry and puts your cockpit on a second monitor, a tablet, or a phone. It also
      shows your org the whole fleet at a glance, with who's flying what, where they are, and who's in trouble.
    </p>
    <p class="links">
      <a href="./cockpit.html">Try the cockpit view</a><span aria-hidden="true">·</span><a href="../">Docs and guide</a
      ><span aria-hidden="true">·</span><a href="https://github.com/bradqui/starglance/releases/latest">Download</a>
    </p>
    <ul class="facts">
      <li><b>It only reads what the game offers</b> Starglance uses the game's local telemetry and log file, and it never touches the game's memory or Easy Anti-Cheat.</li>
      <li><b>You choose what's shared</b> There are eight categories, and you can switch any of them off.</li>
      <li><b>Your org runs its own hub</b> It's open source, and there's no central service that holds your fleet's data.</li>
    </ul>
  </header>

  <section class="demo-section" id="demo">
    <div class="demo-head">
      <div>
        <h2 class="display">Try it</h2>
        <p>
          This is the real fleet page, playing telemetry we recorded in the game. The cards show everyone's numbers at a
          glance, and you can click anyone to open their live dashboard. You can also pick a design and a theme.
          <b>Follow the ship</b> starts out on, so each pilot shows up in the theme and design of the ship they're flying. Turn it
          off to see your own picks everywhere.
        </p>
      </div>
      <div class="switcher" aria-label="Theme">
        <div class="row">
          <span class="lbl">Scheme</span>
          <div class="seg">
            <button class:on={prefs.scheme === "dark"} aria-pressed={prefs.scheme === "dark"} onclick={() => (prefs.scheme = "dark")}
              >Dark</button
            >
            <button class:on={prefs.scheme === "light"} aria-pressed={prefs.scheme === "light"} onclick={() => (prefs.scheme = "light")}
              >Light</button
            >
          </div>
          <label class="check">Follow the ship each pilot is in <input class="set-switch" type="checkbox" role="switch" bind:checked={prefs.matchShip} /></label>
        </div>
        <span class="lbl">Your design</span>
        <div class="brands designs" role="radiogroup" aria-label="Your design">
          {#each DESIGNS as d (d.id)}
            <button
              class="brand"
              class:on={prefs.design === d.id}
              role="radio"
              aria-checked={prefs.design === d.id}
              onclick={() => (prefs.design = d.id)}
              title={t(`design.${d.id}.blurb`)}>{t(`design.${d.id}.name`)}</button
            >
          {/each}
        </div>
        <span class="lbl">Your theme</span>
        <div class="brands" role="radiogroup" aria-label="Your theme">
          {#each THEMES as theme (theme.id)}
            {@const p = palette(theme, prefs.scheme)}
            <button
              class="brand"
              class:on={prefs.theme === theme.id}
              role="radio"
              aria-checked={prefs.theme === theme.id}
              onclick={() => (prefs.theme = theme.id)}
              title="{theme.name}: {maybe(`theme.${theme.id.toLowerCase()}.tagline`) ?? ''}"
            >
              <span class="sw" style:background="linear-gradient(135deg, {p.panel} 0 50%, {p.accent} 50%)"></span>{theme.short}
            </button>
          {/each}
        </div>
      </div>
    </div>

    <div class="frame">
      {#if fleet && mode && me}
        <Board {mode} {me} source={fleet} {store} embedded defaultView="cards" />
      {:else}
        <p class="loading">{loadError || "Loading the fleet…"}</p>
      {/if}
    </div>

    <div class="pilots">
      <span class="lbl">Who's in the demo</span>
      {#each pilots as p (p.id)}
        <button onclick={() => openPilot(p.id)}><b>{p.who}</b> {p.what}</button>
      {/each}
      <span class="note">You'll also see Spock, who isn't in the game, and Zoe, who's offline. We changed the ship names to show more makers, but the telemetry is just as it was recorded.</span>
    </div>
  </section>

  <section>
    <h2 class="display">How it fits together</h2>
    <div class="flow" aria-label="How the parts connect">
      <div class="node"><b>Star Citizen</b><span>Sends its telemetry on your own PC and writes its Game.log</span></div>
      <div class="arrow" aria-hidden="true">→</div>
      <div class="node accent"><b>Agent</b><span>Runs on each player's PC, shows your cockpit view, and sends what you share</span></div>
      <div class="arrow" aria-hidden="true">→</div>
      <div class="node accent"><b>Hub</b><span>Runs on your org's server, with the fleet page, invites, and an API for bots</span></div>
      <div class="arrow" aria-hidden="true">→</div>
      <div class="node"><b>Everyone</b><span>Opens the fleet page in any browser, or uses a Discord bot</span></div>
    </div>
    <p class="small">
      Your PC only connects out, so you don't have to open any ports. A hub can't do anything in your game unless you switch on Actions for it.
    </p>
  </section>

  <section class="cols">
    <div>
      <h2 class="display">On your PC</h2>
      <p>Starglance reads two things on your PC:</p>
      <ul>
        <li>
          <b>The game's telemetry</b> has your ship, flight data, power, warning lights, weapons, fuel, vitals, and seat, about 17
          times a second. It takes one line in <code>user.cfg</code> to turn on, and Starglance can add it and take it out again.
        </li>
        <li>
          <b>Game.log</b> has where you are, your quantum routes, contracts, rewards, and injuries, and ships destroyed by you or
          near you.
        </li>
      </ul>
      <p>The game doesn't say everything, so Starglance works out the rest, like quantum travel, NAV or SCM, takeoffs, landings, and crews.</p>
    </div>
    <div>
      <h2 class="display">Your cockpit view</h2>
      <ul>
        <li>You get a live dashboard with your flight data, ship, warnings, fuel, power, weapons, vitals, and contract.</li>
        <li>There are three layouts, and in one of them you can show, hide, resize, and drag the panels yourself.</li>
        <li>A compact layout puts everything in one narrow column for a thin window or a side screen.</li>
        <li>You can replay recorded sessions, with a timeline of every event, to try things out without the game.</li>
        <li>The master warning is in the top bar, so nothing on the screen moves when it fires.</li>
      </ul>
    </div>
  </section>

  <section class="cols">
    <div>
      <h2 class="display">The fleet page</h2>
      <ul>
        <li><b>The roster</b> groups people by ship, wing, or status, or by server, so you know who you can actually meet in the game.</li>
        <li><b>Anyone's dashboard</b> is a click away, with the same panels as your own.</li>
        <li><b>Fleet alarms</b> show up in the top bar when someone has a master warning or a bad injury, and one click takes you to their screen.</li>
        <li><b>Cards</b> put everyone's numbers side by side for when you're flying together. In a ship, that's their speed, altitude, fuel, and where they're going. On foot, it's their health, oxygen, food, water, and injuries.</li>
        <li><b>The overview</b> has the session's totals, which ships are out and who's aboard, and everyone's activity as it happens.</li>
        <li><b>Ops</b> let you plan a night, take sign-ups, run it live, and read a report afterward.</li>
        <li>All of it works on a phone too.</li>
      </ul>
    </div>
    <div>
      <h2 class="display">Designs and themes</h2>
      <ul>
        <li>There are five designs and nineteen themes. Two of the themes are ours, and there's one for each of seventeen ship makers, with details you'd recognize, like Drake's hazard stripes.</li>
        <li>Every design and theme comes in dark and light.</li>
        <li>Starglance can switch to match the maker of whatever you board, and back to yours when you get out.</li>
        <li>Kruger and Gatac follow their screens in the game, and Argo follows its documented orange interface. The rest are our take on the lore, and we'll adjust them as we collect screenshots.</li>
      </ul>
    </div>
  </section>

  <section class="cols">
    <div>
      <h2 class="display">Joining</h2>
      <ul>
        <li>Open the link your org gave you on your gaming PC. The page walks you through downloading Starglance and linking the PC.</li>
        <li>Starglance opens the fleet page already signed in. On a phone, you type a short code from a device that's signed in.</li>
        <li>There aren't any passwords. You don't need Discord either, but your org can turn on signing in with it.</li>
        <li>Admins can limit how many people use an invite and how long it lasts, and they can suspend or remove members.</li>
      </ul>
    </div>
    <div>
      <h2 class="display">What gets shared</h2>
      <table>
        <tbody>
          <tr><th>status</th><td>your handle, your seat, and whether you're in the game or on foot</td></tr>
          <tr><th>ship</th><td>your ship, its mode, warning lights, fuel, and flight data</td></tr>
          <tr><th>weapons</th><td>your guns and countermeasures</td></tr>
          <tr><th>vitals</th><td>your health, oxygen, food, water, and injuries</td></tr>
          <tr><th>uec</th><td>your balance and what your contracts pay</td></tr>
          <tr><th>location</th><td>your system, planet or moon, landing area, zone, jurisdiction, server, quantum destination, and whose ship you're aboard</td></tr>
          <tr><th>mission</th><td>your contracts and their objectives</td></tr>
          <tr><th>combat</th><td>your kills, lost ships, and counts for the session</td></tr>
        </tbody>
      </table>
      <p class="small">
        Everything is on when you join, and whatever you switch off never gets sent to that fleet. Starglance never sends your
        coordinates, chat, party channels, or anything that isn't in the game's telemetry and log. Whoever runs the hub can see what
        you share.
      </p>
    </div>
  </section>

  <section class="cols">
    <div>
      <h2 class="display">For bots and tools</h2>
      <p>
        Admins can make API keys for a Discord bot or a script. A key can read the roster and anyone's live state, follow events like
        warnings, kills, and quantum jumps as they happen, and hand out invites. That's enough to build a <code>!fleet</code> command,
        readiness checks, or alerts.
      </p>
    </div>
    <div>
      <h2 class="display">Running a hub</h2>
      <p>
        A hub is one Docker container behind an https proxy, and it takes about ten minutes to set up. The first time it starts, it
        prints a link that makes you the admin. If you'd rather not run a server, we host hubs for orgs for free.
      </p>
    </div>
  </section>

  <section class="status">
    <h2 class="display">Where it's at</h2>
    <div class="cols">
      <div>
        <h3>Built and tested</h3>
        <ul>
          <li>The Windows app, with its own window, a tray icon, and one-click updates</li>
          <li>The cockpit view, including on a tablet or phone at home</li>
          <li>Actions, which are buttons that use your own key bindings in the game</li>
          <li>The hub, with the fleet page, ops, invites, admin tools, and the bot API</li>
          <li>All five designs and nineteen themes</li>
          <li>More than 700 automated tests, many of them on recorded sessions</li>
        </ul>
      </div>
      <div>
        <h3>Next</h3>
        <ul>
          <li>Checking Star Citizen 5.0's new readings, like hull and shields, against the live game</li>
          <li>Better themes, as we collect screenshots of each maker's screens</li>
          <li>More from the game as CIG adds it</li>
        </ul>
      </div>
    </div>
  </section>

  <footer>
    <p>
      This is an unofficial Star Citizen fan site, not affiliated with the Cloud Imperium group of companies. All content on this site not authored by its host or users are property of their respective owners. Star Citizen is a trademark of Cloud Imperium Rights LLC. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games. The source code is at
      <a href="https://github.com/bradqui/starglance" target="_blank" rel="noopener">github.com/bradqui/starglance</a>
    </p>
  </footer>
</div>

<style>
  :global(html),
  :global(body) {
    background: var(--bg);
  }
  .page {
    max-width: 1440px;
    margin: 0 auto;
    padding: 28px max(16px, env(safe-area-inset-right, 0px)) 48px max(16px, env(safe-area-inset-left, 0px));
    display: grid;
    gap: 36px;
    color: var(--text);
    font-family: var(--font);
    line-height: 1.55;
  }
  .display {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    letter-spacing: var(--display-spacing);
  }
  h1 {
    font-size: clamp(2.2rem, calc(5vw / var(--z, 1)), 3.6rem);
    line-height: 1.05;
    margin: 4px 0 10px;
  }
  h2 {
    font-size: 1.45rem;
    margin: 0 0 10px;
    text-wrap: balance;
  }
  h3 {
    font-size: 0.72rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--text-3);
    margin: 0 0 6px;
  }
  p {
    margin: 0 0 10px;
    color: var(--text-2);
    max-width: 72ch;
  }
  p b,
  li b {
    color: var(--text);
  }
  ul {
    margin: 0;
    padding-left: 18px;
    display: grid;
    gap: 6px;
    color: var(--text-2);
  }
  code {
    font-family: var(--mono);
    font-size: 0.85em;
    background: var(--bg-2);
    border: 1px solid var(--line);
    border-radius: 3px;
    padding: 0 4px;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  a {
    color: var(--accent);
  }
  .small {
    font-size: 0.88rem;
    color: var(--text-3);
  }
  .eyebrow {
    margin: 0;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .lede {
    font-size: 1.12rem;
    color: var(--text-2);
    max-width: 68ch;
  }
  .links {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 10px;
    margin: 4px 0 0;
    font-weight: 700;
  }
  .links span {
    color: var(--text-3);
  }
  .facts {
    list-style: none;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin-top: 16px;
  }
  .facts li {
    border: 1px solid var(--line);
    border-top: 2px solid var(--accent);
    background: var(--panel);
    border-radius: 4px;
    padding: 10px 12px;
    font-size: 0.88rem;
  }
  .facts li b {
    display: block;
    margin-bottom: 2px;
  }

  /* demo */
  .demo-section {
    display: grid;
    gap: 12px;
  }
  .demo-head {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 560px);
    gap: 20px;
    align-items: end;
  }
  .switcher {
    display: grid;
    gap: 6px;
    padding: 10px 12px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--panel);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 14px;
    align-items: center;
  }
  .lbl {
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .seg {
    display: inline-flex;
    border: 1px solid var(--line-2);
    border-radius: 3px;
    overflow: hidden;
  }
  .seg button {
    border: 0;
    background: var(--bg-2);
    padding: 3px 12px;
    font-size: 0.82rem;
    cursor: pointer;
  }
  .seg button + button {
    border-left: 1px solid var(--line-2);
  }
  .seg button.on {
    background: var(--accent);
    color: var(--bg);
    font-weight: 700;
  }
  .check {
    display: inline-flex;
    gap: 10px;
    align-items: center;
    min-height: 44px;
    font-size: 0.86rem;
    color: var(--text-2);
    cursor: pointer;
  }
  .brands {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
    gap: 4px;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 4px 6px;
    border: 1px solid var(--line-2);
    border-radius: 3px;
    background: var(--bg-2);
    font-size: 0.76rem;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
  }
  .brand:hover {
    border-color: var(--text-3);
  }
  .brand.on {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .brand .sw {
    width: 14px;
    height: 14px;
    flex: none;
    border-radius: 2px;
    border: 1px solid var(--line-2);
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .frame {
    height: min(900px, calc(92vh / var(--z, 1)));
    min-height: 640px;
    border: 1px solid var(--line-2);
    border-radius: 8px;
    overflow: hidden;
    box-shadow: 0 30px 80px -30px rgb(0 0 0 / 0.8);
  }
  .loading {
    margin: 0;
    padding: 40px;
    color: var(--text-3);
  }
  .pilots {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .pilots button {
    border: 1px solid var(--line);
    background: var(--panel);
    border-radius: 3px;
    padding: 4px 10px;
    font-size: 0.82rem;
    color: var(--text-2);
    cursor: pointer;
  }
  .pilots button:hover {
    border-color: var(--accent);
  }
  .note {
    font-size: 0.8rem;
    color: var(--text-3);
    flex-basis: 100%;
  }

  /* sections */
  .cols {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 28px 40px;
  }
  .flow {
    display: flex;
    align-items: stretch;
    gap: 8px;
  }
  .node {
    flex: 1;
    display: grid;
    gap: 4px;
    align-content: start;
    padding: 12px 14px;
    border: 1px solid var(--line);
    background: var(--panel);
    border-radius: 4px;
  }
  .node.accent {
    border-color: color-mix(in srgb, var(--accent) 55%, transparent);
    background: color-mix(in srgb, var(--accent) 7%, var(--panel));
  }
  .node b {
    font-family: var(--font-display);
    font-size: 1.05rem;
  }
  .node span {
    font-size: 0.85rem;
    color: var(--text-2);
  }
  .arrow {
    align-self: center;
    color: var(--accent);
    font-size: 1.4rem;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    font-size: 0.86rem;
    margin-bottom: 10px;
  }
  th {
    text-align: left;
    font-family: var(--mono);
    font-weight: 500;
    color: var(--accent);
    padding: 4px 12px 4px 0;
    white-space: nowrap;
    vertical-align: top;
  }
  td {
    color: var(--text-2);
    padding: 4px 0;
    border-bottom: 1px solid var(--line);
  }
  .status {
    border: 1px solid var(--line);
    background: var(--panel);
    border-radius: 6px;
    padding: 18px 20px;
  }
  footer p {
    font-size: 0.82rem;
    color: var(--text-3);
    max-width: none;
  }

  @container page (max-width: 1100px) {
    .demo-head {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  @container page (max-width: 860px) {
    .cols,
    .facts {
      grid-template-columns: minmax(0, 1fr);
    }
    .flow {
      flex-direction: column;
    }
    .arrow {
      transform: rotate(90deg);
    }
    .frame {
      height: auto;
      min-height: 0;
    }
  }
</style>
