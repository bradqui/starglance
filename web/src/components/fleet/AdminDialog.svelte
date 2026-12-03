<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { api, copy } from "../../lib/api";
  import { ago } from "../../lib/format";
  import { issueUrl, type IssueFields } from "../../lib/issue";
  import type { Account, HubHost, Rank, Role } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import Dialog from "./Dialog.svelte";

  type Tab = "members" | "ranks" | "invites" | "reports" | "integrations" | "settings";
  let {
    me,
    inline = false,
    initialTab = "members",
    onClose,
  }: { me: Account; inline?: boolean; initialTab?: Tab; onClose: () => void } = $props();

  let tab = $state<Tab>(untrack(() => initialTab));
  let error = $state("");
  const now = Date.now();

  interface MemberRow extends Account {
    pcs: number;
    last_seen: number | null;
    presence: string;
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
    discord_guild_id: string | null;
    discord_redirect_uri: string;
    discord_autojoin: boolean;
    discord_member_role_id: string | null;
    host: HubHost | null;
    close_request: { at: number; by: string } | null;
    /** What officers may do (spec decision 32), and every choice with its label. */
    officer_can: string[];
    officer_options: Record<string, string>;
    /** Who may start pick-up wings (spec decision 33). */
    pickup_starters: "admins" | "officers" | "members";
    /** FleetYards (spec decision 38): the fleet it reads, and how that went. */
    fleetyards: { fleet: string | null; updated_at: number | null; ships: number; error: string | null };
    /** Ship holograms from FleetYards on the fleet page (spec decision 53). */
    ship_models: boolean;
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

  async function run(fn: () => Promise<unknown>) {
    error = "";
    try {
      await fn();
    } catch (e) {
      error = (e as Error).message;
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
  onMount(() => run(async () => Promise.all(Object.values(load).map((f) => f()))));

  // -- members
  async function setRole(m: MemberRow, role: string) {
    await run(async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { role });
      await load.members();
    });
  }
  async function setRank(m: MemberRow, value: string) {
    await run(async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { rank: value ? Number(value) : null });
      await Promise.all([load.members(), load.ranks()]);
    });
  }
  async function setActive(m: MemberRow, active: boolean) {
    await run(async () => {
      await api("PATCH", `/api/admin/members/${m.id}`, { active });
      await load.members();
    });
  }
  async function remove(m: MemberRow) {
    if (!confirm(`Remove ${m.name}? Their PCs are unlinked and their history is deleted.`)) return;
    await run(async () => {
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
    const r = ladder[i];
    const who = `${r.members} member${r.members === 1 ? "" : "s"}`;
    if (r.members && !confirm(`Remove ${r.name || "this rank"}? Its ${who} keep their level, with no rank.`)) return;
    ladder = ladder.filter((_, j) => j !== i);
  }
  function setStarting(i: number, on: boolean) {
    ladder = ladder.map((r, j) => ({ ...r, starting: on && j === i }));
  }
  async function saveRanks() {
    await run(async () => {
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
    await run(async () => {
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
    await run(async () => {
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
    await run(async () => {
      texts = null;
      openReport = r.id;
      texts = (await api<{ texts: Record<string, string> }>("GET", `/api/admin/reports/${r.id}`)).texts;
      shown = texts["gamelog.txt"] ? "gamelog.txt" : "report.json";
    });
  }
  async function setStatus(r: Report, status: string) {
    await run(async () => {
      await api("PATCH", `/api/admin/reports/${r.id}`, { status });
      await load.reports();
    });
  }
  async function deleteReport(r: Report) {
    if (!confirm(`Delete ${r.member.name}'s report? It can't be brought back.`)) return;
    await run(async () => {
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
    error = "";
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
      error = `Couldn't download the report: ${(e as Error).message}`;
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
    await run(async () => {
      const scopes = [...(keyRead ? ["read"] : []), ...(keyInvites ? ["invites"] : [])];
      const r = await api<{ key: string }>("POST", "/api/admin/keys", { name: keyName || "Integration", scopes });
      newKey = r.key;
      keyName = "";
      await load.integrations();
    });
  }
  async function deleteKey(k: Key) {
    if (!confirm(`Delete the key "${k.name}"? Anything using it stops working.`)) return;
    await run(async () => {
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
      fy.trim(),
    ]);
  function took(s: Settings) {
    settings = s;
    fyFleet = s.fleetyards?.fleet ?? "";
    savedAs = editable(s, fyFleet);
  }
  async function undoSettings() {
    discordSecret = "";
    await run(load.settings);
  }
  let howto = $state<boolean | null>(null);
  /** A new client secret; empty keeps the saved one. */
  let discordSecret = $state("");
  async function saveSettings() {
    if (!settings) return;
    await run(async () => {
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
    await run(async () => {
      const status = await api<Settings["fleetyards"]>("POST", "/api/admin/fleetyards/refresh");
      if (settings) settings.fleetyards = status;
    });
    fyBusy = false;
  }
  async function discordOff() {
    if (!confirm("Turn off Discord sign-in? Members sign in with their PCs' links or codes instead.")) return;
    await run(async () => {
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
    error = "";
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
      error = `Couldn't download the data: ${(e as Error).message}`;
    }
  }
  let closeName = $state("");
  async function askToClose() {
    await run(async () => {
      took(await api<Settings>("POST", "/api/admin/close", { confirm: closeName }));
      closeName = "";
    });
  }
  async function cancelClose() {
    await run(async () => {
      took(await api<Settings>("DELETE", "/api/admin/close"));
    });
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
</script>

<Dialog title="Admin" wide {inline} {onClose}>
  <nav class="tabs">
    {#each [["members", "Members"], ["ranks", "Ranks"], ["invites", "Invites"], ["reports", "Reports"], ["integrations", "Integrations"], ["settings", "Settings"]] as [id, label] (id)}
      <button class="tap" style:--tap="7px" class:on={tab === id} onclick={() => (tab = id as Tab)}
        >{label}{#if id === "reports" && newReports}<span class="count">{newReports}</span>{/if}</button
      >
    {/each}
  </nav>
  {#if error}<p class="error">{error}</p>{/if}

  {#if tab === "members"}
    <section>
      <div class="list">
        {#each members as m (m.id)}
          <div class="item" class:off={!m.active}>
            <span class="grow"
              ><b>{m.name}</b>{#if m.id === me.id}<small class="you">you</small>{/if}
              <small>
                · {m.pcs} PC{m.pcs === 1 ? "" : "s"}
                · {m.presence === "offline" ? (m.last_seen ? `seen ${ago(m.last_seen, now)}` : "never seen") : m.presence}
                {#if m.discord}· Discord{/if}
                {#if !m.active}· <span class="sus">suspended</span>{/if}
              </small></span
            >
            {#if ranks.length}
              <select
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
              value={m.role}
              onchange={(e) => setRole(m, (e.target as HTMLSelectElement).value)}
              aria-label="Role"
              title={m.rank != null
                ? "Set by their rank; choosing a level here takes the rank away"
                : "Officers start and run wings, as Settings allows; admins manage everything"}
            >
              <option value="member">Member</option>
              <option value="officer">Officer</option>
              <option value="admin">Admin</option>
            </select>
            {#if m.id !== me.id}
              <button class="btn" onclick={() => setActive(m, !m.active)}>{m.active ? "Suspend" : "Restore"}</button>
              <button class="btn danger" onclick={() => remove(m)}>Remove</button>
            {/if}
          </div>
        {/each}
      </div>
    </section>
  {:else if tab === "ranks"}
    <section>
      <p>
        Your org's own ranks, highest first. Each one gives a level (member, officer or admin), so promoting someone is choosing
        their rank on the Members tab. Ranks show by members' names, and the roster can be grouped by them. New members can start
        at one rank; those invited as officers or admins start without one.
      </p>
      <div class="ladder">
        {#each ladder as r, i (r.key)}
          <div class="rung">
            <span class="moves">
              <button class="btn icon" disabled={i === 0} onclick={() => moveRank(i, -1)} aria-label="Move up" title="Move up"
                >▲</button
              >
              <button
                class="btn icon"
                disabled={i === ladder.length - 1}
                onclick={() => moveRank(i, 1)}
                aria-label="Move down"
                title="Move down">▼</button
              >
            </span>
            <input class="rname" type="text" bind:value={r.name} placeholder="Name (e.g. Lieutenant)" maxlength="32" aria-label="Name" />
            <input
              class="rshort"
              type="text"
              bind:value={r.short}
              oninput={() => (r.short = r.short.toUpperCase())}
              placeholder="LT"
              maxlength="4"
              aria-label="Short form"
              title="2 to 4 capitals or digits, shown by names"
            />
            <select bind:value={r.level} aria-label="Level">
              <option value="member">Member</option>
              <option value="officer">Officer</option>
              <option value="admin">Admin</option>
            </select>
            <label title="New members start at this rank"
              ><input type="radio" name="starting" checked={r.starting} onchange={(e) => setStarting(i, e.currentTarget.checked)} />
              Start</label
            >
            <small class="held">{r.members ? `${r.members} member${r.members === 1 ? "" : "s"}` : ""}</small>
            <button class="btn danger" onclick={() => dropRank(i)}>Remove</button>
          </div>
        {:else}
          <p>No ranks yet: members have only their level.</p>
        {/each}
      </div>
      <div class="row">
        <button class="btn" onclick={addRank} disabled={ladder.length >= 20}>Add a rank</button>
        {#if !ladder.length}<button class="btn" onclick={sampleLadder}>Start from a sample</button>{/if}
        {#if ladder.some((r) => r.starting)}<button class="btn" onclick={() => setStarting(-1, false)}>No starting rank</button>{/if}
        <span class="grow"></span>
        {#if ladderChanged}<button class="btn" onclick={() => (ladder = ranks.map(draft))}>Undo</button>{/if}
        <button class="btn primary" disabled={!ladderChanged && !ranksSaved} onclick={saveRanks}
          >{ranksSaved ? "Saved" : "Save ranks"}</button
        >
      </div>
    </section>
  {:else if tab === "invites"}
    <section>
      <h3>New invite</h3>
      <div class="row">
        <select bind:value={invUses} aria-label="Uses">
          <option value="1">1 use</option>
          <option value="5">5 uses</option>
          <option value="25">25 uses</option>
          <option value="none">Unlimited uses</option>
        </select>
        <select bind:value={invDays} aria-label="Expires">
          <option value="1">1 day</option>
          <option value="7">7 days</option>
          <option value="30">30 days</option>
          <option value="none">Never expires</option>
        </select>
        <select bind:value={invRole} aria-label="Role">
          <option value="member">Member</option>
          <option value="officer">Officer</option>
          <option value="admin">Admin</option>
        </select>
        <input type="text" bind:value={invNote} placeholder="Note (who it's for)" maxlength="80" />
        <button class="btn primary" onclick={createInvite}>Create</button>
      </div>
      {#if newInvite}
        <p style="margin-top:10px">Send this link. Players run <code>starglance link &lt;link&gt;</code>; anyone can also open it in a browser.</p>
        <div class="secret">
          <code>{newInvite}</code>
          <button class="btn" onclick={() => copyNow(newInvite!)}>{copied ? "Copied" : "Copy"}</button>
        </div>
      {/if}
    </section>
    <section>
      <h3>Open invites</h3>
      <div class="list">
        {#each invites as i (i.id)}
          <div class="item">
            <span class="grow"
              ><b>{i.note ?? (i.role === "member" ? "Invite" : `${roleName(i.role)} invite`)}</b>
              <small>· {i.uses}{i.max_uses ? `/${i.max_uses}` : ""} used · {expires(i)}{i.role !== "member" ? ` · ${i.role}` : ""}</small></span
            >
            <button class="btn danger" onclick={() => revokeInvite(i)}>Revoke</button>
          </div>
        {:else}
          <p>None. Links are only shown when they're created.</p>
        {/each}
      </div>
    </section>
  {:else if tab === "reports"}
    <section>
      <p>
        Problem reports members sent from Starglance (Report a problem). They hold a few minutes of their telemetry and Game.log,
        with names, IDs and addresses taken out, and are deleted after 30 days. A real bug? <b>Open a GitHub issue</b> fills in the
        project's bug form; download the report and drop it in.
      </p>
      <div class="list">
        {#each reports as r (r.id)}
          <div class="report" class:done={r.status !== "new"}>
            <div class="item">
              <span class="grow"
                ><b>{r.what.split("\n")[0] || "Problem report"}</b>
                <small
                  >{r.member.name}{r.machine ? ` (${r.machine})` : ""} · {ago(r.created_at, now)} · Starglance {r.agent_version ?? "?"}{r.game
                    ? ` · ${r.game}`
                    : ""} · {kb(r.size)}</small
                ></span
              >
              <select value={r.status} onchange={(e) => setStatus(r, (e.target as HTMLSelectElement).value)} aria-label="Status">
                {#each Object.entries(STATUS) as [id, label] (id)}<option value={id}>{label}</option>{/each}
              </select>
            </div>
            <div class="row">
              <button class="btn" onclick={() => viewReport(r)}>{openReport === r.id ? "Hide" : "View"}</button>
              <button
                class="btn"
                class:saved={saving[r.id] === "saved"}
                disabled={saving[r.id] === "busy"}
                onclick={() => download(r)}
                >{saving[r.id] === "busy" ? "Downloading…" : saving[r.id] === "saved" ? "Saved ✓" : "Download"}</button
              >
              <button class="btn" onclick={() => forward(r)}>Open a GitHub issue</button>
              <button class="btn danger" onclick={() => deleteReport(r)}>Delete</button>
            </div>
            {#if openReport === r.id}
              {#if r.expected}<p><b>Expected:</b> {r.expected}</p>{/if}
              {#if r.part}<p><b>Where:</b> {r.part}</p>{/if}
              {#if texts}
                <nav class="files">
                  {#each Object.keys(texts) as name (name)}
                    <button class:on={shown === name} onclick={() => (shown = name)}>{name}</button>
                  {/each}
                </nav>
                <pre>{texts[shown] || "(empty)"}</pre>
              {:else}
                <p>Loading…</p>
              {/if}
            {/if}
          </div>
        {:else}
          <p>None yet. Members send them from Starglance: Report a problem, then Send to my fleet's admins.</p>
        {/each}
      </div>
    </section>
  {:else if tab === "integrations"}
    <section>
      <p>
        API keys let a Discord bot or a script read the fleet, follow events and create invites.
        See <code>docs/HUB_API.md</code> in the project.
      </p>
      <div class="row">
        <input type="text" bind:value={keyName} placeholder="Name (e.g. Discord bot)" maxlength="32" />
        <label><input type="checkbox" bind:checked={keyRead} /> Read the fleet</label>
        <label><input type="checkbox" bind:checked={keyInvites} /> Create invites</label>
        <button class="btn primary" onclick={createKey}>Create key</button>
      </div>
      {#if newKey}
        <p style="margin-top:10px">Copy it now: it isn't shown again.</p>
        <div class="secret">
          <code>{newKey}</code>
          <button class="btn" onclick={() => copyNow(newKey!)}>{copied ? "Copied" : "Copy"}</button>
        </div>
      {/if}
    </section>
    <section>
      <h3>Keys</h3>
      <div class="list">
        {#each keys as k (k.id)}
          <div class="item">
            <span class="grow"
              ><b>{k.name}</b>
              <small>· {k.scopes.join(", ")} · {k.last_used ? `used ${ago(k.last_used, now)}` : "never used"}</small></span
            >
            <button class="btn danger" onclick={() => deleteKey(k)}>Delete</button>
          </div>
        {:else}
          <p>No keys yet.</p>
        {/each}
      </div>
    </section>
  {:else if settings}
    <div class="set-page">
      <Group title="Org">
        <Row label="Org name" hint="On the fleet page, its title and its invites.">
          <input class="set-input field" type="text" bind:value={settings.org_name} maxlength="32" aria-label="Org name" />
        </Row>
      </Group>

      <Group
        title="What officers can do"
        note="Officers never manage members, invites, keys or settings. A wing's lead runs their own wing whatever their role."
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

      <Group title="Pick-up wings" note="Wings for one night: anyone can join, and they close when everyone leaves or has been offline 2 hours.">
        <Row label="Who can start one">
          <select class="set-select" bind:value={settings.pickup_starters} aria-label="Who can start a pick-up wing">
            <option value="members">Everyone</option>
            <option value="officers">Officers and admins</option>
            <option value="admins">Admins only</option>
          </select>
        </Row>
      </Group>

      <Group title="FleetYards">
        {#snippet note()}
          Show your org's ships from <a href="https://fleetyards.net" target="_blank" rel="noopener noreferrer">FleetYards</a>: who owns
          what (a Hangar tab on the fleet page), and ships by kind when planning ops ("medium combat", "96 SCU or more"). Your fleet
          must be public there. The hub reads FleetYards' public data every few hours; it sends nothing about your members.
        {/snippet}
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
          {/snippet}
        </Row>
        <Toggle
          label="Ship models"
          hint="Members' ships as holograms of the real model, which each visitor's browser loads from FleetYards (each person is asked first). Off: a generic ship for everyone."
          bind:checked={settings.ship_models}
        />
      </Group>

      <Group
        title="Discord"
        note={settings.discord
          ? "On: members can connect Discord and sign in with it, through your own Discord application."
          : "Off. To offer “Sign in with Discord”, connect your org's Discord application and server."}
      >
        <Row label="How to set it up" hint="Three steps in Discord, then fill in the four fields below.">
          <button class="set-btn" aria-expanded={howto ?? !settings.discord} onclick={() => (howto = !(howto ?? !settings!.discord))}
            >{(howto ?? !settings.discord) ? "Hide" : "Show"}</button
          >
          {#snippet more()}
            {#if howto ?? !settings?.discord}
              <ol class="howto">
                <li>
                  At <a href="https://discord.com/developers/applications" target="_blank" rel="noopener noreferrer"
                    >discord.com/developers</a
                  >, choose <b>New Application</b> and name it after your org (members see the name when they sign in).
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
          hint="Optional. Only its holders can sign in, and members who connected Discord are suspended if they lose it (restored if they get it back)."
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
          <Toggle label="Join without an invite" hint="Holders of the member role can join the fleet by signing in with Discord." bind:checked={settings.discord_autojoin} />
          <Row label="Turn off Discord" hint="Members sign in with their PCs' links or codes instead.">
            <button class="set-btn danger" onclick={discordOff}>Turn off</button>
          </Row>
        {/if}
      </Group>

      <div class="savebar" class:changed={settingsChanged}>
        <span>{settingsChanged ? "You have changes to save." : saved ? "Saved." : "Changes above are saved together."}</span>
        {#if settingsChanged}<button class="set-btn" onclick={undoSettings}>Undo</button>{/if}
        <button class="set-btn primary" disabled={!settingsChanged} onclick={saveSettings}>{saved ? "Saved" : "Save"}</button>
      </div>

      <Group title="Your data">
        <Row
          label="Download everything"
          hint="Everything this hub keeps, as one file: members, linked PCs, invites, settings, the event history and problem reports (tokens and keys only as hashes). Keep it as a backup, or run it as your own hub."
        >
          <button class="set-btn" class:saved={exporting === "saved"} disabled={exporting === "busy"} onclick={downloadAll}
            >{exporting === "busy" ? "Preparing…" : exporting === "saved" ? "Saved ✓" : "Download"}</button
          >
        </Row>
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
            </Row>
          {:else}
            <Row
              label="Close this org"
              hint="Asks {settings.host.name} to delete it and everything in it. Download your data first if you want to keep it or move to your own hub. To confirm, type the org's name."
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
            </Row>
          {/if}
        </Group>
      {/if}
    </div>
  {/if}
</Dialog>

<style>
  .field {
    width: 220px;
  }
  /* In its place below the settings; it follows you down the page once there's something to save. */
  .savebar {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    font-size: 0.8rem;
    color: var(--text-3);
  }
  .savebar span {
    flex: 1;
  }
  .savebar.changed {
    position: sticky;
    bottom: 8px;
    z-index: 1;
    border-color: var(--accent);
    box-shadow: 0 8px 24px var(--shadow);
    color: var(--text);
  }
  .close {
    max-width: 420px;
  }
  @media (max-width: 560px) {
    .field {
      width: 150px;
    }
  }
  .tabs {
    display: flex;
    gap: 2px;
    margin-bottom: 12px;
    border-bottom: 1px solid var(--line);
  }
  .tabs button {
    border: 0;
    background: none;
    padding: 6px 12px;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-3);
    border-bottom: 2px solid transparent;
    cursor: pointer;
  }
  .tabs button.on {
    color: var(--text);
    border-bottom-color: var(--accent);
  }
  .count {
    margin-left: 6px;
    padding: 0 5px;
    border-radius: var(--radius-chip);
    background: var(--warn);
    color: var(--bg);
    font-size: 0.68rem;
  }
  .report {
    display: grid;
    gap: 6px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--line);
  }
  .report.done b {
    color: var(--text-2);
  }
  .report p {
    margin: 0;
    font-size: 0.85rem;
  }
  .files {
    display: flex;
    gap: 3px;
    flex-wrap: wrap;
  }
  .files button {
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text-2);
    padding: 2px 8px;
    font-size: 0.75rem;
    cursor: pointer;
  }
  .files button.on {
    color: var(--text);
    border-color: var(--accent);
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
  .btn.saved {
    color: var(--good);
    border-color: var(--good);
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
  .ladder {
    display: grid;
    gap: 6px;
    margin-bottom: 10px;
  }
  .rung {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .moves {
    display: inline-flex;
    gap: 2px;
  }
  .btn.icon {
    padding: 0 6px;
    font-size: 0.6rem;
  }
  .rname {
    flex: 1 1 160px;
    min-width: 0;
  }
  .rshort {
    width: 5.5em;
    font-family: var(--mono);
    text-transform: uppercase;
  }
  .held {
    min-width: 6.5em;
    color: var(--text-3);
    font-size: 0.75rem;
  }
  .row .grow {
    flex: 1;
  }
  .item.off b {
    color: var(--text-3);
  }
  .sus {
    color: var(--warn);
  }
  .you {
    margin-left: 6px;
    color: var(--accent) !important;
  }
  label {
    font-size: 0.82rem;
    color: var(--text-2);
    display: inline-flex;
    gap: 5px;
    align-items: center;
  }
</style>
