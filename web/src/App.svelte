<script lang="ts">
  import { fade, USUAL } from "./lib/motion";
  import { onMount, untrack } from "svelte";
  import type { PanelCtx } from "./lib/context";
  import { FleetConnection } from "./lib/fleet.svelte";
  import { fleetPick } from "./lib/fleetpick.svelte";
  import { openInDock, sideways, type Docked } from "./lib/actions/dock";
  import { actionsStore } from "./lib/actions/store.svelte";
  import { LiveConnection } from "./lib/live.svelte";
  import { asPC, view } from "./lib/remote.svelte";
  import { PrefsStore } from "./lib/prefs.svelte";
  import { provideDesign } from "./lib/designs";
  import { applyTheme, forcedTheme, gaugesOf, resolveLook } from "./lib/themes";
  import { Trends } from "./lib/trends.svelte";
  import PageBack from "./components/PageBack.svelte";
  import Customize, { settingsTab as settingsTabOf, type SettingsTab } from "./components/Customize.svelte";
  import Dashboard from "./components/Dashboard.svelte";
  import PanelFrame from "./components/PanelFrame.svelte";
  import ToolsLink from "./components/panels/ToolsLink.svelte";
  import ToolsPanel from "./components/panels/ToolsPanel.svelte";
  import ContentsDrawer from "./components/tools/mining/ContentsDrawer.svelte";
  import { watchActiveList } from "./lib/activelist.svelte";
  import { arrive, contents, leaveCockpit, miningNow } from "./lib/toolpanel.svelte";
  import LayoutEditor from "./components/custom/LayoutEditor.svelte";
  import NewTheme from "./components/look/NewTheme.svelte";
  import ThemeEditor from "./components/look/ThemeEditor.svelte";
  import LayoutView from "./components/custom/LayoutView.svelte";
  import NewLayout from "./components/custom/NewLayout.svelte";
  import Files from "./components/share/Files.svelte";
  import QuickRow from "./components/custom/QuickRow.svelte";
  import { AUTO, canSwitch, choices, needsFleet, screenOf, shownLayout, type CustomLayout } from "./lib/custom/model";
  import { fitsBar } from "./lib/custom/quick";
  import { starter, STARTERS } from "./lib/custom/starters";
  import { layoutStore } from "./lib/custom/store.svelte";
  import { themeStore } from "./lib/look/store.svelte";
  import { showingOf } from "./lib/look/card";
  import { sayShowing } from "./lib/look/showing";
  import FocusStrip from "./components/FocusStrip.svelte";
  import { COMBAT_HOLD_MS, inCombat, phaseOf, SPOTLIGHT } from "./lib/phase";
  import { autoDeck, DeckHold, isDeck, isLayout, type Deck, type FixedLayout } from "./lib/layouts";
  import { myOp } from "./lib/command";
  import LinkOffer from "./components/LinkOffer.svelte";
  import LooksQuestion from "./components/LooksQuestion.svelte";
  import LanguageQuestion from "./components/LanguageQuestion.svelte";
  import DeviceActionNotice from "./components/actions/DeviceActionNotice.svelte";
  import CrewDialog from "./components/actions/CrewDialog.svelte";
  import { CREW_ACTIONS } from "./lib/actions/crew";
  import CrewNotice from "./components/actions/CrewNotice.svelte";
  import LocalFleet from "./components/LocalFleet.svelte";
  import Radar from "./components/Radar.svelte";
  import ReplayBar from "./components/ReplayBar.svelte";
  import ReportProblem from "./components/ReportProblem.svelte";
  import WhatsNew from "./components/WhatsNew.svelte";
  import releaseNotes from "virtual:release-notes";
  import { api } from "./lib/api";
  import ResizeEdges from "./components/ResizeEdges.svelte";
  import TopBar from "./components/TopBar.svelte";
  import ToolsView from "./components/tools/ToolsView.svelte";
  import { needs, needsAll, needsOf, readyJobs } from "./lib/needs.svelte";
  import { followPick, leaveTools, toolName, TOOLS } from "./lib/tools.svelte";
  import type { ViewPick } from "./components/header/ViewSwitch.svelte";
  import ActionsDrawer from "./components/actions/ActionsDrawer.svelte";
  import ActionsPage from "./components/actions/ActionsPage.svelte";
  import CockpitMore from "./components/CockpitMore.svelte";
  import PhoneNav, { ICONS, type PhoneSection } from "./components/PhoneNav.svelte";
  import { canFill, FILL_MIN_H, pageSize } from "./lib/fill.svelte";
  import { ownWindow } from "./lib/appwin.svelte";
  import { followTyping } from "./lib/keepfront";
  import { touch } from "./lib/touch.svelte";
  import { usePageZoom } from "./lib/pagezoom.svelte";
  import { keepAwake } from "./lib/wakelock.svelte";
  import { phone, pickSheet } from "./lib/phone.svelte";
  import { wordsBeside } from "./lib/lang/beside.svelte";
  import { MINE, mineId } from "./lib/lang/choice";
  import { chooseLanguage, followOwn } from "./lib/lang/choose";
  import { maybe, t } from "./lib/lang/lang.svelte";
  import { ENGLISH, language } from "./lib/lang/languages";
  import { takesOwn } from "./lib/lang/mine";
  import { languageStore } from "./lib/lang/mine.svelte";
  import { beside } from "./lib/told";
  import T from "./components/T.svelte";

  // The demo page (GitHub Pages) passes a recording player instead of the agent's socket,
  // and demo: no agent, so no Agent settings or problem reports, but the replay bar.
  let { live = new LiveConnection(), demo = false }: { live?: LiveConnection; demo?: boolean } = $props();
  const trends = new Trends();
  const store = new PrefsStore();
  const prefs = $derived(store.value);

  let now = $state(Date.now());
  onMount(() => {
    const stop = live.start();
    const timer = setInterval(() => (now = Date.now()), 1000);
    const onHash = () => arrive(hash, (to) => (hash = to));
    addEventListener("hashchange", onHash);
    return () => {
      stop();
      clearInterval(timer);
      removeEventListener("hashchange", onHash);
    };
  });

  // Where the page is: the address's #part (#fleet, #actions; on a phone also #ops,
  // #hangar and #more).
  let hash = $state(location.hash);
  const popout = new URLSearchParams(location.search).has("popout");
  /** The fleet or Tools in a window of its own (?window=fleet, decision 364.2; ?window=tools,
   * 382.2): that and nothing else. */
  const only = ownWindow !== null;
  // The phone layout (spec decisions 67 and 292.1): sections in a bar along the bottom, each
  // a whole screen: Ship, Actions, Tools, Fleet (in a fleet: its Roster and Ops), More. Not
  // the pop-out window.
  const phoneOn = $derived(phone.on && !popout && !only);
  const inFleet = $derived(Object.keys(live.uplinks).length > 0);
  type Section = "ship" | "actions" | "fleet" | "ops" | "hangar" | "more" | "tools";
  const section = $derived.by<Section>(() => {
    const h = hash.slice(1);
    if (h === "actions" || h === "fleet" || h === "more" || h === "tools") return h;
    if ((h === "ops" || h === "hangar") && inFleet) return h;
    return "ship";
  });
  function goSection(id: string) {
    if (toolsOpen && id !== "tools") leaveTools(() => showSection(id));
    else if (id !== "ship") leaveCockpit(() => showSection(id));
    else showSection(id);
  }
  function showSection(id: string) {
    const url = id === "ship" ? location.pathname + location.search : `#${id}`;
    history.replaceState(null, "", url);
    hash = location.hash;
    customizing = false;
    scrollTo(0, 0);
  }
  /** Picked in the bar. The section you're in already: its sheet of places (PhonePick). */
  function pickSection(id: string) {
    const again = id === "tools" ? toolsOpen && TOOLS.length > 1 : id === "fleet" && (section === "fleet" || section === "ops");
    if (again && !customizing) pickSheet.open = true;
    else goSection(id);
  }
  // The fleet, in this page (#fleet): the agent relays the hub's fleet stream.
  const fleetOpen = $derived(only ? ownWindow === "fleet" : hash === "#fleet" || (phoneOn && (section === "ops" || section === "hangar")));
  // Tools (#tools, decision 271.3): your own work over hours and days. Not in the pop-out.
  const toolsOpen = $derived(only ? ownWindow === "tools" : hash === "#tools" && !popout && !demo);
  // Where you are, as one text that changes only when you get somewhere else (the tools).
  const where = $derived([live.snapshot?.location?.landing, live.snapshot?.location?.body, live.snapshot?.location?.system].join("|"));
  // It fills the screen unless that's a phone's or too short to share (decision 293.4).
  const toolsFramed = $derived(!phoneOn && pageSize().h > FILL_MIN_H);
  /** This agent keeps tool records (an older one has none): Tools in the phone's bar. */
  const hasTools = $derived(!demo && (!!live.tools || !!live.toolsProblem));
  // Actions on their own (#actions): a whole screen, or the pop-out window (?popout).
  // On the PC, and on a device the PC lets use them (spec decision 63).
  const actionsPage = $derived(hash === "#actions" && !only);
  // Actions: on the PC, and on a device the PC lets use them (spec decision 63).
  const canAct = $derived((!view.remote || view.actions || view.full) && !demo);
  // What waits in Tools (decision 523.1), for the top bars and the phone's. In a seat only a job that's
  // ready does; a question waits until you get up, and is never counted where it can't be answered.
  const jobsReady = $derived(demo ? 0 : readyJobs(live.tools, now));
  const seated = $derived(live.snapshot?.status?.locomotion === "seated");
  const toolNeeds = $derived(needsOf(demo ? null : live.tools, jobsReady, !seated && asPC() && !live.tools?.newer));
  $effect.pre(() => void (needs.now = toolNeeds));

  // Crew (spec decision 65): the dialog opens from the Actions tools on this PC.
  let crewOpen = $state(false);
  $effect(() => {
    const open = () => (crewOpen = CREW_ACTIONS && asPC() && !demo);
    addEventListener("sg:crew", open);
    return () => removeEventListener("sg:crew", open);
  });
  const showActions = () => void (location.hash = "#actions");
  function leaveActions() {
    if (history.length > 1 && !popout) history.back();
    else {
      history.replaceState(null, "", location.pathname);
      hash = location.hash;
    }
  }
  /** The View pick list (decision 261.1, and Tools: 271.3), from any view's top bar. */
  function goView(v: ViewPick) {
    if (toolsOpen && v !== "tools") leaveTools(() => showView(v));
    else if (v !== "cockpit") leaveCockpit(() => showView(v));
    else showView(v);
  }
  function showView(v: ViewPick) {
    if (v === "fleet") {
      if (toolsOpen) {
        history.replaceState(null, "", "#fleet");
        hash = location.hash;
      } else showFleet(true);
      return;
    }
    if (v === "tools") {
      if (fleetOpen || toolsOpen) history.replaceState(null, "", "#tools");
      else history.pushState(null, "", "#tools");
      hash = location.hash;
      customizing = false;
      return;
    }
    if (toolsOpen) {
      history.replaceState(null, "", location.pathname + location.search);
      hash = location.hash;
    }
  }
  onMount(() => {
    const tools = () => goView("tools"); // the fleet view's View list picked Tools
    addEventListener("sg:tools", tools);
    return () => removeEventListener("sg:tools", tools);
  });
  let pushed = false; // we added the #fleet entry, so Back returns to the cockpit
  function showFleet(on: boolean) {
    if (on === fleetOpen || only) return;
    if (on) {
      pushed = true;
      location.hash = "#fleet";
    } else if (pushed) {
      pushed = false;
      history.back();
    } else {
      history.replaceState(null, "", location.pathname + location.search);
      hash = location.hash;
    }
  }

  // -- customizing

  let customizing = $state(new URLSearchParams(location.search).has("customize"));
  // Which settings tab opens: "Join a fleet" buttons (Wingmates, the fleet view) ask for
  // the Agent tab with a "ft:settings" event.
  // (?customize=layout opens on that tab.)
  let settingsTab = $state<SettingsTab>(settingsTabOf(new URLSearchParams(location.search).get("customize")));
  /** Where in the tab to open: your own layouts, from the Style list, or the screenshots, from where
   * one is captured (a new object each time). */
  let settingsAt = $state.raw<{ to: "layouts" | "shots" } | null>(null);
  function openSettings(tab: SettingsTab, at: typeof settingsAt = null) {
    settingsAt = at;
    if (fleetOpen && !phoneOn) showFleet(false);
    settingsTab = tab === "agent" && (!asPC() || demo) ? "look" : tab; // Agent settings: the PC (or Full control)
    customizing = true;
  }
  // (Quarry's full-screen editor is over the page, and makes way.)
  $effect(() => void document.documentElement.classList.toggle("in-settings", customizing));
  onMount(() => {
    const onAsk = (e: Event) => {
      const to = (e as CustomEvent<string | null>).detail;
      openSettings(settingsTabOf(to === "shots" ? "agent" : to), to === "shots" ? { to } : null);
    };
    addEventListener("ft:settings", onAsk);
    return () => removeEventListener("ft:settings", onAsk);
  });
  // Report a problem (the header's mark chip, Settings -> Agent, the tray): this PC only.
  let reporting = $state(false);

  // What's new (decision 274.1): by itself only here, on the PC (never a paired device, a
  // replay or the demo), once per Stable release the agent hasn't shown, and not over another
  // dialog or Settings; it waits for them. Closing it, however, tells the agent it was shown.
  let whatsNew = $state(false);
  let whatsNewOffered = false;
  $effect(() => {
    if (whatsNewOffered || !live.updater?.whats_new || !releaseNotes.notes) return;
    if (view.remote || demo || only || live.replay || customizing || reporting || crewOpen || live.offer) return;
    whatsNewOffered = true;
    whatsNew = true;
  });
  function closeWhatsNew() {
    whatsNew = false;
    if (live.updater?.whats_new && !view.remote && !demo) api("POST", "/api/agent/update/whats-new", {}).catch(() => {});
  }
  onMount(() => {
    const onReport = () => {
      if (!asPC() || demo) return;
      if (fleetOpen && !phoneOn) showFleet(false);
      customizing = false;
      reporting = true;
    };
    addEventListener("ft:report", onReport);
    return () => removeEventListener("ft:report", onReport);
  });
  // -- effects

  // Trends read and write their own state: untrack so only the inputs re-run these.
  $effect(() => {
    const seed = live.trendSeed;
    untrack(() => trends.seed(seed));
  });
  $effect(() => {
    const snap = live.snapshot;
    untrack(() => trends.push(snap));
  });
  $effect(() => {
    if (live.resets) untrack(() => trends.clear());
  });
  $effect(() => {
    JSON.stringify(store.value); // track every preference
    store.save();
  });
  onMount(() => store.follow());
  onMount(followTyping);
  onMount(followPick);
  $effect(() => touch.pick(store.value.buttonsFor));
  $effect(() => keepAwake(store.value.awake));
  // The theme and design: following the ship, its maker's; otherwise yours.
  const forced = forcedTheme();
  const look = $derived(resolveLook(prefs, live.snapshot?.ship?.class));
  const theme = $derived(forced.theme ?? look.theme);
  const design = $derived(forced.design ?? look.design);
  const scheme = $derived(forced.scheme ?? prefs.scheme);
  provideDesign(() => design, () => gaugesOf(theme, design));
  $effect(() => {
    const root = document.documentElement;
    applyTheme(root, theme, scheme, design);
    root.classList.toggle("fx", prefs.effects);
  });

  // The page's size (Settings -> Display -> Size): Auto zooms big screens to fill them like
  // 1080p does. The whole page zooms (Settings, the replay bar, the fleet view too).
  usePageZoom(() => ({ scale: prefs.scale }));

  // Wingmates: the fleet, relayed by the agent, only while that panel is on screen.
  // `?layout=deck&deck=combat` in the address: preview a layout (and a deck) without saving.
  const q = new URLSearchParams(location.search);
  const forcedLayout = isLayout(q.get("layout")) ? (q.get("layout") as typeof prefs.layout) : null;
  const forcedDeck = isDeck(q.get("deck")) ? (q.get("deck") as Deck) : null;
  // (?layout=custom&custom=<id>: one of the player's own.)
  const forcedCustom = q.get("custom");
  const layoutMode = $derived(forcedLayout ?? prefs.layout);
  // The player's own layouts (issue 249), kept by the agent; the demo has the ready-made ones,
  // by their own names (?custom=combat).
  // Asked for each time the agent answers again: another device may have changed them.
  onMount(() => {
    if (!demo) return;
    void layoutStore.load(true);
    void themeStore.load(true);
    for (const s of STARTERS) layoutStore.put({ ...starter(s.id, screen), id: s.id });
  });
  $effect(() => {
    if (!demo && live.socket === "open") untrack(() => (void layoutStore.load(), void themeStore.load()));
  });
  // A language of the player's own (decision 345.4) is the PC's to give, like those: a page
  // that chose one asks for them, and follows what the PC has. Its words may have been
  // replaced there, or the language removed, and then this page is in the supplied one it
  // started from.
  const ownLang = $derived(demo ? null : mineId(prefs.lang));
  $effect(() => {
    if (ownLang && live.socket === "open") untrack(() => void languageStore.want());
  });
  $effect(() => {
    if (!ownLang || !languageStore.loaded) return;
    const own = languageStore.get(ownLang);
    untrack(() => void followOwn(prefs, own));
  });
  // The editor for one of them (decision 346.1), on the PC's own page only: no device
  // changes the player's languages (decision 345.3). Changing one puts the page in it, and
  // closing the editor leaves it there.
  const canWord = $derived(!demo && !view.remote && !popout && takesOwn && languageStore.loaded);
  let wording = $state<string | null>(null);
  let wordMaking = $state(false);
  /** The one the page is being put in, to change it. */
  let wordNext: string | null = null;
  async function word(id: string) {
    wordMaking = false;
    wordNext = id;
    const shown = prefs.lang === MINE + id || (await chooseLanguage(prefs, MINE + id));
    wordNext = null;
    if (shown) wording = id;
  }
  // The page put in another language (in Settings, or the one being changed was removed):
  // the editor has nothing to show its words on, and closes.
  $effect(() => {
    if (wording && prefs.lang !== MINE + wording && prefs.lang !== MINE + wordNext) wording = null;
  });
  // Beside the page, Settings stays open and shows its words changing. Where the editor
  // covers the window (a narrow one, a phone), Settings shuts under it.
  $effect(() => {
    if (wording && !wordsBeside()) customizing = false;
  });
  onMount(() => {
    const onWord = (e: Event) => {
      if (!canWord) return;
      const id = (e as CustomEvent<string | null>).detail;
      if (id) void word(id);
      else wordMaking = true;
    };
    addEventListener("sg:language", onWord);
    return () => removeEventListener("sg:language", onWord);
  });
  $effect(() => themeStore.wear(prefs.theme));
  const screen = $derived(screenOf(pageSize().w, pageSize().h, phoneOn));
  const mine = $derived(choices(layoutStore.all, screen));
  const mayAuto = $derived(canSwitch(mine));
  const customPick = $derived(forcedCustom ?? prefs.custom);
  // What this cockpit shows, for the fleets that may see it (decision 307.1): this PC's word.
  const speaks = $derived(!demo && !view.remote && !popout && !only && layoutStore.loaded && themeStore.loaded);
  $effect(() => {
    if (speaks) sayShowing(JSON.stringify(showingOf(prefs, layoutStore.all, themeStore.all, screen)));
  });
  // Changing them: here, or on a device that may act as the PC, once the PC's are known.
  const canEdit = $derived((asPC() || demo) && layoutStore.loaded);
  /** The one being edited, and whether a new one is being made. */
  let editing = $state<string | null>(null);
  let making = $state(false);
  function pickLayout(id: string) {
    prefs.layout = "custom";
    prefs.custom = id;
  }
  function edit(id: string) {
    leaveCockpit(() => {
      customizing = false;
      making = false;
      editing = id;
      pickLayout(id);
    });
  }
  onMount(() => {
    const onEdit = (e: Event) => {
      if (!canEdit) return;
      const id = (e as CustomEvent<string | null>).detail;
      if (id) return edit(id);
      customizing = false;
      making = true;
    };
    addEventListener("sg:layout", onEdit);
    addEventListener("sg:theme", onTheme);
    return () => {
      removeEventListener("sg:layout", onEdit);
      removeEventListener("sg:theme", onTheme);
    };
  });
  // The player's own themes (issue 252), the same way. Editing one puts it on.
  const canTheme = $derived((asPC() || demo) && themeStore.loaded);
  let themeEditing = $state<string | null>(null);
  let themeMaking = $state(false);
  // Each fleet is asked about once, when there's something of the player's own to see, and
  // never over another dialog, Settings or an editor.
  const askLooks = $derived(
    speaks &&
      (layoutStore.all.some((l) => !l.private) || themeStore.all.some((th) => !th.private)) &&
      !(customizing || reporting || crewOpen || whatsNew || live.offer || editing || making || themeEditing || themeMaking),
  );
  function editTheme(id: string) {
    leaveCockpit(() => {
      customizing = false;
      themeMaking = false;
      themeEditing = id;
      prefs.theme = id;
    });
  }
  function onTheme(e: Event) {
    if (!canTheme) return;
    const id = (e as CustomEvent<string | null>).detail;
    if (id) return editTheme(id);
    customizing = false;
    themeMaking = true;
  }
  // A phone shows the panels in one column, in Grid's order (spec decision 67), or a layout
  // made for a phone. Center stage while none of them is made for this screen.
  const shownMode = $derived.by<"grid" | FixedLayout | "custom">(() => {
    if (layoutMode === "custom" && mine.length) return "custom";
    return phoneOn ? "grid" : layoutMode === "custom" ? "center" : layoutMode;
  });
  const fixedLayout = $derived(shownMode === "center" || shownMode === "deck");
  // Which of yours: the one picked, or the one for what you're doing. (The fleet's stream is
  // open for one that shows it, and to know that an op is live.)
  const custom = $derived.by<CustomLayout | null>(() => (shownMode === "custom" ? shownLayout(layoutStore.all, customPick, screen, deck) : null));
  const customFleet = $derived(!!custom && (needsFleet(custom) || (customPick === AUTO && mine.some((l) => l.when === "ops"))));
  const wingShown = $derived(
    !fleetOpen &&
      !toolsOpen &&
      Object.keys(live.uplinks).length > 0 &&
      (fixedLayout || customFleet || !!editing || (shownMode === "grid" && prefs.full.some((s) => s.id === "wingmates" && !s.hidden))),
  );
  let wing = $state<FleetConnection | null>(null);
  $effect(() => {
    fleetPick.setFrom(live.uplinks);
  });
  $effect(() => {
    if (!wingShown) return;
    const w = new FleetConnection({ local: true, hub: fleetPick.hub });
    const stop = w.start();
    wing = w;
    return () => {
      stop();
      wing = null;
    };
  });

  const snap = $derived(live.snapshot);
  // Following the flight (Settings → Flight phases): panels never move, only emphasis.
  let combatUntil = $state(0);
  $effect(() => {
    if (snap && inCombat(snap)) combatUntil = Date.now() + COMBAT_HOLD_MS;
  });
  const phaseNow = $derived(phaseOf(snap, combatUntil, now));
  const phase = $derived(prefs.focus === "off" ? null : phaseNow);
  // The Context deck: what you're doing picks it (held still for 5 s, combat at once),
  // unless you've pinned one.
  const inLiveOp = $derived.by(() => {
    const me = wing?.me?.id;
    return !!me && myOp(wing?.ops ?? [], me, now)?.state === "live";
  });
  const hold = new DeckHold();
  // A deck you pick in the Style list holds for this session only (decision 261.1): this
  // tab or window, reloads included; a new one starts on Auto.
  const PIN_KEY = "sg.deckPin";
  let sessionPin = $state<Deck | null>(
    (() => {
      try {
        const v = sessionStorage.getItem(PIN_KEY);
        return isDeck(v) ? v : null;
      } catch {
        return null;
      }
    })(),
  );
  function pinDeck(d: Deck | null) {
    sessionPin = d;
    try {
      if (d) sessionStorage.setItem(PIN_KEY, d);
      else sessionStorage.removeItem(PIN_KEY);
    } catch {
      /* storage unavailable: it holds until the page goes */
    }
  }
  const deckPin = $derived(forcedDeck ?? sessionPin);
  const deck = $derived<Deck>(deckPin ?? hold.next(autoDeck(phaseNow, inLiveOp), now));
  const spotlight = $derived(
    phase && (prefs.focus === "spot" || prefs.focus === "both") ? SPOTLIGHT[phase] : null,
  );
  const strip = $derived(!!phase && (prefs.focus === "strip" || prefs.focus === "both"));
  const ship = $derived(snap?.ship ?? null);
  // Playing: frames are arriving, or (the game isn't serving telemetry) its log says you're
  // in the universe and the snapshots are the log's (decision 91).
  const logOnly = $derived(!!live.agent?.log_only && !live.agent?.streaming);
  const waiting = $derived(live.socket !== "open" || !(live.agent?.streaming || live.agent?.log_only) || !snap);
  // What to do about having no telemetry, when the agent knows why (the game's own log).
  // Which actions go through the game itself depends on the game that's running (5.0
  // lists them): ask again when the agent connects to one, or loses it.
  $effect(() => {
    void live.agent?.connected;
    untrack(() => {
      if (actionsStore.catalog) void actionsStore.refreshCatalog();
    });
  });
  // (The reasons with words of their own: `app.why.off` and the rest.)
  const WHY = ["off", "not_served", "passphrase"];
  /** What the agent says it's doing, by its code where it gave one (lib/told.ts). */
  const agentSays = $derived(beside(live.agent, "message")?.() ?? live.agent?.message);
  const why = $derived.by(() => {
    const reason = live.agent?.reason ?? "";
    if (reason === "passphrase" && view.remote) return t("app.why.passphrase_device", { settings: t("settings.title"), agent: t("settings.tab.agent") });
    return (WHY.includes(reason) ? maybe(`app.why.${reason}`, { settings: t("settings.title"), agent: t("settings.tab.agent") }) : null) ?? t("app.why.other");
  });
  // The Actions drawer beside the dashboard: this PC, and a device it lets.
  // (A phone has its Actions section instead.)
  const drawer = $derived(canAct && !phoneOn);
  // The fleet view has one of its own (decision 364.3), and so has Tools (536.1), where there's room
  // beside the page.
  const pageDrawer = $derived(canAct && !phoneOn && pageSize().w > 760);
  /** Esc closes what's open in it first: a tool leaves the key alone then. */
  function actionsFirst(e: KeyboardEvent) {
    if (e.key === "Escape" && toolsOpen && pageDrawer && openInDock()) e.preventDefault();
  }
  // Fleet members with a crew grant on this ship (spec decision 65), on the drawer's Crew.
  const crewCount = $derived((live.crew?.fleets ?? []).reduce((n, f) => n + f.grants.length, 0));
  const sections = $derived<PhoneSection[]>([
    { id: "ship", label: t("nav.ship"), icon: ICONS.ship },
    ...(canAct ? [{ id: "actions", label: t("nav.actions"), icon: ICONS.actions }] : []),
    // Tools: a section of its own (decision 292.1), where the agent keeps tool records.
    ...(hasTools ? [{ id: "tools", label: t("nav.tools"), icon: ICONS.tools, needs: needsAll() }] : []),
    // Ops is under Fleet, beside its Roster (decision 292.1), to make room for Tools.
    ...(inFleet ? [{ id: "fleet", label: t("nav.fleet"), icon: ICONS.fleet }] : []),
    { id: "more", label: t("nav.more"), icon: ICONS.more },
  ]);
  // The quick row (decision 283.3): in the top bar if there's room for the names, else under it.
  const quick = $derived(mine.filter((l) => !l.hidden));
  const quickOn = $derived(shownMode === "custom" && prefs.quickRow !== "off" && quick.length + (mayAuto ? 1 : 0) > 1);
  const quickIn = $derived(quickOn && !phoneOn && prefs.quickRow === "bar" && fitsBar([...(mayAuto ? [t("style.auto.name")] : []), ...quick.map((l) => l.name)], pageSize().w));
  // Why a layout's Actions buttons don't work here.
  const noActions = $derived(demo ? t("app.actions.demo") : canAct ? null : t("app.actions.off_device"));
  const toolWaits = $derived(demo || live.socket !== "open" ? undefined : miningNow(live.tools) ? "mining" as const : undefined);
  // Where to go for the active list, asked while the cockpit is what's shown (decision 533.1).
  watchActiveList(() => ({ tools: live.tools, where, on: !demo && live.socket === "open" && !toolsOpen && !fleetOpen }));
  const ctx = $derived<PanelCtx | null>(
    snap ? { snap, ship, events: live.events, trends, prefs, now, wing, tools: demo ? null : live.tools } : null,
  );
