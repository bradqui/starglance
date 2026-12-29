<script lang="ts">
  import { onMount } from "svelte";
  import { FleetConnection } from "../../lib/fleet.svelte";
  import { fetchHangar, type Hangar } from "../../lib/fleetyards";
  import { t } from "../../lib/lang/lang.svelte";
  import { PrefsStore } from "../../lib/prefs.svelte";
  import { applyTheme, forcedTheme, gaugesOf, resolveLook } from "../../lib/themes";
  import type { Account, HubMode } from "../../lib/types";
  import { provideDesign } from "../../lib/designs";
  import { usePcLook } from "../../lib/look/hub.svelte";
  import Logo from "../Logo.svelte";
  import PageBack from "../PageBack.svelte";
  import TipLink from "../TipLink.svelte";
  import { DISCORD_URL } from "../../lib/help";
  import AccountDialog from "./AccountDialog.svelte";
  import AdminDialog from "./AdminDialog.svelte";
  import OpsView from "./OpsView.svelte";
  import WingsDialog from "./WingsDialog.svelte";
  import LanguageQuestion from "../LanguageQuestion.svelte";

  // Fleet settings (/manage, spec decision 35): your account, wings and, for admins, the admin
  // screens, as a plain settings page with no fleet board. The app opens it in a window of its
  // own, signed in with a one-time link, so it never looks like a second copy of the app.
  // #account, #wings[/<id>], #ops[/new | /<id>], #admin[/<tab>] pick the section.
  let { mode, me }: { mode: HubMode; me: Account } = $props();

  type Section = "account" | "wings" | "ops" | "admin";
  type AdminTab = "members" | "ranks" | "invites" | "reports" | "integrations" | "settings";
  const ADMIN_TABS: AdminTab[] = ["members", "ranks", "invites", "reports", "integrations", "settings"];

  function fromHash(): { section: Section; detail: string } {
    const [s, detail = ""] = location.hash.replace(/^#/, "").split("/");
    const section: Section =
      s === "wings" || s === "ops" || (s === "admin" && me.role === "admin") ? s : "account";
    return { section, detail };
  }
  let place = $state(fromHash());
  function go(section: Section) {
    place = { section, detail: "" };
    history.replaceState(null, "", `#${section}`);
  }
  const adminTab = $derived(
    ADMIN_TABS.includes(place.detail as AdminTab) ? (place.detail as AdminTab) : ("members" as AdminTab),
  );
  const wingId = $derived(place.detail && /^\d+$/.test(place.detail) ? Number(place.detail) : null);
  let now = $state(Date.now());

  // The wings and who's online come from the fleet's live stream, as on the fleet page.
  const fleet = new FleetConnection();
  const rows = $derived(Object.values(fleet.roster));
  const myWing = $derived(
    fleet.roster[me.id]?.wing ?? fleet.wings.find((w) => w.members.some((m) => m.id === me.id))?.id ?? null,
  );

  // FleetYards' data (decision 38), as on the fleet page: the ops planner's kinds of ship,
  // who owns a fitting ship, and which of your ships fit a slot.
  let hangar = $state<Hangar>({ on: false });

  // Your own look, as on the fleet page (decision 307.2): what your PC gave this hub, or what
  // you picked in this browser.
  const store = new PrefsStore();
  usePcLook(fleet, store);
  const forced = forcedTheme();
  const own = $derived(resolveLook(store.value, null));
  const theme = $derived(forced.theme ?? own.theme);
  const scheme = $derived(forced.scheme ?? store.value.scheme);
  const design = $derived(forced.design ?? own.design);
  provideDesign(() => design, () => gaugesOf(theme, design));
  $effect(() => {
    JSON.stringify(store.value); // track every preference
    store.save();
  });
  $effect(() => {
    applyTheme(document.documentElement, theme, scheme, design);
    document.documentElement.classList.toggle("fx", store.value.effects);
    document.title = t("manage.page_title", { org: mode.org });
  });
  onMount(() => {
    const stop = fleet.start();
    void fetchHangar("/api/fleetyards").then((h) => (hangar = h));
    const onHash = () => (place = fromHash());
    addEventListener("hashchange", onHash);
    const timer = setInterval(() => (now = Date.now()), 30_000);
    return () => {
      stop();
      clearInterval(timer);
      removeEventListener("hashchange", onHash);
    };
  });
  $effect(() => {
    if (fleet.signedOut) location.reload(); // back to the sign-in page
  });

  // (Ids: each one's name is looked up where it's drawn.)
  const sections = $derived<Section[]>(["account", "wings", "ops", ...(me.role === "admin" ? (["admin"] as Section[]) : [])]);
  const noop = () => {};
</script>

<PageBack {theme} {scheme} {design} effects={store.value.effects} />
<div class="manage" class:paged={!!theme.mine?.[scheme].page}>
  <header>
    <Logo />
    <div class="what">
      <b class="display">{t("manage.heading", { org: mode.org })}</b>
      <small>{t("manage.signed_in", { host: location.host, name: me.name })}</small>
    </div>
    <span class="grow"></span>
    <TipLink />
  </header>
  <div class="body">
    <nav aria-label={t("manage.nav")}>
      {#each sections as id (id)}
        <button class:on={place.section === id} aria-current={place.section === id ? "page" : undefined} onclick={() => go(id)}
          >{t(`manage.section.${id}`)}</button
        >
      {/each}
      <a class="help" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">{t("manage.help")}</a>
    </nav>
    <main>
      {#if place.section === "ops"}
        {#key place.detail}
          <OpsView
            ops={fleet.ops}
            wings={fleet.wings}
            {rows}
            {me}
            officerCan={mode.officer_can ?? []}
            {now}
            {hangar}
            openId={wingId}
            onOpenOp={(id) => {
              place = { section: "ops", detail: id === null ? "" : String(id) };
              history.replaceState(null, "", id === null ? "#ops" : `#ops/${id}`);
            }}
            startPlanning={place.detail === "new"}
          />
        {/key}
      {:else if place.section === "wings"}
        {#key wingId}
          <WingsDialog
            inline
            {me}
            officerCan={mode.officer_can ?? []}
            pickupStarters={mode.pickup_starters ?? "members"}
            wings={fleet.wings}
            {rows}
            {myWing}
            open={wingId}
            onClose={noop}
          />
        {/key}
      {:else if place.section === "admin"}
        {#key adminTab}
          <AdminDialog inline {me} initialTab={adminTab} onClose={noop} />
        {/key}
      {:else}
        <AccountDialog inline {me} discord={mode.discord} fleetyards={!!mode.fleetyards} onClose={noop} />
      {/if}
    </main>
  </div>
</div>

<!-- This page has no Settings of its own, and in the Windows app it's the only one of the
     hub's that opens: the question a new version asks once is asked here too (decision 344.2). -->
<LanguageQuestion prefs={store.value} />

<style>
  .manage {
    min-height: calc(100dvh - var(--safe-top) - var(--safe-bottom));
    background: var(--bg);
    color: var(--text);
    font-family: var(--font);
  }
  /* A theme the player made has a page background of its own (PageBack, behind this). */
  .manage.paged {
    background: none;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 20px;
    border-bottom: 1px solid var(--line);
    background: var(--panel);
  }
  header :global(svg) {
    width: 30px;
    height: 30px;
  }
  .grow {
    flex: 1;
  }
  .what {
    display: grid;
    line-height: 1.2;
  }
  .what b {
    font-size: 1.05rem;
  }
  .what small {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .body {
    display: grid;
    grid-template-columns: 190px minmax(0, 1fr);
    gap: 20px;
    max-width: 1100px;
    margin: 0 auto;
    padding: 18px 20px 32px;
  }
  nav {
    display: grid;
    align-content: start;
    gap: 2px;
  }
  nav button {
    text-align: left;
    padding: 8px 12px;
    border: 0;
    border-left: 2px solid transparent;
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    background: none;
    color: var(--text-2);
    font: inherit;
    font-size: 0.9rem;
    cursor: pointer;
  }
  nav button.on {
    color: var(--text);
    border-left-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 9%, transparent);
    font-weight: 700;
  }
  .help {
    margin-top: 14px;
    padding: 8px 12px;
    border-top: 1px solid var(--line);
    color: var(--text-3);
    font-size: 0.82rem;
    text-decoration: none;
  }
  @media (hover: hover) {
    nav button:hover,
    .help:hover {
      color: var(--text);
    }
  }
  @media (max-width: 640px) {
    .body {
      grid-template-columns: minmax(0, 1fr);
      padding: 12px;
    }
    nav {
      grid-auto-flow: column;
      justify-content: start;
      border-bottom: 1px solid var(--line);
    }
    nav button {
      border-left: 0;
      border-bottom: 2px solid transparent;
      border-radius: 0;
    }
    nav button.on {
      border-bottom-color: var(--accent);
    }
    /* No room in the row of tabs: the fleet page's More has it on a phone. */
    .help {
      display: none;
    }
  }
  /* Touch screens (spec decision 85): a finger's size. */
  @media (pointer: coarse) {
    nav button,
    nav a {
      min-height: 44px;
    }
  }
</style>
