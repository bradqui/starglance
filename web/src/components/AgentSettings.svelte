<script lang="ts">
  // The agent's own settings, for this PC: the fleets it sends to (one per org's hub, as
  // many as you play with), what it shares with each, and the game's telemetry switch.
  // Saved by the agent (not this browser), applied at once. A device with Full control
  // (spec decision 68) gets this too, without Other devices (the agent leaves them out),
  // installing updates or the window.
  import { onMount } from "svelte";
  import { sayOf, Told, type Said } from "../lib/actions/said";
  import { appWindow, type ShowIn } from "../lib/appwin.svelte";
  import { openReport, reportCall } from "../lib/reports";
  import { view } from "../lib/remote.svelte";
  import { isBeta, versionName } from "../lib/version";
  import type { ReportsStatus, UpdaterStatus, UplinkStatus } from "../lib/types";
  import OtherDevices, { type Lan } from "./OtherDevices.svelte";
  import type { PrefsStore } from "../lib/prefs.svelte";
  import BackUp from "./share/BackUp.svelte";
  import Group from "./settings/Group.svelte";
  import Ask from "./settings/Ask.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import Screenshots from "./settings/Screenshots.svelte";
  import Seg from "./settings/Seg.svelte";
  import { DISCORD_URL } from "../lib/help";
  import { levelChoices, levelHint, type LooksLevel } from "../lib/look/levels";
  import { maybe, t, when } from "../lib/lang/lang.svelte";
  import { beside, told } from "../lib/told";
  import type { ToolsState } from "../lib/tools.svelte";
  import T from "./T.svelte";

  // Where the app shows (spec decision 96, issue #200). Each one's words are keys
  // (`agent.window.show.tray.label`, `.hint`), read when it's drawn.
  const SHOW_IN: ShowIn[] = ["both", "tray", "taskbar"];
  const showIn = $derived(SHOW_IN.map((id) => ({ id, label: t(`agent.window.show.${id}.label`) })));
  // What a field shows as an example: an address and a folder, the same in every language.
  const EXAMPLE_HUB = "fleet.example.org";
  const EXAMPLE_FOLDER = "D:\\Games\\StarCitizen";

  let {
    store,
    uplinks = {},
    updater = null,
    gameReason = null,
    tools = null,
    at = null,
  }: {
    store: PrefsStore;
    uplinks?: Record<string, UplinkStatus>;
    /** Live update progress (the agent's feed); the settings call has it too. */
    updater?: UpdaterStatus | null;
    /** Why the agent has no telemetry, if it knows: "passphrase" asks for one here. */
    gameReason?: string | null;
    /** Its screenshots, which have their settings here. */
    tools?: ToolsState | null;
    /** Opens at those (a new object each time it's asked for). */
    at?: object | null;
  } = $props();

  let shots = $state<HTMLElement>();
  let went: object | null = null;
  $effect(() => {
    if (!at || at === went || !shots) return;
    went = at;
    shots.scrollIntoView({ block: "start" });
  });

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
    /** Who gets your layouts and themes (decision 307.1); null: not answered yet, so nobody. */
    looks?: LooksLevel | null;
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
    /** A test build's name, its branch (decision 282.1); "" or absent in a release. */
    agent_build?: string;
    fleets: Fleet[];
    can_send: boolean;
    joining: string | null;
    suggested_name: string | null;
    /** What this PC is called on its fleets' hubs: the Windows name unless you changed it. */
    pc_name?: string;
    installs: Install[];
    /** In English, for older pages: this one says it by its key, agent.restart.note. */
    restart_note: string;
    lan: Lan | null;
    updates: UpdaterStatus | null;
    reports: ReportsStatus | null;
  }

  let info = $state<State | null>(null);
  // (What went wrong is kept as what to say, and worded where it's drawn: lib/told.ts.)
  let error = $state.raw<Said | null>(null);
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
    error = null;
    const r = await fetch(`/api/agent/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) {
      const status = String(r.status);
      throw new Told(told(data, () => t("kit.said.agent", { status })));
    }
    info = data as State;
  }
  /** "18:42", or "Nov 24, 18:42" when it wasn't today. */
  function checkedAt(at: number): string {
    const today = new Date(at).toDateString() === new Date().toDateString();
    return when(at, { ...(today ? {} : { month: "short", day: "numeric" }), hour: "2-digit", minute: "2-digit" });
  }

  async function act(what: string, path: string, body: unknown) {
    busy = what;
    try {
      await call(path, body);
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = null;
    }
  }

  /** Problem report settings: their own calls, then the settings again. */
  async function reportSet(what: string, path: string, body: unknown) {
    busy = what;
    error = null;
    try {
      await reportCall(path, body);
      await call("settings");
    } catch (e) {
      error = sayOf(e);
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
      error = sayOf(e);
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
  let folderError = $state.raw<Said | null>(null);
  async function useFolder(path: string) {
    busy = "folder";
    folderError = null;
    try {
      await call("game-folder", { path });
      folderOpen = false;
      folder = "";
    } catch (e) {
      folderError = sayOf(e);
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
  // The game's passphrase (5.0). The agent finds it by itself where the game keeps it; a
  // field only when the game refused what it found, or to forget one pasted before. This
  // PC's page only: a device never sends it.
  let pass = $state("");
  let passError = $state.raw<Said | null>(null);
  function asksHere(i: Install): boolean {
    return !!i.pasted || (!!i.asks_passphrase && i.current && gameReason === "passphrase");
  }
  async function savePass(i: Install, text: string) {
    busy = `pass-${i.channel}`;
    passError = null;
    try {
      await call("game-passphrase", { channel: i.channel, passphrase: text });
      pass = "";
    } catch (e) {
      passError = sayOf(e);
    } finally {
      busy = null;
    }
  }

  function live(f: Fleet): { text: string; ok: boolean } {
    if (!f.enabled) return { text: t("agent.fleet.status.paused"), ok: false };
    if (!info?.can_send) return { text: t("agent.fleet.status.cannot"), ok: false };
    const u = uplinks[f.hub];
    if (!u || u.state === "unlinked") return { text: t(f.sending ? "agent.fleet.status.connecting" : "agent.fleet.status.not_sending"), ok: false };
    if (u.state === "connected") return { text: t("agent.fleet.status.connected"), ok: true };
    // (The agent's or the hub's own sentence for it, by its code where it gave one.)
    const says = u.message == null ? null : (beside(u, "message")?.() ?? u.message);
    if (u.state === "rejected") return { text: says ?? t("agent.fleet.status.refused"), ok: false };
    return { text: says ?? t("agent.fleet.status.connecting"), ok: false };
  }
  const offCount = (f: Fleet) => f.share.filter((s) => !s.on).length;
</script>

<div class="set-page">
{#if error}<p class="set-alert" role="alert">{error()}</p>{/if}

{#if !info}
  <p class="set-note">{t("kit.loading")}</p>
{:else}
  <section class="set-group">
    <h3 class="set-title">{t("agent.fleet.title", { count: info.fleets.length > 1 ? "many" : "one" })}</h3>
    {#if info.fleets.length > 1}
      <p class="set-note">{t("agent.fleet.note")}</p>
    {/if}
    {#each info.fleets as f (f.hub)}
      {@const st = live(f)}
      <div class="set-card" class:paused={!f.enabled}>
        <Toggle label={f.label} checked={f.enabled} disabled={busy === `fleet-${f.hub}`} onchange={(on) => enable(f, on)}>
          {#snippet hint()}
            <span class="status" class:ok={st.ok}><span class="set-dot" class:ok={st.ok} class:warn={!st.ok}></span>{st.text}</span>
            <span>{f.member != null ? t("agent.fleet.as_member", { member: f.member, hub: f.hub }) : t("agent.fleet.as_you", { hub: f.hub })}</span>
          {/snippet}
        </Toggle>
        <Row
          label={t("agent.sharing.label")}
          hint={offCount(f) ? t("agent.sharing.off", { n: offCount(f) }) : t("agent.sharing.all")}
        >
          <button class="set-btn" onclick={() => (open = open === f.hub ? null : f.hub)} aria-expanded={open === f.hub}>
            {t(open === f.hub ? "kit.done" : "agent.sharing.change")}
          </button>
          {#snippet more()}
            {#if open === f.hub}
              <div class="set-card inner">
                {#each f.share as s (s.id)}
                  <Toggle
                    label={maybe(`agent.share.${s.id}.label`) ?? s.label}
                    hint={maybe(`agent.share.${s.id}.hint`) ?? s.help}
                    checked={s.on}
                    disabled={busy === `share-${f.hub}-${s.id}`}
                    onchange={(on) => share(f, s, on)}
                  />
                {/each}
              </div>
              <p class="set-note">{t("agent.sharing.note", { fleet: f.label })}</p>
            {/if}
          {/snippet}
        </Row>
        <Toggle
          label={t("agent.fleet.actions.label")}
          hint={t(view.remote ? "agent.fleet.actions.hint_device" : "agent.fleet.actions.hint")}
          checked={!!f.actions}
          disabled={view.remote || busy === `acts-${f.hub}`}
          onchange={(actions) => fleetActions(f, { actions })}
        />
        {#if f.actions}
          <Toggle
            label={t("agent.fleet.guarded.label")}
            hint={t("devices.guarded.hint")}
            checked={!!f.guarded}
            disabled={view.remote || busy === `acts-${f.hub}`}
            onchange={(guarded) => fleetActions(f, { guarded })}
          />
        {/if}
        {#if uplinks[f.hub]?.looks}
          <Row
            label={t("looksq.label")}
            hint={view.remote ? t("agent.fleet.looks.hint_device", { hint: levelHint(f.looks ?? "off", f.label) }) : levelHint(f.looks ?? "off", f.label)}
            stack
          >
            <Seg
              label={t("looksq.who")}
              options={levelChoices()}
              value={f.looks ?? "off"}
              disabled={view.remote || busy === `looks-${f.hub}`}
              onchange={(looks) => act(`looks-${f.hub}`, "looks", { hub: f.hub, looks })}
              fill
            />
          </Row>
        {/if}
        <Row label={t("agent.fleet.leave.label", { fleet: f.label })} hint={t("agent.fleet.leave.hint")}>
          <Ask
            class="set-btn danger"
            label={t(busy === `leave-${f.hub}` ? "agent.fleet.leave.busy" : "agent.fleet.leave.button")}
            question={t("agent.fleet.leave.question", { fleet: f.label })}
            yes={t("agent.fleet.leave.button")}
            no={t("agent.fleet.leave.stay")}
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
          label={t(info.fleets.length ? "agent.join.another" : "agent.join.yours")}
          hint={t("agent.join.pc_only")}
          off
        />
      </div>
    {:else if !info.fleets.length || adding}
      <div class="set-card">
        <Row label={t("agent.join.from_page", { which: info.fleets.length ? "another" : "yours" })} stack>
          {#snippet more()}
            <ol class="steps">
              <li>{t("agent.join.step1")}</li>
              <li><T id="agent.join.step2" values={{ link: t("link.this_pc") }} /></li>
              <li>{t("agent.join.step3")}</li>
            </ol>
            {#if manual}
              <form onsubmit={joinFleet}>
                <label class="set-field"
                  >{t("agent.join.target")}
                  <input
                    class="set-input"
                    type="text"
                    inputmode="url"
                    autocomplete="off"
                    spellcheck="false"
                    placeholder={EXAMPLE_HUB}
                    bind:value={target}
                    required
                  /></label
                >
                {#if isInvite}
                  <label class="set-field"
                    >{t("agent.join.name")}
                    <input class="set-input" type="text" bind:value={name} maxlength="32" placeholder={t("agent.join.name_hint")} required /></label
                  >
                {/if}
                <label class="set-field"
                  >{t("link.pc.name")}
                  <input class="set-input" type="text" bind:value={pcName} maxlength="32" autocomplete="off" spellcheck="false" /></label
                >
                <div class="buttons">
                  <button class="set-btn primary" type="submit" disabled={busy === "join" || !target.trim()}>
                    {t(busy === "join" ? (info?.joining ? "agent.join.confirming" : "link.joining") : isInvite ? "agent.join.submit" : "link.this_pc")}
                  </button>
                  {#if info?.fleets.length}<button class="set-btn" type="button" onclick={() => (adding = false)}>{t("kit.cancel")}</button>{/if}
                </div>
                {#if !isInvite}<p class="set-note">{t("agent.join.opens")}</p>{/if}
              </form>
            {:else}
              <div class="buttons">
                <button class="set-btn" type="button" aria-expanded={manual} onclick={() => (manual = true)}>{t("agent.join.manual")}</button>
                {#if info?.fleets.length}<button class="set-btn" type="button" onclick={() => (adding = false)}>{t("kit.cancel")}</button>{/if}
              </div>
            {/if}
          {/snippet}
        </Row>
      </div>
    {:else}
      <div class="set-card">
        <Row label={t("agent.join.another")} hint={t("agent.join.another_hint")}>
          <button class="set-btn" onclick={() => (adding = true)}>{t("agent.join.button")}</button>
        </Row>
      </div>
    {/if}
  </section>

  <Group
    title={t("agent.game.title")}
    note={info.installs.length ? t("agent.game.note") : undefined}
  >
    {#each info.installs as i (i.path)}
      <Toggle
        label={i.current ? t("agent.game.current", { channel: i.channel }) : i.channel}
        hint={i.path}
        checked={i.telemetry}
        disabled={busy === `tel-${i.channel}`}
        onchange={(on) => telemetry(i, on)}
      >
        {#snippet more()}
          {#if restartFor === i.channel && i.telemetry}<p class="set-alert warn">{t("agent.restart.note")}</p>{/if}
          {#if i.in_game && !i.telemetry}
            <p class="set-note">{t("agent.game.in_game")}</p>
          {/if}
          {#if i.external}
            <p class="set-alert warn"><T id="agent.game.external" /></p>
          {/if}
        {/snippet}
      </Toggle>
      {#if asksHere(i)}
        <Row
          label={t("agent.game.pass.label", { channel: i.channel })}
          hint={t(i.pasted && !(i.current && gameReason === "passphrase") ? "agent.game.pass.pasted" : "agent.game.pass.missing")}
          stack
        >
          {#if view.remote}
            <p class="set-note">{t("agent.game.pass.on_pc")}</p>
          {:else}
            <form class="folder" onsubmit={(e) => (e.preventDefault(), savePass(i, pass))}>
              <input
                class="set-input"
                type="password"
                autocomplete="off"
                spellcheck="false"
                aria-label={t("agent.game.pass.field", { channel: i.channel })}
                placeholder={t("agent.game.pass.placeholder")}
                maxlength="128"
                bind:value={pass}
              />
              {#if passError}<p class="set-alert" role="alert">{passError()}</p>{/if}
              <div class="buttons">
                <button class="set-btn primary" type="submit" disabled={busy === `pass-${i.channel}` || !pass.trim()}>{t("kit.save")}</button>
                {#if i.pasted}
                  <button class="set-btn" type="button" disabled={busy === `pass-${i.channel}`} onclick={() => savePass(i, "")}>{t("agent.game.pass.forget")}</button>
                {/if}
              </div>
            </form>
          {/if}
        </Row>
      {/if}
    {:else}
      <Row label={t("agent.game.none.label")} hint={canChoose ? t("agent.game.none.hint") : undefined}>
        {#if canChoose}{@render chooser()}{/if}
      </Row>
    {/each}
    {#if canChoose && info.installs.length}
      <Row label={t("agent.game.other.label")} hint={t("agent.game.other.hint")}>{@render chooser()}</Row>
    {/if}
    {#if canChoose && (folderOpen || folderError)}
      <Row label={t("agent.game.folder.label")} hint={t("agent.game.folder.hint")} stack>
        <form class="folder" onsubmit={(e) => (e.preventDefault(), useFolder(folder))}>
          <input
            class="set-input"
            type="text"
            autocomplete="off"
            spellcheck="false"
            aria-label={t("agent.game.folder.label")}
            placeholder={EXAMPLE_FOLDER}
            bind:value={folder}
            required
          />
          {#if folderError}<p class="set-alert" role="alert">{folderError()}</p>{/if}
          <div class="buttons">
            <button class="set-btn primary" type="submit" disabled={busy === "folder" || !folder.trim()}>{t("agent.game.folder.use")}</button>
            <button class="set-btn" type="button" onclick={() => ((folderOpen = false), (folderError = null))}>{t("kit.cancel")}</button>
          </div>
        </form>
      </Row>
    {/if}
  </Group>

  {#snippet chooser()}
    <button class="set-btn" type="button" disabled={busy === "folder"} onclick={chooseFolder}>{t("agent.game.folder.choose")}</button>
  {/snippet}

  {#if tools?.captures}
    <div class="shots" bind:this={shots}><Screenshots captures={tools.captures} writes={!tools.newer} /></div>
  {/if}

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
      title={t("agent.update.title")}
      note={t("agent.update.note")}
    >
      <Row label="Starglance {versionName(u.current)}">
        {#snippet hint()}
          {#if info?.agent_build}<b class="new">{t("agent.update.test_build", { build: info.agent_build })}</b>{/if}
          {#if u.available}<b class="new">{t("agent.update.out", { version: versionName(u.available) })}</b>
            {#if u.auto && u.can && u.waits_until && u.waits_until > Date.now()}{t("agent.update.waits", { time: checkedAt(u.waits_until) })}{/if}
          {:else if u.check_error}<span class="warn">{beside(u, "check_error")?.()}</span>
          {:else if u.check || info?.fleets.length}{u.checked ? t("agent.update.current_as_of", { time: checkedAt(u.checked) }) : t("agent.update.current")}
          {:else}<T id="agent.update.unheard" values={{ check: t("agent.update.check_now") }}
              >{#snippet a(words: string)}<a href={u.releases} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
            >{/if}
        {/snippet}
        {#if u.available && view.remote}
          <!-- A device with Full control: updating is the PC's alone (spec decision 68). -->
          <span class="set-hint">{t("agent.update.on_pc")}</span>
        {:else if u.available && u.can}
          <button class="set-btn primary" disabled={working || busy === "update"} onclick={() => act("update", "update", {})}>
            {u.state === "downloading"
              ? t("agent.update.downloading", { percent: Math.round((u.progress ?? 0) * 100) })
              : u.state === "checking"
                ? t("agent.update.checking_download")
                : u.state === "installing"
                  ? t("update.restarting")
                  : t("agent.update.to", { version: versionName(u.available) })}
          </button>
        {:else if u.available}
          <a class="set-btn" href={u.releases} target="_blank" rel="noopener noreferrer">{t("agent.update.download", { version: versionName(u.available) })}</a>
        {:else}
          <button
            class="set-btn"
            disabled={u.checking || busy === "checknow" || working}
            onclick={() => act("checknow", "update/check-now", {})}>{t(u.checking ? "agent.update.check_busy" : "agent.update.check_now")}</button
          >
        {/if}
        {#snippet more()}
          {#if u.state === "error" && u.error}
            <p class="set-alert" role="alert">
              {beside(u, "error")?.()} <a href={u.releases} target="_blank" rel="noopener noreferrer">{t("agent.update.releases")}</a>
            </p>
          {/if}
        {/snippet}
      </Row>
      <Row
        label={t("agent.update.channel.label")}
        hint={t(view.remote ? "agent.update.channel.on_pc" : u.channel === "beta" ? "agent.update.channel.beta_hint" : "agent.update.channel.stable_hint")}
      >
        <Seg
          label={t("agent.update.channel.label")}
          options={[
            { id: "stable", label: t("agent.update.channel.stable") },
            { id: "beta", label: t("agent.update.channel.beta") },
          ]}
          value={u.channel}
          disabled={view.remote || busy === "channel" || working}
          onchange={(channel) => act("channel", "update/channel", { channel })}
        />
      </Row>
      {#if u.channel === "stable" && isBeta(u.current) && !u.available && !view.remote}
        <Row
          label={t("agent.update.still.label", { version: versionName(u.current) })}
          hint={t("agent.update.still.hint")}
        >
          {#if u.can}
            <Ask
              label={u.stable ? t("agent.update.back.to", { version: u.stable }) : t("agent.update.back.stable")}
              question={u.stable != null ? t("agent.update.back.question", { version: u.stable }) : t("agent.update.back.question_latest")}
              yes={t("agent.update.back.yes")}
              disabled={working || busy === "channel"}
              onyes={() => act("channel", "update/channel", { channel: "stable", now: true })}
            />
          {:else}
            <a class="set-btn" href={u.releases} target="_blank" rel="noopener noreferrer">{t("agent.update.releases")}</a>
          {/if}
        </Row>
      {/if}
      <Toggle
        label={t("agent.update.check.label")}
        hint={t("agent.update.check.hint")}
        checked={u.check !== false}
        disabled={busy === "check"}
        onchange={(on) => act("check", "update/check", { on })}
      />
      {#if u.can && !view.remote}
        <Toggle
          label={t("agent.update.auto.label")}
          hint={t(u.channel === "beta" ? "agent.update.auto.beta" : "agent.update.auto.stable")}
          checked={u.auto}
          disabled={busy === "auto"}
          onchange={(on) => act("auto", "update/auto", { on })}
        />
      {/if}
    </Group>
  {/if}

  {#if !view.remote}<BackUp {store} />{/if}

  {#if info.reports?.available}
    {@const r = info.reports}
    <Group title={t("report.group.title")}>
      {#snippet note()}<T id="agent.report.note" values={{ report: t("report.title") }} />{/snippet}
      <Row label={t("report.title")} hint={t(r.keep ? "agent.report.hint" : "agent.report.off")}>
        <button class="set-btn" disabled={!r.keep} onclick={openReport}>{t("agent.report.button")}</button>
      </Row>
      <Toggle
        label={t("report.keep.label", { minutes: r.keep_minutes })}
        hint={t("agent.report.keep_hint")}
        checked={r.keep}
        disabled={busy === "keep"}
        onchange={(on) => reportSet("keep", "keep", { on })}
      />
      <Row
        label={t("agent.report.hotkey.label")}
        hint={t(r.hotkey_on ? "agent.report.hotkey.on" : "agent.report.hotkey.hint")}
        off={!r.keep}
      >
        <select
          class="set-select"
          aria-label={t("agent.report.hotkey.label")}
          value={r.hotkey ?? ""}
          disabled={busy === "hotkey" || !r.keep}
          onchange={(e) => reportSet("hotkey", "hotkey", { key: e.currentTarget.value || null })}
        >
          <option value="">{t("agent.report.hotkey.none")}</option>
          {#each r.hotkeys as h (h.id)}<option value={h.id}>{h.label}</option>{/each}
        </select>
        {#snippet more()}
          {#if r.hotkey_error}<p class="set-alert" role="alert">{beside(r, "hotkey_error")?.()}</p>{/if}
        {/snippet}
      </Row>
    </Group>
  {/if}

  {#if appWindow.inApp && appWindow.state}
    {@const w = appWindow.state}
    <Group title={t("agent.window.title")}>
      <Toggle
        label={t("agent.window.frameless.label")}
        hint={t("agent.window.frameless.hint")}
        checked={w.frameless}
        onchange={(on) => appWindow.setFrameless(on)}
      />
      <Toggle
        label={t("agent.window.on_top.label")}
        hint={t("agent.window.on_top.hint")}
        checked={w.on_top}
        onchange={(on) => appWindow.setOnTop(on)}
      />
      {#if w.keep_front !== undefined}
        <Toggle
          label={t("agent.window.front.label")}
          hint={t("agent.window.front.hint")}
          checked={w.keep_front}
          onchange={(on) => appWindow.setKeepFront(on)}
        />
      {/if}
      <Row label={t("agent.window.show.label")} hint={t(`agent.window.show.${w.show_in ?? "both"}.hint`)} stack>
        <Seg
          label={t("agent.window.show.label")}
          options={showIn}
          fill
          value={w.show_in ?? "both"}
          onchange={(where) => appWindow.setShowIn(where)}
        />
      </Row>
      <Toggle
        label={t("agent.window.autostart.label")}
        hint={t(w.autostart === null ? "agent.window.autostart.exe_only" : w.show_in === "taskbar" ? "agent.window.autostart.minimized" : "agent.window.autostart.tray")}
        checked={!!w.autostart}
        disabled={w.autostart === null}
        onchange={(on) => appWindow.setAutostart(on)}
      />
    </Group>
  {/if}

  <Group title={t("agent.help.title")}>
    <Row label={t("agent.help.label")} hint={t("agent.help.hint")}>
      <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
    </Row>
  </Group>

  <p class="set-note">
    {#if info.agent_build}<T id="agent.about_build" values={{ version: versionName(info.agent_version), build: info.agent_build }} />{:else}{t("agent.about", {
        version: versionName(info.agent_version),
      })}{/if}
  </p>
{/if}
</div>

<style>
  .shots {
    scroll-margin-top: calc(134px + var(--safe-top)); /* clear of Settings' own top, a phone's too */
  }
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
    gap: 8px;
  }
  .new {
    color: var(--accent);
  }
  .warn {
    color: var(--warn);
  }
</style>
