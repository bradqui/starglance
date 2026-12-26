<script lang="ts">
  import { slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
  import FleetYardsMark from "../FleetYardsMark.svelte";
  import { onMount, untrack } from "svelte";
  import { sayOf, Told, type Said } from "../../lib/actions/said";
  import { api, copy } from "../../lib/api";
  import { ago } from "../../lib/format";
  import { maybe, t, when } from "../../lib/lang/lang.svelte";
  import { issueUrl, type IssueFields } from "../../lib/issue";
  import { beside, told } from "../../lib/told";
  import type { Account, HubHost, Rank, Role } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Ask from "../settings/Ask.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import Dialog from "./Dialog.svelte";
  import T from "../T.svelte";
  import { isBeta, versionName } from "../../lib/version";

  type Tab = "members" | "ranks" | "invites" | "reports" | "integrations" | "settings";
  let {
    me,
    inline = false,
    initialTab = "members",
    onClose,
  }: { me: Account; inline?: boolean; initialTab?: Tab; onClose: () => void } = $props();

  let tab = $state<Tab>(untrack(() => initialTab));
  /** What went wrong, by where it's shown: a tab's name (loading it), or the group or row
   * the action was in ("member:<id>", "invite", "settings"...). */
  // (What went wrong is kept as what to say, and worded where it's drawn: lib/told.ts.)
  let errors = $state<Record<string, Said>>({});
  const now = Date.now();

  interface MemberRow extends Account {
    pcs: number;
    /** Their app's version, once it has connected since the hub started. */
    version?: string | null;
    last_seen: number | null;
    presence: string;
    /** They let the fleet see their own layouts and themes, and whether an admin hid them. */
    look?: "shown" | "hidden" | null;
  }
  interface Invite {
    id: number;
    role: string;
    note: string | null;
    expires_at: number | null;
    max_uses: number | null;
    uses: number;
  }
  interface Key {
    id: number;
    name: string;
    scopes: string[];
    created_at: number;
    last_used: number | null;
  }
  interface Settings {
    org_name: string;
    /** Discord sign-in is on (the app and server below are set up). */
    discord: boolean;
    discord_client_id: string | null;
    /** There's a client secret; it's never sent back. */
    discord_secret_set: boolean;
    /** Members' Discord tokens are stored encrypted: the hub has HUB_SECRET_KEY (spec decision 102). */
    discord_tokens_encrypted?: boolean;
    discord_guild_id: string | null;
    discord_redirect_uri: string;
    discord_autojoin: boolean;
    discord_member_role_id: string | null;
    host: HubHost | null;
    close_request: { at: number; by: string } | null;
    /** The hub's own version, and on a hosted hub the channel an admin asked for (null: never
     * asked, so Stable). */
    version: string;
    /** Whatever runs the hub starts it again when it ends: Restart is offered. */
    can_restart: boolean;
    update_channel: { channel: "stable" | "beta"; at: number; by: string } | null;
    /** What officers may do (spec decision 32), and every choice with its label. */
    officer_can: string[];
    officer_options: Record<string, string>;
    /** Who may start pick-up wings (spec decision 33). */
    pickup_starters: "admins" | "officers" | "members";
    /** FleetYards (spec decision 38): the fleet it reads, and how that went. */
    fleetyards: {
      fleet: string | null;
      updated_at: number | null;
      ships: number;
      error: string | null;
      /** `error`'s code and values (decision 331.1). */
      error_code?: string | null;
      error_values?: Record<string, string | number> | null;
    };
    /** Ship holograms from FleetYards on the fleet page (spec decision 53). */
    ship_models: boolean;
    /** Members who say so are shown in their own layouts and themes (decision 307.1). */
    member_looks: boolean;
  }

  let members = $state<MemberRow[]>([]);
  let invites = $state<Invite[]>([]);
  let keys = $state<Key[]>([]);
  let settings = $state<Settings | null>(null);
  interface Report extends IssueFields {
    id: number;
    member: { id: string; name: string };
    machine: string | null;
    created_at: number;
    status: "new" | "forwarded" | "not_a_bug";
    size: number;
    windows: string | null;
  }
  let reports = $state<Report[]>([]);
  const newReports = $derived(reports.filter((r) => r.status === "new").length);

  async function run(where: string, fn: () => Promise<unknown>) {
    delete errors[where];
    try {
      await fn();
    } catch (e) {
      errors[where] = sayOf(e);
    }
  }
  const load = {
    members: async () => (members = await api<MemberRow[]>("GET", "/api/admin/members")),
    ranks: async () => {
      ranks = await api<Rank[]>("GET", "/api/admin/ranks").catch(() => []);
      ladder = ranks.map(draft);
    },
    invites: async () => (invites = await api<Invite[]>("GET", "/api/admin/invites")),
    reports: async () => (reports = await api<Report[]>("GET", "/api/admin/reports").catch(() => [])),
    integrations: async () => (keys = await api<Key[]>("GET", "/api/admin/keys")),
    settings: async () => took(await api<Settings>("GET", "/api/admin/settings")),
  };
  onMount(() => {
    for (const [where, fn] of Object.entries(load)) void run(where, fn);
  });

  // -- members
  async function setRole(m: MemberRow, role: string) {
    await run(`member:${m.id}`, async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { role });
      await load.members();
    });
  }
  async function setRank(m: MemberRow, value: string) {
    await run(`member:${m.id}`, async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { rank: value ? Number(value) : null });
      await Promise.all([load.members(), load.ranks()]);
    });
  }
  async function hideLook(m: MemberRow, hide: boolean) {
    await run(`member:${m.id}`, async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { hide_look: hide });
      await load.members();
    });
  }
  async function setActive(m: MemberRow, active: boolean) {
    await run(`member:${m.id}`, async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { active });
      await load.members();
    });
  }
  async function remove(m: MemberRow) {
    await run(`member:${m.id}`, async () => {
      await api("DELETE", `/api/admin/members/${m.id}`);
      await load.members();
    });
  }

  // -- ranks (spec decision 41): the org's own ladder, highest first, each giving a level
  interface Draft {
    key: string;
    name: string;
    short: string;
    level: Role;
    starting: boolean;
    members: number;
  }
  let ranks = $state<Rank[]>([]);
  let ladder = $state<Draft[]>([]);
  let ranksSaved = $state(false);
  let fresh = 0;
  const draft = (r: Rank): Draft => ({
    key: String(r.id),
    name: r.name,
    short: r.short,
    level: r.level,
    starting: r.starting,
    members: r.members,
  });
  const ladderChanged = $derived(JSON.stringify(ladder) !== JSON.stringify(ranks.map(draft)));
  function addRank() {
    ladder = [...ladder, { key: `new${++fresh}`, name: "", short: "", level: "member", starting: false, members: 0 }];
  }
  function moveRank(i: number, by: number) {
    const next = [...ladder];
    [next[i], next[i + by]] = [next[i + by], next[i]];
    ladder = next;
  }
  function dropRank(i: number) {
    ladder = ladder.filter((_, j) => j !== i);
  }
  function setStarting(i: number, on: boolean) {
    ladder = ladder.map((r, j) => ({ ...r, starting: on && j === i }));
  }
  async function saveRanks() {
    await run("ranks", async () => {
      ranks = await api<Rank[]>("PUT", "/api/admin/ranks", {
        ranks: ladder.map(({ key, name, short, level, starting }) => ({ key, name, short, level, starting })),
      });
      ladder = ranks.map(draft);
      await load.members();
      ranksSaved = true;
      setTimeout(() => (ranksSaved = false), 1500);
    });
  }
  /** A sample ladder to start from, named in the language on show when it's asked for. */
  const SAMPLE = [
    ["admiral", "admin"],
    ["captain", "officer"],
    ["lieutenant", "officer"],
    ["pilot", "member"],
    ["recruit", "member"],
  ] as const;
  function sampleLadder() {
    ladder = SAMPLE.map(([id, level], i) => ({
      key: `new${++fresh}`,
      name: t(`admin.ranks.sample.${id}.name`),
      short: t(`admin.ranks.sample.${id}.short`),
      level,
      starting: i === SAMPLE.length - 1,
      members: 0,
    }));
  }

  // -- invites
  let invUses = $state("1");
  let invDays = $state("7");
  let invRole = $state("member");
  let invNote = $state("");
  let newInvite = $state<string | null>(null);
  let copied = $state(false);
  async function createInvite() {
    await run("invite", async () => {
      const r = await api<{ url: string }>("POST", "/api/admin/invites", {
        uses: invUses === "none" ? null : Number(invUses),
        days: invDays === "none" ? null : Number(invDays),
        role: invRole,
        note: invNote || null,
      });
      newInvite = r.url;
      invNote = "";
      await load.invites();
    });
  }
  async function revokeInvite(i: Invite) {
    await run(`invite:${i.id}`, async () => {
      await api("DELETE", `/api/admin/invites/${i.id}`);
      await load.invites();
    });
  }
  async function copyNow(text: string) {
    copied = await copy(text);
    setTimeout(() => (copied = false), 1500);
  }

  // -- problem reports members sent (docs/REPORTS.md)
  let openReport = $state<number | null>(null);
  let texts = $state<Record<string, string> | null>(null);
  let cut = $state<Record<string, number>>({});
  let shown = $state("gamelog.txt");
  // A file too long to read here comes cut short, with the hub's English note at its end.
  // `cut` says how long that note is (decision 374.1; an older hub sends none): it's taken
  // off, and said in the language on show.
  const shownText = $derived.by(() => {
    const text = texts?.[shown] ?? "";
    const note = Object.hasOwn(cut, shown) ? cut[shown] : 0;
    return Number.isInteger(note) && note > 0 && note <= text.length ? `${text.slice(0, -note)}\n${t("admin.reports.cut")}` : text;
  });
  const STATUSES: Report["status"][] = ["new", "forwarded", "not_a_bug"];
  async function viewReport(r: Report) {
    if (openReport === r.id) {
      openReport = null;
      return;
    }
    await run(`report:${r.id}`, async () => {
      texts = null;
      openReport = r.id;
      const got = await api<{ texts: Record<string, string>; cut?: Record<string, number> }>("GET", `/api/admin/reports/${r.id}`);
      cut = got.cut && typeof got.cut === "object" ? got.cut : {};
      texts = got.texts;
      shown = texts["gamelog.txt"] ? "gamelog.txt" : "report.json";
    });
  }
  async function setStatus(r: Report, status: string) {
    await run(`report:${r.id}`, async () => {
      await api("PATCH", `/api/admin/reports/${r.id}`, { status });
      await load.reports();
    });
  }
  async function deleteReport(r: Report) {
    await run(`report:${r.id}`, async () => {
      await api("DELETE", `/api/admin/reports/${r.id}`);
      if (openReport === r.id) openReport = null;
      await load.reports();
    });
  }
  // Download: fetched here so the button can say what happened (a plain link saves with
  // no sign in many browsers, and a hub error would be a silent failed download).
  let saving = $state<Record<number, "busy" | "saved">>({});
  async function download(r: Report) {
    if (saving[r.id] === "busy") return;
    saving[r.id] = "busy";
    delete errors[`report:${r.id}`];
    try {
      const res = await fetch(`/api/admin/reports/${r.id}/download`);
      if (!res.ok) {
        const body: unknown = await res.json().catch(() => ({}));
        const status = String(res.status);
        throw new Told(told(body, () => t("kit.said.hub", { status })));
      }
      const name =
        /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? `Starglance-report-${r.id}.zip`;
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
      saving[r.id] = "saved";
      setTimeout(() => {
        if (saving[r.id] === "saved") delete saving[r.id];
      }, 2500);
    } catch (e) {
      delete saving[r.id];
      const why = sayOf(e);
      errors[`report:${r.id}`] = () => t("admin.reports.download_failed", { error: why() });
    }
  }
  function forward(r: Report) {
    window.open(
      issueUrl(r, t("admin.reports.issue_logs")),
      "_blank",
      "noopener,noreferrer",
    );
    if (r.status === "new") void setStatus(r, "forwarded");
  }
  const kb = (n: number) => (n < 1024 ? t("report.size.b", { n: String(n) }) : t("report.size.kb", { n: String(Math.round(n / 1024)) }));

  // -- integrations
  let keyName = $state("");
  let keyRead = $state(true);
  let keyInvites = $state(false);
  let newKey = $state<string | null>(null);
  async function createKey() {
    await run("key", async () => {
      const scopes = [...(keyRead ? ["read"] : []), ...(keyInvites ? ["invites"] : [])];
      const r = await api<{ key: string }>("POST", "/api/admin/keys", { name: keyName || t("admin.keys.default_name"), scopes });
      newKey = r.key;
      keyName = "";
      await load.integrations();
    });
  }
  async function deleteKey(k: Key) {
    await run(`key:${k.id}`, async () => {
      await api("DELETE", `/api/admin/keys/${k.id}`);
      await load.integrations();
    });
  }

  // -- settings: saved together, with Save (the bar shows once something changed)
  let saved = $state(false);
  /** What Save sends, as last loaded or saved: to tell whether anything changed. */
  let savedAs = $state("");
  const editable = (s: Settings, fy: string) =>
    JSON.stringify([
      s.org_name,
      s.discord_client_id,
      s.discord_guild_id,
      s.discord_autojoin,
      s.discord_member_role_id,
      [...s.officer_can].sort(),
      s.pickup_starters,
      s.ship_models,
      s.member_looks,
      fy.trim(),
    ]);
  function took(s: Settings) {
    settings = s;
    fyFleet = s.fleetyards?.fleet ?? "";
    savedAs = editable(s, fyFleet);
  }
  async function undoSettings() {
    discordSecret = "";
    await run("settings", load.settings);
  }
  let howto = $state<boolean | null>(null);
  /** A new client secret; empty keeps the saved one. */
  let discordSecret = $state("");
  async function saveSettings() {
    if (!settings) return;
    await run("settings", async () => {
      const s = await api<Settings>("PUT", "/api/admin/settings", {
        org_name: settings!.org_name,
        discord_client_id: settings!.discord_client_id,
        discord_client_secret: discordSecret,
        discord_guild_id: settings!.discord_guild_id,
        discord_autojoin: settings!.discord_autojoin,
        discord_member_role_id: settings!.discord_member_role_id,
        officer_can: settings!.officer_can,
        pickup_starters: settings!.pickup_starters,
        ship_models: settings!.ship_models,
        member_looks: settings!.member_looks,
        fleetyards_fleet: fyFleet.trim(),
      });
      discordSecret = "";
      took(s);
      saved = true;
      setTimeout(() => (saved = false), 1500);
    });
  }
  let fyFleet = $state("");
  const settingsChanged = $derived(!!settings && (editable(settings, fyFleet) !== savedAs || !!discordSecret));
  let fyBusy = $state(false);
  async function fyRefresh() {
    fyBusy = true;
    await run("fleetyards", async () => {
      const status = await api<Settings["fleetyards"]>("POST", "/api/admin/fleetyards/refresh");
      if (settings) settings.fleetyards = status;
    });
    fyBusy = false;
  }
  async function discordOff() {
    await run("discord", async () => {
      discordSecret = "";
      took(
        await api<Settings>("PUT", "/api/admin/settings", {
          discord_client_id: "",
          discord_guild_id: "",
          discord_clear_secret: true,
        }),
      );
    });
  }
  let copiedRedirect = $state(false);
  async function copyRedirect() {
    if (!settings) return;
    await copy(settings.discord_redirect_uri);
    copiedRedirect = true;
    setTimeout(() => (copiedRedirect = false), 1500);
  }

  // -- the org's data, and closing a hosted org (spec decision 28)
  let exporting = $state<"busy" | "saved" | null>(null);
  async function downloadAll() {
    if (exporting === "busy") return;
    exporting = "busy";
    delete errors.export;
    try {
      const res = await fetch("/api/admin/export");
      if (!res.ok) {
        const body: unknown = await res.json().catch(() => ({}));
        const status = String(res.status);
        throw new Told(told(body, () => t("kit.said.hub", { status })));
      }
      const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? "starglance-data.zip";
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
      exporting = "saved";
      setTimeout(() => {
        if (exporting === "saved") exporting = null;
      }, 2500);
    } catch (e) {
      exporting = null;
      const why = sayOf(e);
      errors.export = () => t("admin.settings.data.failed", { error: why() });
    }
  }
  let closeName = $state("");
  async function askToClose() {
    await run("close", async () => {
      took(await api<Settings>("POST", "/api/admin/close", { confirm: closeName }));
      closeName = "";
    });
  }
  async function cancelClose() {
    await run("close", async () => {
      took(await api<Settings>("DELETE", "/api/admin/close"));
    });
  }

  // -- a hosted hub's update channel
  async function setChannel(channel: "stable" | "beta") {
    await run("channel", async () => {
      const s = await api<Settings>("PUT", "/api/admin/settings", { update_channel: channel });
      if (settings) settings.update_channel = s.update_channel; // what's typed elsewhere here stays
    });
  }

  // -- restarting the hub: it ends, and Docker starts it again
  let restarting = $state<"busy" | "done" | null>(null);
  async function restartHub() {
    restarting = "busy";
    await run("restart", async () => {
      const { started } = await api<{ started: number }>("POST", "/api/admin/restart", {});
      const until = Date.now() + 60_000;
      while (Date.now() < until) {
        await new Promise((r) => setTimeout(r, 1000));
        const up = await fetch("/api/health", { cache: "no-store" })
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null);
        if (up && up.started !== started) {
          restarting = "done";
          setTimeout(() => (restarting = null), 4000);
          return;
        }
      }
      throw new Told(() => t("admin.settings.hub.restart.late"));
    });
    if (restarting === "busy") restarting = null;
  }

  const day = (ms: number) => when(ms, { day: "numeric", month: "short", year: "numeric" });

  /** A level this page doesn't know, as it was always shown: the hub's id with a capital. */
  const capital = (id: string) => id.charAt(0).toUpperCase() + id.slice(1);

  function expires(i: Invite): string {
    if (!i.expires_at) return t("admin.invites.open.never");
    const days = Math.ceil((i.expires_at - now) / 86_400_000);
    return days <= 1 ? t("admin.invites.open.today") : t("admin.invites.open.days", { n: days });
  }
  /** An open invite's line: how often it was used, when it ends, and the level it gives. */
  function inviteLine(i: Invite): string {
    const used = t("admin.invites.open.used", { limited: i.max_uses ? "yes" : "no", uses: i.uses, max: i.max_uses ?? 0 });
    const role = i.role === "member" ? "" : ` · ${maybe(`admin.invites.open.role.${i.role}`) ?? i.role}`;
    return `${used} · ${expires(i)}${role}`;
  }

  /** Where a member is: their presence as the hub names it, or when they were last seen. */
  function seen(m: MemberRow): string {
    if (m.presence !== "offline") return maybe(`admin.members.presence.${m.presence}`) ?? m.presence;
    return m.last_seen ? t("admin.members.seen", { ago: ago(m.last_seen, now) }) : t("admin.members.never_seen");
  }

  // The levels are ids: their words are looked up where they're drawn.
  const LEVELS: Role[] = ["member", "officer", "admin"];
  const levels = $derived(LEVELS.map((id) => ({ id, label: t(`standing.${id}`) })));
  const rankName = (r: Draft) => r.name.trim() || t("admin.ranks.new");
  /** A rank's line: who holds it, and whether new members start there. */
  const rankLine = (r: Draft) =>
    `${r.members ? t("admin.ranks.members", { n: r.members }) : t("admin.ranks.nobody")}${r.starting ? ` · ${t("admin.ranks.starting")}` : ""}`;
  const startKey = $derived(ladder.find((r) => r.starting)?.key ?? "");
  function startAt(key: string) {
    const i = ladder.findIndex((r) => r.key === key);
    setStarting(i, i >= 0);
  }
  /** A key's line: what it may do, by its scopes together ("read_invites"), and when it was last used. */
  function keyLine(k: Key): string {
    const does = t("admin.keys.does", { scopes: k.scopes.join("_") || "none", ids: k.scopes.join(", ") });
    return `${does} · ${k.last_used ? t("admin.keys.used", { ago: ago(k.last_used, now) }) : t("admin.keys.never_used")}`;
  }
  const TABS: Tab[] = ["members", "ranks", "invites", "reports", "integrations", "settings"];
  /** Changes not yet saved: the pop-up asks before it closes. */
  const unsaved = () => settingsChanged || ladderChanged;
