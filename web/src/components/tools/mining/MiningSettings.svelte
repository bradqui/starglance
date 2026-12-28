<script module lang="ts">
  type Tab = "rates" | "sold" | "shots" | "history";
  /** The section open last, so checking the same thing twice doesn't start over. */
  let last = $state<Tab>("rates");
</script>

<script lang="ts">
  // Mining's settings (decision 293.4), from the button in the page's Now card: your rates,
  // the screenshots Capture Cargo left, and the history of sessions. What you look at now and
  // then, kept off the page you mine beside. Each change is saved as it's made.
  import type { Snippet } from "svelte";
  import { addUp, miningCall, rateOf, sameOre, spelled, type MiningState } from "../../../lib/mining";
  import { slides } from "../../../lib/motion";
  import type { Materials } from "../../../lib/tools.svelte";
  import Dialog from "../../fleet/Dialog.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Group from "../../settings/Group.svelte";
  import Row from "../../settings/Row.svelte";
  import Toggle from "../../settings/Toggle.svelte";
  import Sales from "../Sales.svelte";
  import type { SalesPart } from "../../../lib/sales";

  let {
    m,
    mats,
    now,
    writes,
    history,
    onClose,
  }: {
    m: MiningState;
    /** Ore names and quality bands. */
    mats: Materials;
    now: number;
    writes: boolean;
    /** The sessions, which are the Tools view's own (decision 271.2). */
    history?: Snippet;
    onClose: () => void;
  } = $props();

  const TABS = $derived<[Tab, string][]>([
    ["rates", "Your rates"],
    ...(m.sales ? [["sold", "Sold"] as [Tab, string]] : []),
    ...(m.captures ? [["shots", "Screenshots"] as [Tab, string]] : []),
    ...(history ? [["history", "History"] as [Tab, string]] : []),
  ]);
  const tab = $derived(TABS.some(([id]) => id === last) ? last : "rates");

  let error = $state("");
  async function call(body: Record<string, unknown>): Promise<boolean> {
    error = "";
    try {
      await miningCall(body);
      return true;
    } catch (e) {
      error = (e as Error).message;
      return false;
    }
  }

  // Rates: the ores you have or mined, and any with a rate.
  const held = $derived(addUp([...m.ships.map((s) => s.lines), ...m.bags.map((b) => b.lines)]));
  let extra = $state<string[]>([]);
  const rateOres = $derived(
    [...held.filter((l) => l.kind !== "inert").map((l) => l.what), ...Object.keys(m.rates), ...(m.session?.lines.map((l) => l.what) ?? []), ...extra]
      .map((what) => spelled(what, mats.ores))
      .filter((what, i, all) => all.findIndex((x) => sameOre(x, what)) === i)
      .sort(),
  );
  let rateDraft = $state<Record<string, string>>({});
  async function saveRate(what: string) {
    const raw = (rateDraft[what] ?? "").trim();
    const rate = raw === "" ? null : Number(raw.replace(/[, ]/g, ""));
    if (rate != null && !Number.isFinite(rate)) {
      error = `${what}: a rate in aUEC per SCU.`;
      return;
    }
    if (await call({ action: "rate", what, rate })) {
      const { [what]: _, ...rest } = rateDraft;
      rateDraft = rest;
    }
  }
  let newRateOre = $state("");
  function addOre() {
    const what = spelled(newRateOre, mats.ores);
    if (!what) return;
    extra = [...extra, what];
    newRateOre = "";
  }
  /** Esc with a rate just typed: leaving the field is what saves it. */
  function close() {
    if (document.activeElement instanceof HTMLInputElement) document.activeElement.blur();
    onClose();
  }
</script>

<Dialog title="Quarry settings" wide onClose={close}>
  <div class="ms">
    <div class="set-tabs" use:slides={tab} role="tablist" aria-label="Quarry settings">
      {#each TABS as [id, label] (id)}
        <button type="button" role="tab" aria-selected={tab === id} class:on={tab === id} onclick={() => ((last = id), (error = ""))}>{label}</button>
      {/each}
    </div>
    {#if error}<p class="set-alert warn" role="alert">{error}</p>{/if}
    <div class="set-page">
      {#if tab === "rates"}
        <Group note="aUEC per SCU of raw ore. What's already mined keeps the rate it had.">
          <div class="rates">
            {#each rateOres as what (what)}
              <label class="rate">
                <span>{what}</span>
                <input
                  class="set-input num"
                  inputmode="numeric"
                  placeholder="No rate"
                  readonly={!writes}
                  value={rateDraft[what] ?? rateOf(m.rates, what) ?? ""}
                  oninput={(e) => (rateDraft = { ...rateDraft, [what]: e.currentTarget.value })}
                  onchange={() => saveRate(what)}
                />
              </label>
            {:else}
              {#if !writes}<span class="none">No rates yet.</span>{/if}
            {/each}
            {#if writes}
              <form
                class="rate"
                onsubmit={(e) => {
                  e.preventDefault();
                  addOre();
                }}
              >
                <input class="set-input" list="sg-rate-ores" placeholder="Another ore" aria-label="Another ore" bind:value={newRateOre} />
                <datalist id="sg-rate-ores">{#each mats.ores as o (o)}<option value={o}></option>{/each}</datalist>
                <button type="submit" class="set-btn" disabled={!newRateOre.trim()}>Add</button>
              </form>
            {/if}
          </div>
        </Group>
      {:else if tab === "sold" && m.sales}
        <Sales sales={m.sales} count={m.sales_count} {now} {writes} onundo={(id) => call({ action: "unsell", id })} onolder={(most) => miningCall<SalesPart>({ action: "sales", most })} />
      {:else if tab === "shots" && m.captures}
        <!-- Capture Cargo's own screenshots (decision 280.3): the game keeps every one, so here's
             how many are left and a way to delete them, never the player's own. -->
        <Group note="Only the ones Capture Cargo had the game take; never your own.">
          <Row
            label={m.captures.count
              ? `${m.captures.count} screenshot${m.captures.count === 1 ? "" : "s"}, ${(m.captures.bytes / 1_048_576).toFixed(1)} MB`
              : "None kept"}
            hint="In the game's screenshots folder{m.captures.count && m.captures.session ? `, ${m.captures.session} of them from this session` : ''}."
          >
            {#if writes && m.captures.count}
              <Ask class="set-btn" label="Delete them" question="Delete {m.captures.count} screenshot{m.captures.count === 1 ? '' : 's'}?" yes="Delete them" no="Keep them" danger onyes={() => call({ action: "captures_delete" })} />
            {/if}
          </Row>
          {#if writes}
            <Toggle label="Delete each one once it's read" hint="Off: kept until you delete them here." checked={m.captures.auto_delete} onchange={(on) => call({ action: "captures_auto", on })} />
          {/if}
        </Group>
      {:else if tab === "history"}
        {@render history?.()}
      {/if}
    </div>
  </div>
</Dialog>

<style>
  /* The same height at least whatever's picked, so the dialog hardly changes size. */
  .ms {
    display: grid;
    gap: 14px;
    align-content: start;
    min-height: min(340px, 50dvh);
  }
  .rates {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(240px, 100%), 1fr));
    gap: 8px 20px;
    padding: 12px 14px;
  }
  .rate {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 8em;
    gap: 8px;
    align-items: center;
    font-size: 0.86rem;
  }
  .rate .num {
    text-align: right;
  }
  .none {
    color: var(--text-3);
    font-size: 0.86rem;
  }
</style>
