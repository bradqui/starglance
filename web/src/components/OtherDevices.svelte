<script lang="ts" module>
  export interface Lan {
    enabled: boolean;
    running: boolean;
    error: string | null;
    /** `error`'s code and values (decision 336.1; lib/told.ts). */
    error_code?: string | null;
    error_values?: Record<string, string | number> | null;
    port: number;
    addresses: string[];
    code: { code: string; expires_in: number; tries: number } | null;
    devices: {
      id: string;
      name: string;
      /** You gave it that name; else it's what its browser says. */
      named?: boolean;
      paired: number;
      seen: number;
      online: boolean;
      /** Paired over the secure address: only these can use Actions (spec decision 63). */
      secure?: boolean;
      actions?: boolean;
      guarded?: boolean;
      /** Full control: acts as this PC (spec decision 68), Actions and guarded actions
       * included (decision 236.1): both are on, and locked, while it's on. */
      full?: boolean;
      /** An update switched its Full control off, because it now includes Actions. */
      full_ended?: boolean;
      /** Just paired, and an older entry may be the same device: asked until it's answered
       * (decision 227.1). `keeps`: the old one has switches a yes carries over. */
      again?: { name: string; seen: number; keeps: boolean } | null;
    }[];
    /** Every device paused: no Actions, no changes (here, or the tray). */
    paused?: boolean;
    /** Secure names: HTTPS on your network (spec decision 62). */
    secure?: {
      names: string;
      status: "off" | "idle" | "working" | "ready" | "error";
      error: string | null;
      error_code?: string | null;
      error_values?: Record<string, string | number> | null;
      name: string | null;
      url: string | null;
      resolves: boolean | null;
    };
  }
</script>

