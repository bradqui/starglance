<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import { api } from "../../lib/api";
  import { ago } from "../../lib/format";
  import type { Account } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Dialog from "./Dialog.svelte";

  let {
    me,
    discord,
    fleetyards = false,
    inline = false,
    onClose,
  }: { me: Account; discord: boolean; fleetyards?: boolean; inline?: boolean; onClose: () => void } = $props();

  interface Pc {
    id: number;
    machine: string;
    created_at: number;
    last_seen: number | null;
    connected: boolean;
  }
  let pcs = $state<Pc[] | null>(null);
  interface Device {
    id: string;
    label: string | null;
    how: string | null;
    created_at: number;
    last_seen: number | null;
    current: boolean;
  }
  let devices = $state<Device[] | null>(null);
  interface SentReport {
    id: number;
    created_at: number;
    what: string;
    status: string;
  }
  let sent = $state<SentReport[] | null>(null);
  const HOW: Record<string, string> = {
    invite: "joined with an invite",
    code: "signed in with a code",
    link: "opened from your PC",
    discord: "signed in with Discord",
    dev: "test sign-in",
  };
  let error = $state("");
  let name = $state("");
  let saved = $state(false);
  let deviceCode = $state<{ code: string; until: number } | null>(null);
  let now = $state(Date.now());
  const hub = location.origin;

  onMount(async () => {
    name = me.name;
    try {
      [pcs, devices, sent] = await Promise.all([
        api<Pc[]>("GET", "/api/me/agents"),
        api<Device[]>("GET", "/api/me/sessions"),
        api<SentReport[]>("GET", "/api/me/reports").catch(() => []),
      ]);
    } catch (e) {
      error = String((e as Error).message);
    }
  });
  const timer = setInterval(() => (now = Date.now()), 1000);
  onDestroy(() => clearInterval(timer));

  async function rename() {
    error = "";
    try {
      await api("PATCH", "/api/me", { name });
      saved = true;
      setTimeout(() => (saved = false), 1500);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  let fyName = $state(untrack(() => me.fleetyards ?? ""));
  let fySaved = $state(false);
  async function saveFleetYards() {
    error = "";
    try {
      await api("PUT", "/api/me/fleetyards", { username: fyName.trim() });
      fySaved = true;
      setTimeout(() => (fySaved = false), 1500);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function deleteReport(r: SentReport) {
    if (!confirm("Delete this report? The admins won't see it any more.")) return;
    try {
      await api("DELETE", `/api/me/reports/${r.id}`);
      sent = (sent ?? []).filter((x) => x.id !== r.id);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function unlink(pc: Pc) {
    if (!confirm(`Unlink ${pc.machine}? It stops sending to the fleet until you link it again.`)) return;
    try {
      await api("POST", `/api/me/agents/${pc.id}/revoke`);
      pcs = (pcs ?? []).filter((p) => p.id !== pc.id);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function signOutDevice(d: Device) {
    const what = d.current ? "this device" : (d.label ?? "that device");
    if (!confirm(`Sign out ${what}? It needs a new code (or Discord) to get back in.`)) return;
    try {
      await api("POST", `/api/me/sessions/${d.id}/end`);
      if (d.current) location.href = "/";
      else devices = (devices ?? []).filter((x) => x.id !== d.id);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function signOutOthers() {
    if (!confirm("Sign out every other device? Only this one stays signed in.")) return;
    try {
      await api("POST", "/api/me/sessions/others/end");
      devices = (devices ?? []).filter((x) => x.current);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function addDevice() {
    const r = await api<{ code: string; expires_in: number }>("POST", "/api/me/device-code");
    deviceCode = { code: r.code, until: Date.now() + r.expires_in * 1000 };
  }
  async function disconnectDiscord() {
    await api("POST", "/api/me/discord/disconnect");
    location.reload();
  }
  async function deleteAccount() {
    if (!confirm("Delete your account? Your PCs are unlinked and the fleet forgets your history. This can't be undone."))
      return;
    try {
      await api("DELETE", "/api/me");
      location.href = "/";
    } catch (e) {
      error = (e as Error).message;
    }
  }
  const left = $derived(deviceCode ? Math.max(0, Math.round((deviceCode.until - now) / 1000)) : 0);
</script>

<Dialog title="Your account" {inline} {onClose}>
  <div class="set-page">
    {#if error}<p class="set-alert" role="alert">{error}</p>{/if}

    <Group title="You">
      <Row label="Display name" hint="How the fleet sees you.">
        <form class="set-inline" onsubmit={(e) => (e.preventDefault(), rename())}>
          <input class="set-input field" type="text" bind:value={name} maxlength="32" required aria-label="Display name" />
          <button class="set-btn" type="submit">{saved ? "Saved" : "Save"}</button>
        </form>
      </Row>
      {#if fleetyards}
        <Row label="FleetYards username" hint="So the fleet's ships there show as yours. Empty if it's your name here.">
          <form class="set-inline" onsubmit={(e) => (e.preventDefault(), saveFleetYards())}>
            <input
              class="set-input field"
              type="text"
              bind:value={fyName}
              maxlength="64"
              placeholder="Your FleetYards username"
              aria-label="FleetYards username"
            />
            <button class="set-btn" type="submit">{fySaved ? "Saved" : "Save"}</button>
          </form>
        </Row>
      {/if}
    </Group>

    <Group title="Your PCs">
      {#snippet note()}
        These send your telemetry to the fleet. To add one, open <a href="/setup">{hub}/setup</a> on it and follow the steps.
      {/snippet}
      {#if pcs === null}
        <Row label="Loading…" />
      {:else}
        {#each pcs as pc (pc.id)}
          <Row label={pc.machine}>
            {#snippet hint()}
              <span class="seen"
                ><span class="set-dot" class:ok={pc.connected}></span>{pc.connected
                  ? "Connected now"
                  : pc.last_seen
                    ? `Last seen ${ago(pc.last_seen, now)}`
                    : "Never connected"}</span
              >
            {/snippet}
            <button class="set-btn danger" onclick={() => unlink(pc)}>Unlink</button>
          </Row>
        {:else}
          <Row label="No PCs linked yet" />
        {/each}
      {/if}
    </Group>

    <Group title="Signed-in devices" note="Browsers signed in to the fleet page. Lost a phone? Sign it out here.">
      {#if devices === null}
        <Row label="Loading…" />
      {:else}
        {#each devices as d (d.id)}
          <Row label={d.label ?? "A browser"}>
            {#snippet hint()}
              <span class="seen"
                ><span class="set-dot" class:ok={d.current}></span>{#if d.current}<b class="here">This device</b> ·
                {/if}{d.how ? `${HOW[d.how] ?? d.how} · ` : ""}{d.current
                  ? "active now"
                  : `last active ${ago(d.last_seen ?? d.created_at, now)}`}</span
              >
            {/snippet}
            <button class="set-btn danger" onclick={() => signOutDevice(d)}>Sign out</button>
          </Row>
        {/each}
        {#if devices.length > 1}
          <Row label="Every other device" hint="Only this one stays signed in.">
            <button class="set-btn" onclick={signOutOthers}>Sign out all</button>
          </Row>
        {/if}
      {/if}
    </Group>

    {#if sent?.length}
      <Group title="Problem reports you sent" note="The admins can read these. They're deleted after 30 days, or now if you'd rather.">
        {#each sent as r (r.id)}
          <Row
            label={r.what.split("\n")[0] || "Problem report"}
            hint="{ago(r.created_at, now)}{r.status === 'forwarded' ? ' · sent on to the project' : ''}"
          >
            <button class="set-btn danger" onclick={() => deleteReport(r)}>Delete</button>
          </Row>
        {/each}
      </Group>
    {/if}

    <Group title="Sign in on another device">
      {#if deviceCode && left > 0}
        <Row label="Your code" stack>
          {#snippet hint()}
            On your phone or other PC, open <b>{hub}</b>, choose “I have a code” and enter it.
          {/snippet}
          {#snippet more()}
            <div class="code">
              <b class="display">{deviceCode?.code}</b>
              <small>{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")} left</small>
            </div>
          {/snippet}
        </Row>
      {:else}
        <Row label="A one-time code" hint="To type on the other device. It works once, for 10 minutes.">
          <button class="set-btn" onclick={addDevice}>Show a code</button>
        </Row>
      {/if}
    </Group>

    {#if discord}
      <Group title="Discord">
        {#if me.discord}
          <Row label="Connected" hint="You can sign in with Discord on any device.">
            <button class="set-btn" onclick={disconnectDiscord}>Disconnect</button>
          </Row>
        {:else}
          <Row label="Not connected" hint="Connect Discord to sign in with it on any device.">
            <a class="set-btn" href="/auth/discord?mode=connect&next=/">Connect Discord</a>
          </Row>
        {/if}
      </Group>
    {/if}

    <Group title="Leave">
      <Row label="Delete my account" hint="Unlinks your PCs and removes your history from the fleet. This can't be undone.">
        <button class="set-btn danger" onclick={deleteAccount}>Delete</button>
      </Row>
    </Group>
  </div>
</Dialog>

<style>
  .field {
    width: 200px;
  }
  .seen {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .here {
    color: var(--good);
  }
  .code {
    display: flex;
    align-items: baseline;
    gap: 12px;
  }
  .code b {
    font-size: 1.6rem;
    letter-spacing: 0.18em;
    color: var(--accent);
  }
  .code small {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  @media (max-width: 560px) {
    .field {
      width: 140px;
    }
  }
</style>