</script>

<!-- What went wrong there, beside it. -->
{#snippet alert(where: string)}
  {#if errors[where]}<p class="set-alert" role="alert">{errors[where]()}</p>{/if}
{/snippet}

{#snippet ranksFoot()}
  {#if errors.ranks}
    <p class="set-alert foot-error" role="alert">{errors.ranks()}</p>
  {:else}
    <span class="foot-note" class:changed={ladderChanged}
      >{ladderChanged ? t("admin.unsaved") : ranksSaved ? t("admin.saved_note") : t("admin.ranks.foot")}</span
    >
  {/if}
  {#if ladderChanged}<button class="set-btn" onclick={() => (ladder = ranks.map(draft))}>{t("admin.undo")}</button>{/if}
  <button class="set-btn primary" disabled={!ladderChanged && !ranksSaved} onclick={saveRanks}>{ranksSaved ? t("admin.saved") : t("admin.ranks.save")}</button>
{/snippet}

{#snippet settingsFoot()}
  {#if errors.settings}
    <p class="set-alert foot-error" role="alert">{errors.settings()}</p>
  {:else}
    <span class="foot-note" class:changed={settingsChanged}
      >{settingsChanged ? t("admin.unsaved") : saved ? t("admin.saved_note") : t("admin.settings.foot")}</span
    >
  {/if}
  {#if settingsChanged}<button class="set-btn" onclick={undoSettings}>{t("admin.undo")}</button>{/if}
  <button class="set-btn primary" disabled={!settingsChanged} onclick={saveSettings}>{saved ? t("admin.saved") : t("kit.save")}</button>
{/snippet}

<Dialog
  title={t("admin.title")}
  wide
  {inline}
  {onClose}
  {unsaved}
  footer={tab === "ranks" ? ranksFoot : tab === "settings" && settings ? settingsFoot : undefined}
>
  <div class="set-tabs tabs" use:slides={tab} use:snug role="tablist" aria-label={t("admin.title")}>
    {#each TABS as id (id)}
      <button role="tab" aria-selected={tab === id} class:on={tab === id} onclick={() => (tab = id)}
        >{t(`admin.tab.${id}`)}{#if id === "reports" && newReports}<span class="count">{newReports}</span>{/if}</button
      >
    {/each}
  </div>

  {#if tab === "members"}
    <div class="set-page narrow-stack">
      {@render alert("members")}
      <Group
        title={t("admin.members.title", { n: members.length })}
        note={t("admin.members.note")}
      >
        {#each members as m (m.id)}
          <Row label={m.name}>
            {#snippet hint()}
              {#if m.id === me.id}<b class="you">{t("admin.members.you")}</b>{" · "}{/if}{#if !m.active}<b class="sus">{t("admin.members.suspended")}</b>{" · "}{/if}{t("admin.members.pcs", { n: m.pcs })} · {seen(m)}{m.discord ? " · Discord" : ""}{m.version ? ` · Starglance ${versionName(m.version)}` : ""}
            {/snippet}
            {#if ranks.length}
              <select
                class="set-select"
                value={m.rank != null ? String(m.rank) : ""}
                onchange={(e) => setRank(m, (e.target as HTMLSelectElement).value)}
                aria-label={t("admin.members.rank.label")}
                title={t("admin.members.rank.title")}
              >
                <option value="">{t("admin.members.rank.none")}</option>
                {#each ranks as r (r.id)}<option value={String(r.id)}>{r.name}</option>{/each}
              </select>
            {/if}
            <select
              class="set-select"
              value={m.role}
              onchange={(e) => setRole(m, (e.target as HTMLSelectElement).value)}
              aria-label={t("admin.members.role.label")}
              title={m.rank != null ? t("admin.members.role.title_ranked") : t("admin.members.role.title")}
            >
              {#each levels as l (l.id)}<option value={l.id}>{l.label}</option>{/each}
            </select>
            {#if m.look}
              <button class="set-btn" title={m.look === "hidden" ? t("admin.members.look.show_title") : t("admin.members.look.hide_title")} onclick={() => hideLook(m, m.look !== "hidden")}>{m.look === "hidden" ? t("admin.members.look.show") : t("admin.members.look.hide")}</button>
            {/if}
            {#if m.id !== me.id}
              <button class="set-btn" onclick={() => setActive(m, !m.active)}>{m.active ? t("admin.members.suspend") : t("admin.members.restore")}</button>
              <Ask class="set-btn danger" label={t("admin.members.remove.button")} question={t("admin.members.remove.question", { name: m.name })} danger onyes={() => remove(m)} />
            {/if}
            {#snippet more()}{@render alert(`member:${m.id}`)}{/snippet}
          </Row>
        {/each}
      </Group>
    </div>
  {:else if tab === "ranks"}
    <div class="set-page narrow-stack">
      <Group
        title={t("admin.ranks.title")}
        note={t("admin.ranks.note")}
      >
        {#each ladder as r, i (r.key)}
          <Row label={rankName(r)} hint={rankLine(r)}>
            <button class="set-btn icon" disabled={i === 0} onclick={() => moveRank(i, -1)} aria-label={t("admin.ranks.up")} title={t("admin.ranks.up")}>▲</button>
            <button
              class="set-btn icon"
              disabled={i === ladder.length - 1}
              onclick={() => moveRank(i, 1)}
              aria-label={t("admin.ranks.down")}
              title={t("admin.ranks.down")}>▼</button
            >
            <Ask
              class="set-btn danger"
              label={t("admin.ranks.remove.button")}
              question={r.members ? t("admin.ranks.remove.question", { named: r.name ? "yes" : "no", name: r.name, n: r.members }) : null}
              danger
              onyes={() => dropRank(i)}
            />
            {#snippet more()}
              <div class="rank-edit">
                <input class="set-input rname" type="text" bind:value={r.name} placeholder={t("admin.ranks.name.placeholder")} maxlength="32" aria-label={t("admin.ranks.name.label")} />
                <input
                  class="set-input rshort"
                  type="text"
                  bind:value={r.short}
                  oninput={() => (r.short = r.short.toUpperCase())}
                  placeholder={t("admin.ranks.short.placeholder")}
                  maxlength="4"
                  aria-label={t("admin.ranks.short.label")}
                  title={t("admin.ranks.short.title")}
                />
                <Seg label={t("admin.ranks.level")} options={levels} bind:value={r.level} />
              </div>
            {/snippet}
          </Row>
        {:else}
          <Row label={t("admin.ranks.empty.label")} hint={t("admin.ranks.empty.hint")}>
            <button class="set-btn" onclick={sampleLadder}>{t("admin.ranks.empty.sample")}</button>
          </Row>
        {/each}
        <Row label={t("admin.ranks.add.label")} hint={ladder.length >= 20 ? t("admin.ranks.add.full") : t("admin.ranks.add.hint")}>
          <button class="set-btn" onclick={addRank} disabled={ladder.length >= 20}>{t("admin.ranks.add.button")}</button>
        </Row>
      </Group>
      {#if ladder.length}
        <Group title={t("admin.ranks.start.title")}>
          <Row label={t("admin.ranks.start.label")} hint={startKey ? t("admin.ranks.start.hint") : t("admin.ranks.start.none_hint")}>
            <select class="set-select" value={startKey} onchange={(e) => startAt(e.currentTarget.value)} aria-label={t("admin.ranks.start.aria")}>
              <option value="">{t("admin.ranks.start.none")}</option>
              {#each ladder as r (r.key)}<option value={r.key}>{rankName(r)}</option>{/each}
            </select>
          </Row>
        </Group>
      {/if}
    </div>
  {:else if tab === "invites"}
    <div class="set-page narrow-stack">
      {@render alert("invites")}
      <Group title={t("admin.invites.new.title")}>
        <Row label={t("admin.invites.uses.label")} hint={invUses === "1" ? t("admin.invites.uses.one") : undefined}>
          <Seg
            label={t("admin.invites.uses.label")}
            bind:value={invUses}
            options={[
              { id: "1", label: "1" },
              { id: "5", label: "5" },
              { id: "25", label: "25" },
              { id: "none", label: t("admin.invites.uses.unlimited") },
            ]}
          />
        </Row>
        <Row label={t("admin.invites.expires.label")}>
          <Seg
            label={t("admin.invites.expires.label")}
            bind:value={invDays}
            options={[
              { id: "1", label: t("admin.invites.expires.days", { n: 1 }) },
              { id: "7", label: t("admin.invites.expires.days", { n: 7 }) },
              { id: "30", label: t("admin.invites.expires.days", { n: 30 }) },
              { id: "none", label: t("admin.invites.expires.never") },
            ]}
          />
        </Row>
        <Row label={t("admin.invites.role.label")} hint={maybe(`admin.invites.role_hint.${invRole}`) ?? undefined}>
          <Seg label={t("admin.invites.role.label")} bind:value={invRole} options={levels} />
        </Row>
        <Row label={t("admin.invites.note.label")} hint={t("admin.invites.note.hint")}>
          <input class="set-input field" type="text" bind:value={invNote} placeholder={t("admin.invites.note.placeholder")} maxlength="80" aria-label={t("admin.invites.note.label")} />
        </Row>
        <Row label={t("admin.invites.make.label")} hint={t("admin.invites.make.hint")}>
          <button class="set-btn primary" onclick={createInvite}>{t("admin.invites.make.button")}</button>
          {#snippet more()}
            {@render alert("invite")}
            {#if newInvite}
              <span class="set-hint"><T id="admin.invites.made" /></span>
              <div class="secret">
                <code>{newInvite}</code>
                <button class="set-btn" onclick={() => copyNow(newInvite!)}>{copied ? t("admin.copied") : t("admin.copy")}</button>
              </div>
            {/if}
          {/snippet}
        </Row>
      </Group>
      <Group title={t("admin.invites.open.title")}>
        {#each invites as i (i.id)}
          <Row label={i.note ?? t("admin.invites.open.name", { role: i.role, name: capital(i.role) })} hint={inviteLine(i)}>
            <button class="set-btn danger" onclick={() => revokeInvite(i)}>{t("admin.invites.revoke")}</button>
            {#snippet more()}{@render alert(`invite:${i.id}`)}{/snippet}
          </Row>
        {:else}
          <Row label={t("admin.invites.open.none")} hint={t("admin.invites.open.none_hint")} />
        {/each}
      </Group>
    </div>
  {:else if tab === "reports"}
    <div class="set-page narrow-stack">
      {@render alert("reports")}
      <Group title={t("admin.reports.title")}>
        {#snippet note()}<T id="admin.reports.note" values={{ issue: t("admin.reports.issue") }} />{/snippet}
        {#each reports as r (r.id)}
          <Row
            label={r.what.split("\n")[0] || t("admin.reports.untitled")}
            hint="{r.member.name}{r.machine ? ` (${r.machine})` : ''} · {ago(r.created_at, now)} · Starglance {versionName(
              r.agent_version ?? '?',
            )}{r.game ? ` · ${r.game}` : ''} · {kb(r.size)}"
          >
            <select class="set-select" value={r.status} onchange={(e) => setStatus(r, (e.target as HTMLSelectElement).value)} aria-label={t("admin.reports.status.label")}>
              {#each STATUSES as id (id)}<option value={id}>{t(`admin.reports.status.${id}`)}</option>{/each}
            </select>
            {#snippet more()}
              <div class="buttons">
                <button class="set-btn" aria-expanded={openReport === r.id} onclick={() => viewReport(r)}
                  >{openReport === r.id ? t("admin.reports.hide") : t("admin.reports.view")}</button
                >
                <button
                  class="set-btn"
                  class:saved={saving[r.id] === "saved"}
                  disabled={saving[r.id] === "busy"}
                  onclick={() => download(r)}
                  >{saving[r.id] === "busy" ? t("admin.reports.downloading") : saving[r.id] === "saved" ? t("admin.reports.saved") : t("admin.reports.download")}</button
                >
                <button class="set-btn" onclick={() => forward(r)}>{t("admin.reports.issue")}</button>
                <Ask class="set-btn danger" label={t("admin.reports.delete.button")} question={t("admin.reports.delete.question", { name: r.member.name })} danger onyes={() => deleteReport(r)} />
              </div>
              {@render alert(`report:${r.id}`)}
              {#if openReport === r.id}
                {#if r.expected}<p class="said"><T id="admin.reports.expected" values={{ text: r.expected }} /></p>{/if}
                {#if r.part}<p class="said"><T id="admin.reports.where" values={{ text: r.part }} /></p>{/if}
                {#if texts}
                  <div class="set-tabs files" use:slides={shown} role="tablist" aria-label={t("admin.reports.files")}>
                    {#each Object.keys(texts) as name (name)}
                      <button role="tab" aria-selected={shown === name} class:on={shown === name} onclick={() => (shown = name)}>{name}</button>
                    {/each}
                  </div>
                  <pre>{shownText || t("admin.reports.empty_file")}</pre>
                {:else}
                  <p class="said">{t("kit.loading")}</p>
                {/if}
              {/if}
            {/snippet}
          </Row>
        {:else}
          <Row label={t("admin.reports.none")} hint={t("admin.reports.none_hint", { report: t("report.title") })} />
        {/each}
      </Group>
    </div>
  {:else if tab === "integrations"}
    <div class="set-page narrow-stack">
      {@render alert("integrations")}
      <Group title={t("admin.keys.new.title")}>
        {#snippet note()}<T id="admin.keys.new.note" />{/snippet}
        <Row label={t("admin.keys.name.label")} hint={t("admin.keys.name.hint")}>
          <input class="set-input field" type="text" bind:value={keyName} placeholder={t("admin.keys.name.placeholder")} maxlength="32" aria-label={t("admin.keys.name.label")} />
        </Row>
        <Toggle label={t("scope.read.label")} hint={t("scope.read.hint")} bind:checked={keyRead} />
        <Toggle label={t("scope.invites.label")} hint={t("scope.invites.hint")} bind:checked={keyInvites} />
        <Row label={t("admin.keys.make.label")} hint={t("admin.keys.make.hint")}>
          <button class="set-btn primary" onclick={createKey}>{t("admin.keys.make.button")}</button>
          {#snippet more()}
            {@render alert("key")}
            {#if newKey}
              <div class="secret">
                <code>{newKey}</code>
                <button class="set-btn" onclick={() => copyNow(newKey!)}>{copied ? t("admin.copied") : t("admin.copy")}</button>
              </div>
            {/if}
          {/snippet}
        </Row>
      </Group>
      <Group title={t("admin.keys.list.title")}>
        {#each keys as k (k.id)}
          <Row label={k.name} hint={keyLine(k)}>
            <Ask class="set-btn danger" label={t("admin.keys.delete.button")} question={t("admin.keys.delete.question", { name: k.name })} danger onyes={() => deleteKey(k)} />
            {#snippet more()}{@render alert(`key:${k.id}`)}{/snippet}
          </Row>
        {:else}
          <Row label={t("admin.keys.none")} />
        {/each}
      </Group>
    </div>
  {:else if settings}
    <div class="set-page">
      <Group title={t("admin.settings.org.title")}>
        <Row label={t("admin.settings.org.name.label")} hint={t("admin.settings.org.name.hint")}>
          <input class="set-input field" type="text" bind:value={settings.org_name} maxlength="32" aria-label={t("admin.settings.org.name.label")} />
        </Row>
      </Group>

      <Group title={t("admin.settings.officers.title")} note={t("admin.settings.officers.note")}>
        {#each Object.entries(settings.officer_options) as [key, text] (key)}
          <Toggle
            label={maybe(`perm.${key}`) ?? text}
            checked={settings.officer_can.includes(key)}
            onchange={(on) =>
              (settings!.officer_can = on ? [...settings!.officer_can, key] : settings!.officer_can.filter((k) => k !== key))}
          />
        {/each}
      </Group>

      <Group title={t("admin.settings.pickup.title")} note={t("admin.settings.pickup.note")}>
        <Row label={t("admin.settings.pickup.label")}>
          <select class="set-select" bind:value={settings.pickup_starters} aria-label={t("admin.settings.pickup.aria")}>
            <option value="members">{t("admin.settings.pickup.members")}</option>
            <option value="officers">{t("admin.settings.pickup.officers")}</option>
            <option value="admins">{t("admin.settings.pickup.admins")}</option>
          </select>
        </Row>
      </Group>

      <Group title="FleetYards">
        {#snippet icon()}<FleetYardsMark size={18} name={false} />{/snippet}
        {#snippet note()}
          <T id="admin.fleetyards.note"
            >{#snippet a(words: string)}<a href="https://fleetyards.net" target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
          >
        {/snippet}
        {#if !settings.fleetyards?.fleet}
          <Row label={t("admin.fleetyards.not_yet.label")} hint={t("admin.fleetyards.not_yet.hint")}>
            <FleetYardsMark size={18} />
          </Row>
        {/if}
        <Row
          label={t("admin.fleetyards.fleet.label")}
          hint={settings.fleetyards?.fleet
            ? t("admin.fleetyards.fleet.on", {
                read: settings.fleetyards.updated_at ? "yes" : "no",
                n: settings.fleetyards.ships,
                ago: settings.fleetyards.updated_at ? ago(settings.fleetyards.updated_at, now) : "",
              })
            : t("admin.fleetyards.fleet.off")}
        >
          <input class="set-input field" type="text" bind:value={fyFleet} placeholder={t("admin.fleetyards.fleet.placeholder")} aria-label={t("admin.fleetyards.fleet.aria")} />
          {#if settings.fleetyards?.fleet}
            <button class="set-btn" disabled={fyBusy} onclick={fyRefresh}>{fyBusy ? t("admin.fleetyards.reading") : t("admin.fleetyards.refresh")}</button>
          {/if}
          {#snippet more()}
            {#if settings?.fleetyards?.error}<p class="set-alert warn">{beside(settings.fleetyards, "error")?.()}</p>{/if}
            {@render alert("fleetyards")}
          {/snippet}
        </Row>
        <Toggle
          label={t("admin.fleetyards.models.label")}
          hint={t("admin.fleetyards.models.hint")}
          bind:checked={settings.ship_models}
        />
      </Group>

      <Group title={t("admin.settings.looks.title")}>
        <Toggle
          label={t("admin.settings.looks.label")}
          hint={t("admin.settings.looks.hint")}
          bind:checked={settings.member_looks}
        />
      </Group>

      <Group
        title="Discord"
        note={settings.discord ? t("admin.discord.note.on") : t("admin.discord.note.off", { button: t("signin.discord.button") })}
      >
        <Row label={t("admin.discord.howto.label")} hint={t("admin.discord.howto.hint")}>
          <button class="set-btn" aria-expanded={howto ?? !settings.discord} onclick={() => (howto = !(howto ?? !settings!.discord))}
            >{(howto ?? !settings.discord) ? t("admin.discord.howto.hide") : t("admin.discord.howto.show")}</button
          >
          {#snippet more()}
            {#if howto ?? !settings?.discord}
              <ol class="howto">
                <li>
                  <T id="admin.discord.howto.step1"
                    >{#snippet a(words: string)}<a href="https://discord.com/developers/applications" target="_blank" rel="noopener noreferrer"
                        >{words}</a
                      >{/snippet}</T
                  >
                </li>
                <li>
                  <T id="admin.discord.howto.step2" />
                  <span class="redirect"
                    ><code>{settings?.discord_redirect_uri}</code>
                    <button class="set-btn" onclick={copyRedirect}>{copiedRedirect ? t("admin.copied") : t("admin.copy")}</button></span
                  >
                </li>
                <li><T id="admin.discord.howto.step3" /></li>
              </ol>
            {/if}
          {/snippet}
        </Row>
        <Row label={t("admin.discord.client_id")}>
          <input class="set-input field" type="text" bind:value={settings.discord_client_id} inputmode="numeric" autocomplete="off" aria-label={t("admin.discord.client_id")} />
        </Row>
        <Row label={t("admin.discord.secret.label")} hint={settings.discord_secret_set ? t("admin.discord.secret.saved") : undefined}>
          <input class="set-input field" type="password" bind:value={discordSecret} autocomplete="new-password" aria-label={t("admin.discord.secret.label")} />
        </Row>
        <Row label={t("admin.discord.server.label")} hint={t("admin.discord.server.hint")}>
          <input class="set-input field" type="text" bind:value={settings.discord_guild_id} inputmode="numeric" autocomplete="off" aria-label={t("admin.discord.server.label")} />
        </Row>
        <Row label={t("admin.discord.role.label")} hint={t("admin.discord.role.hint")}>
          <input
            class="set-input field"
            type="text"
            bind:value={settings.discord_member_role_id}
            inputmode="numeric"
            placeholder={t("admin.discord.role.placeholder")}
            aria-label={t("admin.discord.role.label")}
          />
        </Row>
        {#if settings.discord}
          <Row
            label={t("admin.discord.tokens.label")}
            hint={settings.discord_tokens_encrypted
              ? t("admin.discord.tokens.encrypted")
              : settings.host
                ? t("admin.discord.tokens.hosted", { host: settings.host.name })
                : t("admin.discord.tokens.plain")}
          />
          <Toggle label={t("admin.discord.autojoin.label")} hint={t("admin.discord.autojoin.hint")} bind:checked={settings.discord_autojoin} />
          <Row label={t("admin.discord.off.label")} hint={t("admin.discord.off.hint")}>
            <Ask class="set-btn danger" label={t("admin.discord.off.button")} question={t("admin.discord.off.question")} danger onyes={discordOff} />
            {#snippet more()}{@render alert("discord")}{/snippet}
          </Row>
        {/if}
      </Group>

      <Group title={t("admin.settings.data.title")}>
        <Row label={t("admin.settings.data.all.label")} hint={t("admin.settings.data.all.hint")}>
          <button class="set-btn" class:saved={exporting === "saved"} disabled={exporting === "busy"} onclick={downloadAll}
            >{exporting === "busy" ? t("admin.settings.data.preparing") : exporting === "saved" ? t("admin.settings.data.saved") : t("admin.settings.data.download")}</button
          >
          {#snippet more()}{@render alert("export")}{/snippet}
        </Row>
      </Group>

      <Group title={t("admin.settings.hub.title")}>
        {@const onBeta = isBeta(settings.version)}
        {@const asked = settings.update_channel}
        {@const beta = asked?.channel === "beta"}
        <Row label={t("admin.settings.hub.runs", { version: versionName(settings.version) })}>
          {#snippet hint()}
            {#if !settings?.host}
              {t("admin.hosting.channel.own")}
            {:else if beta && onBeta}
              {t("admin.hosting.channel.beta")}
            {:else if beta}
              {t("admin.hosting.channel.asked", { by: asked?.by ?? "", date: day(asked?.at ?? 0), host: settings.host.name })}
            {:else if onBeta}
              {t("admin.hosting.channel.leaving", { host: settings.host.name })}
            {:else}
              {t("admin.hosting.channel.stable")}
            {/if}
          {/snippet}
          {#if settings.host && beta && onBeta}
            <Ask label={t("admin.hosting.channel.to_stable.button")} question={t("admin.hosting.channel.to_stable.question")} onyes={() => setChannel("stable")} />
          {:else if settings.host && beta}
            <button class="set-btn" onclick={() => setChannel("stable")}>{t("admin.hosting.channel.stay_stable")}</button>
          {:else if settings.host && onBeta}
            <button class="set-btn" onclick={() => setChannel("beta")}>{t("admin.hosting.channel.stay_beta")}</button>
          {:else if settings.host}
            <Ask
              label={t("admin.hosting.channel.to_beta.button")}
              question={t("admin.hosting.channel.to_beta.question", { host: settings.host.name })}
              onyes={() => setChannel("beta")}
            />
          {/if}
          {#snippet more()}{@render alert("channel")}{/snippet}
        </Row>
        {#if settings.can_restart}
          <Row label={t("admin.settings.hub.restart.label")} hint={t("admin.settings.hub.restart.hint")}>
            <Ask
              label={restarting === "busy"
                ? t("admin.settings.hub.restart.busy")
                : restarting === "done"
                  ? t("admin.settings.hub.restart.done")
                  : t("admin.settings.hub.restart.button")}
              question={t("admin.settings.hub.restart.question")}
              yes={t("admin.settings.hub.restart.button")}
              disabled={restarting !== null}
              onyes={restartHub}
            />
            {#snippet more()}{@render alert("restart")}{/snippet}
          </Row>
        {/if}
      </Group>

      {#if settings.host}
        <Group title={t("admin.hosting.title")}>
          {#snippet note()}
            {#if settings?.host?.url}
              <T id="admin.hosting.note_link" values={{ host: settings.host.name, org: settings.org_name }}
                >{#snippet a(words: string)}<a href={settings?.host?.url} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
              >
            {:else}
              {t("admin.hosting.note", { host: settings?.host?.name ?? "", org: settings?.org_name ?? "" })}
            {/if}
          {/snippet}
          {#if settings.close_request}
            <Row
              label={t("admin.hosting.closing.label")}
              hint={t("admin.hosting.closing.hint", { by: settings.close_request.by, host: settings.host.name, date: day(settings.close_request.at) })}
            >
              <button class="set-btn" onclick={cancelClose}>{t("admin.hosting.closing.withdraw")}</button>
              {#snippet more()}{@render alert("close")}{/snippet}
            </Row>
          {:else}
            <Row
              label={t("admin.hosting.close.label")}
              hint={t("admin.hosting.close.hint", { host: settings.host.name })}
              stack
            >
              <div class="set-inline close">
                <input class="set-input" type="text" bind:value={closeName} placeholder={settings.org_name} aria-label={t("admin.hosting.close.name")} />
                <button
                  class="set-btn danger"
                  disabled={closeName.trim().toLowerCase() !== settings.org_name.trim().toLowerCase()}
                  onclick={askToClose}>{t("admin.hosting.close.button")}</button
                >
              </div>
              {#snippet more()}{@render alert("close")}{/snippet}
            </Row>
          {/if}
        </Group>
      {/if}
    </div>
  {:else}
    <div class="set-page">{@render alert("settings")}</div>
  {/if}
</Dialog>

<style>
  .field {
    width: 220px;
  }
  .close {
    max-width: 420px;
  }
  .tabs {
    margin-bottom: 14px;
    /* Scrolls on a phone, rather than widening the page to fit every tab. */
    contain: inline-size;
  }
  .count {
    margin-left: 6px;
    padding: 0 5px;
    border-radius: var(--radius-chip);
    background: var(--warn);
    color: var(--bg);
    font-size: 0.68rem;
  }
  /* The bar at the bottom: what's to save, or what went wrong saving it, then the buttons. */
  .foot-note {
    flex: 1;
    font-size: 0.8rem;
    color: var(--text-3);
  }
  .foot-note.changed {
    color: var(--text);
  }
  .foot-error {
    flex: 1 1 260px;
  }
  .you {
    color: var(--accent);
  }
  .sus {
    color: var(--warn);
  }
  .rank-edit {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .rname {
    flex: 1 1 180px;
    width: auto;
  }
  .rshort {
    flex: 0 0 7ch;
    font-family: var(--mono);
    text-transform: uppercase;
  }
  .set-btn.icon {
    width: 30px;
    padding-inline: 0;
    font-size: 0.6rem;
  }
  .set-btn.saved {
    color: var(--good);
    border-color: var(--good);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .said.said {
    margin: 0;
  }
  .files button {
    flex: 0 0 auto;
    padding-inline: 10px;
    font-family: var(--mono);
    text-transform: none;
    letter-spacing: 0;
    font-style: normal;
  }
  pre {
    margin: 0;
    max-height: 320px;
    overflow: auto;
    padding: 8px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    font-family: var(--mono);
    font-size: 0.72rem;
    white-space: pre;
  }
  .howto {
    margin: 0;
    padding-left: 20px;
    display: grid;
    gap: 6px;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .redirect {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    margin-top: 4px;
  }
  .redirect code {
    font-family: var(--mono);
    font-size: 0.75rem;
    overflow-wrap: anywhere;
  }
  /* A row with several controls: on a phone they go under its label. */
  @media (max-width: 600px) {
    .field {
      width: 150px;
    }
    .narrow-stack :global(div.set-row) {
      grid-template-columns: minmax(0, 1fr);
    }
    .narrow-stack :global(div.set-row > .set-control) {
      justify-content: flex-start;
    }
    .narrow-stack .field {
      width: 100%;
    }
  }
</style>
