<script lang="ts">
  // The agent's own settings, for this PC: the fleets it sends to (one per org's hub, as
  // many as you play with), what it shares with each, and the game's telemetry switch.
  // Saved by the agent (not this browser), applied at once. A device with Full control
  // (spec decision 68) gets this too, without Other devices (the agent leaves them out),
  // installing updates or the window.
  import { onMount } from "svelte";
  import { appWindow, type ShowIn } from "../lib/appwin.svelte";
  import { openReport, reportCall } from "../lib/reports";
  import { actionsStore } from "../lib/actions/store.svelte";
  import { view } from "../lib/remote.svelte";
  import type { ReportsStatus, UpdaterStatus, UplinkStatus } from "../lib/types";
  import OtherDevices, { type Lan } from "./OtherDevices.svelte";
  import Group from "./settings/Group.svelte";
  import Ask from "./settings/Ask.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import Seg from "./settings/Seg.svelte";
  import { DISCORD_URL } from "../lib/help";

  // Where the app shows (spec decision 96, issue #200).
  const SHOW_IN: { id: ShowIn; label: string }[] = [
    { id: "both", label: "Taskbar and tray" },
    { id: "tray", label: "Tray only" },
    { id: "taskbar", label: "Taskbar only" },
  ];
  const SHOW_IN_HINT: Record<ShowIn, string> = {
    both: "Closing the window keeps Starglance running in the tray.",
    tray: "No taskbar button: closing or minimizing the window keeps Starglance running in the tray.",
    taskbar: "No tray icon: closing the window quits Starglance, and your fleet stops seeing you until you start it again.",
  };

  let {
    uplinks = {},
    updater = null,
    gameReason = null,
  }: {
    uplinks?: Record<string, UplinkStatus>;
    /** Live update progress (the agent's feed); the settings call has it too. */
    updater?: UpdaterStatus | null;
    /** Why the agent has no telemetry, if it knows: "passphrase" asks for one here. */
    gameReason?: string | null;
  } = $props();

  interface Share {
    id: string;
    label: string;
    help: string;
    on: boolean;
  }
  interface Fleet {
    hub: string;
    org: string | null;
    label: string;
    member: string | null;
    enabled: boolean;
    linked: boolean;
    sending: boolean;
    share: Share[];
    /** This fleet's page may use Actions on this PC as you (spec decision 98)... */
    actions?: boolean;
    /** ...and the guarded ones. */
    guarded?: boolean;
  }
  interface Install {
    channel: string;
    path: string;
    telemetry: boolean;
    current: boolean;
    /** Star Citizen 5.0 (decision 87): the game has a switch of its own... */
    new_switch?: boolean;
    /** ...which its Options menu says is on, */
    in_game?: boolean;
    /** other computers may connect to the game (Local Services Access: External), */
    external?: boolean;
    /** and it asks apps for a passphrase. Where the agent has one from; never the passphrase. */
    asks_passphrase?: boolean;
    passphrase?: "game" | "pasted" | null;
    /** One you pasted is kept (it can be forgotten here). */
    pasted?: boolean;
  }
  interface State {
    agent_version: string;
    fleets: Fleet[];
    can_send: boolean;
    joining: string | null;
    suggested_name: string | null;
    /** What this PC is called on its fleets' hubs: the Windows name unless you changed it. */
    pc_name?: string;
    installs: Install[];
    /** Star Citizen 5.0's new readings and action API (decision 90): acted on or not, and
     * whether this run decides it whatever is saved. */
    game50?: { on: boolean; forced: boolean };
    restart_note: string;
    lan: Lan | null;
    updates: UpdaterStatus | null;
    reports: ReportsStatus | null;
  }

  let info = $state<State | null>(null);
  let error = $state("");
  let busy = $state<string | null>(null);
  let target = $state("");
  let name = $state("");
  let pcName = $state("");
  let restartFor = $state<string | null>(null);
  let adding = $state(false);
  /** Typing the hub's address instead of linking from its page. */
  let manual = $state(false);
  /** Which fleet's sharing is open (one at a time). */
  let open = $state<string | null>(null);

  async function call(path: string, body?: unknown): Promise<void> {
    error = "";
    const r = await fetch(`/api/agent/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
    info = data as State;
  }
  /** "18:42", or "Nov 24, 18:42" when it wasn't today. */
  function checkedAt(t: number): string {
    const d = new Date(t);
    const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return d.toDateString() === new Date().toDateString()
      ? time
      : `${d.toLocaleDateString([], { month: "short", day: "numeric" })}, ${time}`;
  }

  async function act(what: string, path: string, body: unknown) {
    busy = what;
    try {
      await call(path, body);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = null;
    }
  }

  /** Problem report settings: their own calls, then the settings again. */
  async function reportSet(what: string, path: string, body: unknown) {
    busy = what;
    error = "";
    try {
      await reportCall(path, body);
      await call("settings");
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = null;
    }
  }

  // Linked from a hub's page (LinkOffer): show the new fleet.
  onMount(() => {
    const changed = () => {
      adding = false;
      void call("settings").catch(() => {});
    };
    addEventListener("ft:fleets-changed", changed);
    return () => removeEventListener("ft:fleets-changed", changed);
  });

  onMount(async () => {
    try {
      await call("settings");
      name = info?.suggested_name ?? "";
      pcName = info?.pc_name ?? "";
      if (info && info.fleets.length === 1) open = info.fleets[0].hub;
    } catch (e) {
      error = (e as Error).message;
    }
  });

  const isInvite = $derived(/\/join\/[^/\s]+\s*$/.test(target));
  async function joinFleet(e: SubmitEvent) {
    e.preventDefault();
    const before = info?.fleets.length ?? 0;
    await act("join", "join", { target, name, machine: pcName.trim() || undefined });
    if ((info?.fleets.length ?? 0) > before || !error) {
      target = "";
      adding = false;
    }
  }
  async function leave(f: Fleet) {
    await act(`leave-${f.hub}`, "leave", { hub: f.hub });
  }
  async function share(f: Fleet, s: Share, on: boolean) {
    await act(`share-${f.hub}-${s.id}`, "share", { hub: f.hub, share: { [s.id]: on } });
  }
  async function enable(f: Fleet, on: boolean) {
    await act(`fleet-${f.hub}`, "fleet", { hub: f.hub, enabled: on });
  }
  // Whether a fleet's page may use Actions here is decided at this PC (spec decision 98):
  // a device with Full control sees the switches and can't change them.
  async function fleetActions(f: Fleet, change: { actions?: boolean; guarded?: boolean }) {
    await act(`acts-${f.hub}`, "fleet-actions", { hub: f.hub, ...change });
  }
  // The game in a folder Starglance doesn't look in (issue #166): Windows' folder picker in
  // the app, a field in a browser. This PC's page only, never another device.
  const canChoose = $derived(!view.remote);
  let folderOpen = $state(false);
  let folder = $state("");
  let folderError = $state("");
  async function useFolder(path: string) {
    busy = "folder";
    folderError = "";
    try {
      await call("game-folder", { path });
      folderOpen = false;
      folder = "";
    } catch (e) {
      folderError = (e as Error).message;
      folder = path;
      folderOpen = true;
    } finally {
      busy = null;
    }
  }
  async function chooseFolder() {
    const pick = appWindow.api?.pick_folder;
    if (!pick) {
      folderOpen = true;
      return;
    }
    const path = await pick().catch(() => null);
    if (path) await useFolder(path);
  }

  async function telemetry(i: Install, on: boolean) {
    await act(`tel-${i.channel}`, "telemetry", { channel: i.channel, on });
    if (on) restartFor = i.channel;
  }
  // 5.0's new readings and action API wait behind one switch until they've been checked
  // against a real 5.0 game (decision 90). Offered only when the game being read is 5.0.
  const on50 = $derived(!!info?.installs.some((i) => i.current && i.new_switch));
  async function game50(on: boolean) {
    await act("game50", "game50", { on });
    if (actionsStore.catalog) void actionsStore.refreshCatalog(); // which actions go through the game
  }
  // The game's passphrase (5.0). The agent finds it by itself where the game keeps it; a
  // field only when the game refused what it found, or to forget one pasted before. This
  // PC's page only: a device never sends it.
  let pass = $state("");
  let passError = $state("");
  function asksHere(i: Install): boolean {
    return !!i.pasted || (!!i.asks_passphrase && i.current && gameReason === "passphrase");
  }
  async function savePass(i: Install, text: string) {
    busy = `pass-${i.channel}`;
    passError = "";
    try {
      await call("game-passphrase", { channel: i.channel, passphrase: text });
      pass = "";
    } catch (e) {
      passError = (e as Error).message;
    } finally {
      busy = null;
    }
  }

  function live(f: Fleet): { text: string; ok: boolean } {
    if (!f.enabled) return { text: "Paused: nothing sent", ok: false };
    if (!info?.can_send) return { text: "Not sending (replay, or --no-uplink)", ok: false };
    const u = uplinks[f.hub];
    if (!u || u.state === "unlinked") return { text: f.sending ? "Connecting…" : "Not sending", ok: false };
    if (u.state === "connected") return { text: "Connected", ok: true };
    if (u.state === "rejected") return { text: u.message ?? "Refused by the hub", ok: false };
    return { text: u.message ?? "Connecting…", ok: false };
  }
  const offCount = (f: Fleet) => f.share.filter((s) => !s.on).length;
</script>

<div class="set-page">
{#if error}<p class="set-alert" role="alert">{error}</p>{/if}

{#if !info}
  <p class="set-note">Loading…</p>
{:else}
  <section class="set-group">
    <h3 class="set-title">{info.fleets.length > 1 ? "Fleets" : "Fleet"}</h3>
    {#if info.fleets.length > 1}
      <p class="set-note">Each org's hub sees only what you share with it. Switch a fleet off to stop sending to it without leaving.</p>
    {/if}
    {#each info.fleets as f (f.hub)}
      {@const st = live(f)}
      <div class="set-card" class:paused={!f.enabled}>
        <Toggle label={f.label} checked={f.enabled} disabled={busy === `fleet-${f.hub}`} onchange={(on) => enable(f, on)}>
          {#snippet hint()}
            <span class="status" class:ok={st.ok}><span class="set-dot" class:ok={st.ok} class:warn={!st.ok}></span>{st.text}</span>
            <span>as {f.member ?? "you"} · {f.hub}</span>
          {/snippet}
        </Toggle>
        <Row
          label="What you share"
          hint={offCount(f) ? `${offCount(f)} switched off for this hub` : "Everything: switch any of it off for this hub"}
        >
          <button class="set-btn" onclick={() => (open = open === f.hub ? null : f.hub)} aria-expanded={open === f.hub}>
            {open === f.hub ? "Done" : "Change"}
          </button>
          {#snippet more()}
            {#if open === f.hub}
              <div class="set-card inner">
                {#each f.share as s (s.id)}
                  <Toggle
                    label={s.label}
                    hint={s.help}
                    checked={s.on}
                    disabled={busy === `share-${f.hub}-${s.id}`}
                    onchange={(on) => share(f, s, on)}
                  />
                {/each}
              </div>
              <p class="set-note">Anything off never leaves this PC for {f.label}.</p>
            {/if}
          {/snippet}
        </Row>
        <Toggle
          label="Actions from its page"
          hint={view.remote
            ? "Whether you can use your Actions from this fleet's page in a browser. Changed at the PC only."
            : f.actions
              ? "You can use your Actions from this fleet's page in a browser, signed in as you. So could whoever runs its hub, while the game is in front."
              : "Off: this fleet's page can't use Actions on this PC. Switch on to use yours from its page in a browser."}
          checked={!!f.actions}
          disabled={view.remote || busy === `acts-${f.hub}`}
          onchange={(actions) => fleetActions(f, { actions })}
        />
        {#if f.actions}
          <Toggle
            label="Guarded actions from its page"
            hint="Eject, emergency exit, respawn, door locks: what can't be undone."
            checked={!!f.guarded}
            disabled={view.remote || busy === `acts-${f.hub}`}
            onchange={(guarded) => fleetActions(f, { guarded })}
          />
        {/if}
        <Row label="Leave {f.label}" hint="This PC stops sending to it, and its hub forgets this PC.">
          <Ask
            class="set-btn danger"
            label={busy === `leave-${f.hub}` ? "Leaving…" : "Leave"}
            question="Leave {f.label}? This PC stops sending to it, and its hub forgets this PC. You can join again with an invite link."
            yes="Leave"
            no="Stay"
            danger
            disabled={busy === `leave-${f.hub}`}
            onyes={() => leave(f)}
          />
        </Row>
      </div>
    {/each}

    {#if view.remote}
      <!-- Whom this PC sends to is decided at the PC (spec decision 99). -->
      <div class="set-card">
        <Row
          label={info.fleets.length ? "Another org's fleet" : "Join your org's fleet"}
          hint="Joining a fleet, and linking this PC to one, is done in Starglance on the PC itself."
          off
        />
      </div>
    {:else if !info.fleets.length || adding}
      <div class="set-card">
        <Row label="Join {info.fleets.length ? "another org's" : "your org's"} fleet from its page" stack>
          {#snippet more()}
            <ol class="steps">
              <li>Open the link your org gave you (an invite, or the hub's address) in your browser.</li>
              <li>Sign in, then click <b>Link this PC</b>.</li>
              <li>Starglance asks you here to confirm. That's all.</li>
            </ol>
            {#if manual}
              <form onsubmit={joinFleet}>
                <label class="set-field"
                  >The hub's address, or an invite link
                  <input
                    class="set-input"
                    type="text"
                    inputmode="url"
                    autocomplete="off"
                    spellcheck="false"
                    placeholder="fleet.example.org"
                    bind:value={target}
                    required
                  /></label
                >
                {#if isInvite}
                  <label class="set-field"
                    >Your name in this fleet
                    <input class="set-input" type="text" bind:value={name} maxlength="32" placeholder="Your in-game handle" required /></label
                  >
                {/if}
                <label class="set-field"
                  >This PC's name on the hub
                  <input class="set-input" type="text" bind:value={pcName} maxlength="32" autocomplete="off" spellcheck="false" /></label
                >
                <div class="buttons">
                  <button class="set-btn primary" type="submit" disabled={busy === "join" || !target.trim()}>
                    {busy === "join" ? (info?.joining ? "Confirm in your browser…" : "Joining…") : isInvite ? "Join the fleet" : "Link this PC"}
                  </button>
                  {#if info?.fleets.length}<button class="set-btn" type="button" onclick={() => (adding = false)}>Cancel</button>{/if}
                </div>
                {#if !isInvite}<p class="set-note">The hub's page opens in your browser to confirm it's you.</p>{/if}
              </form>
            {:else}
              <div class="buttons">
                <button class="set-btn" type="button" aria-expanded={manual} onclick={() => (manual = true)}>Enter the hub's address</button>
                {#if info?.fleets.length}<button class="set-btn" type="button" onclick={() => (adding = false)}>Cancel</button>{/if}
              </div>
            {/if}
          {/snippet}
        </Row>
      </div>
    {:else}
      <div class="set-card">
        <Row label="Another org's fleet" hint="Play with more than one org? Each hub gets only what you share with it.">
          <button class="set-btn" onclick={() => (adding = true)}>Join</button>
        </Row>
      </div>
    {/if}
  </section>

  <Group
    title="Game telemetry"
    note={info.installs.length
      ? "The game's own setting (in its user.cfg) that lets Starglance read it. Switching it off puts the file back as it was. From Star Citizen 5.0 the game's Options have the same switch."
      : undefined}
  >
    {#each info.installs as i (i.path)}
      <Toggle
        label={i.current ? `${i.channel} · this one` : i.channel}
        hint={i.path}
        checked={i.telemetry}
        disabled={busy === `tel-${i.channel}`}
        onchange={(on) => telemetry(i, on)}
      >
        {#snippet more()}
          {#if restartFor === i.channel && i.telemetry}<p class="set-alert warn">{info?.restart_note}</p>{/if}
          {#if i.in_game && !i.telemetry}
            <p class="set-note">Game Telemetry is on in the game's own Options, so this switch isn't needed. To switch it off, do it there.</p>
          {/if}
          {#if i.external}
            <p class="set-alert warn">
              The game is set to let other computers connect to it (Options → Local Services Access: External). Anyone on your network
              could then read your game and use actions in it. Starglance only needs <b>Local Only</b>.
            </p>
          {/if}
        {/snippet}
      </Toggle>
      {#if asksHere(i)}
        <Row
          label="Game Telemetry passphrase · {i.channel}"
          hint={i.pasted && !(i.current && gameReason === "passphrase")
            ? "Starglance keeps the one you pasted. It stays on this PC and goes only to the game."
            : "The game asks apps for it, and Starglance couldn't find the right one. In the game: Options → Game Telemetry Passphrase copies it."}
          stack
        >
          {#if view.remote}
            <p class="set-note">Paste it into Starglance on the PC.</p>
          {:else}
            <form class="folder" onsubmit={(e) => (e.preventDefault(), savePass(i, pass))}>
              <input
                class="set-input"
                type="password"
                autocomplete="off"
                spellcheck="false"
                aria-label="Game Telemetry passphrase for {i.channel}"
                placeholder="Paste it here"
                maxlength="128"
                bind:value={pass}
              />
              {#if passError}<p class="set-alert" role="alert">{passError}</p>{/if}
              <div class="buttons">
                <button class="set-btn primary" type="submit" disabled={busy === `pass-${i.channel}` || !pass.trim()}>Save</button>
                {#if i.pasted}
                  <button class="set-btn" type="button" disabled={busy === `pass-${i.channel}`} onclick={() => savePass(i, "")}>Forget it</button>
                {/if}
              </div>
            </form>
          {/if}
        </Row>
      {/if}
    {:else}
      <Row label="No Star Citizen install found" hint={canChoose ? "Installed somewhere else? Choose its folder." : undefined}>
        {#if canChoose}{@render chooser()}{/if}
      </Row>
    {/each}
    {#if on50 && info.game50}
      <Toggle
        label="Star Citizen 5.0's new readings and actions"
        hint={view.remote
          ? "Switched on the PC."
          : info.game50.forced
            ? "Decided for this run when Starglance was started."
            : "Off until they've been checked against a real 5.0 game: until then Starglance reads 5.0 as it reads 4.x. On: hull, shields, master mode, quantum travel and location as the game states them, and Actions through the game itself where it offers them."}
        checked={info.game50.on}
        disabled={busy === "game50" || info.game50.forced || view.remote}
        onchange={(on) => game50(on)}
      />
    {/if}
    {#if canChoose && info.installs.length}
      <Row label="Another copy of the game" hint="In a folder Starglance didn't find by itself">{@render chooser()}</Row>
    {/if}
    {#if canChoose && (folderOpen || folderError)}
      <Row label="The game's folder" hint="Your StarCitizen folder: the one with LIVE in it" stack>
        <form class="folder" onsubmit={(e) => (e.preventDefault(), useFolder(folder))}>
          <input
            class="set-input"
            type="text"
            autocomplete="off"
            spellcheck="false"
            aria-label="The game's folder"
            placeholder="D:\Games\StarCitizen"
            bind:value={folder}
            required
          />
          {#if folderError}<p class="set-alert" role="alert">{folderError}</p>{/if}
          <div class="buttons">
            <button class="set-btn primary" type="submit" disabled={busy === "folder" || !folder.trim()}>Use this folder</button>
            <button class="set-btn" type="button" onclick={() => ((folderOpen = false), (folderError = ""))}>Cancel</button>
          </div>
        </form>
      </Row>
    {/if}
  </Group>

  {#snippet chooser()}
    <button class="set-btn" type="button" disabled={busy === "folder"} onclick={chooseFolder}>Choose folder…</button>
  {/snippet}

  {#if info.lan}
    <OtherDevices
      lan={info.lan}
      fleets={Object.values(uplinks).some((u) => u.state === "connected")}
      {busy}
      {act}
      refresh={() => call("settings")}
    />
  {/if}

  {@const u = updater ?? info.updates}
  {#if u}
    {@const working = ["downloading", "checking", "installing"].includes(u.state)}
    <Group
      title="Updates"
      note="GitHub or your fleet's hub says when there's a new version. Starglance downloads it from the project's GitHub releases only, and checks it before replacing itself. Your settings stay."
    >
      <Row label="Starglance {u.current}">
        {#snippet hint()}
          {#if u.available}<b class="new">{u.available} is out.</b>
          {:else if u.check_error}<span class="warn">{u.check_error}</span>
          {:else if u.check || info?.fleets.length}Up to date{u.checked ? ` · checked at ${checkedAt(u.checked)}` : ""}.
          {:else}With the regular check off and no fleet, nothing tells it about new versions: use Check now, or the
            <a href={u.releases} target="_blank" rel="noopener noreferrer">releases page</a>.{/if}
        {/snippet}
        {#if u.available && view.remote}
          <!-- A device with Full control: updating is the PC's alone (spec decision 68). -->
          <span class="set-hint">Update on the PC</span>
        {:else if u.available && u.can}
          <button class="set-btn primary" disabled={working || busy === "update"} onclick={() => act("update", "update", {})}>
            {u.state === "downloading"
              ? `Downloading… ${Math.round((u.progress ?? 0) * 100)}%`
              : u.state === "checking"
                ? "Checking the download…"
                : u.state === "installing"
                  ? "Restarting…"
                  : `Update to ${u.available}`}
          </button>
        {:else if u.available}
          <a class="set-btn" href={u.releases} target="_blank" rel="noopener noreferrer">Download {u.available}</a>
        {:else}
          <button
            class="set-btn"
            disabled={u.checking || busy === "checknow" || working}
            onclick={() => act("checknow", "update/check-now", {})}>{u.checking ? "Checking…" : "Check now"}</button
          >
        {/if}
        {#snippet more()}
          {#if u.state === "error" && u.error}
            <p class="set-alert" role="alert">
              {u.error} <a href={u.releases} target="_blank" rel="noopener noreferrer">Releases page</a>
            </p>
          {/if}
        {/snippet}
      </Row>
      <Toggle
        label="Check for new versions"
        hint="Asks this project's GitHub page which release is the latest, when Starglance starts and every few hours. Nothing about you or your game goes with it."
        checked={u.check !== false}
        disabled={busy === "check"}
        onchange={(on) => act("check", "update/check", { on })}
      />
      {#if u.can && !view.remote}
        <Toggle
          label="Update automatically"
          hint="When a new version is out and Star Citizen isn't running. Starglance restarts by itself, back where it was (open or in the tray)."
          checked={u.auto}
          disabled={busy === "auto"}
          onchange={(on) => act("auto", "update/auto", { on })}
        />
      {/if}
    </Group>
  {/if}

  {#if info.reports?.available}
    {@const r = info.reports}
    <Group title="Problem reports">
      {#snippet note()}
        Something shown wrong, or missing? <b>Report a problem</b> makes one file from the minutes around it, to attach to a GitHub
        issue. Mark the moment with the flag in the top bar (or the hotkey) and report it later.
      {/snippet}
      <Row label="Report a problem" hint={r.keep ? "From the last few minutes, or a moment you marked." : "Switch on keeping the last minutes first."}>
        <button class="set-btn" disabled={!r.keep} onclick={openReport}>Report…</button>
      </Row>
      <Toggle
        label="Keep the last {r.keep_minutes} minutes"
        hint="What the game sent and what Starglance made of it, on this PC only (1–2.5 MB). Marked moments are kept for a day. Switching it off deletes it all."
        checked={r.keep}
        disabled={busy === "keep"}
        onchange={(on) => reportSet("keep", "keep", { on })}
      />
      <Row
        label="Hotkey to mark a moment"
        hint={r.hotkey_on ? "Works over the game; a short sound says it marked. The key does nothing else while it's on." : "From inside the game, without leaving it."}
        off={!r.keep}
      >
        <select
          class="set-select"
          aria-label="Hotkey to mark a moment"
          value={r.hotkey ?? ""}
          disabled={busy === "hotkey" || !r.keep}
          onchange={(e) => reportSet("hotkey", "hotkey", { key: e.currentTarget.value || null })}
        >
          <option value="">Off</option>
          {#each r.hotkeys as h (h.id)}<option value={h.id}>{h.label}</option>{/each}
        </select>
        {#snippet more()}
          {#if r.hotkey_error}<p class="set-alert" role="alert">{r.hotkey_error}</p>{/if}
        {/snippet}
      </Row>
    </Group>
  {/if}

  {#if appWindow.inApp && appWindow.state}
    {@const w = appWindow.state}
    <Group title="Window">
      <Toggle
        label="Hide the title bar"
        hint="Drag the window by its top bar; its buttons move there too."
        checked={w.frameless}
        onchange={(on) => appWindow.setFrameless(on)}
      />
      <Toggle
        label="Always on top"
        hint="Over the game, for a second screen or a thin window beside it."
        checked={w.on_top}
        onchange={(on) => appWindow.setOnTop(on)}
      />
      <Row label="Show Starglance in" hint={SHOW_IN_HINT[w.show_in ?? "both"]} stack>
        <Seg
          label="Show Starglance in"
          options={SHOW_IN}
          fill
          value={w.show_in ?? "both"}
          onchange={(where) => appWindow.setShowIn(where)}
        />
      </Row>
      <Toggle
        label="Start with Windows"
        hint={w.autostart === null
          ? "Only in the installed starglance.exe."
          : w.show_in === "taskbar"
            ? "Minimized when you sign in, ready before the game."
            : "In the tray when you sign in, ready before the game."}
        checked={!!w.autostart}
        disabled={w.autostart === null}
        onchange={(on) => appWindow.setAutostart(on)}
      />
    </Group>
  {/if}

  <Group title="Help">
    <Row label="Ask on the Starglance Discord" hint="Questions, problems and ideas: other players and the developers are there.">
      <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
    </Row>
  </Group>

  <p class="set-note">Agent {info.agent_version} · settings saved on this PC, for every window.</p>
{/if}
</div>

<style>
  .paused > :global(:not(:first-child)) {
    opacity: 0.6;
  }
  .status {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--warn);
  }
  .status.ok {
    color: var(--good);
  }
  .status + span {
    display: block;
  }
  .inner {
    background: var(--bg-2);
  }
  .steps {
    margin: 0;
    padding-left: 20px;
    display: grid;
    gap: 3px;
    font-size: 0.8rem;
    color: var(--text-2);
  }
  form {
    display: grid;
    gap: 8px;
  }
  .folder {
    display: grid;
    gap: 8px;
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .new {
    color: var(--accent);
  }
  .warn {
    color: var(--warn);
  }
</style>