<script lang="ts">
  // Show on other devices (Settings → Agent): the agent's server on your home network.
  // Switch it on, pair a tablet or phone with a code (or its QR), see and remove paired
  // devices. Pairing finishes on the device, so this checks back while a code shows. With a
  // secure name (spec decision 62) the QR opens the HTTPS address instead, and a device
  // paired there can use Actions once you switch them on for it (decision 63).
  import qrcode from "qrcode-generator";
  import { copy } from "../lib/api";
  import Group from "./settings/Group.svelte";
  import Ask from "./settings/Ask.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import { beside } from "../lib/told";

  let {
    lan,
    fleets = false,
    busy,
    act,
    refresh,
  }: {
    lan: Lan;
    /** Connected to a fleet: you can use Actions from its page too (spec decision 64). */
    fleets?: boolean;
    busy: string | null;
    act: (what: string, path: string, body: unknown) => Promise<void>;
    refresh: () => Promise<void>;
  } = $props();

  // Check back: every 2 s while a code shows (has the device paired?) or a secure name is
  // on its way, else every 15 s (who's watching now).
  $effect(() => {
    if (!lan.running) return;
    const quick = lan.code || lan.secure?.status === "working";
    const timer = setInterval(() => void refresh().catch(() => {}), quick ? 2000 : 15000);
    return () => clearInterval(timer);
  });

  // The code's countdown, between check-backs.
  let now = $state(Date.now());
  let codeAt = $state(Date.now());
  $effect(() => {
    if (lan.code) {
      void lan.code.expires_in; // each check-back restarts the count from the agent's
      codeAt = now = Date.now();
    }
  });
  $effect(() => {
    if (!lan.code) return;
    const timer = setInterval(() => (now = Date.now()), 1000);
    return () => clearInterval(timer);
  });
  const left = $derived(lan.code ? Math.max(0, lan.code.expires_in - Math.floor((now - codeAt) / 1000)) : 0);
  const clock = $derived(`${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`);

  const secure = $derived(lan.secure);
  /** The HTTPS address, unless this PC's router won't resolve its name. */
  const secureUrl = $derived(secure?.url && secure.resolves !== false ? secure.url : null);
  const main = $derived(secureUrl ?? lan.addresses[0] ?? `http://this-pc:${lan.port}`);
  const others = $derived(secureUrl ? [] : lan.addresses.slice(1));
  // For a device with no camera (a laptop): the address to type there, or to send it. The
  // secure one is long and random, so copying beats typing.
  let copied = $state(false);
  async function copyAddress() {
    copied = await copy(main);
    if (copied) setTimeout(() => (copied = false), 1500);
  }

  let customNames = $state("");
  const namesChoice = $derived(
    !secure || secure.names === "off" ? "off" : secure.names === "starglance" ? "starglance" : "custom",
  );
  function setNames(el: HTMLSelectElement): void {
    const choice = el.value;
    if (choice === "custom") {
      const url = prompt(t("devices.secure.prompt"), customNames || "https://");
      if (!url) {
        el.value = namesChoice;
        return;
      }
      customNames = url.trim();
      void act("names", "lan/names", { names: customNames });
    } else void act("names", "lan/names", { names: choice });
  }
  const secureText = $derived.by(() => {
    if (!secure || secure.status === "off") return t("devices.secure.off_hint");
    if (secure.status === "idle") return t("devices.secure.idle");
    if (secure.status === "working") return t("devices.secure.working");
    if (secure.status === "error") return t("devices.secure.error", { error: beside(secure, "error")?.() ?? secure.error ?? "" });
    if (secure.resolves === false)
      return t("devices.secure.unresolved", { name: String(secure.name), domain: String(secure.name?.split(".").slice(1).join(".")) });
    return t("devices.secure.on", { url: String(secure.url) });
  });

  /** The QR: the pairing page with the code filled in. Dark on light, whatever the theme:
   * that's what phone cameras read. */
  const qr = $derived.by(() => {
    if (!lan.code) return null;
    const q = qrcode(0, "M");
    q.addData(`${main}/pair?code=${lan.code.code}`);
    q.make();
    const n = q.getModuleCount();
    let d = "";
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) d += `M${c} ${r}h1v1h-1z`;
    return { n, d };
  });

  function ago(ms: number): string {
    const s = Math.max(0, (Date.now() - ms) / 1000);
    if (s < 90) return t("devices.ago.now");
    if (s < 3600) return t("devices.ago.minutes", { n: Math.round(s / 60) });
    if (s < 86400 * 2) return t("devices.ago.hours", { n: Math.round(s / 3600) });
    return t("devices.ago.days", { n: String(Math.round(s / 86400)) });
  }

  // Naming a device, in its row (decision 227.1).
  let naming = $state<string | null>(null);
  let newName = $state("");
  async function rename(e: SubmitEvent): Promise<void> {
    e.preventDefault();
    const id = naming;
    naming = null;
    if (id) await act(`dev-${id}`, "lan/device", { id, name: newName.trim() });
  }
  const focus = (el: HTMLInputElement) => el.select();

  const forget = (id: string | null) => act(`forget-${id ?? "all"}`, "lan/forget", { id });
</script>

