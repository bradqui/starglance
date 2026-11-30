<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import { api } from "../../lib/api";
  import { ago } from "../../lib/format";
  import type { Account } from "../../lib/types";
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
  {#if error}<p class="error">{error}</p>{/if}

  <section>
    <h3>Display name</h3>
    <form class="row" onsubmit={(e) => (e.preventDefault(), rename())}>
      <input type="text" bind:value={name} maxlength="32" required />
      <button class="btn" type="submit">{saved ? "Saved" : "Save"}</button>
    </form>
  </section>
  {#if fleetyards}
    <section>
      <h3>FleetYards</h3>
      <p>Your username on FleetYards, so the fleet's ships there show as yours. Leave it empty if it's the same as your name here.</p>
      <form class="row" onsubmit={(e) => (e.preventDefault(), saveFleetYards())}>
        <input type="text" bind:value={fyName} maxlength="64" placeholder="Your FleetYards username" />
        <button class="btn" type="submit">{fySaved ? "Saved" : "Save"}</button>
      </form>
    </section>
  {/if}

  <section>
    <h3>Your PCs</h3>
    <p>These send your telemetry to the fleet. To add one, open <a href="/setup">{hub}/setup</a> on it and follow the steps.</p>
    {#if pcs === null}
      <p>Loading…</p>
    {:else if pcs.length === 0}
      <p>No PCs linked yet.</p>
    {:else}
      <div class="list">
        {#each pcs as pc (pc.id)}
          <div class="item">
            <span class="dot" style:color={pc.connected ? "var(--good)" : "var(--text-3)"}></span>
            <span class="grow"
              ><b>{pc.machine}</b>
              <small
                >{pc.connected ? "Connected now" : pc.last_seen ? `Last seen ${ago(pc.last_seen, now)}` : "Never connected"}</small
              ></span
            >
            <button class="btn danger" onclick={() => unlink(pc)}>Unlink</button>
          </div>
        {/each}
      </div>
    {/if}
  </section>

  <section>
    <h3>Signed-in devices</h3>
    <p>Browsers signed in to the fleet page. Lost a phone? Sign it out here.</p>
    {#if devices === null}
      <p>Loading…</p>
    {:else}
      <div class="list">
        {#each devices as d (d.id)}
          <div class="item">
            <span class="dot" style:color={d.current ? "var(--good)" : "var(--text-3)"}></span>
            <span class="grow"
              ><b>{d.label ?? "A browser"}{#if d.current}<em class="here">this device</em>{/if}</b>
              <small
                >{d.how ? `${HOW[d.how] ?? d.how} · ` : ""}{d.current
                  ? "active now"
                  : `last active ${ago(d.last_seen ?? d.created_at, now)}`}</small
              ></span
            >
            <button class="btn danger" onclick={() => signOutDevice(d)}>Sign out</button>
          </div>
        {/each}
      </div>
      {#if devices.length > 1}
        <button class="btn" onclick={signOutOthers}>Sign out all other devices</button>
      {/if}
    {/if}
  </section>

  {#if sent?.length}
    <section>
      <h3>Problem reports you sent</h3>
      <p>The admins can read these. They're deleted after 30 days, or now if you'd rather.</p>
      <div class="list">
        {#each sent as r (r.id)}
          <div class="item">
            <span class="grow"
              ><b>{r.what.split("\n")[0] || "Problem report"}</b>
              <small>{ago(r.created_at, now)}{r.status === "forwarded" ? " · sent on to the project" : ""}</small></span
            >
            <button class="btn danger" onclick={() => deleteReport(r)}>Delete</button>
          </div>
        {/each}
      </div>
    </section>
  {/if}

  <section>
    <h3>Sign in on another device</h3>
    {#if deviceCode && left > 0}
      <p>On your phone or other PC, open <code>{hub}</code>, choose “I have a code” and enter:</p>
      <div class="secret">
        <code class="big">{deviceCode.code}</code>
        <small>{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</small>
      </div>
    {:else}
      <p>Get a short code to type on the other device. It works once, for 10 minutes.</p>
      <button class="btn" onclick={addDevice}>Show a code</button>
    {/if}
  </section>

  {#if discord}
    <section>
      <h3>Discord</h3>
      {#if me.discord}
        <p>Connected: you can sign in with Discord.</p>
        <button class="btn" onclick={disconnectDiscord}>Disconnect Discord</button>
      {:else}
        <p>Connect Discord to sign in with it on any device.</p>
        <a class="btn" href="/auth/discord?mode=connect&next=/">Connect Discord</a>
      {/if}
    </section>
  {/if}

  <section>
    <h3>Leave</h3>
    <p>Deleting your account unlinks your PCs and removes your history from the fleet.</p>
    <button class="btn danger" onclick={deleteAccount}>Delete my account</button>
  </section>
</Dialog>

<style>
  .big {
    font-size: 1.6rem !important;
    font-weight: 800;
    letter-spacing: 0.18em;
    color: var(--accent) !important;
  }
  a.btn {
    color: inherit;
    text-decoration: none;
    display: inline-block;
  }
  .here {
    margin-left: 6px;
    font-style: normal;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: var(--label-spacing);
    text-transform: var(--label-case);
    color: var(--good);
  }
</style>
