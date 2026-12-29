<script lang="ts">
  // Pods that were entered as items, so Quarry never had them (decision 450.1): whether they're in it
  // already, at the top of Quarry and of the Ledger. Asked once: "Not now" folds it to a line and
  // changes nothing, and it stays folded on this device until there are others to ask about.
  import { t } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import type { Stray } from "../../lib/mining";

  let { strays, writes, busy, onsay }: { strays: Stray[]; writes: boolean; busy: boolean; /** Those in Quarry already, by entry. */ onsay: (there: Record<string, number>) => void } = $props();

  const KEY = "sg.pods_later";
  const read = (): string => {
    try {
      return localStorage.getItem(KEY) ?? "";
    } catch {
      return "";
    }
  };
  const which = $derived(strays.map((x) => `${x.id}:${x.n}`).sort().join(" "));
  const all = $derived(strays.reduce((n, x) => n + x.n, 0));
  let later = $state(read());
  let some = $state(false);
  let typed = $state<Record<string, string>>({});
  const folded = $derived(later === which);
  const there = $derived(Object.fromEntries(strays.map((x) => [x.id, typed[x.id]?.trim() ? Number(typed[x.id]) : 0])));
  const wrong = $derived(strays.some((x) => !(Number.isInteger(there[x.id]) && there[x.id] >= 0 && there[x.id] <= x.n)));
  // Others to ask about, or the same again after an Undo: the question starts over.
  $effect(() => {
    void which;
    some = false;
    typed = {};
  });
  function wait(on: boolean) {
    later = on ? which : "";
    some = false;
    try {
      localStorage.setItem(KEY, later);
    } catch {
      /* it's asked again next time, then */
    }
  }
</script>

{#if strays.length && folded}
  <div class="waits" transition:fold>
    <span class="sub">{t("tools.pods.waiting", { n: all })}</span>
    {#if writes}<button type="button" class="set-btn small" onclick={() => wait(false)}>{t("tools.pods.answer")}</button>{/if}
  </div>
{:else if strays.length}
  <section class="card panel-frame asked" aria-label={t("tools.pods.ask", { n: all })} transition:fold>
    <div class="words">
      <b>{t("tools.pods.ask", { n: all })}</b>
      <p class="sub">{t("tools.pods.why")}</p>
      <ul>
        {#each strays as x (x.id)}
          <li>
            <span>{t("tools.pods.row", { n: String(x.n), name: x.what, is: x.ship ? "ship" : x.place ? "place" : "unsaid", where: x.ship ?? x.place ?? "" })}</span>
            {#if writes && some}
              <label class="set-field"><span>{t("tools.pods.there", { n: String(x.n) })}</span><input class="set-input num" type="number" inputmode="numeric" min="0" max={x.n} placeholder="0" value={typed[x.id] ?? ""} oninput={(e) => (typed = { ...typed, [x.id]: e.currentTarget.value })} /></label>
            {/if}
          </li>
        {/each}
      </ul>
    </div>
    {#if writes && some}
      <div class="acts">
        <button type="button" class="set-btn" onclick={() => (some = false)}>{t("kit.back")}</button>
        <button type="button" class="set-btn primary" disabled={busy || wrong} onclick={() => onsay(there)}>{t("kit.save")}</button>
      </div>
    {:else if writes}
      <div class="acts">
        <button type="button" class="set-btn primary" disabled={busy} onclick={() => onsay({})}>{t("tools.pods.no", { n: all })}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={() => onsay(Object.fromEntries(strays.map((x) => [x.id, x.n])))}>{t("tools.pods.yes", { n: all })}</button>
        {#if all > 1}<button type="button" class="set-btn" disabled={busy} onclick={() => (some = true)}>{t("tools.pods.some")}</button>{/if}
        <button type="button" class="set-btn" onclick={() => wait(true)}>{t("tools.pods.later")}</button>
      </div>
    {/if}
  </section>
{/if}

<style>
  .asked {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px 20px;
    flex: none;
    padding: 10px 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--panel);
    font-size: 0.9rem;
  }
  .words {
    flex: 1 1 320px;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  p {
    margin: 2px 0 0;
  }
  ul {
    display: grid;
    gap: 6px;
    margin: 6px 0 0;
    padding: 0;
    list-style: none;
    font-size: 0.84rem;
  }
  li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
  }
  li .set-input {
    width: 5em;
  }
  .sub {
    color: var(--text-2);
    font-size: 0.8rem;
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .waits {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
    flex: none;
    padding: 0 2px;
  }
</style>
