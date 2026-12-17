<script lang="ts">
  // "Link this PC" from a hub's page: the browser handed the app a starglance:// link, the
  // agent asked the hub whose it is, and here the person says yes or no. Nothing is linked
  // before Join. Any website can open such a link, so the hub's address is shown plainly.
  // Built from the settings kit (settings.css, docs/THEMES.md).
  import { fly } from "svelte/transition";
  import type { LinkOffer } from "../lib/types";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";

  let { offer }: { offer: LinkOffer } = $props();

  let telemetry = $state(true);
  // What this PC is called on the hub: the Windows computer name unless you change it here
  // (spec decision 100). Nothing is sent before Join.
  // svelte-ignore state_referenced_locally
  let machine = $state(offer.machine);
  let busy = $state(false);
  let error = $state("");
  let switched = $state(false);
  // Any website can open a link, and a new one replaces the request shown here. Join waits
  // a moment after that, so a click meant for the request before can't land on this one.
  let settled = $state(false);
  $effect(() => {
    void offer.id;
    void offer.hub;
    settled = false;
    const t = setTimeout(() => (settled = true), 1500);
    return () => clearTimeout(t);
  });

  const host = $derived.by(() => {
    try {
      return offer.hub ? new URL(offer.hub).host : "";
    } catch {
      return offer.hub ?? "";
    }
  });
  const title = $derived(
    offer.state === "checking"
      ? "Checking the link…"
      : offer.state === "error"
        ? "Can't use this link"
        : offer.state === "done"
          ? `You're in ${offer.org ?? "the fleet"}`
          : // Any website can open a link, and the fleet's name is whatever its hub says:
            // the address is what you're saying yes to (spec decision 100).
            `Join the fleet at ${host || "this address"}?`,
  );

  async function answer(accept: boolean) {
    busy = true;
    error = "";
    try {
      const r = await fetch("/api/agent/offer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id: offer.id,
          accept,
          telemetry: accept && telemetry && !!offer.telemetry,
          machine: accept ? machine.trim() : undefined,
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
      if (data.telemetry_changed) switched = true;
      if (accept) dispatchEvent(new CustomEvent("ft:fleets-changed"));
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  function close() {
    if (offer.state !== "joining") void answer(false);
  }
  function fleetSettings() {
    close();
    dispatchEvent(new CustomEvent("ft:settings", { detail: "agent" }));
  }
</script>

<div class="scrim" role="presentation" onclick={close}></div>
<div class="dialog panel-frame" role="dialog" aria-modal="true" aria-label="Join a fleet" transition:fly={{ y: 12, duration: 180 }}>
  <header><h2>{title}</h2></header>

  <div class="body set-page">
    {#if offer.state === "checking"}
      <p class="set-note">Asking {host || "the hub"} whose link this is…</p>
    {:else if offer.state === "error"}
      <p class="set-alert" role="alert">{offer.error}</p>
    {:else if offer.state === "done"}
      <Group>
        <Row label="You" hint="Who this PC sends as"><span class="val">{offer.member}</span></Row>
      </Group>
      {#if switched}
        <p class="set-alert warn">
          The game's telemetry is on for {offer.telemetry?.channel}. If Star Citizen is running, <b>restart it</b>, because it only reads the
          setting when it starts.
        </p>
      {:else if offer.telemetry}
        <p class="set-alert warn">The game's telemetry is still off. You can switch it on under Settings → Agent.</p>
      {/if}
    {:else}
      <Group>
        <Row label="Address" hint="Make sure this is the hub you meant."><span class="val host">{host}</span></Row>
        <Row label="Fleet" hint="What this hub calls itself"><span class="val">{offer.org ?? "—"}</span></Row>
        <Row label="You" hint="Who this PC sends as"><span class="val">{offer.member}</span></Row>
        <Row label="This PC" hint="Its name on the hub, which you can change">
          <input
            class="set-input pc"
            type="text"
            aria-label="This PC's name on the hub"
            maxlength="32"
            autocomplete="off"
            spellcheck="false"
            bind:value={machine}
            disabled={offer.state === "joining"}
          />
        </Row>
      </Group>
      {#if offer.already && offer.already_as && offer.already_as !== offer.member}
        <p class="set-alert warn">This PC is already in this fleet as <b>{offer.already_as}</b>. Joining moves it to <b>{offer.member}</b>, and switches off Actions from this fleet's page until you switch them on again.</p>
      {:else if offer.already}
        <p class="set-alert warn">This PC is already in this fleet. Joining again gives it a new key.</p>
      {/if}
      {#if offer.telemetry}
        <Group>
          <Toggle
            label="Switch on the game's telemetry"
            hint="Starglance needs this to read the game. It changes one line in user.cfg for {offer.telemetry.channel}, and switching it off puts the file back."
            bind:checked={telemetry}
            disabled={offer.state === "joining"}
          />
        </Group>
      {/if}
      <p class="set-note">
        Whoever runs this hub can see what you share. Everything is shared at first, and you can change that under <b>Settings → Agent</b>.
        If you didn't click <b>Link this PC</b> on a page you trust, choose Cancel.
      </p>
    {/if}
  </div>

  {#if offer.state !== "checking"}
    <footer class="foot">
      {#if offer.state === "error"}
        <span class="grow"></span>
        <button class="set-btn" onclick={close}>Close</button>
      {:else if offer.state === "done"}
        <span class="grow"></span>
        <button class="set-btn" onclick={fleetSettings}>What I share…</button>
        <button class="set-btn primary" onclick={close}>Done</button>
      {:else}
        {#if error}<p class="set-alert foot-error" role="alert">{error}</p>{/if}
        <span class="grow"></span>
        <button class="set-btn" disabled={offer.state === "joining"} onclick={close}>Cancel</button>
        <button class="set-btn primary" disabled={busy || !settled || offer.state === "joining"} onclick={() => answer(true)}
          >{offer.state === "joining" ? "Joining…" : "Join"}</button
        >
      {/if}
    </footer>
  {/if}
</div>

<style>
  /* Above the settings drawer: an offer can arrive while that's open. */
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 40;
    background: var(--scrim);
  }
  .dialog {
    position: fixed;
    z-index: 41;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(460px, calc(calc(100vw / var(--z, 1)) - 24px));
    max-height: calc(calc(100vh / var(--z, 1)) - 24px);
    box-sizing: border-box;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr) auto;
    background: var(--panel-2);
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    /* Holo's panels are see-through; a pop-up over the dashboard can't be. */
    --holo-fill: var(--bg);
  }
  header {
    padding: 12px 16px 8px;
    border-bottom: 1px solid var(--line);
  }
  h2 {
    margin: 0;
    font-size: 1.05rem;
  }
  .body {
    overflow-y: auto;
    padding: 14px 16px 16px;
    gap: 14px;
  }
  .val {
    max-width: 24ch;
    font-size: 0.86rem;
    font-weight: 600;
    text-align: right;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  .host {
    font-family: var(--mono);
    font-size: 0.82rem;
  }
  /* The PC's name: a field as wide as a name gets (32 characters), never the row. */
  .pc {
    width: 24ch;
    max-width: 100%;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 10px 16px;
    border-top: 1px solid var(--line);
  }
  .grow {
    flex: 1;
  }
  .foot-error {
    flex: 1 1 100%;
  }
</style>
