<script lang="ts">
  // Customize → Header alerts: which warning lights go in your top bar and in the fleet
  // header, as warnings (major) and as cautions (minor). Saved in this browser.
  import { defaultAlerts, LIGHTS, whyNoCaution, type AlertPick, type Alerts } from "../lib/alerts";
  import { t } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";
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

  type Col = { pick: AlertPick; level: "warning" | "caution" };
  const cols = $derived<Col[]>([
    ...(self
      ? [
          { pick: alerts.self, level: "warning" },
          { pick: alerts.self, level: "caution" },
        ]
      : []),
    { pick: alerts.fleet, level: "warning" },
    { pick: alerts.fleet, level: "caution" },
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

<Group title={t("alerts.title")}>
  {#snippet note()}<T id={self ? "alerts.note.both" : "alerts.note.fleet"} />{/snippet}
  <div class="grid">
    <table>
      <thead>
        <tr>
          <th></th>
          {#if self}<th colspan="2" class="grp">{t("alerts.group.self")}</th>{/if}
          <th colspan="2" class="grp">{t("alerts.group.fleet")}</th>
        </tr>
        <tr>
          <th></th>
          {#each cols as c, i (i)}
            <th>
              <button
                class="col {c.level}"
                onclick={() => toggleColumn(c)}
                title={t("alerts.col.title", { level: c.level })}>{t(`alerts.col.${c.level}`)}</button
              >
            </th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each LIGHTS as light (light)}
          <tr>
            <th scope="row">{t(`light.${light}`)}</th>
            {#each cols as c, i (i)}
              {@const never = c.level === "caution" ? whyNoCaution(light) : null}
              {#if never}
                <td class="na" title={never}>–</td>
              {:else}
                <td>
                  <input
                    type="checkbox"
                    class={c.level}
                    checked={c.pick[c.level].includes(light)}
                    onchange={(e) => set(c.pick, c.level, light, e.currentTarget.checked)}
                    aria-label={t("alerts.cell", { light: t(`light.${light}`), which: `${c.pick === alerts.self ? "self" : "fleet"}_${c.level}` })}
                    data-on={t("alerts.on")}
                    data-off={t("alerts.off")}
                  />
                </td>
              {/if}
            {/each}
          </tr>
        {/each}
        <tr>
          <th scope="row">{t("alerts.hurt.label")}</th>
          {#if self}<td colspan="2" class="na">–</td>{/if}
          <td>
            <input
              type="checkbox"
              class="warning"
              bind:checked={alerts.fleet.hurt}
              aria-label={t("alerts.hurt.cell")}
              data-on={t("alerts.on")}
              data-off={t("alerts.off")}
            />
          </td>
          <td class="na">–</td>
        </tr>
      </tbody>
    </table>
  </div>
</Group>

<Group>
  <Toggle label={t("alerts.me.label")} hint={t("alerts.me.hint")} bind:checked={alerts.fleet.me} />
  <Row label={t("alerts.start.label")}>
    <button class="set-btn" onclick={() => preset("default")} title={t("alerts.start.defaults_title")}>{t("alerts.start.defaults")}</button>
    <button class="set-btn" onclick={() => preset("all")}>{t("alerts.start.all")}</button>
    <button class="set-btn" onclick={() => preset("none")}>{t("alerts.start.none")}</button>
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
    /* (The words are the language's: `alerts.off` and `alerts.on`, given on the input.) */
    td > input::after {
      content: attr(data-off);
    }
    td > input:checked::after {
      content: attr(data-on);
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
