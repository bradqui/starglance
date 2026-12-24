<script lang="ts">
  // "Link this PC" from a hub's page: the browser handed the app a starglance:// link, the
  // agent asked the hub whose it is, and here the person says yes or no. Nothing is linked
  // before Join. Any website can open such a link, so the hub's address is shown plainly.
  // Built from the settings kit (settings.css, docs/THEMES.md).
  import { sayOf, Told, type Said } from "../lib/actions/said";
  import { dialog, fade } from "../lib/motion";
  import { beside, told } from "../lib/told";
  import type { LinkOffer } from "../lib/types";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";

  let { offer }: { offer: LinkOffer } = $props();

  let telemetry = $state(true);
  // What this PC is called on the hub: the Windows computer name unless you change it here
  // (spec decision 100). Nothing is sent before Join.
  // svelte-ignore state_referenced_locally
  let machine = $state(offer.machine);
  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  let switched = $state(false);
  // Any website can open a link, and a new one replaces the request shown here. Join waits
  // a moment after that, so a click meant for the request before can't land on this one.
  let settled = $state(false);
  $effect(() => {
    void offer.id;
    void offer.hub;
    settled = false;
    const timer = setTimeout(() => (settled = true), 1500);
    return () => clearTimeout(timer);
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
      ? t("link.title.checking")
      : offer.state === "error"
        ? t("link.title.error")
        : offer.state === "done"
          ? offer.org != null
            ? t("link.title.done", { org: offer.org })
            : t("link.title.done_unnamed")
          : // Any website can open a link, and the fleet's name is whatever its hub says:
            // the address is what you're saying yes to (spec decision 100).
            host
            ? t("link.title.ask", { host })
            : t("link.title.ask_unnamed"),
  );

  async function answer(accept: boolean) {
    busy = true;
    error = null;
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
      if (!r.ok) {
        const status = String(r.status);
        throw new Told(told(data, () => t("kit.said.agent", { status })));
      }
      if (data.telemetry_changed) switched = true;
      if (accept) dispatchEvent(new CustomEvent("ft:fleets-changed"));
    } catch (e) {
      error = sayOf(e);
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

<div class="scrim" transition:fade role="presentation" onclick={close}></div>
<div class="dialog panel-frame" role="dialog" aria-modal="true" aria-label={t("link.label")} transition:dialog>
  <header><h2>{title}</h2></header>

  <div class="body set-page">
    {#if offer.state === "checking"}
      <p class="set-note">{host ? t("link.checking", { host }) : t("link.checking_unnamed")}</p>
    {:else if offer.state === "error"}
      <p class="set-alert" role="alert">{beside(offer, "error")?.() ?? offer.error}</p>
    {:else if offer.state === "done"}
      <Group>
        <Row label={t("link.you.label")} hint={t("link.you.hint")}><span class="val">{offer.member}</span></Row>
      </Group>
      {#if switched}
        <p class="set-alert warn"><T id="link.telemetry.switched" values={{ channel: offer.telemetry?.channel ?? "" }} /></p>
      {:else if offer.telemetry}
        <p class="set-alert warn">{t("link.telemetry.still_off", { settings: t("settings.title"), agent: t("settings.tab.agent") })}</p>
      {/if}
    {:else}
      <Group>
        <Row label={t("link.address.label")} hint={t("link.address.hint")}><span class="val host">{host}</span></Row>
        <Row label={t("link.fleet.label")} hint={t("link.fleet.hint")}><span class="val">{offer.org ?? "—"}</span></Row>
        <Row label={t("link.you.label")} hint={t("link.you.hint")}><span class="val">{offer.member}</span></Row>
        <Row label={t("link.pc.label")} hint={t("link.pc.hint")}>
          <input
            class="set-input pc"
            type="text"
            aria-label={t("link.pc.name")}
            maxlength="32"
            autocomplete="off"
            spellcheck="false"
            bind:value={machine}
            disabled={offer.state === "joining"}
          />
        </Row>
      </Group>
      {#if offer.already && offer.already_as && offer.already_as !== offer.member}
        <p class="set-alert warn"><T id="link.already.moves" values={{ was: offer.already_as, member: offer.member ?? "" }} /></p>
      {:else if offer.already}
        <p class="set-alert warn">{t("link.already.again")}</p>
      {/if}
      {#if offer.telemetry}
        <Group>
          <Toggle
            label={t("link.telemetry.label")}
            hint={t("link.telemetry.hint", { channel: offer.telemetry.channel })}
            bind:checked={telemetry}
            disabled={offer.state === "joining"}
          />
        </Group>
      {/if}
      <p class="set-note"><T id="link.note" values={{ link: t("link.this_pc"), cancel: t("link.cancel"), settings: t("settings.title"), agent: t("settings.tab.agent") }} /></p>
    {/if}
  </div>

  {#if offer.state !== "checking"}
    <footer class="foot">
      {#if offer.state === "error"}
        <span class="grow"></span>
        <button class="set-btn" onclick={close}>{t("kit.close")}</button>
      {:else if offer.state === "done"}
        <span class="grow"></span>
        <button class="set-btn" onclick={fleetSettings}>{t("link.share")}</button>
        <button class="set-btn primary" onclick={close}>{t("kit.done")}</button>
      {:else}
        {#if error}<p class="set-alert foot-error" role="alert">{error()}</p>{/if}
        <span class="grow"></span>
        <button class="set-btn" disabled={offer.state === "joining"} onclick={close}>{t("link.cancel")}</button>
        <button class="set-btn primary" disabled={busy || !settled || offer.state === "joining"} onclick={() => answer(true)}
          >{t(offer.state === "joining" ? "link.joining" : "link.join")}</button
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