</script>

{#snippet quickRow(own: boolean)}
  <QuickRow list={quick} auto={mayAuto} picked={shownMode === "custom" ? customPick : ""} showing={custom?.id ?? null} {own} onPick={pickLayout} />
{/snippet}
{#snippet quickBar()}{@render quickRow(false)}{/snippet}

{#snippet bar(toolsView: boolean)}
  <TopBar
    socket={live.socket}
    agent={live.agent}
    snapshot={snap}
    phone={phoneOn}
    replay={live.replay}
    alerts={prefs.alerts.self}
    uplinks={Object.values(live.uplinks)}
    updater={live.updater}
    reports={live.reports}
    layout={layoutMode}
    {deck}
    {deckPin}
    onLayout={(l) => (prefs.layout = l)}
    onPin={pinDeck}
    mine={{
      list: mine,
      auto: mayAuto,
      picked: customPick,
      showing: custom,
      onPick: pickLayout,
      onEdit: canEdit && custom ? () => edit(custom.id) : undefined,
      onNew: canEdit && layoutStore.room ? () => (making = true) : undefined,
      onManage: canEdit && layoutStore.all.length ? () => openSettings("layout", { to: "layouts" }) : undefined,
    }}
    quick={quickIn && !toolsView ? quickBar : undefined}
    onCustomize={() => (customizing ? (customizing = false) : openSettings("look"))}
    onFleet={() => showFleet(true)}
    tools={demo ? null : live.tools}
    {toolsView}
    onView={demo ? undefined : goView}
  />
{/snippet}

{#snippet docked(d: Docked, where: "fleet" | "tools", whole: () => void)}
  <ActionsDrawer
    {snap}
    open={d.open}
    dock={d.dock}
    cols={d.cols}
    rows={d.rows}
    align={d.align}
    {where}
    onToggle={() => (d.open = !d.open)}
    onDock={(to) => Object.assign(d, to)}
    onWhole={only ? null : whole}
    crew={crewCount}
  />
{/snippet}
{#snippet fleetActions()}{@render docked(prefs.fleetActions, "fleet", showActions)}{/snippet}

<svelte:window onkeydowncapture={actionsFirst} />

<ResizeEdges />
<PageBack {theme} {scheme} {design} effects={prefs.effects} />

{#if editing}
  <LayoutEditor id={editing} ctx={waiting ? null : ctx} {prefs} off={noActions} onOpen={edit} onNew={() => (making = true)} onClose={() => (editing = null)} />
{:else if themeEditing}
  <ThemeEditor id={themeEditing} ctx={waiting ? null : ctx} {prefs} off={noActions} onOpen={editTheme} onNew={() => (themeMaking = true)} onClose={() => (themeEditing = null)} />
{:else if phoneOn && section === "more"}
  <CockpitMore
    agent={live.agent}
    socket={live.socket}
    reports={live.reports}
    replay={live.replay}
    {demo}
    {inFleet}
    onSettings={() => openSettings("look")}
    onHangar={() => goSection("hangar")}
    onTools={hasTools ? undefined : () => goSection("tools")}
    onWhatsNew={() => (whatsNew = true)}
  />
{:else if toolsOpen}
  <main in:fade={{ duration: USUAL }} class="tools-main" class:phone={phoneOn} class:replay={live.replay && !view.remote && !only} class:frame={toolsFramed}>
    {@render bar(true)}
    <!-- (The row is there without Actions too: a window made narrower drops nothing that's typed.) -->
    <div class="dash-row dock-{prefs.toolsActions.dock}" class:with-actions={pageDrawer}>
      <div class="tool-room" class:low={toolsFramed && pageDrawer && prefs.toolsActions.open && !sideways(prefs.toolsActions.dock)}>
        <ToolsView tools={live.tools} problem={live.toolsProblem} {now} {where} framed={toolsFramed} socket={live.socket} {prefs} />
      </div>
      {#if pageDrawer}{@render docked(prefs.toolsActions, "tools", () => leaveTools(showActions))}{/if}
    </div>
  </main>
{:else if actionsPage && canAct}
  <ActionsPage snap={live.snapshot} {popout} replay={live.replay && !popout} onBack={leaveActions} />
{:else if fleetOpen}
  <LocalFleet
    {store}
    onBack={phoneOn || only ? undefined : () => showFleet(false)}
    section={phoneOn ? (section === "ops" ? "ops" : section === "hangar" ? "hangar" : "roster") : undefined}
    onSection={phoneOn ? (s) => goSection(s === "ops" ? "ops" : "fleet") : undefined}
    actions={pageDrawer ? fleetActions : undefined}
    actionsDock={prefs.fleetActions.dock}
  />
{:else}
<main in:fade={{ duration: USUAL }} class:phone={phoneOn} class:replay={live.replay} class:custom={!!custom} class:fit={!waiting && !!ctx && (custom ? !custom.scroll : !phoneOn && canFill())}>
  {@render bar(false)}

  {#if quickOn && !quickIn}{@render quickRow(true)}{/if}

  {#if waiting || !ctx}
    <section class="waiting">
      <Radar />
      {#if live.socket !== "open"}
        {#if view.remote}
          <h1>{t("app.waiting.pc.title")}</h1>
          <p>{t("app.waiting.pc.how", { show: t("devices.show.label") })}</p>
        {:else}
          <h1>{t("app.waiting.agent.title")}</h1>
          <p><T id="app.waiting.agent.how" /></p>
        {/if}
      {:else if live.agent?.connected}
        <h1>{t("app.waiting.connected.title")}</h1>
        <p>{t("app.waiting.connected.how")}</p>
      {:else}
        <h1>{t("app.waiting.game.title")}</h1>
        <p>{t("app.waiting.game.detail", { message: agentSays ?? t("app.waiting.game.starting"), why })}</p>
      {/if}
    </section>
    {#if toolWaits}
      <!-- A session that still runs with the game closed: it can be ended, or updated, from here. -->
      <div class="tool-waits" in:fade><PanelFrame title={toolName(toolWaits)} span={12}>{#snippet head()}<ToolsLink panel="waits" id={toolWaits!} all={[toolWaits!]} tools={live.tools} />{/snippet}<ToolsPanel ctx={{ tools: live.tools, now, show: toolWaits }} /></PanelFrame></div>
    {/if}
  {:else}
    {#if logOnly}
      <!-- In the Focus strip's row: it needs the ship's readings, which aren't there. -->
      <p class="focus-strip log-only" role="status">
        <T id="app.log_only" values={{ message: agentSays ?? "", why }} />
      </p>
    {:else if strip && phase && !customizing}<FocusStrip {ctx} {phase} />{/if}
    <div class="dash-row dock-{prefs.actionsDock}" class:with-actions={drawer} class:open={drawer && prefs.actionsOpen}>
      {#if custom}
        {#key custom.id}<LayoutView layout={custom} {ctx} off={noActions} />{/key}
      {:else}
        <Dashboard
          {ctx}
          layout={prefs.full}
          mode={shownMode === "custom" ? "center" : shownMode}
          {deck}
          editing={customizing}
          {spotlight}
          fillScreen={canFill() && !phoneOn}
        />
      {/if}
      {#if drawer}
        <ActionsDrawer
          snap={snap}
          open={prefs.actionsOpen}
          fill={canFill()}
          dock={prefs.actionsDock}
          cols={prefs.actionsCols}
          rows={prefs.actionsRows}
          align={prefs.actionsAlign}
          onToggle={() => (prefs.actionsOpen = !prefs.actionsOpen)}
          onDock={(to) => {
            if (to.dock) prefs.actionsDock = to.dock;
            if (to.cols) prefs.actionsCols = to.cols;
            if (to.rows) prefs.actionsRows = to.rows;
            if (to.align) prefs.actionsAlign = to.align;
          }}
          onWhole={() => (location.hash = "#actions")}
          crew={crewCount}
        />
      {/if}
    </div>
  {/if}

</main>

{/if}

{#if contents.open && live.tools && !demo}
  <!-- Update contents from the cockpit (decision 524.1). Here, so no change of layout closes it. -->
  {#key contents.open}<ContentsDrawer tools={live.tools} {now} ship={contents.open.ship} capture={contents.open.capture} />{/key}
{/if}

{#if phoneOn && !editing && !themeEditing && !wording}
  <PhoneNav {sections} active={section === "hangar" || (section === "tools" && !hasTools) ? "more" : section === "ops" ? "fleet" : section} onPick={pickSection} />
{/if}

{#if live.replay && !fleetOpen && !only && !editing && !themeEditing && (demo || !view.remote)}
  <ReplayBar {live} />
{/if}

{#if askLooks}
  <LooksQuestion uplinks={live.uplinks} />
{/if}
<!-- Asked once, on the PC and on a paired device alike (each browser has its own language,
     decision 344.2): never in the demo, the Actions pop-out or the fleet's own window. -->
{#if !demo && !popout && !only}
  <LanguageQuestion {prefs} hold={customizing || reporting || crewOpen || whatsNew || !!live.offer || !!editing || making || !!themeEditing || themeMaking || !!wording || wordMaking} />
{/if}
{#if live.offer && !view.remote && !demo && !only}
  <LinkOffer offer={live.offer} />
{/if}

{#if asPC() && !demo && !only}
  {#if !view.remote}<DeviceActionNotice latest={live.deviceAction} />{/if}
  <CrewNotice notice={live.crewNotice} />
  {#if crewOpen}
    <CrewDialog live={live.crew} onClose={() => (crewOpen = false)} />
  {/if}
{/if}

{#if reporting}
  <ReportProblem reports={live.reports} onClose={() => (reporting = false)} />
{/if}

{#if whatsNew}
  <WhatsNew onClose={closeWhatsNew} />
{/if}

{#if themeMaking}
  <NewTheme
    {prefs}
    onMake={(made, side) => {
      prefs.scheme = side;
      editTheme(made.id);
    }}
    onClose={() => (themeMaking = false)}
  />
{/if}
<!-- (Fetched when they're asked for: few players make a language, and none while flying.) -->
{#if wordMaking}
  {#await import("./components/lang/NewLanguage.svelte") then { default: NewLanguage }}
    <NewLanguage base={language(prefs.lang)?.tag ?? ENGLISH} onMake={(made) => void word(made.id)} onClose={() => (wordMaking = false)} />
  {/await}
{/if}
{#if wording && canWord}
  {#await import("./components/lang/LanguageEditor.svelte") then { default: LanguageEditor }}
    <LanguageEditor id={wording} onOpen={(id) => void word(id)} onClose={() => (wording = null)} />
  {/await}
{/if}
{#if making}
  <NewLayout {screen} fleet={inFleet} onMake={(l) => edit(l.id)} onClose={() => (making = false)} />
{/if}

<Files {store} theme={{ ...theme, design }} {scheme} {screen} mayChange={canEdit && canTheme} {demo} />

{#if customizing && (!fleetOpen || phoneOn || only)}
  <Customize {store} fleet={fleetPick.choices.length > 0} agent={asPC() && !demo} editLayouts={canEdit} editThemes={canTheme} uplinks={live.uplinks} updater={live.updater} gameReason={live.agent?.reason} records={live.tools} tab={settingsTab} at={settingsAt} onClose={() => (customizing = false)} onWhatsNew={() => (whatsNew = true)} />
{/if}

<style>
  main {
    max-width: 1920px;
    margin: 0 auto;
    padding: 8px clamp(8px, calc(1.2vw / var(--z, 1)), 16px) 12px;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--gap);
  }
  /* The dashboard fills the screen: it takes what the top bar (and the Focus strip) leave.
     Not when the page is too small for it (lib/fill). */
  /* Why most of the dashboard is missing, for as long as it is. */
  .log-only {
    margin: 0;
    padding: 7px 12px;
    border: 1px solid var(--warn);
    border-radius: var(--radius-sm);
    background: var(--warn-dim);
    color: var(--text);
    font-size: 0.82rem;
    line-height: 1.4;
  }
  main.fit {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom) - var(--phone-nav-h, 0px));
    display: flex;
    flex-direction: column;
  }
  /* Tools fills the screen too (decision 293.4): the top bar stays, and the tool scrolls inside. */
  main.frame {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom));
    grid-template-rows: auto minmax(0, 1fr);
  }
  main.fit > .dash-row {
    flex: 1;
  }
  /* The player's own layout: all the width there is, an ultrawide's too. */
  main.custom {
    max-width: none;
  }
  /* The dashboard and, docked to one of its edges, the Actions drawer (folded to a rail, or
     open: as wide or tall as its columns or rows of buttons). */
  .dash-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    gap: var(--gap);
    min-height: 0;
  }
  .dash-row.with-actions.dock-right {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .dash-row.with-actions.dock-left {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .dash-row.with-actions.dock-top {
    grid-template-rows: auto minmax(0, 1fr);
  }
  .dash-row.with-actions.dock-bottom {
    grid-template-rows: minmax(0, 1fr) auto;
  }
  .dash-row:is(.dock-left, .dock-top) > :global(:is(.drawer, .rail)) {
    order: -1;
  }
  .tool-room {
    min-width: 0;
    min-height: 0;
  }
  /* In a window too low to share, the page scrolls and Actions stay in view, under the top bar. */
  .tools-main:not(.frame, .phone) > .dash-row > :global(.drawer) {
    position: sticky;
    top: 60px;
    align-self: start;
    z-index: 3;
  }
  .tools-main:not(.frame, .phone) > .dash-row > :global(.drawer.side) {
    height: calc(100dvh / var(--z, 1) - var(--safe-top) - var(--safe-bottom) - 68px);
  }
  .tools-main:not(.frame, .phone) > .dash-row.dock-bottom > :global(.drawer) {
    top: auto;
    bottom: 8px;
    align-self: end;
  }
  /* Open along the top or bottom, Actions can leave a tool less than it lays itself out to: it keeps
     that, and scrolls. */
  .tool-room.low {
    overflow-y: auto;
    overscroll-behavior: contain;
  }
  .tool-room.low > :global(.tools) {
    min-height: 600px;
  }
  /* Room for the replay bar (it says how tall it is). */
  main.replay {
    padding-bottom: calc(var(--dock, 108px) + 18px);
  }
  .tool-waits {
    width: min(480px, 100%);
    margin: 12px auto 0;
  }
  .waiting {
    display: grid;
    justify-items: center;
    text-align: center;
    padding: 72px 24px;
    gap: 6px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .waiting h1 {
    margin: 22px 0 0;
    font-size: 1.5rem;
  }
  .waiting p {
    margin: 0;
    color: var(--text-2);
    max-width: 46ch;
  }
  /* (Drawn by T.svelte, so it's reached from here.) */
  .waiting :global(code) {
    font-family: var(--mono);
    background: var(--bg-2);
    border: 1px solid var(--line);
    border-radius: 6px;
    padding: 1px 6px;
    font-size: 0.9em;
  }
</style>
