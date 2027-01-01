<script lang="ts">
  // How many of you did some contracts, whose reputation is split evenly then (decision 529.1).
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { parsePeople } from "../../../lib/reputation";

  let { ids, was = null, last = null, hint = "", onclose }: { ids: string[]; /** As it was said. */ was?: number | null; /** What's filled in to begin with. */ last?: number | null; hint?: string; /** There's something to close. */ onclose?: () => void } = $props();

  let typing = $state<string | null>(null);
  const shown = $derived(typing ?? String(was ?? last ?? ""));
  const people = $derived(parsePeople(shown));
  const ready = $derived(!Number.isNaN(people) && people !== was);
  const id = $props.id();

  async function save(e: SubmitEvent) {
    e.preventDefault();
    if (!ready || cargo.busy) return;
    if ((await changeCargo({ action: "shared", ids, people })) === undefined) return;
    typing = null;
    onclose?.();
  }
</script>

<form onsubmit={save}>
  <label for="{id}-n">{t("ledger.reputation.shared.people")}</label>
  <input id="{id}-n" class="set-input num" inputmode="numeric" maxlength="3" autocomplete="off" value={shown} oninput={(e) => (typing = e.currentTarget.value)} />
  <button class="set-btn primary" disabled={!ready || cargo.busy}>{t("kit.save")}</button>
  {#if onclose}<button type="button" class="set-btn" onclick={onclose}>{t("kit.cancel")}</button>{/if}
</form>
{#if hint}<p class="sub">{hint}</p>{/if}

<style>
  form {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin: 8px 0 4px;
    font-size: 0.86rem;
  }
  input {
    width: 4.2em;
  }
  p {
    margin: 4px 0;
    font-size: 0.8rem;
  }
</style>
