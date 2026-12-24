<script lang="ts">
  import { sayOf, type Said } from "../../lib/actions/said";
  import { api } from "../../lib/api";
  import { DISCORD_URL } from "../../lib/help";
  import { t } from "../../lib/lang/lang.svelte";
  import type { HubMode } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Card from "./Card.svelte";
  import DiscordAsks from "./DiscordAsks.svelte";
  import T from "../T.svelte";

  let { mode }: { mode: HubMode } = $props();
  const next = location.pathname + location.search + location.hash;

  let code = $state("");
  let invite = $state("");
  let devName = $state("");
  let error = $state.raw<Said | null>(null);

  async function useCode(e: Event) {
    e.preventDefault();
    error = null;
    try {
      await api("POST", "/api/signin/code", { code });
      location.reload();
    } catch (err) {
      error = sayOf(err);
    }
  }
  function useInvite(e: Event) {
    e.preventDefault();
    const m = /\/join\/([A-Za-z0-9_-]+)/.exec(invite.trim());
    const c = m ? m[1] : invite.trim();
    if (c) location.href = `/join/${encodeURIComponent(c)}`;
  }
</script>

<Card title={mode.org} subtitle="Starglance" host={mode.host}>
  {#if mode.setup}
    <p class="set-alert warn"><T id="signin.setup" /></p>
  {/if}

  <div class="intro">
    {#if mode.discord_join}
      <h1>{t("signin.join.title", { org: mode.org })}</h1>
      <p>{t("signin.join.text", { org: mode.org })}</p>
    {:else}
      <h1>{t("signin.title")}</h1>
    {/if}
  </div>

  {#if mode.discord}
    <a class="discord" href="/auth/discord?next={encodeURIComponent(next)}">{t("signin.discord.button")}</a>
    <DiscordAsks org={mode.org} instead={t("signin.discord.instead")} />
  {/if}

  <Group title={t("signin.invite.title")}>
    <Row label={t("signin.invite.label")} hint={mode.discord_join ? undefined : t("signin.invite.hint")} stack>
      <form class="set-inline" onsubmit={useInvite}>
        <input class="set-input" bind:value={invite} placeholder={t("signin.invite.placeholder")} required aria-label={t("signin.invite.label")} />
        <button class="set-btn">{t("signin.invite.open")}</button>
      </form>
    </Row>
  </Group>

  <Group title={t("signin.code.title")}>
    <Row label={t("signin.code.label")} stack>
      <!-- (The menu's own word for the account, so the two can't drift apart.) -->
      {#snippet hint()}<T id="signin.code.hint" values={{ account: t("fleet.bar.menu.account"), code: t("account.code.title") }} />{/snippet}
      <form class="set-inline" onsubmit={useCode}>
        <input
          class="set-input"
          bind:value={code}
          placeholder={t("signin.code.placeholder")}
          maxlength="10"
          autocomplete="one-time-code"
          required
          aria-label={t("signin.code.label")}
        />
        <button class="set-btn">{t("signin.submit")}</button>
      </form>
      {#snippet more()}{#if error}<p class="set-alert" role="alert">{error()}</p>{/if}{/snippet}
    </Row>
  </Group>

  <Group title={t("signin.pc.title")}>
    <Row label={t("signin.pc.label")}>
      <!-- (The view's and the menu item's own words.) -->
      {#snippet hint()}<T id="signin.pc.hint" values={{ fleet: t("view.fleet.name"), hub: t("fleet.bar.menu.hub") }} />{/snippet}
    </Row>
  </Group>

  {#if mode.dev_login}
    <Group title={t("signin.dev.title")}>
      <Row label={t("signin.dev.label")} hint={t("signin.dev.hint")} stack>
        <form class="set-inline" method="get" action="/auth/dev">
          <input type="hidden" name="next" value={next} />
          <input class="set-input" name="name" placeholder={t("signin.dev.placeholder")} bind:value={devName} required maxlength="32" aria-label={t("signin.dev.label")} />
          <button class="set-btn" type="submit">{t("signin.submit")}</button>
        </form>
      </Row>
    </Group>
  {/if}

  <p class="set-note">
    <T id="signin.stuck">{#snippet a(words: string)}<a href={DISCORD_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>
  </p>
</Card>
