<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "../../lib/api";
  import type { HubMode } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Card from "./Card.svelte";
  import DiscordAsks from "./DiscordAsks.svelte";

  // /join/<code>: an invite. Join here (with Discord, or a name), then the page walks you
  // through getting Starglance onto your PC (Welcome.svelte). The app also takes the
  // invite link itself (Settings -> Agent, or `starglance link <link>`).
  let { mode, code }: { mode: HubMode; code: string } = $props();

  let info = $state<{ org: string; role: string } | null>(null);
  let phase = $state<"loading" | "ready" | "error">("loading");
  let error = $state("");
  let name = $state("");
  let busy = $state(false);

  onMount(async () => {
    try {
      info = await api("GET", `/api/invite/${encodeURIComponent(code)}`);
      phase = "ready";
    } catch (e) {
      error = (e as Error).message;
      phase = "error";
    }
  });

  async function join(e: Event) {
    e.preventDefault();
    error = "";
    busy = true;
    try {
      await api("POST", "/api/join", { code, name });
      location.href = "/"; // signed in: the setup steps come next
    } catch (err) {
      error = (err as Error).message;
      busy = false;
    }
  }
</script>

<Card title={info?.org ?? mode.org} subtitle="Starglance" host={mode.host}>
  {#if mode.me}
    <div class="intro">
      <h1>You're already a member</h1>
      <p>You're signed in as <b>{mode.me.name}</b>.</p>
    </div>
    <div class="actions">
      <a class="set-btn primary" href="/">Go to the fleet</a>
      <a class="set-btn" href="/setup">Set up a PC</a>
    </div>
  {:else if phase === "loading"}
    <p>Checking the invite…</p>
  {:else if phase === "error"}
    <h1>Can't use this invite</h1>
    <p class="set-alert" role="alert">{error}</p>
    <p>Ask whoever sent it for a new one.</p>
  {:else if info}
    <div class="intro">
      <h1>Join {info.org}{info.role !== "member" ? ` as ${info.role}` : ""}</h1>
      <p>See who's flying what, where, live, and share your own ship and status with the fleet.</p>
    </div>
    {#if mode.discord}
      <a class="discord" href="/auth/discord?mode=join&invite={encodeURIComponent(code)}&next=/">Join with Discord</a>
      <DiscordAsks org={info.org} instead="Rather not? Pick a name below: it joins without Discord." />
    {/if}
    <Group title={mode.discord ? "Or pick a name" : "Pick a name"}>
      <Row label="Your name in the fleet" hint="Your in-game handle is a good choice." stack>
        <form class="set-inline" onsubmit={join}>
          <input class="set-input" bind:value={name} placeholder="Your handle" maxlength="32" required aria-label="Your name in the fleet" />
          <button class="set-btn primary" disabled={busy}>Join</button>
        </form>
        {#snippet more()}{#if error}<p class="set-alert" role="alert">{error}</p>{/if}{/snippet}
      </Row>
    </Group>
    <p class="next">Next, this page helps you set up Starglance on your PC: download it, then one click to link it.</p>
  {/if}
</Card>

<style>
  .next {
    font-size: 0.8rem;
  }
</style>
