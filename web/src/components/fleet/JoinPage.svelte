<script lang="ts">
  import { sayOf, type Said } from "../../lib/actions/said";
  import { onMount } from "svelte";
  import { api } from "../../lib/api";
  import { t } from "../../lib/lang/lang.svelte";
  import type { HubMode } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Card from "./Card.svelte";
  import DiscordAsks from "./DiscordAsks.svelte";
  import T from "../T.svelte";

  // /join/<code>: an invite. Join here (with Discord, or a name), then the page walks you
  // through getting Starglance onto your PC (Welcome.svelte). The app also takes the
  // invite link itself (Settings -> Agent, or `starglance link <link>`).
  let { mode, code }: { mode: HubMode; code: string } = $props();

  let info = $state<{ org: string; role: string } | null>(null);
  let phase = $state<"loading" | "ready" | "error">("loading");
  let error = $state.raw<Said | null>(null);
  let name = $state("");
  let busy = $state(false);

  onMount(async () => {
    try {
      info = await api("GET", `/api/invite/${encodeURIComponent(code)}`);
      phase = "ready";
    } catch (e) {
      error = sayOf(e);
      phase = "error";
    }
  });

  async function join(e: Event) {
    e.preventDefault();
    error = null;
    busy = true;
    try {
      await api("POST", "/api/join", { code, name });
      location.href = "/"; // signed in: the setup steps come next
    } catch (err) {
      error = sayOf(err);
      busy = false;
    }
  }
</script>

<Card title={info?.org ?? mode.org} subtitle="Starglance" host={mode.host}>
  {#if mode.me}
    <div class="intro">
      <h1>{t("join.already.title")}</h1>
      <p><T id="join.already.as" values={{ name: mode.me.name }} /></p>
    </div>
    <div class="actions">
      <a class="set-btn primary" href="/">{t("join.already.go")}</a>
      <a class="set-btn" href="/setup">{t("join.already.setup")}</a>
    </div>
  {:else if phase === "loading"}
    <p>{t("join.checking")}</p>
  {:else if phase === "error"}
    <h1>{t("join.error.title")}</h1>
    <p class="set-alert" role="alert">{error?.()}</p>
    <p>{t("join.error.hint")}</p>
  {:else if info}
    <div class="intro">
      <h1>{t("join.title", { org: info.org, role: info.role })}</h1>
      <p>{t("join.about")}</p>
    </div>
    {#if mode.discord}
      <a class="discord" href="/auth/discord?mode=join&invite={encodeURIComponent(code)}&next=/">{t("join.discord.button")}</a>
      <DiscordAsks org={info.org} instead={t("join.discord.instead")} />
    {/if}
    <Group title={mode.discord ? t("join.name.title_or") : t("join.name.title")}>
      <Row label={t("join.name.label")} hint={t("join.name.hint")} stack>
        <form class="set-inline" onsubmit={join}>
          <input class="set-input" bind:value={name} placeholder={t("join.name.placeholder")} maxlength="32" required aria-label={t("join.name.label")} />
          <button class="set-btn primary" disabled={busy}>{t("join.name.button")}</button>
        </form>
        {#snippet more()}{#if error}<p class="set-alert" role="alert">{error()}</p>{/if}{/snippet}
      </Row>
    </Group>
    <p class="next">{t("join.next")}</p>
  {/if}
</Card>

<style>
  .next {
    font-size: 0.8rem;
  }
</style>
