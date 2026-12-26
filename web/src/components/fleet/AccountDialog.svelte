<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import { api } from "../../lib/api";
  import { ago } from "../../lib/format";
  import { maybe, t } from "../../lib/lang/lang.svelte";
  import type { Account } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Ask from "../settings/Ask.svelte";
  import Row from "../settings/Row.svelte";
  import Dialog from "./Dialog.svelte";
  import T from "../T.svelte";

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
  /** How a device was signed in, by the hub's name for it ("invite", "code", "link", "device",
   * "discord", "dev"); one this page doesn't know shows as that name. */
  const how = (id: string) => maybe(`account.devices.how.${id}`) ?? id;
  let error = $state("");
  let name = $state("");
  let saved = $state(false);
  let deviceCode = $state<{ code: string; until: number } | null>(null);
  let deviceError = $state("");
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
    try {
      await api("DELETE", `/api/me/reports/${r.id}`);
      sent = (sent ?? []).filter((x) => x.id !== r.id);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function unlink(pc: Pc) {
    try {
      await api("POST", `/api/me/agents/${pc.id}/revoke`);
      pcs = (pcs ?? []).filter((p) => p.id !== pc.id);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function signOutDevice(d: Device) {
    try {
      await api("POST", `/api/me/sessions/${d.id}/end`);
      if (d.current) location.href = "/";
      else devices = (devices ?? []).filter((x) => x.id !== d.id);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function signOutOthers() {
    try {
      await api("POST", "/api/me/sessions/others/end");
      devices = (devices ?? []).filter((x) => x.current);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function addDevice() {
    deviceError = "";
    try {
      const r = await api<{ code: string; expires_in: number }>("POST", "/api/me/device-code");
      deviceCode = { code: r.code, until: Date.now() + r.expires_in * 1000 };
    } catch (e) {
      deviceError = (e as Error).message; // a page a paired device opened can't make one
    }
  }
  async function disconnectDiscord() {
    await api("POST", "/api/me/discord/disconnect");
    location.reload();
  }
  async function deleteAccount() {
    try {
      await api("DELETE", "/api/me");
      location.href = "/";
    } catch (e) {
      error = (e as Error).message;
    }
  }
  const left = $derived(deviceCode ? Math.max(0, Math.round((deviceCode.until - now) / 1000)) : 0);
</script>

<Dialog title={t("account.title")} {inline} {onClose}>
  <div class="set-page">
    {#if error}<p class="set-alert" role="alert">{error}</p>{/if}

    <Group title={t("account.you.title")}>
      <Row label={t("account.name.label")} hint={t("account.name.hint")}>
        <form class="set-inline" onsubmit={(e) => (e.preventDefault(), rename())}>
          <input class="set-input field" type="text" bind:value={name} maxlength="32" required aria-label={t("account.name.label")} />
          <button class="set-btn" type="submit">{saved ? t("account.saved") : t("kit.save")}</button>
        </form>
      </Row>
      {#if fleetyards}
        <Row label={t("account.fleetyards.label")} hint={t("account.fleetyards.hint")}>
          <form class="set-inline" onsubmit={(e) => (e.preventDefault(), saveFleetYards())}>
            <input
              class="set-input field"
              type="text"
              bind:value={fyName}
              maxlength="64"
              placeholder={t("account.fleetyards.placeholder")}
              aria-label={t("account.fleetyards.label")}
            />
            <button class="set-btn" type="submit">{fySaved ? t("account.saved") : t("kit.save")}</button>
          </form>
        </Row>
      {/if}
    </Group>

    <Group title={t("account.pcs.title")}>
      {#snippet note()}
        <T id="account.pcs.note" values={{ address: `${hub}/setup` }}>{#snippet a(words: string)}<a href="/setup">{words}</a>{/snippet}</T>
      {/snippet}
      {#if pcs === null}
        <Row label={t("kit.loading")} />
      {:else}
        {#each pcs as pc (pc.id)}
          <Row label={pc.machine}>
            {#snippet hint()}
              <span class="seen"
                ><span class="set-dot" class:ok={pc.connected}></span>{pc.connected
                  ? t("account.pcs.connected")
                  : pc.last_seen
                    ? t("account.pcs.seen", { ago: ago(pc.last_seen, now) })
                    : t("account.pcs.never")}</span
              >
            {/snippet}
            <Ask class="set-btn danger" label={t("account.pcs.unlink.button")} question={t("account.pcs.unlink.question", { name: pc.machine })} danger onyes={() => unlink(pc)} />
          </Row>
        {:else}
          <Row label={t("account.pcs.none")} />
        {/each}
      {/if}
    </Group>

    <Group title={t("account.devices.title")} note={t("account.devices.note")}>
      {#if devices === null}
        <Row label={t("kit.loading")} />
      {:else}
        {#each devices as d (d.id)}
          <Row label={d.label ?? t("account.devices.browser")}>
            {#snippet hint()}
              <span class="seen"
                ><span class="set-dot" class:ok={d.current}></span>{#if d.current}<b class="here">{t("account.devices.this")}</b> ·
                {/if}{d.how ? `${how(d.how)} · ` : ""}{d.current
                  ? t("account.devices.active")
                  : t("account.devices.last_active", { ago: ago(d.last_seen ?? d.created_at, now) })}</span
              >
            {/snippet}
            <Ask
              class="set-btn danger"
              label={t("account.devices.sign_out.button")}
              question={t("account.devices.sign_out.question", { which: d.current ? "this" : d.label != null ? "named" : "that", name: d.label ?? "" })}
              danger
              onyes={() => signOutDevice(d)}
            />
          </Row>
        {/each}
        {#if devices.length > 1}
          <Row label={t("account.devices.others.label")} hint={t("account.devices.others.hint")}>
            <Ask class="set-btn" label={t("account.devices.others.button")} question={t("account.devices.others.question")} danger onyes={signOutOthers} />
          </Row>
        {/if}
      {/if}
    </Group>

    {#if sent?.length}
      <Group title={t("account.reports.title")} note={t("account.reports.note")}>
        {#each sent as r (r.id)}
          <Row
            label={r.what.split("\n")[0] || t("account.reports.untitled")}
            hint={`${ago(r.created_at, now)}${r.status === "forwarded" ? ` · ${t("account.reports.forwarded")}` : ""}`}
          >
            <Ask class="set-btn danger" label={t("account.reports.delete.button")} question={t("account.reports.delete.question")} danger onyes={() => deleteReport(r)} />
          </Row>
        {/each}
      </Group>
    {/if}

    <Group title={t("account.code.title")}>
      {#if deviceCode && left > 0}
        <Row label={t("account.code.yours")} stack>
          {#snippet hint()}<T id="account.code.how" values={{ hub, code: t("signin.code.title") }} />{/snippet}
          {#snippet more()}
            <div class="code">
              <b class="display">{deviceCode?.code}</b>
              <small>{t("account.code.left", { time: `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}` })}</small>
            </div>
          {/snippet}
        </Row>
      {:else}
        <Row label={t("account.code.label")} hint={t("account.code.hint")}>
          <button class="set-btn" onclick={addDevice}>{t("account.code.show")}</button>
          {#snippet more()}{#if deviceError}<p class="set-alert" role="alert">{deviceError}</p>{/if}{/snippet}
        </Row>
      {/if}
    </Group>

    {#if discord}
      <Group title="Discord">
        {#if me.discord}
          <Row label={t("account.discord.on.label")} hint={t("account.discord.on.hint")}>
            <button class="set-btn" onclick={disconnectDiscord}>{t("account.discord.disconnect")}</button>
          </Row>
        {:else}
          <Row label={t("account.discord.off.label")} hint={t("account.discord.off.hint")}>
            <a class="set-btn" href="/auth/discord?mode=connect&next=/">{t("account.discord.connect")}</a>
          </Row>
        {/if}
      </Group>
    {/if}

    <Group title={t("account.leave.title")}>
      <Row label={t("account.delete.label")} hint={t("account.delete.hint")}>
        <Ask class="set-btn danger" label={t("account.delete.button")} question={t("account.delete.question")} yes={t("account.delete.yes")} no={t("account.delete.no")} danger onyes={deleteAccount} />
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
