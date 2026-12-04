<script lang="ts">
  // Getting Starglance onto the PC you play on, from the hub's page: download it, open it,
  // then "Link this PC" hands the app a one-time starglance:// link (the app registers the
  // scheme when it starts, and asks before linking). Nothing to type or paste. The page
  // watches the account's PCs to say when it worked.
  import { onDestroy } from "svelte";
  import { api } from "../../lib/api";
  import { DISCORD_URL } from "../../lib/help";
  import type { HubMode } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";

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
  let error = $state("");
  let copied = $state(false);
  let timer: ReturnType<typeof setInterval> | undefined;
  let hint: ReturnType<typeof setTimeout> | undefined;
  onDestroy(() => {
    clearInterval(timer);
    clearTimeout(hint);
  });

  async function linkPC() {
    error = "";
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
      error = (e as Error).message;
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

<Group title="Set up this PC">
  {#if phase === "linked"}
    <Row label="{linked} is linked" hint="Starglance sends to the fleet whenever it's running.">
      <span class="set-dot ok" aria-hidden="true"></span>
    </Row>
  {:else if !windows}
    <Row
      label="On the PC you play on"
      hint="Starglance runs on the Windows PC you play Star Citizen on. On that PC, open this page and sign in, then follow the steps."
      stack
    >
      <div class="set-inline">
        <input class="set-input" type="text" readonly value={setupUrl} aria-label="This page's address" />
        <button class="set-btn" onclick={copy}>{copied ? "Copied" : "Copy"}</button>
      </div>
    </Row>
  {:else}
    <Row label="1. Download Starglance">
      {#snippet hint()}One file, <code>starglance.exe</code>. It can stay in Downloads: opening it installs it for you, with a Start menu entry.{/snippet}
      <a class="set-btn primary" href={download}>Download</a>
    </Row>
    <Row label="2. Open it">
      {#snippet hint()}If Windows says it protected your PC, choose <b>More info → Run anyway</b> (Windows warns about a new release until
        enough people have run it). It opens in its own window. If Windows says <b>Smart App Control</b> blocked it, see
        <a href="https://www.starglance.app/guide/updates#if-smart-app-control-blocks-it" target="_blank" rel="noopener noreferrer"
          >what to do</a
        >.{/snippet}
    </Row>
    <Row label="3. Link this PC">
      {#snippet hint()}Your browser asks to open Starglance: allow it, then choose <b>Join</b> in Starglance.{/snippet}
      <button class="set-btn primary" disabled={phase === "opening"} onclick={linkPC}
        >{phase === "idle" ? "Link this PC" : "Try again"}</button
      >
      {#snippet more()}
        {#if phase === "waiting" || phase === "opening"}
          <p class="set-alert warn" aria-live="polite">
            Waiting for Starglance… Nothing happened? Make sure Starglance is open (step 2), then click <b>Try again</b>. Or in
            Starglance, open <b>Settings → Agent</b>, choose <b>Or enter the hub's address</b>, and enter <code>{location.host}</code>.
          </p>
        {/if}
        {#if error}<p class="set-alert" role="alert">{error}</p>{/if}
      {/snippet}
    </Row>
  {/if}
</Group>
{#if phase !== "linked"}
  <p class="set-note">
    Stuck? Ask on the <a href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Starglance Discord</a>.
  </p>
{/if}
