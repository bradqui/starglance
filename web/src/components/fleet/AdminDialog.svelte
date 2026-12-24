<script lang="ts">
  import { slides } from "../../lib/motion";
  import FleetYardsMark from "../FleetYardsMark.svelte";
  import { onMount, untrack } from "svelte";
  import { api, copy } from "../../lib/api";
  import { ago } from "../../lib/format";
  import { issueUrl, type IssueFields } from "../../lib/issue";
  import type { Account, HubHost, Rank, Role } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Ask from "../settings/Ask.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import Dialog from "./Dialog.svelte";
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
  let errors = $state<Record<string, string>>({});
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
    fleetyards: { fleet: string | null; updated_at: number | null; ships: number; error: string | null };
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
      errors[where] = (e as Error).message;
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
  /** A sample ladder to start from. */
  function sampleLadder() {
    const sample: [string, string, Role][] = [
      ["Admiral", "ADM", "admin"],
      ["Captain", "CPT", "officer"],
      ["Lieutenant", "LT", "officer"],
      ["Pilot", "PLT", "member"],
      ["Recruit", "RCT", "member"],
    ];
    ladder = sample.map(([name, short, level], i) => ({
      key: `new${++fresh}`,
      name,
      short,
      level,
      starting: i === sample.length - 1,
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
  let shown = $state("gamelog.txt");
  const STATUS: Record<Report["status"], string> = { new: "New", forwarded: "Forwarded", not_a_bug: "Not a bug" };
  async function viewReport(r: Report) {
    if (openReport === r.id) {
      openReport = null;
      return;
    }
    await run(`report:${r.id}`, async () => {
      texts = null;
      openReport = r.id;
      texts = (await api<{ texts: Record<string, string> }>("GET", `/api/admin/reports/${r.id}`)).texts;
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
        const body = await res.json().catch(() => ({}));
        throw new Error((body as { error?: string }).error ?? `The hub said ${res.status}.`);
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
      errors[`report:${r.id}`] = `Couldn't download the report: ${(e as Error).message}`;
    }
  }
  function forward(r: Report) {
    window.open(
      issueUrl(r, "Sent through a fleet hub. Report file: drop it here."),
      "_blank",
      "noopener,noreferrer",
    );
    if (r.status === "new") void setStatus(r, "forwarded");
  }
  const kb = (n: number) => (n < 1024 ? `${n} B` : `${Math.round(n / 1024)} KB`);

  // -- integrations
  let keyName = $state("");
  let keyRead = $state(true);
  let keyInvites = $state(false);
  let newKey = $state<string | null>(null);
  async function createKey() {
    await run("key", async () => {
      const scopes = [...(keyRead ? ["read"] : []), ...(keyInvites ? ["invites"] : [])];
      const r = await api<{ key: string }>("POST", "/api/admin/keys", { name: keyName || "Integration", scopes });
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
        const body = await res.json().catch(() => ({}));
        throw new Error((body as { error?: string }).error ?? `The hub said ${res.status}.`);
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
      errors.export = `Couldn't download the data: ${(e as Error).message}`;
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
      throw new Error("The hub hasn't come back yet. Give it another minute, then ask whoever runs its server.");
    });
    if (restarting === "busy") restarting = null;
  }

  const day = (ms: number) => new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

  function roleName(role: string): string {
    return role.charAt(0).toUpperCase() + role.slice(1);
  }

  function expires(i: Invite): string {
    if (!i.expires_at) return "never expires";
    const days = Math.ceil((i.expires_at - now) / 86_400_000);
    return days <= 1 ? "expires today" : `expires in ${days} days`;
  }

  const LEVELS: { id: Role; label: string }[] = [
    { id: "member", label: "Member" },
    { id: "officer", label: "Officer" },
    { id: "admin", label: "Admin" },
  ];
  const ROLE_HINT: Record<string, string | undefined> = {
    officer: "Officers start and run wings, as Settings allows.",
    admin: "Admins manage everything, this screen included.",
  };
  const people = (n: number) => `${n} member${n === 1 ? "" : "s"}`;
  const rankName = (r: Draft) => r.name.trim() || "New rank";
  const startKey = $derived(ladder.find((r) => r.starting)?.key ?? "");
  function startAt(key: string) {
    const i = ladder.findIndex((r) => r.key === key);
    setStarting(i, i >= 0);
  }
  const SCOPE: Record<string, string> = { read: "reads the fleet", invites: "creates invites" };
  function scopes(k: Key): string {
    const text = k.scopes.map((s) => SCOPE[s] ?? s).join(", ") || "no access";
    return text[0].toUpperCase() + text.slice(1);
  }
  const TABS: [Tab, string][] = [
    ["members", "Members"],
    ["ranks", "Ranks"],
    ["invites", "Invites"],
    ["reports", "Reports"],
    ["integrations", "Integrations"],
    ["settings", "Settings"],
  ];
  /** Changes not yet saved: the pop-up asks before it closes. */
  const unsaved = () => settingsChanged || ladderChanged;
</script>

<!-- What went wrong there, beside it. -->
{#snippet alert(where: string)}
  {#if errors[where]}<p class="set-alert" role="alert">{errors[where]}</p>{/if}
{/snippet}

{#snippet ranksFoot()}
  {#if errors.ranks}
    <p class="set-alert foot-error" role="alert">{errors.ranks}</p>
  {:else}
    <span class="foot-note" class:changed={ladderChanged}
      >{ladderChanged ? "You have changes to save." : ranksSaved ? "Saved." : "Changes to the ranks are saved together."}</span
    >
  {/if}
  {#if ladderChanged}<button class="set-btn" onclick={() => (ladder = ranks.map(draft))}>Undo</button>{/if}
  <button class="set-btn primary" disabled={!ladderChanged && !ranksSaved} onclick={saveRanks}>{ranksSaved ? "Saved" : "Save ranks"}</button>
{/snippet}

{#snippet settingsFoot()}
  {#if errors.settings}
    <p class="set-alert foot-error" role="alert">{errors.settings}</p>
  {:else}
    <span class="foot-note" class:changed={settingsChanged}
      >{settingsChanged ? "You have changes to save." : saved ? "Saved." : "Changes to the settings are saved together."}</span
    >
  {/if}
  {#if settingsChanged}<button class="set-btn" onclick={undoSettings}>Undo</button>{/if}
  <button class="set-btn primary" disabled={!settingsChanged} onclick={saveSettings}>{saved ? "Saved" : "Save"}</button>
{/snippet}

<Dialog
  title="Admin"
  wide
  {inline}
  {onClose}
  {unsaved}
  footer={tab === "ranks" ? ranksFoot : tab === "settings" && settings ? settingsFoot : undefined}
>
  <div class="set-tabs tabs" use:slides={tab} role="tablist" aria-label="Admin">
    {#each TABS as [id, label] (id)}
      <button role="tab" aria-selected={tab === id} class:on={tab === id} onclick={() => (tab = id)}
        >{label}{#if id === "reports" && newReports}<span class="count">{newReports}</span>{/if}</button
      >
    {/each}
  </div>

  {#if tab === "members"}
    <div class="set-page narrow-stack">
      {@render alert("members")}
      <Group
        title="Members · {members.length}"
        note="A person's rank sets their level, so choosing a level here takes their rank away. Admins manage everything, and officers can do what you allow in Settings."
      >
        {#each members as m (m.id)}
          <Row label={m.name}>
            {#snippet hint()}
              {#if m.id === me.id}<b class="you">You</b>{" · "}{/if}{#if !m.active}<b class="sus">Suspended</b>{" · "}{/if}{m.pcs} PC{m.pcs === 1
                ? ""
                : "s"} · {m.presence === "offline" ? (m.last_seen ? `seen ${ago(m.last_seen, now)}` : "never seen") : m.presence}{m.discord
                ? " · Discord"
                : ""}{m.version ? ` · Starglance ${versionName(m.version)}` : ""}
            {/snippet}
            {#if ranks.length}
              <select
                class="set-select"
                value={m.rank != null ? String(m.rank) : ""}
                onchange={(e) => setRank(m, (e.target as HTMLSelectElement).value)}
                aria-label="Rank"
                title="Their rank, which gives its level (Ranks tab)"
              >
                <option value="">No rank</option>
                {#each ranks as r (r.id)}<option value={String(r.id)}>{r.name}</option>{/each}
              </select>
            {/if}
            <select
              class="set-select"
              value={m.role}
              onchange={(e) => setRole(m, (e.target as HTMLSelectElement).value)}
              aria-label="Role"
              title={m.rank != null
                ? "Set by their rank; choosing a level here takes the rank away"
                : "Officers start and run wings, as Settings allows; admins manage everything"}
            >
              {#each LEVELS as l (l.id)}<option value={l.id}>{l.label}</option>{/each}
            </select>
            {#if m.look}
              <button class="set-btn" title={m.look === "hidden" ? "Shows their own layouts and themes to the fleet again" : "Stops showing the fleet their own layouts and themes"} onclick={() => hideLook(m, m.look !== "hidden")}>{m.look === "hidden" ? "Show look" : "Hide look"}</button>
            {/if}
            {#if m.id !== me.id}
              <button class="set-btn" onclick={() => setActive(m, !m.active)}>{m.active ? "Suspend" : "Restore"}</button>
              <Ask class="set-btn danger" label="Remove" question="Remove {m.name}? Their PCs are unlinked and their history is deleted." danger onyes={() => remove(m)} />
            {/if}
            {#snippet more()}{@render alert(`member:${m.id}`)}{/snippet}
          </Row>
        {/each}
      </Group>
    </div>
  {:else if tab === "ranks"}
    <div class="set-page narrow-stack">
      <Group
        title="Ranks, highest first"
        note="Each rank sets a level, which is member, officer, or admin. To promote someone, pick their new rank on the Members tab. Ranks show next to people's names, and you can group the roster by them."
      >
        {#each ladder as r, i (r.key)}
          <Row label={rankName(r)} hint="{r.members ? people(r.members) : 'Nobody yet'}{r.starting ? ' · new members start here' : ''}">
            <button class="set-btn icon" disabled={i === 0} onclick={() => moveRank(i, -1)} aria-label="Move up" title="Move up">▲</button>
            <button
              class="set-btn icon"
              disabled={i === ladder.length - 1}
              onclick={() => moveRank(i, 1)}
              aria-label="Move down"
              title="Move down">▼</button
            >
            <Ask
              class="set-btn danger"
              label="Remove"
              question={r.members ? `Remove ${r.name || "this rank"}? Its ${r.members} member${r.members === 1 ? "" : "s"} keep their level, with no rank.` : null}
              danger
              onyes={() => dropRank(i)}
            />
            {#snippet more()}
              <div class="rank-edit">
                <input class="set-input rname" type="text" bind:value={r.name} placeholder="Name, like Lieutenant" maxlength="32" aria-label="Name" />
                <input
                  class="set-input rshort"
                  type="text"
                  bind:value={r.short}
                  oninput={() => (r.short = r.short.toUpperCase())}
                  placeholder="LT"
                  maxlength="4"
                  aria-label="Short form"
                  title="2 to 4 capitals or digits, shown by names"
                />
                <Seg label="Level" options={LEVELS} bind:value={r.level} />
              </div>
            {/snippet}
          </Row>
        {:else}
          <Row label="No ranks yet" hint="Start from a sample and change it, or add your own.">
            <button class="set-btn" onclick={sampleLadder}>Start from a sample</button>
          </Row>
        {/each}
        <Row label="Add a rank" hint={ladder.length >= 20 ? "You can have up to twenty." : "It goes at the bottom, and you can move it with the arrows."}>
          <button class="set-btn" onclick={addRank} disabled={ladder.length >= 20}>Add</button>
        </Row>
      </Group>
      {#if ladder.length}
        <Group title="New members">
          <Row
            label="They start at"
            hint={startKey ? "People you invite as officers or admins start without a rank." : "They start without a rank."}
          >
            <select class="set-select" value={startKey} onchange={(e) => startAt(e.currentTarget.value)} aria-label="New members start at">
              <option value="">No rank</option>
              {#each ladder as r (r.key)}<option value={r.key}>{rankName(r)}</option>{/each}
            </select>
          </Row>
        </Group>
      {/if}
    </div>
  {:else if tab === "invites"}
    <div class="set-page narrow-stack">
      {@render alert("invites")}
      <Group title="New invite">
        <Row label="Uses" hint={invUses === "1" ? "For one person." : undefined}>
          <Seg
            label="Uses"
            bind:value={invUses}
            options={[
              { id: "1", label: "1" },
              { id: "5", label: "5" },
              { id: "25", label: "25" },
              { id: "none", label: "Unlimited" },
            ]}
          />
        </Row>
        <Row label="Expires">
          <Seg
            label="Expires"
            bind:value={invDays}
            options={[
              { id: "1", label: "1 day" },
              { id: "7", label: "7 days" },
              { id: "30", label: "30 days" },
              { id: "none", label: "Never" },
            ]}
          />
        </Row>
        <Row label="Role" hint={ROLE_HINT[invRole]}>
          <Seg label="Role" bind:value={invRole} options={LEVELS} />
        </Row>
        <Row label="Note" hint="Who it's for, so you can tell the links apart">
          <input class="set-input field" type="text" bind:value={invNote} placeholder="Optional" maxlength="80" aria-label="Note" />
        </Row>
        <Row label="Make the link" hint="It's only shown once, so copy it and send it.">
          <button class="set-btn primary" onclick={createInvite}>Create</button>
          {#snippet more()}
            {@render alert("invite")}
            {#if newInvite}
              <span class="set-hint">Send this link. People can open it in a browser or run <code>starglance link &lt;link&gt;</code>.</span>
              <div class="secret">
                <code>{newInvite}</code>
                <button class="set-btn" onclick={() => copyNow(newInvite!)}>{copied ? "Copied" : "Copy"}</button>
              </div>
            {/if}
          {/snippet}
        </Row>
      </Group>
      <Group title="Open invites">
        {#each invites as i (i.id)}
          <Row
            label={i.note ?? (i.role === "member" ? "Invite" : `${roleName(i.role)} invite`)}
            hint="{i.uses}{i.max_uses ? ` of ${i.max_uses}` : ''} used · {expires(i)}{i.role !== 'member' ? ` · ${i.role}` : ''}"
          >
            <button class="set-btn danger" onclick={() => revokeInvite(i)}>Revoke</button>
            {#snippet more()}{@render alert(`invite:${i.id}`)}{/snippet}
          </Row>
        {:else}
          <Row label="None" hint="A link is only shown when you make it." />
        {/each}
      </Group>
    </div>
  {:else if tab === "reports"}
    <div class="set-page narrow-stack">
      {@render alert("reports")}
      <Group title="Problem reports">
        {#snippet note()}
          These are reports your members sent from Starglance. They have a few minutes of telemetry and Game.log, with names, IDs,
          and addresses taken out, and they're deleted after 30 days. If one looks like a real bug, download it, choose <b>Open a
          GitHub issue</b>, and attach it to the form.
        {/snippet}
        {#each reports as r (r.id)}
          <Row
            label={r.what.split("\n")[0] || "Problem report"}
            hint="{r.member.name}{r.machine ? ` (${r.machine})` : ''} · {ago(r.created_at, now)} · Starglance {versionName(
              r.agent_version ?? '?',
            )}{r.game ? ` · ${r.game}` : ''} · {kb(r.size)}"
          >
            <select class="set-select" value={r.status} onchange={(e) => setStatus(r, (e.target as HTMLSelectElement).value)} aria-label="Status">
              {#each Object.entries(STATUS) as [id, label] (id)}<option value={id}>{label}</option>{/each}
            </select>
            {#snippet more()}
              <div class="buttons">
                <button class="set-btn" aria-expanded={openReport === r.id} onclick={() => viewReport(r)}
                  >{openReport === r.id ? "Hide" : "View"}</button
                >
                <button
                  class="set-btn"
                  class:saved={saving[r.id] === "saved"}
                  disabled={saving[r.id] === "busy"}
                  onclick={() => download(r)}
                  >{saving[r.id] === "busy" ? "Downloading…" : saving[r.id] === "saved" ? "Saved ✓" : "Download"}</button
                >
                <button class="set-btn" onclick={() => forward(r)}>Open a GitHub issue</button>
                <Ask class="set-btn danger" label="Delete" question="Delete {r.member.name}'s report? It can't be brought back." danger onyes={() => deleteReport(r)} />
              </div>
              {@render alert(`report:${r.id}`)}
              {#if openReport === r.id}
                {#if r.expected}<p class="said"><b>Expected:</b> {r.expected}</p>{/if}
                {#if r.part}<p class="said"><b>Where:</b> {r.part}</p>{/if}
                {#if texts}
                  <div class="set-tabs files" use:slides={shown} role="tablist" aria-label="Files in the report">
                    {#each Object.keys(texts) as name (name)}
                      <button role="tab" aria-selected={shown === name} class:on={shown === name} onclick={() => (shown = name)}>{name}</button>
                    {/each}
                  </div>
                  <pre>{texts[shown] || "(empty)"}</pre>
                {:else}
                  <p class="said">Loading…</p>
                {/if}
              {/if}
            {/snippet}
          </Row>
        {:else}
          <Row label="None yet" hint="Members send them from Starglance with Report a problem." />
        {/each}
      </Group>
    </div>
  {:else if tab === "integrations"}
    <div class="set-page narrow-stack">
      {@render alert("integrations")}
      <Group title="New key">
        {#snippet note()}
          API keys let a Discord bot or a script read the fleet, follow events, and create invites. <code>docs/HUB_API.md</code> in the
          project explains how.
        {/snippet}
        <Row label="Name" hint="What will use it">
          <input class="set-input field" type="text" bind:value={keyName} placeholder="Discord bot" maxlength="32" aria-label="Name" />
        </Row>
        <Toggle label="Read the fleet" hint="The roster, members' live status, ops, and events" bind:checked={keyRead} />
        <Toggle label="Create invites" hint="Only for members, never officers or admins" bind:checked={keyInvites} />
        <Row label="Make the key" hint="It's only shown once, so copy it now.">
          <button class="set-btn primary" onclick={createKey}>Create key</button>
          {#snippet more()}
            {@render alert("key")}
            {#if newKey}
              <div class="secret">
                <code>{newKey}</code>
                <button class="set-btn" onclick={() => copyNow(newKey!)}>{copied ? "Copied" : "Copy"}</button>
              </div>
            {/if}
          {/snippet}
        </Row>
      </Group>
      <Group title="Keys">
        {#each keys as k (k.id)}
          <Row
            label={k.name}
            hint="{scopes(k)} · {k.last_used ? `used ${ago(k.last_used, now)}` : 'never used'}"
          >
            <Ask class="set-btn danger" label="Delete" question={`Delete the key "${k.name}"? Anything using it stops working.`} danger onyes={() => deleteKey(k)} />
            {#snippet more()}{@render alert(`key:${k.id}`)}{/snippet}
          </Row>
        {:else}
          <Row label="No keys yet" />
        {/each}
      </Group>
    </div>
  {:else if settings}
    <div class="set-page">
      <Group title="Org">
        <Row label="Org name" hint="Shows on the fleet page and its invites.">
          <input class="set-input field" type="text" bind:value={settings.org_name} maxlength="32" aria-label="Org name" />
        </Row>
      </Group>

      <Group
        title="What officers can do"
        note="Officers can't manage members, invites, keys, or settings. A wing's lead can always run their own wing."
      >
        {#each Object.entries(settings.officer_options) as [key, text] (key)}
          <Toggle
            label={text}
            checked={settings.officer_can.includes(key)}
            onchange={(on) =>
              (settings!.officer_can = on ? [...settings!.officer_can, key] : settings!.officer_can.filter((k) => k !== key))}
          />
        {/each}
      </Group>

      <Group title="Pick-up wings" note="These wings are for one night. Anyone can join, and they close when everyone leaves or has been offline for 2 hours.">
        <Row label="Who can start one">
          <select class="set-select" bind:value={settings.pickup_starters} aria-label="Who can start a pick-up wing">
            <option value="members">Everyone</option>
            <option value="officers">Officers and admins</option>
            <option value="admins">Admins only</option>
          </select>
        </Row>
      </Group>

      <Group title="FleetYards">
        {#snippet icon()}<FleetYardsMark size={18} name={false} />{/snippet}
        {#snippet note()}
          Show your org's ships from <a href="https://fleetyards.net" target="_blank" rel="noopener noreferrer">FleetYards.net</a>. You get a
          Hangar tab with who owns what, and you can ask for a kind of ship when you plan ops, like "medium combat" or "96 SCU or more."
          Your fleet has to be public there. The hub reads FleetYards' public data every few hours and doesn't send anything about your members.
        {/snippet}
        {#if !settings.fleetyards?.fleet}
          <Row label="Not on FleetYards yet?" hint="Make your org's fleet there and set it to public, then enter its name below.">
            <FleetYardsMark size={18} />
          </Row>
        {/if}
        <Row
          label="Your fleet on FleetYards"
          hint={settings.fleetyards?.fleet
            ? `On: ${settings.fleetyards.ships} ships${settings.fleetyards.updated_at ? `, updated ${ago(settings.fleetyards.updated_at, now)}` : ", reading…"}.`
            : "Off. The name in your fleet's FleetYards address; empty switches it off."}
        >
          <input class="set-input field" type="text" bind:value={fyFleet} placeholder="your-fleet" aria-label="FleetYards fleet" />
          {#if settings.fleetyards?.fleet}
            <button class="set-btn" disabled={fyBusy} onclick={fyRefresh}>{fyBusy ? "Reading…" : "Refresh"}</button>
          {/if}
          {#snippet more()}
            {#if settings?.fleetyards?.error}<p class="set-alert warn">{settings.fleetyards.error}</p>{/if}
            {@render alert("fleetyards")}
          {/snippet}
        </Row>
        <Toggle
          label="Ship models"
          hint="Shows members' ships as holograms of the real models. Each person is asked first, and their browser loads them from FleetYards. If this is off, everyone sees a generic ship."
          bind:checked={settings.ship_models}
        />
      </Group>

      <Group title="Looks">
        <Toggle
          label="Members' own looks"
          hint="Anyone who chooses to can show the fleet the layouts and themes they made, on their card and their page. If this is off, nobody sees them."
          bind:checked={settings.member_looks}
        />
      </Group>

      <Group
        title="Discord"
        note={settings.discord
          ? "On: members can connect Discord and sign in with it, through your own Discord application."
          : "Off. To offer “Sign in with Discord”, connect your org's Discord application and server."}
      >
        <Row label="How to set it up" hint="Do these three steps in Discord, then fill in the four fields below.">
          <button class="set-btn" aria-expanded={howto ?? !settings.discord} onclick={() => (howto = !(howto ?? !settings!.discord))}
            >{(howto ?? !settings.discord) ? "Hide" : "Show"}</button
          >
          {#snippet more()}
            {#if howto ?? !settings?.discord}
              <ol class="howto">
                <li>
                  At <a href="https://discord.com/developers/applications" target="_blank" rel="noopener noreferrer"
                    >discord.com/developers</a
                  >, choose <b>New Application</b> and name it after your org. Members see the name when they sign in.
                </li>
                <li>
                  On its <b>OAuth2</b> page, add this redirect, then copy the Client ID and Client Secret below:
                  <span class="redirect"
                    ><code>{settings?.discord_redirect_uri}</code>
                    <button class="set-btn" onclick={copyRedirect}>{copiedRedirect ? "Copied" : "Copy"}</button></span
                  >
                </li>
                <li>
                  In Discord, turn on <b>Developer Mode</b> (User Settings → Advanced). Right-click your server's icon →
                  <b>Copy Server ID</b>; for a member role, Server Settings → Roles → right-click it → <b>Copy Role ID</b>.
                </li>
              </ol>
            {/if}
          {/snippet}
        </Row>
        <Row label="Client ID">
          <input class="set-input field" type="text" bind:value={settings.discord_client_id} inputmode="numeric" autocomplete="off" aria-label="Client ID" />
        </Row>
        <Row label="Client secret" hint={settings.discord_secret_set ? "Saved. Type a new one to change it." : undefined}>
          <input class="set-input field" type="password" bind:value={discordSecret} autocomplete="new-password" aria-label="Client secret" />
        </Row>
        <Row label="Server ID" hint="Only Discord accounts in your server can sign in.">
          <input class="set-input field" type="text" bind:value={settings.discord_guild_id} inputmode="numeric" autocomplete="off" aria-label="Server ID" />
        </Row>
        <Row
          label="Member role ID"
          hint="Optional. Only people with this role can sign in. Members who connected Discord are suspended if they lose it and restored if they get it back."
        >
          <input
            class="set-input field"
            type="text"
            bind:value={settings.discord_member_role_id}
            inputmode="numeric"
            placeholder="Any member"
            aria-label="Member role ID"
          />
        </Row>
        {#if settings.discord}
          <Row
            label="Members' Discord tokens"
            hint={settings.discord_tokens_encrypted
              ? "Encrypted in this hub's database, with a key kept outside it."
              : settings.host
                ? `Stored without encryption. ${settings.host.name} can switch it on for this hub.`
                : "These aren't encrypted. Set HUB_SECRET_KEY where the hub runs to encrypt them. The guide explains how under Setting up a hub."}
          />
          <Toggle label="Join without an invite" hint="People with the member role can join just by signing in with Discord." bind:checked={settings.discord_autojoin} />
          <Row label="Turn off Discord" hint="Members sign in with their PCs' links or codes instead.">
            <Ask class="set-btn danger" label="Turn off" question="Turn off Discord sign-in? Members sign in with their PCs' links or codes instead." danger onyes={discordOff} />
            {#snippet more()}{@render alert("discord")}{/snippet}
          </Row>
        {/if}
      </Group>

      <Group title="Your data">
        <Row
          label="Download everything"
          hint="Saves everything this hub keeps as one file. Tokens and keys in it are only hashes. Use it as a backup or to run your own hub."
        >
          <button class="set-btn" class:saved={exporting === "saved"} disabled={exporting === "busy"} onclick={downloadAll}
            >{exporting === "busy" ? "Preparing…" : exporting === "saved" ? "Saved ✓" : "Download"}</button
          >
          {#snippet more()}{@render alert("export")}{/snippet}
        </Row>
      </Group>

      <Group title="This hub">
        {@const onBeta = isBeta(settings.version)}
        {@const asked = settings.update_channel}
        {@const beta = asked?.channel === "beta"}
        <Row label="This hub runs {versionName(settings.version)}">
          {#snippet hint()}
            {#if !settings?.host}
              Whoever runs the hub's server updates it and chooses its channel.
            {:else if beta && onBeta}
              You're on Beta, so this hub gets new versions early.
            {:else if beta}
              {asked?.by} asked for Beta on {day(asked?.at ?? 0)}. {settings.host.name} moves this hub to the next beta when they update it.
            {:else if onBeta}
              You're going back to Stable. This hub stays on the beta until a Stable release is newer. If you can't wait, ask {settings.host
                .name} to restore the backup from before the switch.
            {:else}
              You're on Stable. Beta gets new versions early, so some things may not work yet.
            {/if}
          {/snippet}
          {#if settings.host && beta && onBeta}
            <Ask
              label="Switch to Stable"
              question="Switch this hub back to Stable? It stays on this beta until a Stable release is newer, and nothing is lost."
              onyes={() => setChannel("stable")}
            />
          {:else if settings.host && beta}
            <button class="set-btn" onclick={() => setChannel("stable")}>Stay on Stable</button>
          {:else if settings.host && onBeta}
            <button class="set-btn" onclick={() => setChannel("beta")}>Stay on Beta</button>
          {:else if settings.host}
            <Ask
              label="Switch to Beta"
              question="Switch this hub to Beta? {settings.host
                .name} backs it up first. To come back, you wait for the next Stable release, or they restore that backup and you lose what changed since. Members choose their own app's channel."
              onyes={() => setChannel("beta")}
            />
          {/if}
          {#snippet more()}{@render alert("channel")}{/snippet}
        </Row>
        {#if settings.can_restart}
          <Row label="Restart the hub" hint="Try this if something on it is stuck. Everyone reconnects by themselves within a few seconds.">
            <Ask
              label={restarting === "busy" ? "Restarting…" : restarting === "done" ? "Restarted ✓" : "Restart"}
              question="Restart the hub? The fleet page and everyone's connection drop for a few seconds. Nothing is lost."
              yes="Restart"
              disabled={restarting !== null}
              onyes={restartHub}
            />
            {#snippet more()}{@render alert("restart")}{/snippet}
          </Row>
        {/if}
      </Group>

      {#if settings.host}
        <Group title="Hosting">
          {#snippet note()}
            {settings?.host?.name} runs this hub for {settings?.org_name}{#if settings?.host?.url}{" "}(<a
                href={settings.host.url}
                target="_blank"
                rel="noopener noreferrer">privacy and terms</a
              >){/if}.
          {/snippet}
          {#if settings.close_request}
            <Row
              label="Closing requested"
              hint="{settings.close_request.by} asked {settings.host.name} on {day(settings.close_request
                .at)} to close this org. They delete the org and all its data; download it first if you want to keep it."
            >
              <button class="set-btn" onclick={cancelClose}>Withdraw</button>
              {#snippet more()}{@render alert("close")}{/snippet}
            </Row>
          {:else}
            <Row
              label="Close this org"
              hint="Asks {settings.host.name} to delete it and everything in it. Download your data first if you want to keep it. Type the org's name to confirm."
              stack
            >
              <div class="set-inline close">
                <input class="set-input" type="text" bind:value={closeName} placeholder={settings.org_name} aria-label="The org's name" />
                <button
                  class="set-btn danger"
                  disabled={closeName.trim().toLowerCase() !== settings.org_name.trim().toLowerCase()}
                  onclick={askToClose}>Ask to close this org</button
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
