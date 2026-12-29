<script lang="ts">
  // Getting Starglance onto the PC you play on, from the hub's page: download it, open it,
  // then "Link this PC" hands the app a one-time starglance:// link (the app registers the
  // scheme when it starts, and asks before linking). Nothing to type or paste. The page
  // watches the account's PCs to say when it worked.
  import { sayOf, type Said } from "../../lib/actions/said";
  import { onDestroy } from "svelte";
  import { api } from "../../lib/api";
  import { DISCORD_URL } from "../../lib/help";
  import { t } from "../../lib/lang/lang.svelte";
  import type { HubMode } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import T from "../T.svelte";

  let { mode, onLinked }: { mode: HubMode; onLinked?: (machine: string) => void } = $props();

  interface Pc {
    id: number;
    machine: string;
  }
  const windows = /Windows/i.test(navigator.userAgent);
  const download = $derived(mode.download_url ?? "https://github.com/bradqui/starglance/releases/latest");
  const setupUrl = location.origin + "/setup";

  let phase = $state<"idle" | "opening" | "waiting" | "linked">("idle");
  let linked = $state("");
  let error = $state.raw<Said | null>(null);
  let copied = $state(false);
  let timer: ReturnType<typeof setInterval> | undefined;
  let hint: ReturnType<typeof setTimeout> | undefined;
  onDestroy(() => {
    clearInterval(timer);
    clearTimeout(hint);
  });

  async function linkPC() {
    error = null;
    phase = "opening";
    try {
      const before = new Set((await api<Pc[]>("GET", "/api/me/agents")).map((p) => p.id));
      const { url, expires_in } = await api<{ url: string; expires_in: number }>("POST", "/api/me/pc-link");
      location.assign(url); // the browser asks to open Starglance
      clearTimeout(hint);
      hint = setTimeout(() => {
        if (phase === "opening") phase = "waiting";
      }, 4000);
      clearInterval(timer);
      const until = Date.now() + expires_in * 1000;
      timer = setInterval(async () => {
        if (Date.now() > until) {
          clearInterval(timer);
          if (phase !== "linked") phase = "idle";
          return;
        }
        try {
          const pc = (await api<Pc[]>("GET", "/api/me/agents")).find((p) => !before.has(p.id));
          if (pc) {
            clearInterval(timer);
            linked = pc.machine;
            phase = "linked";
            onLinked?.(pc.machine);
          }
        } catch {
          /* a blip: try again */
        }
      }, 2000);
    } catch (e) {
      error = sayOf(e);
      phase = "idle";
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(setupUrl);
      copied = true;
      setTimeout(() => (copied = false), 1500);
    } catch {
      /* the address is on screen anyway */
    }
  }
</script>

<Group title={t("setup.title")}>
  {#if phase === "linked"}
    <Row label={t("setup.linked.label", { pc: linked })} hint={t("setup.linked.hint")}>
      <span class="set-dot ok" aria-hidden="true"></span>
    </Row>
  {:else if !windows}
    <Row
      label={t("setup.other.label")}
      hint={t("setup.other.hint")}
      stack
    >
      <div class="set-inline">
        <input class="set-input" type="text" readonly value={setupUrl} aria-label={t("setup.other.address")} />
        <button class="set-btn" onclick={copy}>{copied ? t("setup.other.copied") : t("setup.other.copy")}</button>
      </div>
    </Row>
  {:else}
    <Row label={t("setup.download.label")}>
      {#snippet hint()}<T id="setup.download.hint" />{/snippet}
      <a class="set-btn primary" href={download}>{t("setup.download.button")}</a>
    </Row>
    <Row label={t("setup.open.label")}>
      {#snippet hint()}<T id="setup.open.hint"
          >{#snippet a(words: string)}<a href="https://www.starglance.app/guide/updates#if-smart-app-control-blocks-it" target="_blank" rel="noopener noreferrer"
              >{words}</a
            >{/snippet}</T
        >{/snippet}
    </Row>
    <Row label={t("setup.link.label")}>
      {#snippet hint()}<T id="setup.link.hint" values={{ join: t("link.join") }} />{/snippet}
      <button class="set-btn primary" disabled={phase === "opening"} onclick={linkPC}
        >{phase === "idle" ? t("link.this_pc") : t("setup.link.again")}</button
      >
      {#snippet more()}
        {#if phase === "waiting" || phase === "opening"}
          <!-- The button's own word for trying again, so the two can't drift apart. -->
          <p class="set-alert warn" aria-live="polite"><T id="setup.link.waiting" values={{ again: t("setup.link.again"), host: location.host, settings: t("settings.title"), agent: t("settings.tab.agent"), manual: t("agent.join.manual") }} /></p>
        {/if}
        {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
      {/snippet}
    </Row>
  {/if}
</Group>
{#if phase !== "linked"}
  <p class="set-note">
    <T id="setup.stuck">{#snippet a(words: string)}<a href={DISCORD_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>
  </p>
{/if}
