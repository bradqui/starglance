<script lang="ts">
  import { pop, QUICK } from "../../lib/motion";
  import { avatarUrl } from "../../lib/safe";
  import Logo from "../Logo.svelte";
  import { chosen, defaultAlerts, type Alerts } from "../../lib/alerts";
  import { lightName } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import type { Account, MemberSummary, Wing } from "../../lib/types";
  import TipLink from "../TipLink.svelte";
  import WindowButtons from "../WindowButtons.svelte";
  import Conn from "../header/Conn.svelte";
  import ViewSwitch from "../header/ViewSwitch.svelte";
  import { phone } from "../../lib/phone.svelte";
  import WingTag from "./WingTag.svelte";

  let {
    org,
    me,
    rows,
    demo = false,
    socket,
    onOpen,
    onAccount,
    onAdmin,
    onWings,
    onSettings,
    wings = [],
    myWing = null,
    onCustomize,
    onSignOut,
    onBack,
    onHub,
    fleets = [],
    fleetHub = null,
    onPickFleet,
    alerts = defaultAlerts().fleet,
    only = null,
    onOps = null,
  }: {
    org: string;
    me: Account;
    rows: MemberSummary[];
    /** The showcase: no account to manage. */
    demo?: boolean;
    socket: "connecting" | "open" | "closed";
    onOpen: (id: string) => void;
    onAccount: () => void;
    onAdmin: () => void;
    /** The Wings dialog (the hub's page; your own wings in the cockpit page). */
    onWings?: () => void;
    /** The cockpit page: Fleet settings, in their own window (the hub's /manage). */
    onSettings?: (section: string) => void;
    wings?: Wing[];
    /** The wing you fly with: its alarms come first. */
    myWing?: number | null;
    onCustomize: () => void;
    onSignOut: () => void;
    /** In the cockpit page: back to your own dashboard. */
    onBack?: () => void;
    /** In the cockpit page: open the hub's fleet page (phones, other screens, account). */
    onHub?: () => void;
    fleets?: { hub: string; label: string }[];
    fleetHub?: string | null;
    onPickFleet?: (hub: string) => void;
    /** Which lights the header shows (Customize → Header alerts). */
    alerts?: Alerts["fleet"];
    /** While you're on a live op: only its people's alarms (decision 47). */
    only?: string[] | null;
    /** While an op is live: how many are on one (decision 48). */
    onOps?: number | null;
  } = $props();

  const online = $derived(rows.filter((m) => m.presence !== "offline"));
  const inGame = $derived(rows.filter((m) => m.presence === "live" || m.presence === "stale"));
  const inShips = $derived(online.filter((m) => m.ship));

  /** Who needs attention: the lights this browser chose (by default, warnings for getting
   * hit or hostiles on radar; no cautions: thruster damage stays on for minutes), held a
   * second by the hub, and anyone badly hurt. Everything else stays on cards and dashboards. */
  const said = (lights: string[]) => lights.map(lightName).join(", ");
  const wingById = $derived(new Map(wings.map((w) => [w.id, w])));
  const alarms = $derived.by(() => {
    const out: { id: string; name: string; text: string; level: "bad" | "warn"; wing?: Wing }[] = [];
    const within = only ? new Set(only) : null;
    for (const m of online) {
      if (!alerts.me && m.id === me.id) continue;
      if (within && !within.has(m.id)) continue;
      // An older hub sends only the old fleet alarm: getting hit, radar; warnings.
      const lit = m.ship?.alerts ?? Object.fromEntries((m.ship?.fleet_lights ?? []).map((l) => [l, "major" as const]));
      const { warning, caution } = chosen(lit, alerts);
      const hurt = alerts.hurt && (m.vitals?.injury === "severe" || (m.vitals?.health != null && m.vitals.health < 0.3));
      if (warning.length || hurt) {
        const text = [said(warning), hurt ? t("fleet.bar.alarm.hurt") : ""].filter(Boolean).join(", ");
        out.push({ id: m.id, name: m.name, text, level: "bad", wing: wingOf(m) });
      } else if (caution.length) {
        out.push({ id: m.id, name: m.name, text: said(caution), level: "warn", wing: wingOf(m) });
      }
    }
    // Your wing's first, then warnings before cautions.
    const mine = (a: { wing?: Wing }) => Number(myWing != null && a.wing?.id === myWing);
    return out.sort((a, b) => mine(b) - mine(a) || (a.level === b.level ? 0 : a.level === "bad" ? -1 : 1));
  });
  function wingOf(m: MemberSummary): Wing | undefined {
    return m.wing != null ? wingById.get(m.wing) : undefined;
  }
  const worst = $derived(alarms.some((a) => a.level === "bad") ? "bad" : alarms.length ? "warn" : null);

  let menu = $state(false);
  // Cockpit | Fleet: in the cockpit page (a phone has its sections instead).
  const switcher = $derived(!!onBack && !phone.on);
