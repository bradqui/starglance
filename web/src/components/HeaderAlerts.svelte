<script lang="ts">
  // Customize → Header alerts: which warning lights go in your top bar and in the fleet
  // header, as warnings (major) and as cautions (minor). Saved in this browser.
  import { defaultAlerts, LIGHTS, type AlertPick, type Alerts } from "../lib/alerts";
  import { LIGHT_NAMES } from "../lib/format";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";

  let {
    alerts,
    self = true,
  }: {
    /** prefs.alerts (changed in place: the preferences save themselves). */
    alerts: Alerts;
    /** Show the top bar's columns (the cockpit view; not the hub's fleet page). */
    self?: boolean;
  } = $props();

  type Col = { pick: AlertPick; level: "warning" | "caution"; label: string };
  const cols = $derived<Col[]>([
    ...(self
      ? [
          { pick: alerts.self, level: "warning", label: "Warn" },
          { pick: alerts.self, level: "caution", label: "Caut" },
        ]
      : []),
    { pick: alerts.fleet, level: "warning", label: "Warn" },
    { pick: alerts.fleet, level: "caution", label: "Caut" },
  ] as Col[]);

  function set(pick: AlertPick, level: "warning" | "caution", light: string, on: boolean) {
    const now = pick[level].filter((l) => l !== light);
    pick[level] = on ? [...now, light] : now;
  }
  /** A column's header: all on, or (when all are on already) all off. */
  function toggleColumn(c: Col) {
    c.pick[c.level] = c.pick[c.level].length === LIGHTS.length ? [] : [...LIGHTS];
  }
  function preset(which: "default" | "all" | "none") {
    const d = defaultAlerts();
    const all = { warning: [...LIGHTS], caution: [...LIGHTS] };
    const none = { warning: [], caution: [] };
    const p = which === "default" ? d : which === "all" ? { self: all, fleet: all } : { self: none, fleet: none };
    alerts.self.warning = [...p.self.warning];
    alerts.self.caution = [...p.self.caution];
    alerts.fleet.warning = [...p.fleet.warning];
    alerts.fleet.caution = [...p.fleet.caution];
  }
</script>

<Group title="Header alerts">
  {#snippet note()}
    Choose which warning lights show up in {self ? "your top bar and the fleet header" : "the fleet header"}. A <b>warning</b> is
    major (red) and a <b>caution</b> is minor (amber). The fleet header waits until a light has been on for a second. Cards and dashboards always show every light.
  {/snippet}
  <div class="grid">
    <table>
      <thead>
        <tr>
          <th></th>
          {#if self}<th colspan="2" class="grp">Your top bar</th>{/if}
          <th colspan="2" class="grp">Fleet header</th>
        </tr>
        <tr>
          <th></th>
          {#each cols as c, i (i)}
            <th>
              <button
                class="col {c.level}"
                onclick={() => toggleColumn(c)}
                title={`Turn all ${c.level === "warning" ? "warnings" : "cautions"} on or off`}>{c.label}</button
              >
            </th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each LIGHTS as light (light)}
          <tr>
            <th scope="row">{LIGHT_NAMES[light] ?? light}</th>
            {#each cols as c, i (i)}
              {#if light === "hit" && c.level === "caution"}
                <td class="na" title="Getting hit is always a warning">–</td>
              {:else}
                <td>
                  <input
                    type="checkbox"
                    class={c.level}
                    checked={c.pick[c.level].includes(light)}
                    onchange={(e) => set(c.pick, c.level, light, e.currentTarget.checked)}
                    aria-label={`${LIGHT_NAMES[light] ?? light}: ${c.level} in ${c.pick === alerts.self ? "your top bar" : "the fleet header"}`}
                  />
                </td>
              {/if}
            {/each}
          </tr>
        {/each}
        <tr>
          <th scope="row">Badly hurt</th>
          {#if self}<td colspan="2" class="na">–</td>{/if}
          <td>
            <input type="checkbox" class="warning" bind:checked={alerts.fleet.hurt} aria-label="Badly hurt: warning in the fleet header" />
          </td>
          <td class="na">–</td>
        </tr>
      </tbody>
    </table>
  </div>
</Group>

<Group>
  <Toggle label="You in the fleet header too" hint="Adds your own lights, the way the fleet sees them." bind:checked={alerts.fleet.me} />
  <Row label="Start from">
    <button class="set-btn" onclick={() => preset("default")} title="All of your own lights, and getting hit and radar as warnings for the fleet"
      >Defaults</button
    >
    <button class="set-btn" onclick={() => preset("all")}>All</button>
    <button class="set-btn" onclick={() => preset("none")}>None</button>
  </Row>
</Group>

<style>
  .grid {
    padding: 6px 8px 8px;
  }
  table {
    border-collapse: collapse;
    font-size: 0.82rem;
    width: 100%;
  }
  th,
  td {
    padding: 3px 4px;
    text-align: center;
  }
  tbody th {
    text-align: left;
    font-weight: 600;
    color: var(--text-2);
  }
  tbody tr:nth-child(odd) {
    background: color-mix(in srgb, var(--text) 4%, transparent);
  }
  .grp {
    padding-bottom: 4px;
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: var(--label-spacing);
    text-transform: var(--label-case);
    color: var(--text-3);
    border-bottom: 1px solid var(--line);
  }
  .col {
    border: 0;
    background: none;
    padding: 2px 2px 4px;
    font: inherit;
    font-size: 0.68rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    cursor: pointer;
  }
  .col.warning {
    color: var(--bad);
  }
  .col.caution {
    color: var(--warn);
  }
  input.warning {
    accent-color: var(--bad);
  }
  input.caution {
    accent-color: var(--warn);
  }
  .na {
    color: var(--text-3);
  }
  /* Touch screens (spec decision 85): each light a 44px tile that lights red (a warning) or
     amber (a caution) when it's on, like the light it chooses; a mouse keeps the checkboxes. */
  @media (pointer: coarse) {
    td {
      padding: 3px;
    }
    td > input {
      appearance: none;
      display: grid;
      place-items: center;
      width: 100%;
      min-width: 52px;
      height: 44px;
      margin: 0;
      border: 1px solid var(--line-2);
      border-radius: var(--radius-sm);
      background: var(--bg-2);
      color: var(--text-3);
      font: inherit;
      font-size: 0.64rem;
      font-weight: 800;
      letter-spacing: 0.08em;
      cursor: pointer;
    }
    td > input::after {
      content: "OFF";
    }
    td > input:checked::after {
      content: "ON";
    }
    input.warning:checked {
      border-color: var(--bad);
      background: var(--bad-dim);
      color: var(--bad);
      box-shadow: inset 0 0 0 1px var(--bad);
    }
    input.caution:checked {
      border-color: var(--warn);
      background: var(--warn-dim);
      color: var(--warn);
      box-shadow: inset 0 0 0 1px var(--warn);
    }
    .col {
      min-height: 44px;
      min-width: 44px;
      padding: 8px 6px;
    }
  }
</style>