<Group title={t("devices.title")} note={t(!lan.running ? "devices.note.off" : secureUrl ? "devices.note.https" : "devices.note.http")}>
  <Toggle
    label={t("devices.show.label")}
    hint={t("devices.show.hint")}
    checked={lan.enabled}
    disabled={busy === "lan"}
    onchange={(on) => act("lan", "lan", { on })}
  >
    {#snippet more()}
      {#if lan.error}<p class="set-alert" role="alert">{beside(lan, "error")?.()}</p>{/if}
    {/snippet}
  </Toggle>

  {#if fleets || lan.devices.some((d) => d.actions || d.full)}
    <Toggle
      label={t("devices.pause.label")}
      hint={t("devices.pause.hint")}
      checked={!!lan.paused}
      disabled={busy === "pause"}
      onchange={(paused) => act("pause", "lan/pause", { paused })}
    />
  {/if}

  {#if lan.running}
    <Row label={t("devices.open.label")}>
      {#snippet hint()}
        <b class="addr">{main}</b>{#if others.length}<span class="others">{t("devices.open.or", { addresses: others.join(" · ") })}</span>{/if}
      {/snippet}
      <button class="set-btn copy" onclick={copyAddress} title={t("devices.copy.title")}
        >{t(copied ? "devices.copy.done" : "devices.copy.button")}</button
      >
    </Row>

    {#if lan.code}
      <Row label={t("devices.pair.label")} stack>
        {#snippet more()}
          <div class="pair">
            {#if qr}
              <svg class="qr" viewBox="-2 -2 {qr.n + 4} {qr.n + 4}" shape-rendering="crispEdges" role="img" aria-label={t("devices.pair.qr")}>
                <rect x="-2" y="-2" width={qr.n + 4} height={qr.n + 4} />
                <path d={qr.d} />
              </svg>
            {/if}
            <div class="codebox">
              {#if secureUrl}<span class="lock">{t("devices.pair.https")}</span>{/if}
              <span class="label">{t("devices.pair.code")}</span>
              <b class="display code">{lan.code?.code.slice(0, 3)} {lan.code?.code.slice(3)}</b>
              <small>{t("devices.pair.how", { time: clock })}</small>
              <button class="set-btn" onclick={() => act("code", "lan/code", { cancel: true })}>{t("devices.pair.cancel")}</button>
            </div>
          </div>
        {/snippet}
      </Row>
    {:else}
      <Row label={t("devices.pair.label")} hint={t("devices.pair.hint")}>
        <button class="set-btn primary" disabled={busy === "code"} onclick={() => act("code", "lan/code", {})}>{t("devices.pair.button")}</button>
      </Row>
    {/if}

    {#each lan.devices as d (d.id)}
      <Row label={d.name}>
        {#snippet hint()}
          <span class="seen"
            ><span class="set-dot" class:ok={d.online}></span>{d.online
              ? t("devices.device.watching", { paired: ago(d.paired) })
              : t("devices.device.seen", { seen: ago(d.seen), paired: ago(d.paired) })}</span
          >
        {/snippet}
        <button
          class="set-btn"
          aria-expanded={naming === d.id}
          onclick={() => {
            newName = d.name;
            naming = naming === d.id ? null : d.id;
          }}>{t("devices.device.rename")}</button
        >
        <Ask
          class="set-btn danger"
          label={t("devices.device.remove")}
          question={t("devices.device.remove_question", { name: d.name })}
          danger
          disabled={busy === `forget-${d.id}`}
          onyes={() => forget(d.id)}
        />
        {#snippet more()}
          {#if naming === d.id}
            <form class="set-inline naming" onsubmit={rename}>
              <input
                class="set-input"
                type="text"
                maxlength="40"
                autocomplete="off"
                spellcheck="false"
                aria-label={t("devices.device.name_for", { name: d.name })}
                placeholder={t(d.named ? "devices.device.name_empty" : "devices.device.name_example")}
                bind:value={newName}
                use:focus
                onkeydown={(e) => {
                  if (e.key === "Escape") {
                    e.stopPropagation();
                    naming = null;
                  }
                }}
              />
              <button class="set-btn primary" type="submit">{t("kit.save")}</button>
            </form>
          {/if}
          <div class="set-card sub">
            {#if d.again}
              <Row
                label={t("devices.again.label")}
                hint={t("devices.again.hint", { name: d.again.name, seen: ago(d.again.seen), keeps: d.again.keeps ? "yes" : "no" })}
                stack
              >
                <button
                  class="set-btn primary"
                  disabled={busy === `same-${d.id}`}
                  onclick={() => act(`same-${d.id}`, "lan/same", { id: d.id, same: true })}>{t("devices.again.same")}</button
                >
                <button
                  class="set-btn"
                  disabled={busy === `same-${d.id}`}
                  onclick={() => act(`same-${d.id}`, "lan/same", { id: d.id, same: false })}>{t("devices.again.both")}</button
                >
              </Row>
            {/if}
            {#if d.secure}
              <Toggle
                label={t("devices.actions.label")}
                hint={t(d.full ? "devices.full.includes" : "devices.actions.hint")}
                checked={!!d.actions}
                disabled={busy === `dev-${d.id}` || !!d.full}
                onchange={(actions) => act(`dev-${d.id}`, "lan/device", { id: d.id, actions })}
              />
              {#if d.actions}
                <Toggle
                  label={t("devices.guarded.label")}
                  hint={t(d.full ? "devices.full.includes" : "devices.guarded.hint")}
                  checked={!!d.guarded}
                  disabled={busy === `dev-${d.id}` || !!d.full}
                  onchange={(guarded) => act(`dev-${d.id}`, "lan/device", { id: d.id, guarded })}
                />
              {/if}
              {#if d.full_ended}
                <Row
                  label={t("devices.full.ended.label")}
                  hint={t("devices.full.ended.hint")}
                  stack
                >
                  <button
                    class="set-btn"
                    disabled={busy === `dev-${d.id}`}
                    onclick={() => act(`dev-${d.id}`, "lan/device", { id: d.id, noted: true })}>{t("devices.full.ended.ok")}</button
                  >
                </Row>
              {/if}
              <Toggle
                label={t("devices.full.label")}
                hint={t(d.full ? "devices.full.on" : "devices.full.off")}
                checked={!!d.full}
                disabled={busy === `dev-${d.id}`}
                onchange={(full) => act(`dev-${d.id}`, "lan/device", { id: d.id, full })}
              />
            {:else}
              <Row label={t("devices.watch_only.label")} hint={t("devices.watch_only.hint")} off />
            {/if}
          </div>
        {/snippet}
      </Row>
    {/each}
    {#if lan.devices.length > 1}
      <Row label={t("devices.all.label")} hint={t("devices.all.hint")}>
        <Ask
          class="set-btn danger"
          label={t("devices.all.remove")}
          question={t("devices.all.question")}
          danger
          disabled={busy === "forget-all"}
          onyes={() => forget(null)}
        />
      </Row>
    {/if}

    <Row label={t("devices.secure.label")} hint={secureText}>
      <select
        class="set-select"
        aria-label={t("devices.secure.label")}
        value={namesChoice}
        disabled={busy === "names"}
        onchange={(e) => setNames(e.currentTarget)}
      >
        <option value="starglance">{t("devices.secure.starglance")}</option>
        <option value="custom">{t("devices.secure.custom")}</option>
        <option value="off">{t("devices.secure.off")}</option>
      </select>
    </Row>
  {/if}
</Group>

<style>
  .naming {
    margin-bottom: 8px;
  }
  .addr {
    color: var(--accent);
    user-select: all;
  }
  .others {
    display: block;
  }
  /* Room for the longer of its two labels: "Copied" doesn't shrink the button. */
  .copy {
    min-width: 13ch;
  }
  .seen {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .pair {
    display: flex;
    gap: 14px;
    align-items: center;
  }
  .qr {
    width: 132px;
    height: 132px;
    flex: none;
  }
  /* Dark modules on light, in every theme: what cameras read. */
  .qr rect {
    fill: white;
  }
  .qr path {
    fill: black;
  }
  .codebox {
    display: grid;
    gap: 4px;
    justify-items: start;
  }
  .codebox small {
    color: var(--text-3);
    font-size: 0.75rem;
  }
  .code {
    font-size: 1.9rem;
    letter-spacing: 0.12em;
    font-variant-numeric: tabular-nums;
  }
  .lock {
    font-size: 0.7rem;
    letter-spacing: 0.12em;
    color: var(--good);
    border: 1px solid var(--good);
    border-radius: var(--radius-chip);
    padding: 0 6px;
  }
  .set-select {
    max-width: 170px;
  }
  /* A device's own switches, under its row. */
  .sub {
    background: var(--bg-2);
  }
</style>
