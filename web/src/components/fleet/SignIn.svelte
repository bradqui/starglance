<script lang="ts">
  import { api } from "../../lib/api";
  import { DISCORD_URL } from "../../lib/help";
  import type { HubMode } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Card from "./Card.svelte";
  import DiscordAsks from "./DiscordAsks.svelte";

  let { mode }: { mode: HubMode } = $props();
  const next = location.pathname + location.search + location.hash;

  let code = $state("");
  let invite = $state("");
  let devName = $state("");
  let error = $state("");

  async function useCode(e: Event) {
    e.preventDefault();
    error = "";
    try {
      await api("POST", "/api/signin/code", { code });
      location.reload();
    } catch (err) {
      error = (err as Error).message;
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
    <p class="set-alert warn">
      This hub has no admin yet. Its setup link is in the hub's log (for Docker: <code>docker compose logs hub</code>).
    </p>
  {/if}

  <div class="intro">
    {#if mode.discord_join}
      <h1>Join {mode.org}</h1>
      <p>In the {mode.org} Discord? Sign in with Discord to join the fleet (or to sign back in). Next, this page helps you set up Starglance on your PC.</p>
    {:else}
      <h1>Sign in to see the fleet</h1>
    {/if}
  </div>

  {#if mode.discord}
    <a class="discord" href="/auth/discord?next={encodeURIComponent(next)}">Sign in with Discord</a>
    <DiscordAsks org={mode.org} instead="Rather not? An invite link joins without Discord." />
  {/if}

  <Group title="I have an invite">
    <Row label="Invite link" hint={mode.discord_join ? undefined : "New here? Ask your org's admins for one."} stack>
      <form class="set-inline" onsubmit={useInvite}>
        <input class="set-input" bind:value={invite} placeholder="Paste the invite link" required aria-label="Invite link" />
        <button class="set-btn">Open</button>
      </form>
    </Row>
  </Group>

  <Group title="I have a code">
    <Row label="Your code" stack>
      {#snippet hint()}From <b>Your account → Sign in on another device</b>, on a device that's signed in.{/snippet}
      <form class="set-inline" onsubmit={useCode}>
        <input
          class="set-input"
          bind:value={code}
          placeholder="ABCD-1234"
          maxlength="10"
          autocomplete="one-time-code"
          required
          aria-label="Your code"
        />
        <button class="set-btn">Sign in</button>
      </form>
      {#snippet more()}{#if error}<p class="set-alert" role="alert">{error}</p>{/if}{/snippet}
    </Row>
  </Group>

  <Group title="From your gaming PC">
    <Row label="Already linked?">
      {#snippet hint()}In Starglance, open <b>Fleet</b>, then <b>Open on the hub</b> in your name's menu.{/snippet}
    </Row>
  </Group>

  {#if mode.dev_login}
    <Group title="Test sign-in (local hub only)">
      <Row label="Name" hint="Any name: this hub lets anyone in, for testing." stack>
        <form class="set-inline" method="get" action="/auth/dev">
          <input type="hidden" name="next" value={next} />
          <input class="set-input" name="name" placeholder="Any name" bind:value={devName} required maxlength="32" aria-label="Name" />
          <button class="set-btn" type="submit">Sign in</button>
        </form>
      </Row>
    </Group>
  {/if}

  <p class="set-note">
    Stuck? Your org's admins can help, or ask on the <a href={DISCORD_URL} target="_blank" rel="noopener noreferrer"
      >Starglance Discord</a
    >.
  </p>
</Card>
