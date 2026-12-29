<script lang="ts">
  // A ship you have, added without leaving Spacedock (decision 413.1): the Ledger's own picker and its own
  // change, so it's the same ship as one added there. The one that's open is offered first.
  import { onMount } from "svelte";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import PickShips from "../cargo/PickShips.svelte";

  let { open, have, models, back, onadded, onclose }: { /** The ship on show. */ open: { cls: string; name: string } | null; /** How many of it are yours. */ have: number; /** How many ships the game's files know. */ models: number; back: boolean; /** What was added, and the thing when it's one ship. */ onadded: (ships: string[], id: string | null) => void; onclose: () => void } = $props();

  let first = $state<HTMLButtonElement>();
  onMount(() => first?.focus());
  async function add(cls: string) {
    const id = await changeCargo({ action: "own", ships: [cls] });
    if (id !== undefined) onadded([cls], id);
  }
</script>

<section class="card panel-frame side" aria-label={t("spacedock.add.button")}>
  <div><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
  <h2 class="title">{t("spacedock.add.button")}</h2>
  {#if open}
    {@const ship = open}
    <div class="field">
      <button bind:this={first} type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => void add(ship.cls)}>{t(have ? "spacedock.add.another" : "spacedock.add.this", { ship: ship.name })}</button>
      {#if have}<p class="note">{t("ledger.ships.have", { n: String(have) })}</p>{/if}
    </div>
  {/if}
  <PickShips {models} focused={!open} label={open ? t("spacedock.add.others") : undefined} onadded={(id, ships) => onadded(ships, id)} />
</section>

<style>
  section > :global(*) {
    width: 100%;
    max-width: 480px;
  }
  .field .set-btn {
    justify-content: center;
    white-space: normal;
    overflow-wrap: anywhere;
  }
</style>
