<script lang="ts">
  // What can be said of one thing no other tool runs (decision 356.4): moved, used, sold, lost,
  // still there, entered by mistake; and of any ship of yours, whichever tool added it (380.4):
  // moved, renamed, destroyed, still there, removed. What you bought or looted has the same, on its own page and
  // the one in Received (410.4), and its likely places are one press each (408.1): the game's log doesn't say
  // where it went. With nothing to ask, a button does it at once: the result
  // line has Undo. Only one question is open at a time.
  import { untrack } from "svelte";
  import { likely, type Place, type Way } from "../../../lib/bought";
  import { aboard, amount, holds, inside, onMe, placeSaid, samePlace, title, weighed, whereSaid, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { andList } from "../../../lib/mining";
  import { calm, fold } from "../../../lib/motion";
  import { slack } from "../../../lib/scu";
  import { parsePrice, parseScu } from "../../../lib/shopping.svelte";
  import { alsoSaid, toolName } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Amount from "../shopping/Amount.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { thing, all, ships, here, from, way, onchanged }: { thing: Thing; all: Thing[]; ships: Thing[]; here: string; /** Where it was bought or looted, null when nobody knows; left out when it was neither. */ from?: string | null; /** Which of them; left out: bought. */ way?: Way; onchanged: (id: string | null) => void } = $props();

  type What = "move" | "rename" | "used" | "sold" | "lost" | "destroyed" | "forget";
  /** What became of it: these only change the records, so they stand under "Mark as" (452.1). */
  const MARKS: readonly What[] = ["used", "sold", "lost", "destroyed"];
  const ship = $derived(thing.kind === "ship");
  const inIt = $derived(aboard(thing, all));
  /** A list counts on it, or another tool runs the ship: removing it asks first, in the words every
   * tool uses (decision 357.1). */
  const also = $derived(alsoSaid({ tools: ship ? thing.also.tools.filter((x) => x !== "shopping") : [], claims: thing.also.claims }));
  /** A ship that goes: everything in it, at any depth, is asked about. */
  const load = $derived(inside(thing, all));
  const full = $derived(holds(load));
  const loose = $derived(load.some((x) => x.in === thing.id && ["ore", "inert"].includes(x.kind)));
  const lost = $derived(holds(load.filter((x) => x.kind !== "ship")));
  const kept = $derived(load.filter((x) => x.kind === "ship").map(title));
  const pod = $derived(thing.kind === "bag");
  /** What's in a pod goes where the pod goes. */
  const inPod = $derived(all.some((x) => x.id === thing.in && x.kind === "bag"));
  /** The ships it can go in: never itself. One it's inside of already is where it is. */
  const others = $derived(ships.filter((s) => s.id !== thing.id && s.id !== thing.in));

  /** What was bought or looted says where it is with one press, so it has no Move beside that. */
  const bought = $derived(from !== undefined);
  const spots = $derived(bought ? likely(thing, from ?? null, ships.filter((s) => s.id !== thing.id), way) : []);
  const elsewhere = $derived(bought && !spots.some((x) => x.on) && !!(thing.place || thing.in));
  const unsaid = $derived(way === "bought" && !!from && !thing.in && samePlace(thing.place, from));

  let open = $state<What | null>(null);
  let n = $state(1);
  /** Of a commodity, how much by the SCU; empty for all of it. */
  let some = $state("");
  const bySCU = $derived(weighed(thing));
  const much = $derived(some.trim() ? parseScu(some) : thing.n);
  const badMuch = $derived(bySCU && !(much > 0 && much <= thing.n + slack(thing.n)));
  let paid = $state("");
  let called = $state("");
  let to = $state<To>({ into: null, place: "" });
  let rest = $state<"along" | "stay" | "">("");
  // Another thing, or another number of it: the question starts over.
  const about = $derived(`${thing.id} ${thing.n}`);
  $effect(() => {
    void about;
    untrack(() => (open = null));
  });

  function ask(what: What) {
    if (open === what) {
      open = null;
      return;
    }
    n = thing.n;
    some = "";
    paid = "";
    called = title(thing);
    rest = pod ? "along" : ""; // what's in a pod that's gone is gone with it
    to = { into: null, place: thing.place === here ? "" : here };
    if (what === "destroyed" || ((what === "used" || what === "lost") && thing.n === 1 && !bySCU)) void say(what);
    else if (what === "forget" && !also && !full) void say(what);
    else open = what;
  }
  /** To one of the likely places. What's in a ship is asked about first. */
  async function put(x: Place) {
    if (x.on) return;
    if (inIt.length) {
      if (open !== "move") ask("move");
      to = { into: x.into, place: x.place };
      return;
    }
    const id = await changeCargo({ action: "move", id: thing.id, ...(x.into ? { into: x.into } : { place: x.place }) });
    if (id !== undefined) onchanged(id);
  }
  const price = $derived(parsePrice(paid));
  const badPrice = $derived(open === "sold" && Number.isNaN(price));
  /** What's in it goes along or stays. */
  const asks = $derived(open === "move" && inIt.length > 0);
  const ready = $derived(!cargo.busy && !badPrice && !badMuch && (!asks || rest !== "") && (open !== "rename" || (!!called.trim() && called.trim() !== title(thing))) && (open !== "move" || !!to.into || !!to.place.trim()));

  async function say(action: string) {
    const body: Record<string, unknown> = { action, id: thing.id };
    if (pod && thing.n > 1 && (open === null || open === "forget")) body.amount = thing.n; // all of them, as of any item
    if (open === "forget") Object.assign(body, { still: false }, full ? { aboard: rest } : {});
    else if (open) {
      if (bySCU) Object.assign(body, much < thing.n ? { amount: much } : {});
      else if (thing.n > 1) body.amount = n;
      if (asks) body.aboard = rest;
      if (action === "rename") body.name = called;
      if (action === "move") Object.assign(body, to.into ? { into: to.into } : { place: to.place });
      if (action === "sold" && price !== null) body.price = price;
    }
    const id = await changeCargo(body);
    if (id === undefined) return;
    open = null;
    onchanged(id);
  }
  /** "Contents: Pod 1", "Contents: 3 items" */
  const restAsk = $derived(inIt.length === 1 ? t("ledger.change.rest.one", { name: title(inIt[0]) }) : t("ledger.change.rest.many", { n: inIt.length }));
  /** What can be said of it that asks something first, or (destroyed) is done at once. A button
   * and the one that answers its question say the same word: `ledger.change.<what>`. */
  const CHOICES = ["move", "rename", "used", "sold", "lost", "destroyed"] as const;
  /** The game has no way to sell a ship, and one that's destroyed is claimed again (decision 380.2). */
  const choices = $derived(CHOICES.filter((c) => !((bought || inPod) && c === "move") && !(pod && full && (c === "used" || c === "sold")) && (ship ? c === "move" || c === "rename" || (c === "destroyed" && thing.mine) : c !== "rename" && c !== "destroyed")));
  const marks = $derived(choices.filter((c) => MARKS.includes(c)));
  const removing = $derived(ship ? t("ledger.change.remove.title_ship") : bought ? t("ledger.change.remove.title_received", { tool: toolName("cargo"), received: t("ledger.received.title") }) : t("ledger.change.remove.title"));
  /** What becomes of what's in a ship that goes: one whole sentence for each outcome. */
  const goes = $derived.by(() => {
    if (rest === "along") {
      const names = andList(kept);
      return lost && kept.length ? t("ledger.change.goes.lost_kept", { things: lost, n: kept.length, names }) : lost ? t("ledger.change.goes.lost", { things: lost }) : kept.length ? t("ledger.change.goes.kept", { n: kept.length, names }) : "";
    }
    if (rest !== "stay") return "";
    if (loose) return t("ledger.change.goes.loose", { tool: toolName("mining"), remove: t("quarry.remove.open") });
    return thing.place ? t("ledger.change.goes.still_at", { things: full, place: placeSaid(thing.place) }) : t("ledger.change.goes.still", { things: full });
  });
  /** On a phone the result line stays over the foot of the page: a question opens clear of it. */
  const clear = (e: Event) => (e.currentTarget as HTMLElement).scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
</script>

{#snippet mover()}
  <button type="button" class="set-btn small" class:primary={elsewhere} aria-expanded={open === "move"} disabled={cargo.busy} onclick={() => ask("move")}>{elsewhere ? whereSaid(thing, new Map(all.map((x) => [x.id, x]))) : bySCU ? t("ledger.change.else.scu") : thing.n > 1 ? t("ledger.change.else.some") : t("ledger.change.else.one")}</button>
{/snippet}

{#snippet choice(c: (typeof CHOICES)[number])}
  <button type="button" class="set-btn small" title={c === "destroyed" ? t("ledger.change.destroyed_title") : undefined} aria-expanded={c === "destroyed" ? undefined : open === c} disabled={cargo.busy} onclick={() => ask(c)}>{t(`ledger.change.${c}`)}</button>
{/snippet}

<section>
  {#if bought}
    <p class="sub">{unsaid ? t("ledger.change.spots.unsaid") : t("ledger.add.where")}</p>
    <div class="acts spots" role="group" aria-label={t("ledger.add.where")}>
      {#each spots as x (x.label)}
        <button type="button" class="set-btn small" class:primary={x.on} aria-pressed={x.on} disabled={cargo.busy} onclick={() => void put(x)}>{x.label}</button>
      {/each}
      {@render mover()}
    </div>
  {/if}
  <div class="acts">
    {#each choices.filter((c) => !MARKS.includes(c)) as c (c)}{@render choice(c)}{/each}
    <button type="button" class="set-btn small" title={t("ledger.change.still.title")} disabled={cargo.busy} onclick={() => say("known")}>{t("ledger.change.still.button")}</button>
    {#if thing.removable}<button type="button" class="set-btn small danger" title={removing} disabled={cargo.busy} aria-expanded={also || full ? open === "forget" : undefined} onclick={() => ask("forget")}>{bought && !ship ? t("ledger.change.remove.button_bought", { tool: toolName("cargo") }) : t("ledger.change.remove.button")}</button>{/if}
    {#if marks.length}
      <div class="marks" role="group" aria-labelledby="ledger-mark-as">
        <span class="label" id="ledger-mark-as">{t("ledger.change.mark")}</span>
        {#each marks as c (c)}{@render choice(c)}{/each}
      </div>
    {/if}
  </div>
  {#if open === "forget"}
    <div class="still" transition:fold onintroend={clear} role="group" aria-label={t("ledger.change.forget.ask")}>
      <p>{t("ledger.change.forget.ask")} {also}</p>
      {#if full && pod}
        {#if goes}<p class="sub">{goes}</p>{/if}
      {:else if full}
        <div class="set-field rest">
          <span>{t("ledger.change.forget.rest", { things: full })}</span>
          <Seg options={[{ id: "along", label: t("ledger.change.rest.along.gone") }, { id: "stay", label: t("ledger.change.rest.stay.kept") }]} bind:value={rest} label={t("ledger.change.forget.rest_label", { things: full })} />
        </div>
        {#if goes}<p class="sub" class:warn={rest === "stay" && loose} aria-live="polite">{goes}</p>{/if}
      {/if}
      <div class="acts end">
        <button type="button" class="set-btn small" onclick={() => (open = null)}>{t("ledger.change.forget.keep")}</button>
        <button type="button" class="set-btn small danger" disabled={cargo.busy || (!!full && (!rest || (rest === "stay" && loose)))} onclick={() => say("forget")}>{t("ledger.change.forget.remove")}</button>
      </div>
    </div>
  {:else if open}
    <form
      transition:fold
      onintroend={clear}
      onsubmit={(e) => {
        e.preventDefault();
        if (ready) void say(open!);
      }}
    >
      <div class="fields">
        {#if bySCU}
          <label class="set-field"><span>{t("ledger.count.scu_of", { amount: amount(thing, thing.n) })}</span><input class="set-input num" inputmode="decimal" maxlength="9" placeholder={t("ledger.count.all")} bind:value={some} /></label>
        {:else if thing.n > 1}<span class="set-field"><span>{t("ledger.count.of", { n: String(thing.n) })}</span><Amount label={t("ledger.count.label")} max={thing.n} bind:value={n} /></span>{/if}
        {#if open === "move"}<WhereTo bind:to ships={others} label={t("ledger.change.where")} carried={!ship && !onMe(thing.place)} />{/if}
        {#if open === "rename"}<label class="set-field"><span>{t("ledger.change.name")}</span><input class="set-input" maxlength="80" autocomplete="off" spellcheck="false" bind:value={called} /></label>{/if}
        {#if open === "sold"}<label class="set-field"><span>{bySCU ? t("ledger.change.paid.scu") : thing.n > 1 && n > 1 ? t("ledger.change.paid.all", { n: String(n) }) : t("ledger.change.paid.one")}</span><input class="set-input num" inputmode="numeric" placeholder={t("ledger.optional")} bind:value={paid} /></label>{/if}
      </div>
      {#if asks}
        <div class="set-field rest">
          <span>{restAsk}</span>
          <Seg options={[{ id: "along", label: t("ledger.change.rest.along.move") }, { id: "stay", label: t("ledger.change.rest.stay.move") }]} bind:value={rest} label={restAsk} />
        </div>
      {/if}
      {#if badMuch}<p class="set-alert warn">{t("ledger.change.bad_amount", { amount: amount(thing, thing.n) })}</p>{/if}
      {#if badPrice}<p class="set-alert warn">{t("ledger.change.bad_price")}</p>{/if}
      <div class="acts end">
        <button type="button" class="set-btn small" onclick={() => (open = null)}>{t("kit.cancel")}</button>
        <button type="submit" class="set-btn small primary" disabled={!ready}>{t(`ledger.change.${open}`)}</button>
      </div>
    </form>
  {/if}
</section>

<style>
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  /* (five buttons in one row on a tablet, in the widest design) */
  @media (pointer: coarse) {
    .acts {
      gap: 6px;
    }
  }
  /* A row of its own: what's beside it isn't under its label. */
  .marks {
    display: flex;
    flex-basis: 100%;
    flex-wrap: wrap;
    align-items: center;
    gap: inherit;
  }
  .spots {
    margin: 8px 0 14px;
  }
  .spots > .set-btn {
    max-width: 100%;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .end {
    justify-content: flex-end;
  }
  form,
  .still {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding-top: 12px;
  }
  :global(html.phone) form,
  :global(html.phone) .still {
    scroll-margin-bottom: calc(var(--phone-nav-h, 0px) + 84px); /* the result line, two lines of it */
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    align-items: end;
    gap: 8px 10px;
  }
  /* Another language's hint in the place's field is longer: on a phone each field takes a
     row of its own. */
  :global(:root:not([lang="en"])) .fields {
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  }
  .rest {
    justify-items: start;
    align-items: flex-start;
  }
  p {
    margin: 0;
  }
  .warn {
    color: var(--warn);
  }
</style>
