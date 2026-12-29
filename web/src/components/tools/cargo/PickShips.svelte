<script lang="ts">
  // Ships that are yours, picked from every ship the player's own game files know (decision
  // 377.2): several at once, two of one model too. The search stays where it was as they're picked.
  import { onMount } from "svelte";
  import { askShips, findShips, type Model } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";

  let { models, label, focused = true, onadded, ontype }: { models: number; label?: string; /** Its field is the first thing here to use. */ focused?: boolean; /** The thing, when it's one ship; and the class of each. */ onadded: (id: string | null, ships: string[]) => void; /** To type a name the files don't have, where that can be done. */ ontype?: () => void } = $props();

  const MOST = 60; // as the agent takes at once
  const SHOWN = 8;
  let all = $state.raw<Model[]>([]);
  let q = $state("");
  let picked = $state<Record<string, number>>({});
  let failed = $state(false);

  // Asked again when the files are read anew.
  $effect(() => {
    void models;
    let left = false;
    askShips().then(
      (s) => !left && ((all = s), (failed = false)),
      () => !left && (failed = true),
    );
    return () => (left = true);
  });
  let field: HTMLInputElement;
  onMount(() => {
    if (focused) field.focus();
  });

  const found = $derived(findShips(all, q));
  const chosen = $derived(all.filter((m) => picked[m.cls]));
  const many = $derived(chosen.reduce((n, m) => n + picked[m.cls], 0));
  function set(m: Model, n: number) {
    if (n > 0) picked[m.cls] = n;
    else delete picked[m.cls];
  }
  async function add() {
    if (!many || many > MOST || cargo.busy) return;
    const ships = chosen.flatMap((m) => Array<string>(picked[m.cls]).fill(m.cls));
    const id = await changeCargo({ action: "own", ships });
    if (id !== undefined) onadded(id, ships);
  }
</script>

<form
  onsubmit={(e) => {
    e.preventDefault();
    void add();
  }}
>
  <label class="set-field">
    <span>{label ?? t("ledger.ships.which")}</span>
    <input bind:this={field} class="set-input" type="search" maxlength="80" autocomplete="off" spellcheck="false" placeholder={t("ledger.ships.find")} bind:value={q} onkeydown={(e) => e.key === "Enter" && e.preventDefault()} />
  </label>
  <div class="ships" role="group" aria-label={t("ledger.where.ships")}>
    {#each found.slice(0, SHOWN) as m (m.cls)}
      <button type="button" class="ship" aria-pressed={!!picked[m.cls]} disabled={many >= MOST && !picked[m.cls]} onclick={() => set(m, picked[m.cls] ? 0 : 1)}>
        <span class="name">{m.name}{#if m.have}<span class="sub">{t("ledger.ships.have", { n: String(m.have) })}</span>{/if}</span>
        <span class="mark" aria-hidden="true">{picked[m.cls] ? "✓" : "+"}</span>
      </button>
    {:else}
      <p class="sub">{failed ? t("ledger.ships.failed") : all.length ? t("ledger.ships.none") : t("ledger.ships.reading")}</p>
    {/each}
    {#if found.length > SHOWN}<p class="sub">{t("ledger.ships.more", { n: found.length - SHOWN })}</p>{/if}
  </div>
  {#if chosen.length}
    <div class="picked" role="group" aria-label={t("ledger.ships.picked")}>
      {#each chosen as m (m.cls)}
        <div class="one">
          <span class="name">{m.name}</span>
          <span class="count" role="group" aria-label={t("ledger.ships.count", { ship: m.name })}>
            <button type="button" class="set-btn small" aria-label={t("req.amount.fewer")} onclick={() => set(m, picked[m.cls] - 1)}>−</button>
            <span class="num" aria-live="polite">{picked[m.cls]}</span>
            <button type="button" class="set-btn small" aria-label={t("req.amount.more")} disabled={many >= MOST} onclick={() => set(m, picked[m.cls] + 1)}>+</button>
          </span>
        </div>
      {/each}
    </div>
  {/if}
  <button type="submit" class="set-btn primary" disabled={cargo.busy || !many}>{many > 1 ? t("ledger.ships.add", { n: many }) : t("ledger.add.button")}</button>
  {#if ontype}<button type="button" class="other" onclick={ontype}>{t("ledger.ships.type")}</button>{/if}
</form>

<style>
  form {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  form > .set-btn {
    justify-content: center;
  }
  .ships,
  .picked {
    display: flex;
    flex-direction: column;
  }
  .picked {
    gap: 4px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
  }
  .ship,
  .one {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    padding: 6px 8px;
    font-size: 0.86rem;
  }
  .ship {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    min-height: 34px;
    padding: 5px 8px;
    border-radius: var(--radius-sm);
    font-size: 0.86rem;
    cursor: pointer;
  }
  .ship[aria-pressed="true"] {
    color: var(--accent);
  }
  .ship:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .ship:focus-visible,
  .other:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .name {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 8px;
    overflow-wrap: anywhere;
  }
  .name .sub {
    font-weight: 400;
  }
  .mark {
    width: 1.2em;
    text-align: center;
  }
  .count {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .count .num {
    min-width: 1.6em;
    text-align: center;
  }
  .count button {
    min-width: 30px;
    justify-content: center;
  }
  .other {
    all: unset;
    align-self: center;
    padding: 4px 8px;
    color: var(--text-3);
    font-size: 0.82rem;
    cursor: pointer;
  }
  p {
    margin: 0;
    padding: 5px 8px;
  }
  @media (hover: hover) {
    .ship:not(:disabled):hover {
      background: var(--panel-2);
    }
    .other:hover {
      color: var(--accent);
    }
  }
  @media (pointer: coarse) {
    .ship,
    .other {
      min-height: 44px;
    }
    .other {
      display: inline-flex;
      align-items: center;
    }
  }
</style>
