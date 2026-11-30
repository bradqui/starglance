<script lang="ts">
  import { api } from "../../lib/api";
  import type { HubMode, Me } from "../../lib/types";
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
    <p class="error">{error}</p>
    <p><a href="/">Go to the fleet</a></p>
  {:else if phase === "done"}
    <h1>Linked</h1>
    <p><b>{info?.machine}</b> now sends your telemetry to the fleet. The agent picks it up in a few seconds; you can close this tab.</p>
    <p><a href="/">Go to the fleet</a></p>
  {:else if phase === "ready" && info}
    <h1>Link <b>{info.machine}</b> to {me.name}?</h1>
    <p>Asked {ago(info.started_at)} by a PC named <b>{info.machine}</b>.</p>
    <p>Only link a PC you're sitting at: a linked PC sends data as you, and can open the fleet page as you.</p>
    <div class="row">
      <button class="btn primary" onclick={confirm}>Link this PC</button>
      <a class="btn" href="/">Cancel</a>
    </div>
  {:else}
    <h1>Link a PC</h1>
    <p>Type the code Starglance shows on the PC you're linking (it ran <code>starglance link</code>).</p>
    <form onsubmit={check}>
      <input class="code" bind:value={typed} placeholder="ABCD-1234" maxlength="10" autocomplete="off" required aria-label="The code your PC shows" />
      {#if error}<p class="error">{error}</p>{/if}
      <div class="row">
        <button class="btn primary" disabled={busy || !typed.trim()}>Next</button>
        <a class="btn" href="/">Cancel</a>
      </div>
    </form>
  {/if}
</Card>

<style>
  .code {
    width: 100%;
    color: var(--accent);
    font-family: var(--mono);
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: 0.18em;
    text-align: center;
    padding: 10px;
    margin: 4px 0 10px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--accent);
  }
  a.btn {
    display: inline-grid;
    place-items: center;
    text-decoration: none;
    color: var(--text-2);
  }
</style>