</script>

<header class="top topbar pywebview-drag-region {worst ? `alarm-${worst}` : ''}">
  <div class="brand pywebview-drag-region">
    <Logo />
    {#if !switcher}{@render orgName()}{/if}
  </div>

  {#if switcher}
    <ViewSwitch
      view="fleet"
      onPick={(v) => {
        // Compact: back to the cockpit, in Compact; Tools: the Tools view (App listens).
        if (v === "tools") return void dispatchEvent(new Event("sg:tools"));
        if (v === "compact") dispatchEvent(new Event("sg:compact"));
        onBack?.();
      }}
      fleet={socket === "open" ? "connected" : "connecting"}
      fleetTitle={t("view.your_fleet")}
    />
  {/if}

  <!-- Which fleet, and how many are about: where the cockpit has your ship. -->
  <div class="who">
    {#if switcher}{@render orgName()}{/if}
    <div class="counts" aria-label={t("fleet.bar.counts.label")}>
      <span class="kv"><b>{t("fleet.bar.counts.online")}</b><span class="num">{online.length}<small>/{rows.length}</small></span></span>
      <span class="kv"><b>{t("fleet.bar.counts.in_game")}</b><span class="num">{inGame.length}</span></span>
      <span class="kv"><b>{t("fleet.bar.counts.in_ships")}</b><span class="num">{inShips.length}</span></span>
      {#if onOps != null}<span class="kv onops"><b>{t("fleet.bar.counts.on_ops")}</b><span class="num">{onOps}</span></span>{/if}
    </div>
  </div>

  <!-- Anyone's master warning: a slot of its own, so it moves nothing else. -->
  <div class="mid">
    {#if alarms.length}
      <div class="alarms" role="alert" data-fit="cut scroll">
        <span class="tag {worst}">{t(worst === "bad" ? "alarm.warning" : "alarm.caution")}</span>
        {#each alarms.slice(0, 4) as a (a.id)}
          <button class="who-alarm {a.level}" onclick={() => onOpen(a.id)} title={t("fleet.bar.alarm.open", { name: a.name })}>
            {#if a.wing}<WingTag wing={a.wing} />{/if}<b>{a.name}</b>{a.text}
          </button>
        {/each}
        {#if alarms.length > 4}<span class="more">+{alarms.length - 4}</span>{/if}
      </div>
    {/if}
  </div>

  <!-- The same order as the cockpit's: this view's own button, a gap, then Tip,
       settings and the connection. -->
  <div class="right">
    <div class="me">
      <button class="hd-btn tap" onclick={() => (menu = !menu)} aria-expanded={menu} aria-haspopup="menu" title={t("fleet.bar.me.title")}>
        {#if avatarUrl(me.avatar)}<img src={avatarUrl(me.avatar)} alt="" referrerpolicy="no-referrer" />{/if}<span class="nm">{me.name}</span>
        <svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 6.5 8 10l3.5-3.5" /></svg>
      </button>
      {#if menu}
        <div class="menu" transition:pop={{ from: "top", duration: QUICK }} role="menu">
          {#if !demo}<button role="menuitem" onclick={() => ((menu = false), onAccount())}>{t("fleet.bar.menu.account")}</button>{/if}
          {#if onHub}
            <button role="menuitem" onclick={() => ((menu = false), onHub())}>{t("fleet.bar.menu.hub")}</button>
          {/if}
          {#if onWings}
            <button role="menuitem" onclick={() => ((menu = false), onWings())}>{t("fleet.bar.menu.wings")}</button>
          {/if}
          {#if onSettings}
            <button role="menuitem" onclick={() => ((menu = false), onSettings("account"))}>{t("fleet.bar.menu.settings")}</button>
            {#if me.role === "admin"}
              <button role="menuitem" onclick={() => ((menu = false), onSettings("admin"))}>{t("fleet.bar.menu.admin")}</button>
            {/if}
          {/if}
          {#if me.role === "admin" && !demo}
            <button role="menuitem" onclick={() => ((menu = false), onAdmin())}>{t("fleet.bar.menu.admin")}</button>
          {/if}
          {#if !demo}<button role="menuitem" onclick={() => ((menu = false), onSignOut())}>{t("fleet.bar.menu.sign_out")}</button>{/if}
        </div>
      {/if}
    </div>
    <TipLink />
    <button class="hd-btn hd-icon settings" onclick={onCustomize} title={t("fleet.bar.settings.title")} aria-label={t("topbar.settings.label")}>
      <svg viewBox="0 0 16 16" aria-hidden="true"
        ><path d="M2 4h7M13 4h1M2 12h1M7 12h7M11 2.5v3M5 10.5v3M2 8h3M9 8h5M7 6.5v3" /></svg
      >
    </button>
    <Conn
      state={socket === "open" ? "live" : "waiting"}
      label={t(socket === "open" ? "conn.live" : "conn.connecting")}
      title={t(socket === "open" ? "fleet.bar.conn.connected" : "fleet.bar.conn.reconnecting")}
    />
    <WindowButtons />
  </div>
</header>

{#snippet orgName()}
  {#if fleets.length > 1 && onPickFleet}
    <select
      class="display orgpick"
      value={fleetHub}
      onchange={(e) => onPickFleet?.(e.currentTarget.value)}
      aria-label={t("fleet.bar.pick.label")}
      title={t("fleet.bar.pick.title")}
    >
      {#each fleets as f (f.hub)}<option value={f.hub}>{f.label}</option>{/each}
    </select>
  {:else}
    <span class="display org">{org}</span>
  {/if}
{/snippet}

<style>
  /* The top bar, the cockpit's shape (TopBar.svelte): logo, Cockpit | Fleet, the fleet and
     its counts, a middle slot for alarms, then the controls on the right. */
  .top {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 44px;
    padding: 5px 10px 5px 12px;
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    background: color-mix(in srgb, var(--panel) 85%, transparent);
    min-width: 0;
  }
  .top.alarm-warn {
    --frame-edge: var(--warn);
    border-color: var(--warn);
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--warn) 40%, transparent);
  }
  .top.alarm-bad {
    --frame-edge: var(--bad);
    border-color: var(--bad);
    animation: alarm var(--alarm) steps(1) infinite;
  }
  @keyframes alarm {
    50% {
      background: color-mix(in srgb, var(--bad) 18%, var(--panel));
    }
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 9px;
    font-weight: 700;
    flex: 0 1 auto;
    min-width: 0;
  }
  .who {
    display: flex;
    align-items: center;
    gap: 12px;
    flex: 0 1 auto;
    min-width: 0;
  }
  /* A long org name shrinks (ellipsis) before anything pushes the page wider. */
  .org {
    font-size: 1.05rem;
    font-weight: 700;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .counts {
    display: flex;
    gap: 4px;
    flex: none;
  }
  .kv {
    display: inline-flex;
    align-items: center;
    height: 22px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    overflow: hidden;
  }
  .kv > b,
  .kv > span {
    display: flex;
    align-items: center;
    height: 100%;
    padding: 0 7px;
  }
  .kv > b {
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
    background: var(--bg-2);
    border-right: 1px solid var(--line-2);
  }
  .kv > span {
    font-weight: 800;
    font-size: 0.82rem;
  }
  .kv small {
    color: var(--text-3);
    font-weight: 600;
    font-size: 0.7rem;
    margin-left: 1px;
  }
  .mid {
    flex: 1 1 0;
    min-width: 0;
    display: flex;
    align-items: center;
  }
  .alarms {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    overflow: hidden;
  }
  .tag {
    flex: none;
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    padding: 3px 7px;
    border-radius: var(--radius-sm);
  }
  .tag.bad {
    background: var(--bad);
    color: var(--on-bad);
    animation: flash var(--alarm) steps(1) infinite;
  }
  .tag.warn {
    background: var(--warn);
    color: var(--bg);
  }
  .who-alarm {
    height: 24px;
    border: 1px solid currentColor;
    background: none;
    border-radius: var(--radius-chip);
    padding: 0 8px;
    font: inherit;
    font-size: 0.76rem;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
  }
  .who-alarm b {
    margin-right: 6px;
  }
  .who-alarm :global(.wtag) {
    margin-right: 5px;
    vertical-align: 1px;
  }
  .who-alarm.bad {
    color: color-mix(in srgb, var(--bad) 35%, var(--text));
    border-color: var(--bad);
  }
  .who-alarm.warn {
    color: var(--warn);
  }
  .more {
    color: var(--text-3);
    font-size: 0.75rem;
  }
  .right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex: none;
  }
  /* The same gap as the cockpit's (TopBar.svelte). */
  :global(html:not(.phone)) .right > :global(.tip) {
    margin-left: 26px;
  }
  .me {
    position: relative;
    min-width: 0;
  }
  .me .hd-btn {
    gap: 6px;
    padding: 0 6px 0 8px;
    color: var(--text);
  }
  .me img {
    width: 18px;
    height: 18px;
    margin-left: -4px;
    border-radius: var(--radius-sm);
  }
  .nm {
    min-width: 0;
    max-width: 16ch;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .caret {
    width: 12px !important;
    height: 12px !important;
    color: var(--text-3);
  }
  .menu {
    position: absolute;
    right: 0;
    top: calc(100% + 4px);
    z-index: 20;
    display: grid;
    min-width: 160px;
    border: 1px solid var(--line-2);
    background: var(--panel-2);
    border-radius: var(--radius-sm);
    box-shadow: 0 10px 24px rgb(0 0 0 / 0.3);
  }
  .menu button {
    border: 0;
    background: none;
    text-align: left;
    padding: 7px 12px;
    font: inherit;
    font-size: 0.82rem;
    color: var(--text);
    cursor: pointer;
  }
  @media (pointer: coarse) {
    .menu button {
      padding: 12px 14px;
    }
  }
  @media (hover: hover) {
    .menu button:hover {
      background: var(--accent-dim);
    }
  }
  /* A tablet on its end (768 to 834 px) and narrower: the first count only, so the warnings
     in the middle keep their room. */
  @container page (max-width: 860px) {
    .counts .kv:nth-child(n + 2),
    .right > :global(.conn) {
      display: none;
    }
    :global(html:not(.phone)) .right > :global(.tip) {
      margin-left: 6px;
    }
    .alarms .who-alarm b {
      margin: 0;
    }
  }
  /* A phone: only the org, the tip and you; your name shrinks too. */
  @container page (max-width: 520px) {
    .top {
      gap: 8px;
      padding: 5px 8px;
    }
    .counts {
      display: none;
    }
    .right {
      flex: 0 1 auto;
      min-width: 0;
      gap: 6px;
    }
    .me .hd-btn {
      max-width: 34vw;
    }
  }
  .brand > :global(:not(select)) {
    pointer-events: none;
  }
  .orgpick {
    height: 26px;
    min-width: 0;
    max-width: 22ch;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-weight: 700;
    padding: 0 6px;
    cursor: pointer;
  }
  /* The phone layout (spec decision 67): warnings on a line of their own, each a finger's
     size to tap; Theme and layout is under More. */
  :global(html.phone) .top {
    flex-wrap: wrap;
  }
  :global(html.phone) .right {
    margin-left: auto;
  }
  :global(html.phone) .settings {
    display: none;
  }
  :global(html.phone) .mid {
    order: 5;
    flex: 1 0 100%;
  }
  :global(html.phone) .mid:empty {
    display: none;
  }
  :global(html.phone) .alarms {
    overflow-x: auto;
    scrollbar-width: none;
  }
  :global(html.phone) .who-alarm {
    flex: none;
    min-height: 44px;
  }
  /* Touch screens (spec decision 85): a finger's size. */
  @media (pointer: coarse) {
    .who-alarm {
      height: 44px;
    }
  }
</style>
