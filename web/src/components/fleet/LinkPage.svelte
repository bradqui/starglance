<script lang="ts">
  import { api } from "../../lib/api";
  import type { HubMode, Me } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Card from "./Card.svelte";

  // /link: the browser half of `starglance link <hub>` (another PC). You type the code your
  // PC shows: never a code from the address, so a link someone sends can't link their PC
  // to you with one click.
  let { mode, me }: { mode: HubMode; me: Me } = $props();

  let typed = $state("");
  let info = $state<{ code: string; machine: string; started_at?: number; confirmed: boolean } | null>(null);
  let phase = $state<"typing" | "ready" | "done" | "error">("typing");
  let error = $state("");
  let busy = $state(false);

  async function check(e: Event) {
    e.preventDefault();
    error = "";
    busy = true;
    try {
      info = await api("GET", `/api/link/${encodeURIComponent(typed.trim())}`);
      phase = info!.confirmed ? "done" : "ready";
    } catch (err) {
      error = (err as Error).message;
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
      error = (e as Error).message;
      phase = "error";
    }
  }
  const ago = (t?: number) => {
    if (!t) return "";
    const s = Math.max(0, Math.round((Date.now() - t) / 1000));
    return s < 60 ? `${s} s ago` : `${Math.round(s / 60)} min ago`;
  };
</script>

<Card title={mode.org} subtitle="Link a PC" host={mode.host}>
  {#if phase === "error"}
    <h1>Can't link</h1>
    <p class="set-alert" role="alert">{error}</p>
    <div class="actions"><a class="set-btn" href="/">Go to the fleet</a></div>
  {:else if phase === "done"}
    <div class="intro">
      <h1>Linked</h1>
      <p><b>{info?.machine}</b> now sends your telemetry to the fleet. Starglance picks it up in a few seconds, so you can close this tab.</p>
    </div>
    <div class="actions"><a class="set-btn primary" href="/">Go to the fleet</a></div>
  {:else if phase === "ready" && info}
    <div class="intro">
      <h1>Link <b>{info.machine}</b> to {me.name}?</h1>
    </div>
    <Group>
      <Row label={info.machine} hint={info.started_at ? `This PC asked ${ago(info.started_at)}.` : "This is the PC that asked."} />
    </Group>
    <p class="set-alert warn">Only link a PC you're sitting at, because a linked PC sends data as you and can open the fleet page as you.</p>
    <div class="actions">
      <button class="set-btn primary" onclick={confirm}>Link this PC</button>
      <a class="set-btn" href="/">Cancel</a>
    </div>
  {:else}
    <div class="intro">
      <h1>Link a PC</h1>
      <p>Type the code Starglance shows on the PC you're linking, after you run <code>starglance link</code> there.</p>
      <p class="set-alert warn">Only type a code you see on your own PC. A code someone sent you would link their PC as you.</p>
    </div>
    <form class="set-page" onsubmit={check}>
      <Group>
        <Row label="The code your PC shows" stack>
          <input
            class="set-input code"
            bind:value={typed}
            placeholder="ABCD-1234"
            maxlength="10"
            autocomplete="off"
            required
            aria-label="The code your PC shows"
          />
          {#snippet more()}{#if error}<p class="set-alert" role="alert">{error}</p>{/if}{/snippet}
        </Row>
      </Group>
      <div class="actions">
        <button class="set-btn primary" disabled={busy || !typed.trim()}>Next</button>
        <a class="set-btn" href="/">Cancel</a>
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
