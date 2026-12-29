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
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { fixed, t } from "../../../lib/lang/lang.svelte";
  import { addUp, miningCall, rateOf, sameOre, spelled, type MiningState } from "../../../lib/mining";
  import { slides } from "../../../lib/motion";
  import { snug } from "../../../lib/snug.svelte";
  import type { Materials } from "../../../lib/tools.svelte";
  import { whatName, type Named } from "../../../lib/toolwords";
  import { parseAmount, typedAmount } from "../../../lib/typed";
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

  /** The sections there are; each one's name is `quarryform.settings.tab.<id>`. */
  const TABS = $derived<Tab[]>(["rates", ...(m.sales ? (["sold"] as const) : []), ...(m.captures ? (["shots"] as const) : []), ...(history ? (["history"] as const) : [])]);
  const tab = $derived(TABS.includes(last) ? last : "rates");

  /** What went wrong, said where it's drawn: the page's own words, or the agent's as they came. */
  let error = $state<Said | null>(null);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    error = null;
    try {
      await miningCall(body);
      return true;
    } catch (e) {
      error = sayOf(e);
      return false;
    }
  }

  // Rates: the ores you have or mined, and any with a rate.
  const held = $derived(addUp([...m.ships.map((s) => s.lines), ...m.bags.map((b) => b.lines)]));
  let extra = $state<string[]>([]);
  /** What the agent says of a name, by the name: an ore it couldn't name is said in the page's words. */
  const named = $derived(new Map<string, Named>([...held, ...(m.session?.lines ?? [])].map((l) => [l.what, l])));
  const rateOres = $derived(
    [...held.filter((l) => l.kind !== "inert").map((l) => l.what), ...Object.keys(m.rates), ...(m.session?.lines.map((l) => l.what) ?? []), ...extra]
      .map((what) => spelled(what, mats.ores))
      .filter((what, i, all) => all.findIndex((x) => sameOre(x, what)) === i)
      .sort(),
  );
  let rateDraft = $state<Record<string, string>>({});
  async function saveRate(what: string) {
    const rate = parseAmount(rateDraft[what] ?? "");
    if (rate != null && !Number.isFinite(rate)) {
      error = () => t("quarryform.settings.rate.bad", { what });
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

<Dialog title={t("quarryform.settings.title", { tool: t("tool.mining.name") })} wide onClose={close}>
  <div class="ms">
    <div class="set-tabs" use:slides={tab} use:snug={{ english: true }} role="tablist" aria-label={t("quarryform.settings.title", { tool: t("tool.mining.name") })}>
      {#each TABS as id (id)}
        <button type="button" role="tab" aria-selected={tab === id} class:on={tab === id} onclick={() => ((last = id), (error = null))}>{t(`quarryform.settings.tab.${id}`)}</button>
      {/each}
    </div>
    {#if error}<p class="set-alert warn" role="alert">{error()}</p>{/if}
    <div class="set-page">
      {#if tab === "rates"}
        <Group note={t("quarryform.settings.rates.note")}>
          <div class="rates">
            {#each rateOres as what (what)}
              {@const rate = rateOf(m.rates, what)}
              <label class="rate">
                <span>{whatName(named.get(what) ?? { what })}</span>
                <input
                  class="set-input num"
                  inputmode="numeric"
                  placeholder={t("quarryform.settings.rate.none")}
                  readonly={!writes}
                  value={rateDraft[what] ?? (rate != null ? typedAmount(rate) : "")}
                  oninput={(e) => (rateDraft = { ...rateDraft, [what]: e.currentTarget.value })}
                  onchange={() => saveRate(what)}
                />
              </label>
            {:else}
              {#if !writes}<span class="none">{t("quarryform.settings.rates.empty")}</span>{/if}
            {/each}
            {#if writes}
              <form
                class="rate"
                onsubmit={(e) => {
                  e.preventDefault();
                  addOre();
                }}
              >
                <input class="set-input" list="sg-rate-ores" placeholder={t("quarryform.settings.rate.another")} aria-label={t("quarryform.settings.rate.another")} bind:value={newRateOre} />
                <datalist id="sg-rate-ores">{#each mats.ores as o (o)}<option value={o}></option>{/each}</datalist>
                <button type="submit" class="set-btn" disabled={!newRateOre.trim()}>{t("quarryform.add")}</button>
              </form>
            {/if}
          </div>
        </Group>
      {:else if tab === "sold" && m.sales}
        <Sales sales={m.sales} count={m.sales_count} {now} {writes} onundo={(id) => call({ action: "unsell", id })} onolder={(most) => miningCall<SalesPart>({ action: "sales", most })} />
      {:else if tab === "shots" && m.captures}
        <!-- Capture Cargo's own screenshots (decision 280.3): the game keeps every one, so here's
             how many are left and a way to delete them, never the player's own. -->
        <Group note={t("quarryform.settings.shots.note", { capture: t("quarry.contents.capture") })}>
          <Row
            label={m.captures.count ? t("quarryform.settings.shots.count", { n: m.captures.count, size: fixed(m.captures.bytes / 1_048_576, 1) }) : t("quarryform.settings.shots.none")}
            hint={m.captures.count && m.captures.session ? t("quarryform.settings.shots.where_session", { n: m.captures.session }) : t("quarryform.settings.shots.where")}
          >
            {#if writes && m.captures.count}
              <Ask class="set-btn" label={t("quarryform.settings.shots.delete")} question={t("quarryform.settings.shots.delete_ask", { n: m.captures.count })} yes={t("quarryform.settings.shots.delete")} no={t("quarryform.settings.shots.keep")} danger onyes={() => call({ action: "captures_delete" })} />
            {/if}
          </Row>
          {#if writes}
            <Toggle label={t("quarryform.settings.shots.auto.label")} hint={t("quarryform.settings.shots.auto.hint")} checked={m.captures.auto_delete} onchange={(on) => call({ action: "captures_auto", on })} />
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
  /* Four tabs are a little more than a phone's width: closer together they fit, and only a row
     that still doesn't scrolls and fades at its edge. */
  :global(html.phone .ms > .set-tabs:not([data-snug="3"])) {
    mask-image: none;
  }
  :global(html.phone .ms > .set-tabs[data-snug] button) {
    padding-inline: 4px;
  }
  :global(html.phone .ms > .set-tabs:not([data-snug="3"]) button) {
    flex: 1 1 auto;
    margin-right: 0;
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
  /* Another language's hints are longer ("Pas de tarif", "Un altro minerale"): the rate's
     field is wider, and the field for another ore has what Add leaves. */
  :global(:root:not([lang="en"])) .rate {
    grid-template-columns: minmax(0, 1fr) 9.5em;
  }
  :global(:root:not([lang="en"])) form.rate {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .none {
    color: var(--text-3);
    font-size: 0.86rem;
  }
</style>
