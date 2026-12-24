<script lang="ts">
  import { sayOf, type Said } from "../../lib/actions/said";
  import { api } from "../../lib/api";
  import { t } from "../../lib/lang/lang.svelte";
  import type { HubMode, Me } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Card from "./Card.svelte";
  import T from "../T.svelte";

  // /link: the browser half of `starglance link <hub>` (another PC). You type the code your
  // PC shows: never a code from the address, so a link someone sends can't link their PC
  // to you with one click.
  let { mode, me }: { mode: HubMode; me: Me } = $props();

  let typed = $state("");
  let info = $state<{ code: string; machine: string; started_at?: number; confirmed: boolean } | null>(null);
  let phase = $state<"typing" | "ready" | "done" | "error">("typing");
  let error = $state.raw<Said | null>(null);
  let busy = $state(false);

  async function check(e: Event) {
    e.preventDefault();
    error = null;
    busy = true;
    try {
      info = await api("GET", `/api/link/${encodeURIComponent(typed.trim())}`);
      phase = info!.confirmed ? "done" : "ready";
    } catch (err) {
      error = sayOf(err);
    } finally {
      busy = false;
    }
  }

  async function confirm() {
    if (!info) return;
    try {
      await api("POST", `/api/link/${encodeURIComponent(info.code)}/confirm`);
      phase = "done";
    } catch (e) {
      error = sayOf(e);
      phase = "error";
    }
  }
  /** "This PC asked 12 s ago." (The numbers go as text, written as they always were.) */
  const asked = (at?: number) => {
    if (!at) return t("linkpc.confirm.asked");
    const s = Math.max(0, Math.round((Date.now() - at) / 1000));
    return s < 60 ? t("linkpc.confirm.asked_seconds", { s: String(s) }) : t("linkpc.confirm.asked_minutes", { m: String(Math.round(s / 60)) });
  };
</script>

<Card title={mode.org} subtitle={t("linkpc.subtitle")} host={mode.host}>
  {#if phase === "error"}
    <h1>{t("linkpc.error.title")}</h1>
    <p class="set-alert" role="alert">{error?.()}</p>
    <div class="actions"><a class="set-btn" href="/">{t("linkpc.go")}</a></div>
  {:else if phase === "done"}
    <div class="intro">
      <h1>{t("linkpc.done.title")}</h1>
      <p><T id="linkpc.done.text" values={{ pc: info?.machine ?? "" }} /></p>
    </div>
    <div class="actions"><a class="set-btn primary" href="/">{t("linkpc.go")}</a></div>
  {:else if phase === "ready" && info}
    <div class="intro">
      <h1><T id="linkpc.confirm.title" values={{ pc: info.machine, name: me.name }} /></h1>
    </div>
    <Group>
      <Row label={info.machine} hint={asked(info.started_at)} />
    </Group>
    <p class="set-alert warn">{t("linkpc.confirm.warning")}</p>
    <div class="actions">
      <button class="set-btn primary" onclick={confirm}>{t("link.this_pc")}</button>
      <a class="set-btn" href="/">{t("linkpc.cancel")}</a>
    </div>
  {:else}
    <div class="intro">
      <h1>{t("linkpc.type.title")}</h1>
      <p><T id="linkpc.type.how" /></p>
      <p class="set-alert warn">{t("linkpc.type.warning")}</p>
    </div>
    <form class="set-page" onsubmit={check}>
      <Group>
        <Row label={t("linkpc.type.label")} stack>
          <input
            class="set-input code"
            bind:value={typed}
            placeholder={t("linkpc.type.placeholder")}
            maxlength="10"
            autocomplete="off"
            required
            aria-label={t("linkpc.type.label")}
          />
          {#snippet more()}{#if error}<p class="set-alert" role="alert">{error()}</p>{/if}{/snippet}
        </Row>
      </Group>
      <div class="actions">
        <button class="set-btn primary" disabled={busy || !typed.trim()}>{t("linkpc.type.next")}</button>
        <a class="set-btn" href="/">{t("linkpc.cancel")}</a>
      </div>
    </form>
  {/if}
</Card>

<style>
  .code {
    color: var(--accent);
    font-family: var(--mono);
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: 0.18em;
    text-align: center;
    padding: 10px;
  }
</style>
