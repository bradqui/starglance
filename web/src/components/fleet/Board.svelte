<script lang="ts">
  import { slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
  import { onMount, untrack, type Snippet } from "svelte";
  import type { ActionsDock } from "../../lib/actions/dock";
  import type { DemoFleet } from "../../lib/demo-fleet.svelte";
  import { FleetConnection } from "../../lib/fleet.svelte";
  import { PrefsStore } from "../../lib/prefs.svelte";
  import { modelsAllowed } from "../../lib/holo/support.svelte";
  import PageBack from "../PageBack.svelte";
  import { provideDesign } from "../../lib/designs";
  import { applyTheme, forcedTheme, gaugesOf, resolveLook } from "../../lib/themes";
  import Customize from "../Customize.svelte";
  import { themeStore } from "../../lib/look/store.svelte";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import { screenOf } from "../../lib/custom/model";
  import { pageSize } from "../../lib/fill.svelte";
  import { ownCard, showingOf } from "../../lib/look/card";
  import { usePcLook, wornOn } from "../../lib/look/hub.svelte";
  import { asPC } from "../../lib/remote.svelte";
  import { Trends } from "../../lib/trends.svelte";
  import type { Account, HubMode } from "../../lib/types";
  import AccountDialog from "./AccountDialog.svelte";
  import AdminDialog from "./AdminDialog.svelte";
  import Cards from "./Cards.svelte";
  import FleetBar from "./FleetBar.svelte";
  import MemberView from "./MemberView.svelte";
  import { keepAwake } from "../../lib/wakelock.svelte";
  import Overview from "./Overview.svelte";
  import { fetchHangar, type Hangar } from "../../lib/fleetyards";
  import { commandOps, crewOf, liveOpOf, myOp, undecided } from "../../lib/command";
  import { crewRoleName } from "../../lib/actions/crew";
  import { api } from "../../lib/api";
  import CommandView from "./CommandView.svelte";
  import HangarView from "./HangarView.svelte";
  import LooksView from "./LooksView.svelte";
  import OpsView from "./OpsView.svelte";
  import Roster from "./Roster.svelte";
  import WingsDialog from "./WingsDialog.svelte";
  import { phone, pickSheet } from "../../lib/phone.svelte";
  import { TIP_URL } from "../../lib/tip";
  import { DISCORD_URL } from "../../lib/help";
  import PhoneNav, { ICONS, type PhoneSection } from "../PhoneNav.svelte";
  import PhonePick, { type Place } from "../PhonePick.svelte";
  import DockRail from "../DockRail.svelte";
  import { chosen } from "../../lib/alerts";
  import { keyed } from "../../lib/keys";
  import { opsLine, rosterLine } from "../../lib/fleetplaces";
  import { OP_TAB_EVENT, takeOpTab } from "../../lib/optab";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import WhatsNew from "../WhatsNew.svelte";
  import LanguageQuestion from "../LanguageQuestion.svelte";
  import WhatsNewRow from "../WhatsNewRow.svelte";
  import { t } from "../../lib/lang/lang.svelte";

  let {
    mode,
    me,
    source,
    store: givenStore,
    embedded = false,
    localHub = null,
    viewOnly = false,
    defaultView = "overview",
    onBack,
    onHub,
    fleets = [],
    fleetHub = null,
    onPickFleet,
    wingAction,
    onSettings,
    opAction,
    hangarUrl,
    section,
    onSection,
    actions,
    actionsDock = "right",
  }: {
    mode: HubMode;
    me: Account;
    /** Where the fleet comes from: the hub (default) or a recording (the showcase). */
    source?: FleetConnection | DemoFleet;
    /** Shared preferences (the showcase's theme switcher drives the same store). */
    store?: PrefsStore;
    /** Inside another page: fills its box, themes only itself, leaves the address alone. */
    embedded?: boolean;
    /** Inside the cockpit (embedded): which of this PC's fleets, for Actions (decision 66). */
    localHub?: string | null;
    /** The cockpit on a paired device without Full control (decisions 21, 68): see, don't change. */
    viewOnly?: boolean;
    /** What the main area shows with nobody open, until the viewer picks. */
    defaultView?: "overview" | "cards";
    /** In the cockpit page: back to your own dashboard; open the hub's page. */
    onBack?: () => void;
    onHub?: () => void;
    /** The cockpit page, in several fleets: which one this is, and switching. */
    fleets?: { hub: string; label: string }[];
    fleetHub?: string | null;
    onPickFleet?: (hub: string) => void;
    /** The cockpit page: join, leave or fly with a wing through this PC (decision 34). */
    wingAction?: (action: "join" | "leave" | "fly", wing: number) => Promise<unknown>;
    /** The cockpit page: open Fleet settings (the hub's /manage) on a section (decision 35). */
    onSettings?: (section: string) => void;
    /** The cockpit page: sign up for an op through this PC (decision 36). */
    opAction?: (body: Record<string, unknown>) => Promise<unknown>;
    /** Where FleetYards' data comes from: the hub's /api/fleetyards, or the agent's relay. */
    hangarUrl?: string;
    /** In the cockpit's phone layout: which of its sections this is (spec decision 67). */
    section?: "roster" | "ops" | "hangar";
    /** The cockpit's phone layout has Ops inside Fleet (decision 292.1): the places to
     * pick (PhonePick) gain Ops, and pick it here. */
    onSection?: (s: "roster" | "ops") => void;
    /** The cockpit page: your own Actions, docked to an edge under the top bar (364.3). */
    actions?: Snippet;
    actionsDock?: ActionsDock;
  } = $props();

  // Overview (totals, ships, activity) or Cards (everyone's numbers), remembered per browser.
  type View = "overview" | "cards" | "ops" | "hangar" | "command" | "looks";
  function savedView(): View {
    try {
      const v = localStorage.getItem("ft.fleet.view");
      if (v === "overview" || v === "cards" || v === "ops" || v === "hangar" || v === "command" || v === "looks") return v;
    } catch {
      /* storage unavailable */
    }
    return untrack(() => defaultView);
  }
  let view = $state<View>(savedView());
  function setView(v: View) {
    view = v;
    try {
      localStorage.setItem("ft.fleet.view", v);
    } catch {
      /* fine */
    }
  }

  const fleet = untrack(() => source) ?? new FleetConnection();
  const demo = untrack(() => source) !== undefined;
  const trends = new Trends();
  const store = untrack(() => givenStore) ?? new PrefsStore();
  const prefs = $derived(store.value);
  let now = $state(Date.now());
  let root: HTMLDivElement;
  // ?account, ?admin or ?wings opens that dialog on load (links from docs, screenshots).
  const q = new URLSearchParams(location.search);
  let customizing = $state(!untrack(() => embedded) && q.has("customize"));
  let dialog = $state<"account" | "admin" | "wings" | "whatsnew" | null>(
    untrack(() => embedded)
      ? null
      : q.has("admin") && untrack(() => me.role) === "admin"
        ? "admin"
        : q.has("account")
          ? "account"
          : q.has("wings") && !untrack(() => source)
            ? "wings"
            : null,
  );

  // The open member lives in the address (#m=<id>), so Back returns to the fleet; an op
  // too (#op=<id>: the links bots post).
  function fromHash(): string | null {
    const m = /^#m=(.+)$/.exec(location.hash);
    return m ? decodeURIComponent(m[1]) : null;
  }
  function opFromHash(): number | null {
    const m = /^#op=(\d+)$/.exec(location.hash);
    return m ? Number(m[1]) : null;
  }
  const opAtStart = untrack(() => embedded) ? null : opFromHash();
  let opOpen = $state<number | null>(opAtStart);
  if (opAtStart !== null) view = "ops";

  // The phone layout (spec decision 67): one section at a time. The hub's page has its own
  // bar (Roster, Overview, Ops, Hangar, More); in the cockpit, its bar picks (`section`).
  // A member opens over the roster; Ops shows your op, with All ops beside it. The roster's
  // section holds the roster, the cards and the looks, on both pages (issue #153), picked from
  // a sheet (decision 358.1).
  type PhoneSec = "roster" | "overview" | "ops" | "hangar" | "cards" | "looks" | "more";
  let hubSection = $state<PhoneSec>(opAtStart !== null ? "ops" : "roster");
  let rosterPick = $state<"roster" | "cards" | "looks">("roster");
  const phoneSec = $derived.by<PhoneSec>(() => {
    const s = embedded ? (section ?? "roster") : hubSection;
    return s === "roster" ? rosterPick : s;
  });
  let opsPick = $state<"op" | "all">(opAtStart !== null ? "all" : "op");
  function openOp(id: number | null) {
    opOpen = id;
    if (!embedded) {
      if (id !== null) history.pushState(null, "", `#op=${id}`);
      else if (location.hash.startsWith("#op=")) history.pushState(null, "", location.pathname);
    }
  }
  function open(id: string | null) {
    if (id === fleet.focus) return;
    if (!embedded) {
      const hash = id ? `#m=${encodeURIComponent(id)}` : " ";
      history.pushState(null, "", hash === " " ? location.pathname : hash);
    }
    fleet.open(id);
  }

  // Back to the fleet: Esc (unless a dialog or the Customize drawer has it), or clicking
  // the open member in the roster again.
  // Something open in the docked Actions has Esc first: its menu, its editor, a lifted cover.
  // (Looked at before anybody answers the key, since that closes it.)
  let openThere = false;
  function beforeKey(e: KeyboardEvent) {
    openThere =
      e.key === "Escape" && !!actions && !!document.querySelector('[aria-modal="true"], .drawer [aria-expanded="true"], .drawer .act.open');
  }
  function onKey(e: KeyboardEvent) {
    if (e.key !== "Escape" || openThere || customizing || dialog || pickSheet.open) return;
    if (fleet.focus) open(null);
    else onBack?.(); // the cockpit page: Esc on the fleet goes back to your dashboard
  }
  function toggle(id: string) {
    open(id === fleet.focus ? null : id);
  }

  onMount(() => {
    const stop = fleet.start();
    const aside = () => (customizing = false); // a theme is opened in the editor (the cockpit page)
    addEventListener("sg:theme", aside);
    const onPop = () => {
      fleet.open(fromHash());
      opOpen = opFromHash();
      if (opOpen !== null) {
        view = "ops";
        // On a phone the section shows it, as when the page opens on a link.
        hubSection = "ops";
        opsPick = "all";
      }
    };
    if (!embedded) {
      fleet.open(fromHash());
      addEventListener("popstate", onPop);
      addEventListener("hashchange", onPop); // a pasted #op= link while the page is open
    }
    const timer = setInterval(() => (now = Date.now()), 1000);
    // The cockpit's Op panel asked for the op's tab (decision 260.1).
    const toOpTab = () => {
      if (!takeOpTab()) return;
      if (fleet.focus) open(null);
      setView("command");
      opsPick = "op";
      pickedOp = null;
    };
    toOpTab();
    addEventListener(OP_TAB_EVENT, toOpTab);
    return () => {
      removeEventListener("sg:theme", aside);
      removeEventListener(OP_TAB_EVENT, toOpTab);
      stop();
      removeEventListener("popstate", onPop);
      removeEventListener("hashchange", onPop);
      clearInterval(timer);
    };
  });

  $effect(() => {
    fleet.focus; // a different member: start their trends afresh
    untrack(() => trends.clear());
  });
  $effect(() => {
    const snap = fleet.focusSnap;
    untrack(() => trends.push(snap));
  });
  // The fleet page wears your own theme and design; with Follow the ship, each member's card
  // and their open panel wear their ship's maker.
  const forced = forcedTheme();
  // (yours whatever ship you're in: no ship's class to follow)
  const own = $derived(resolveLook(prefs, null));
  const theme = $derived(forced.theme ?? own.theme);
  const scheme = $derived(forced.scheme ?? prefs.scheme);
  const pageDesign = $derived(forced.design ?? own.design);
  provideDesign(() => pageDesign, () => gaugesOf(theme, pageDesign));
  // Your own layouts and themes on the hub's page (decision 307.2): what your PC gave it.
  const onHubPage = untrack(() => !embedded) && !demo;
  if (onHubPage) usePcLook(fleet, store);
  // Your own card has your own instruments whoever else sees them: from the PC here in the
  // cockpit, from the hub on its page.
  const myCard = $derived.by(() => {
    if (onHubPage) return ownCard(fleet.ownLook?.showing);
    if (!localHub) return null;
    const open = layoutStore.all.map(({ private: _, ...l }) => l);
    return ownCard(showingOf(prefs, open, themeStore.all, screenOf(pageSize().w, pageSize().h, phone.on)));
  });
  const cardLooks = $derived(!prefs.theirCards ? {} : myCard ? { ...fleet.looks, [me.id]: myCard } : fleet.looks);
  // What others let you take a copy of: asked of the hub, or in the cockpit through this PC,
  // where it can go straight into your own.
  const lookHub = $derived(onHubPage ? null : (localHub ?? ""));
  const mayAddLooks = $derived(!!localHub && asPC() && themeStore.loaded && layoutStore.loaded);
  const toSave = $derived((onHubPage || !!localHub) && Object.entries(fleet.looks).some(([id, l]) => l.save && id !== me.id && fleet.roster[id]));
  // The hub's admin can switch FleetYards' ship models off for its fleet page (decision 53).
  $effect(() => {
    if (!embedded && !demo) modelsAllowed.fleetyards = mode.ship_models !== false;
  });
  $effect(() => {
    if (embedded) {
      if (root) applyTheme(root, theme, scheme, pageDesign);
    } else {
      applyTheme(document.documentElement, theme, scheme, pageDesign);
      document.documentElement.classList.toggle("fx", prefs.effects);
    }
  });
  $effect(() => {
    JSON.stringify(store.value); // track every preference
    if (!demo) store.save();
  });
  $effect(() => {
    if (!demo) keepAwake(store.value.awake);
  });
  $effect(() => {
    if (fleet.signedOut) location.reload(); // back to the sign-in page
  });

  const rows = $derived(Object.values(fleet.roster));
  // The wing you fly with: the hub says, on your roster row; without a PC linked, the first
  // you're in.
  const myWing = $derived(
    fleet.roster[me.id]?.wing ?? fleet.wings.find((w) => w.members.some((m) => m.id === me.id))?.id ?? null,
  );
  // Ops: on the hub's page and in the cockpit, on the PC (it has onHub) or a paired device
  // (onHub only with Full control, so viewOnly says so), not the showcase (no hub behind it).
  const showOps = !demo || !!untrack(() => onHub) || untrack(() => viewOnly);
  // FleetYards' data (decision 38), when the hub has it on: asked once, and on the tab.
  const fyUrl = untrack(() => hangarUrl) ?? (demo ? null : "/api/fleetyards");
  let hangar = $state<Hangar>({ on: false });
  function loadHangar() {
    if (fyUrl) void fetchHangar(fyUrl).then((h) => (hangar = h));
  }
  onMount(loadHangar);
  const liveOps = $derived(fleet.ops.some((o) => o.state === "live"));
  // The op's own tab (decisions 39, 44), named after it: your op (live, just ended, or your
  // next one); without one, a live op (or one due within the hour) to watch.
  const yourOp = $derived(showOps ? myOp(fleet.ops, me.id, now) : undefined);
  const watching = $derived(showOps ? commandOps(fleet.ops, now) : []);
  // An op opened from Live now (or the tab's picker) shows instead, while it's live.
  let pickedOp = $state<number | null>(null);
  const tabOp = $derived(
    watching.find((o) => o.id === pickedOp) ?? yourOp ?? watching[0],
  );
  // What the main area shows: the tab picked, or on a phone the section.
  const shownView = $derived.by<View>(() => {
    if (!phone.on || phoneSec === "roster" || phoneSec === "more") return view;
    if (phoneSec === "ops") return opsPick === "op" && tabOp ? "command" : "ops";
    return phoneSec;
  });
  function pickRoster(pick: "roster" | "cards" | "looks") {
    rosterPick = pick;
    if (fleet.focus) open(null);
    scrollTo(0, 0);
  }
  // The places in the roster's section, and Ops in the cockpit (decision 292.1).
  const places = $derived<Place[]>([
    { id: "roster", name: t("fleet.board.tab.roster"), icon: ICONS.roster, line: rosterLine(rows) },
    { id: "cards", name: t("fleet.board.tab.cards"), icon: ICONS.cards, line: { text: t("fleet.board.place.cards"), live: false } },
    ...(onSection ? [{ id: "ops", name: t("fleet.board.tab.ops"), icon: ICONS.ops, line: opsLine(fleet.ops, now, tabOp) }] : []),
    ...(toSave ? [{ id: "looks", name: t("fleet.board.tab.looks"), icon: ICONS.looks, line: { text: t("fleet.board.place.looks"), live: false } }] : []),
  ]);
  function pickPlace(id: string) {
    if (id === "ops") return onSection?.("ops");
    if (phoneSec === "ops") onSection?.("roster");
    pickRoster(id as typeof rosterPick);
  }
  // The section tapped again with a member open over it: back to it first.
  $effect(() => {
    if (!pickSheet.open || !phone.on || !fleet.focus) return;
    pickSheet.open = false;
    untrack(() => open(null));
  });
  function pickSection(id: string) {
    if (id === "roster" && picking && !customizing) return void (pickSheet.open = true);
    hubSection = id as PhoneSec;
    if (fleet.focus) open(null);
    if (id === "hangar") loadHangar();
    scrollTo(0, 0);
  }
  // The cockpit's bar changed section: whoever was open closes.
  $effect(() => {
    if (!section) return;
    const s = section;
    untrack(() => {
      if (fleet.focus) fleet.open(null);
      if (s === "hangar") loadHangar();
    });
  });
  const phoneSections = $derived<PhoneSection[]>([
    { id: "roster", label: t("fleet.board.section.roster"), icon: ICONS.roster },
    { id: "overview", label: t("fleet.board.section.overview"), icon: ICONS.overview },
    ...(showOps ? [{ id: "ops", label: t("fleet.board.section.ops"), icon: ICONS.ops, dot: liveOps ? ("good" as const) : null }] : []),
    ...(hangar.on ? [{ id: "hangar", label: t("fleet.board.section.hangar"), icon: ICONS.hangar }] : []),
    { id: "more", label: t("fleet.board.section.more"), icon: ICONS.more },
  ]);
  const tabOthers = $derived(
    [...watching, ...(yourOp ? [yourOp] : [])].filter((o, i, all) => o.id !== tabOp?.id && all.findIndex((x) => x.id === o.id) === i),
  );
  // Two of your ops live and you haven't said which you're on (decision 47): ask.
  const deciding = $derived(showOps && !viewOnly ? undecided(fleet.ops, me.id) : []);
  async function beOn(id: number) {
    try {
      if (opAction && !manageWings) await opAction({ action: "on", op: id });
      else await api("POST", `/api/ops/${id}/on`);
      pickedOp = null;
    } catch {
      /* the next ops message says how it stands */
    }
  }
  // On ops (decision 48): while one is live, how many online are on one.
  const onOps = $derived.by(() => {
    if (!showOps || !fleet.ops.some((o) => o.state === "live")) return null;
    const of = liveOpOf(fleet.ops);
    return rows.filter((r) => r.presence !== "offline" && of.has(r.id)).length;
  });
  // While you're on a live op, the top bar's alarms are only about its people.
  const alarmOnly = $derived(yourOp?.state === "live" && !(yourOp.away ?? []).includes(me.id) ? crewOf(yourOp) : null);
  // Wings are managed on the hub's page (not the showcase, not the cockpit's relay); the
  // cockpit does your own: join, leave, fly with.
  const manageWings = !demo && !untrack(() => onHub);
  const wingsDialog = manageWings || !!untrack(() => wingAction);
  let wingOpen = $state<number | null>(null);
  function openWings(id: number | null = null) {
    wingOpen = id;
    dialog = "wings";
  }
  const myShard = $derived(fleet.roster[me.id]?.location?.shard ?? null);
  // The folded roster's dot: someone online has a warning (the lights this browser chose).
  const rosterWarn = $derived(
    rows.some((m) => {
      if (m.presence === "offline" || !m.ship) return false;
      const lit = m.ship.alerts ?? Object.fromEntries((m.ship.fleet_lights ?? []).map((l) => [l, "major" as const]));
      return chosen(lit, prefs.alerts.fleet).warning.length > 0;
    }),
  );
  const member = $derived(fleet.focus ? (fleet.roster[fleet.focus] ?? null) : null);
  /** On a phone, somewhere the button picks from (PhonePick); not under an open member. */
  const picking = $derived(phone.on && !member && places.some((p) => p.id === phoneSec));
  // Depends on the events and who's open, not on their roster row (that changes constantly).
  const memberEvents = $derived(fleet.focus ? fleet.eventsOf(fleet.focus) : []);

  async function signOut() {
    await fetch("/auth/logout", { method: "POST" });
    location.href = "/";
  }
</script>

<svelte:window onkeydowncapture={beforeKey} onkeydown={onKey} />

{#if !embedded}<PageBack {theme} {scheme} design={pageDesign} effects={prefs.effects} />{/if}
<div class="board" class:embedded class:paged={!!theme.mine?.[scheme].page} bind:this={root}>
  <main class:detail={!!member} class:phone={phone.on} class:acting={!!actions} class="sec-{phoneSec} act-{actionsDock}">
    <FleetBar
      alerts={prefs.alerts.fleet}
      only={alarmOnly}
      {onOps}
      org={mode.org}
      {me}
      {rows}
      {demo}
      socket={fleet.socket}
      onOpen={open}
      onAccount={() => (dialog = "account")}
      onAdmin={() => (dialog = "admin")}
      onWings={wingsDialog ? () => openWings() : undefined}
      wings={fleet.wings}
      {myWing}
      {onSettings}
      onCustomize={() => (customizing = true)}
      onSignOut={signOut}
      {onBack}
      {onHub}
      {fleets}
      {fleetHub}
      {onPickFleet}
    />
    <div class="body" class:folded={!prefs.rosterOpen} class:picking>
      {#if picking}
        <PhonePick title={t("fleet.board.tablist.fleet")} what={t("fleet.board.tablist.fleet")} {places} at={phoneSec} mark={onSection && liveOps && phoneSec !== "ops" ? t("fleet.board.live.mark") : null} onPick={pickPlace} />
      {/if}
      <aside>
        {#if !prefs.rosterOpen}
          <!-- Folded (spec decision 69): a bar down the edge, the whole of it opening the roster. -->
          <div class="rail">
            <DockRail edge="left" name={t("fleet.board.rail.name")} title={t("dock.show.roster")} onOpen={() => (prefs.rosterOpen = true)}>
              {#if rosterWarn}<i class="warn-dot" title={t("fleet.board.rail.warning")}></i>{/if}
              <b class="num online" title={t("fleet.board.rail.online")}>{rows.filter((r) => r.presence !== "offline").length}</b>
            </DockRail>
          </div>
        {/if}
        <div class="roster-slot">
        <Roster
          {rows}
          focus={fleet.focus}
          {myShard}
          {now}
          wings={fleet.wings}
          {myWing}
          ranks={fleet.ranks}
          ops={showOps ? fleet.ops : []}
          me={me.id}
          onOpen={toggle}
          onHide={phone.on ? undefined : () => (prefs.rosterOpen = false)}
        />
        </div>
      </aside>
      <section class="main">
        {#if member}
          {#key member.id}
          <MemberView
            {member}
            snap={fleet.focusSnap}
            events={memberEvents}
            {trends}
            {prefs}
            {now}
            {myShard}
            isMe={member.id === me.id}
            crewRole={fleet.crew.find((c) => c.member === member.id)?.role ?? null}
            local={embedded ? { hub: localHub } : null}
            onClose={() => open(null)}
            nameOf={(id) => fleet.roster[id]?.name}
            inLiveOp={showOps && myOp(fleet.ops, member.id, now)?.state === "live"}
            theirs={fleet.looks[member.id] ?? null}
            page={fleet.focusLook}
            {lookHub}
            {mayAddLooks}
            wing={fleet instanceof FleetConnection ? fleet : null}
          />
          {/key}
        {:else if phone.on && phoneSec === "roster"}
          <!-- A phone's Roster is the list alone: this area isn't shown there (the rule
               below), so the view it would hold isn't built and kept up to date, ten times
               a second, for nobody (spec decision 82). -->
        {:else if phone.on && phoneSec === "more"}
          <!-- The phone layout's More (spec decision 67): what the account menu holds. -->
          <div class="phone-more">
            <Group>
                {#if wingsDialog}
                <Row label={t("fleet.bar.menu.wings")} hint={t("fleet.board.more.wings.hint")}>
                  <button type="button" class="set-btn" onclick={() => openWings()}>{t("kit.open")}</button>
                </Row>
              {/if}
              <Row label={t("fleet.board.more.look.label")} hint={t("fleet.board.more.look.hint")}>
                <button type="button" class="set-btn" onclick={() => (customizing = true)}>{t("kit.open")}</button>
              </Row>
              {#if !embedded}<WhatsNewRow onOpen={() => (dialog = "whatsnew")} />{/if}
            </Group>
            <Group>
              {#if !demo}
                <Row label={t("fleet.bar.menu.account")} hint={me.name}>
                  <button type="button" class="set-btn" onclick={() => (dialog = "account")}>{t("kit.open")}</button>
                </Row>
              {/if}
              {#if onSettings}
                <Row label={t("fleet.bar.menu.settings")}>
                  <button type="button" class="set-btn" onclick={() => onSettings("account")}>{t("kit.open")}</button>
                </Row>
              {/if}
              {#if me.role === "admin" && !demo && !onSettings}
                <Row label={t("fleet.bar.menu.admin")} hint={t("fleet.board.more.admin.hint")}>
                  <button type="button" class="set-btn" onclick={() => (dialog = "admin")}>{t("kit.open")}</button>
                </Row>
              {/if}
              <Row label={t("more.help.label")} hint={t("more.help.hint")}>
                <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
              </Row>
              <Row label={t("more.tip.label")} hint={t("more.tip.hint")}>
                <a class="set-btn" href={TIP_URL} target="_blank" rel="noopener noreferrer">{t("tip.label")}</a>
              </Row>
              {#if !demo}
                <Row label={t("fleet.bar.menu.sign_out")}>
                  <button type="button" class="set-btn" onclick={signOut}>{t("fleet.bar.menu.sign_out")}</button>
                </Row>
              {/if}
            </Group>
          </div>
        {:else}
          <!-- One row of the page area: the prompt (if any) and the tabs. -->
          <div class="tabsrow">
          {#if fleet.crew.length}
            <div class="deciding crewing">
              {#each keyed(fleet.crew, (x) => x.member) as { e: c, key } (key)}
                <span>{t("fleet.board.crew.on", { name: c.name, role: crewRoleName(c.role) ?? c.role })}</span>
                <button onclick={() => open(c.member)}>{t("fleet.board.crew.open")}</button>
              {/each}
            </div>
          {/if}
          {#if deciding.length}
            <div class="deciding" role="alert">
              <span>{t("fleet.board.deciding", { n: deciding.length })}</span>
              {#each deciding as o (o.id)}<button onclick={() => beOn(o.id)}>{o.title}</button>{/each}
            </div>
          {/if}
          {#if phone.on}
            {#if phoneSec === "ops" && tabOp}
              <div class="view-tabs views" use:slides={shownView} use:snug role="tablist" aria-label={t("fleet.board.tablist.ops")}>
                <button class="tap optab" role="tab" aria-selected={shownView === "command"} class:on={shownView === "command"} onclick={() => (opsPick = "op")}
                  ><span class="optitle">{tabOp.title}</span>{#if tabOp.state === "live"}<span class="live-dot" title={t("fleet.board.live.this")}></span>{/if}</button
                >
                <button class="tap" role="tab" aria-selected={shownView === "ops"} class:on={shownView === "ops"} onclick={() => (opsPick = "all")}>{t("fleet.board.tab.all_ops")}</button>
              </div>
            {/if}
          {:else}
          <div class="view-tabs views" use:slides={view} use:snug role="tablist" aria-label={t("fleet.board.tablist.view")}>
            <button class="tap" role="tab" aria-selected={view === "overview"} class:on={view === "overview"} onclick={() => setView("overview")}
              >{t("fleet.board.tab.overview")}</button
            >
            <button class="tap" role="tab" aria-selected={view === "cards"} class:on={view === "cards"} onclick={() => setView("cards")}
              >{t("fleet.board.tab.cards")}</button
            >
            {#if showOps}
              <button class="tap" role="tab" aria-selected={view === "ops"} class:on={view === "ops"} onclick={() => setView("ops")}
                >{t("fleet.board.tab.ops")}{#if liveOps}<span class="live-dot" title={t("fleet.board.live.any")}></span>{/if}</button
              >
            {/if}
            {#if tabOp}
              <button
                class="tap optab"
                role="tab"
                aria-selected={view === "command"}
                class:on={view === "command"}
                title={tabOp.title}
                onclick={() => setView("command")}
                ><span class="optitle">{tabOp.title}</span>{#if tabOp.state === "live"}<span class="live-dot" title={t("fleet.board.live.this")}></span>{/if}</button
              >
            {/if}
            {#if hangar.on}
              <button class="tap" role="tab" aria-selected={view === "hangar"} class:on={view === "hangar"} onclick={() => (setView("hangar"), loadHangar())}
                >{t("fleet.board.tab.hangar")}</button
              >
            {/if}
            {#if toSave}
              <button class="tap" role="tab" aria-selected={view === "looks"} class:on={view === "looks"} onclick={() => setView("looks")}>{t("fleet.board.tab.looks")}</button>
            {/if}
          </div>
          {/if}
          </div>
          {#if shownView === "command" && tabOp}
            <CommandView
              op={tabOp}
              others={tabOthers}
              onPick={(id) => (pickedOp = id === yourOp?.id ? null : id)}
              onOpenOp={(id) => (setView("ops"), (opsPick = "all"), openOp(id))}
              wings={fleet.wings}
              roster={fleet.roster}
              events={fleet.events}
              {me}
              officerCan={mode.officer_can ?? []}
              {now}
              {hangar}
              act={manageWings ? undefined : opAction}
              {viewOnly}
              ranks={fleet.ranks}
              onOpenMember={open}
              looks={cardLooks}
              {prefs}
            />
          {:else if shownView === "looks" && toSave}
            <LooksView {rows} looks={fleet.looks} hub={lookHub} {prefs} {scheme} mayAdd={mayAddLooks} />
          {:else if shownView === "hangar" && hangar.on}
            <HangarView {hangar} {rows} {now} />
          {:else if shownView === "ops" && showOps}
            <OpsView
              ops={fleet.ops}
              wings={fleet.wings}
              {rows}
              {me}
              officerCan={mode.officer_can ?? []}
              {now}
              openId={opOpen}
              onOpenOp={openOp}
              {hangar}
              signupAct={manageWings ? undefined : opAction}
              {viewOnly}
              onOpenLive={(id) => ((pickedOp = id), (opsPick = "op"), setView("command"))}
            />
          {:else if shownView === "cards"}
            <Cards
              {rows}
              meId={me.id}
              {myShard}
              {prefs}
              {now}
              onOpen={open}
              orderKey={fleetHub ?? location.host}
              wings={fleet.wings}
              {myWing}
              ranks={fleet.ranks}
              events={fleet.events}
              looks={cardLooks}
            />
          {:else}
            <Overview
              roster={fleet.roster}
              events={fleet.events}
              {now}
              destroyed={prefs.destroyed}
              onOpen={open}
              wings={fleet.wings}
              {myWing}
              onWing={wingsDialog ? openWings : undefined}
              ops={showOps ? fleet.ops : []}
            />
          {/if}
        {/if}
      </section>
    </div>
    {@render actions?.()}
  </main>

  {#if phone.on && !embedded}
    <PhoneNav sections={phoneSections} active={phoneSec === "cards" || phoneSec === "looks" ? "roster" : phoneSec} onPick={pickSection} />
  {/if}

  <!-- The hub's own page asks once too (decision 344.2); inside the cockpit, the cockpit does. -->
  {#if onHubPage}<LanguageQuestion {prefs} hold={customizing || dialog !== null} />{/if}

  {#if customizing}
    <Customize {store} compact={false} selfAlerts={embedded} tools={embedded} fleet likePc={onHubPage && !!wornOn(fleet.ownLook)} editThemes={embedded && asPC() && themeStore.loaded} onClose={() => (customizing = false)} onWhatsNew={embedded ? undefined : () => (dialog = "whatsnew")} />
  {/if}

  {#if dialog === "whatsnew"}
    <WhatsNew onClose={() => (dialog = null)} />
  {:else if dialog === "account"}
    <AccountDialog {me} discord={mode.discord} fleetyards={!!mode.fleetyards} onClose={() => (dialog = null)} />
  {:else if dialog === "admin"}
    <AdminDialog {me} onClose={() => (dialog = null)} />
  {:else if dialog === "wings"}
    <WingsDialog
      {me}
      officerCan={mode.officer_can ?? []}
      pickupStarters={mode.pickup_starters ?? "members"}
      wings={fleet.wings}
      {rows}
      {myWing}
      open={wingOpen}
      act={manageWings ? undefined : wingAction}
      onHub={onSettings ? () => onSettings(wingOpen != null ? `wings/${wingOpen}` : "wings") : onHub}
      onClose={() => (dialog = null)}
    />
  {/if}
</div>

<style>
  .board.embedded {
    height: 100%;
    background: radial-gradient(900px 500px at 70% -10%, color-mix(in srgb, var(--accent) 9%, var(--bg)) 0%, transparent 60%), var(--bg);
    color: var(--text);
    font-family: var(--font);
    color-scheme: inherit;
  }
  main {
    max-width: 2200px;
    margin: 0 auto;
    /* The cockpit's (App.svelte): the two top bars line up, so Cockpit | Fleet stays put. */
    padding: 8px clamp(8px, calc(1.2vw / var(--z, 1)), 16px);
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: var(--gap);
  }
  .embedded main {
    height: 100%;
  }
  /* Your Actions docked beside the page (the cockpit's fleet view), under the top bar. */
  main.acting.act-right {
    grid-template: auto minmax(0, 1fr) / minmax(0, 1fr) auto;
    grid-template-areas: "bar bar" "body acts";
  }
  main.acting.act-left {
    grid-template: auto minmax(0, 1fr) / auto minmax(0, 1fr);
    grid-template-areas: "bar bar" "acts body";
  }
  main.acting.act-top {
    grid-template: auto auto minmax(0, 1fr) / minmax(0, 1fr);
    grid-template-areas: "bar" "acts" "body";
  }
  main.acting.act-bottom {
    grid-template: auto minmax(0, 1fr) auto / minmax(0, 1fr);
    grid-template-areas: "bar" "body" "acts";
  }
  main.acting > :global(.topbar) {
    grid-area: bar;
  }
  main.acting > .body {
    grid-area: body;
  }
  main.acting > :global(:is(.drawer, .rail)) {
    grid-area: acts;
  }
  .body {
    display: grid;
    grid-template-columns: 320px minmax(0, 1fr);
    gap: var(--gap);
    min-height: 0;
  }
  aside {
    position: relative;
    min-height: 0;
  }
  /* A theme the player made has a page background of its own (PageBack, behind this). */
  .board.paged,
  .board.paged .main {
    background: none;
  }
  .roster-slot {
    height: 100%;
  }
  /* The roster folded to a rail (its button, or the rail to open it again). */
  /* As wide as the rail makes itself (32px, 44px on a touch screen: DockRail), as the
     cockpit's Actions rail is: a set 32px let the touch one run under the page beside it. */
  .body.folded {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .folded .roster-slot {
    display: none;
  }
  .rail {
    height: 100%;
  }
  .warn-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--bad);
  }
  .online {
    color: var(--good);
  }
  .main {
    min-height: 0;
    overflow-y: auto;
    overflow-x: hidden;
    display: grid;
    /* (never wider than its room, however long a row of tabs' words are in a language) */
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr);
    align-content: start;
  }
  .main:has(> :global(.member)) {
    display: block;
  }
  /* Cards that don't fit scroll here. The scrollbar's room is kept while they do: with a
     scrollbar that comes and goes by itself, the browser lays every card out twice each
     time a number on one changes (a tenth of the time per pass with its room kept). Only
     then, so nothing shifts when the cards fit. */
  .main:has(:global(.cards.flow)) {
    scrollbar-gutter: stable;
  }
  /* A member's dashboard filling the space (MemberView): it lays itself out, no scroll. */
  .main:has(> :global(.member.fill)) {
    overflow: hidden;
  }
  /* the view tabs (app.css .view-tabs): space under them */
  .views {
    margin-bottom: var(--gap);
  }
  .tabsrow {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
  }
  .deciding {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    margin-bottom: 6px;
    padding: 6px 10px;
    border: 1px solid var(--warn);
    border-radius: var(--radius);
    font-size: 0.85rem;
  }
  .deciding button {
    border: 1px solid var(--accent);
    background: var(--bg-2);
    color: var(--text);
    border-radius: var(--radius-sm);
    padding: 2px 10px;
    cursor: pointer;
  }
  .optab {
    display: inline-flex;
    align-items: center;
    max-width: 16em;
  }
  .optitle {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .live-dot {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-left: 6px;
    border-radius: 50%;
    background: var(--good);
    vertical-align: 1px;
  }
  @container page (max-width: 1100px) {
    .body:not(.folded) {
      grid-template-columns: 270px minmax(0, 1fr);
    }
  }
  /* The phone layout (spec decision 67): one section at a time, the page scrolling. The
     roster is its own section, a member opens over it full screen. The doubled classes
     outrank the narrow-page rules below, which can apply at the same time. */
  main.phone {
    height: auto;
    min-height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom) - var(--phone-nav-h, 0px));
    padding: 6px 8px 10px;
  }
  .embedded main.phone {
    min-height: 100%;
  }
  main.phone .body.body {
    grid-template-columns: minmax(0, 1fr);
  }
  /* The button that picks a place (PhonePick), and the place under it. */
  main.phone .body.picking {
    grid-template-rows: auto minmax(0, 1fr);
  }
  main.phone .body > :global(.pick.pick) {
    margin-bottom: 0;
  }
  main.phone .rail.rail {
    display: none;
  }
  main.phone .folded .roster-slot.roster-slot {
    display: block;
  }
  main.phone.phone aside {
    height: auto;
    display: flex;
    flex-direction: column;
  }
  /* Under the button that picks a place: the rest of the screen, never under the bar. */
  main.phone .roster-slot.roster-slot {
    flex: 1 1 auto;
    min-height: 0;
    height: auto;
  }
  main.phone.phone:not(.sec-roster) aside,
  main.phone.phone.detail aside,
  main.phone.phone.sec-roster:not(.detail) .main {
    display: none;
  }
  main.phone.phone:not(.sec-roster):not(.detail) .main {
    display: grid;
  }
  main.phone .main {
    overflow: visible;
  }
  /* What More holds: the tip link, and on the hub's page the account menu. The counts are
     the Overview's. */
  .board:not(.embedded) main.phone :global(.topbar .me),
  main.phone :global(.topbar .tip),
  main.phone :global(.topbar .counts) {
    display: none;
  }
  .phone-more {
    display: grid;
    gap: 14px;
    max-width: 640px;
    width: 100%;
    margin: 0 auto;
  }
  a.set-btn {
    text-decoration: none;
  }

  /* Phones: the roster is the page; a member opens full screen. */
  @container page (max-width: 760px) {
    main {
      height: auto;
      min-height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    }
    .embedded main {
      min-height: 100%;
    }
    /* Both states, so this outranks the roster column above (.body:not(.folded)): else a
       member opened with the roster unfolded got only the roster's 270px. */
    .body:not(.folded),
    .body.folded {
      grid-template-columns: minmax(0, 1fr);
    }
    /* Phones: the roster is the page; folding doesn't apply. */
    .folded .roster-slot {
      display: block;
    }
    .rail {
      display: none;
    }
    main.detail aside,
    main:not(.detail) .main {
      display: none;
    }
    aside {
      height: calc(100dvh / var(--z, 1) - 70px - var(--safe-top) - var(--safe-bottom));
    }
    .embedded aside {
      height: 620px;
    }
  }
</style>
