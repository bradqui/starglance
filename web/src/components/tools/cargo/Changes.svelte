<script lang="ts">
  // What can be said of one thing no other tool runs (decision 356.4): moved, used, sold, lost,
  // still there, entered by mistake. With nothing to ask, a button does it at once: the result
  // line has Undo. Only one question is open at a time.
  import { untrack } from "svelte";
  import { aboard, title, type Spot, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { calm, fold } from "../../../lib/motion";
  import { parsePrice } from "../../../lib/shopping.svelte";
  import { alsoSaid } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Amount from "../shopping/Amount.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { thing, all, ships, places, here, onchanged }: { thing: Thing; all: Thing[]; ships: Thing[]; places: Spot[]; here: string; onchanged: (id: string | null) => void } = $props();

  type What = "move" | "used" | "sold" | "lost" | "forget";
  const ship = $derived(thing.kind === "ship");
  const inIt = $derived(aboard(thing, all));
  /** A list counts on it: removing it asks first, in the words every tool uses (decision 357.1). */
  const also = $derived(alsoSaid({ tools: [], claims: thing.also.claims }));
  /** The ships it can go in: never itself. One it's inside of already is where it is. */
  const others = $derived(ships.filter((s) => s.id !== thing.id && s.id !== thing.in));

  let open = $state<What | null>(null);
  let n = $state(1);
  let paid = $state("");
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
    paid = "";
    rest = "";
    to = { into: null, place: thing.place === here ? "" : here };
    if ((what === "used" || what === "lost") && thing.n === 1 && !inIt.length) void say(what);
    else if (what === "forget" && !also) void say(what);
    else open = what;
  }
  const price = $derived(parsePrice(paid));
  const badPrice = $derived(open === "sold" && Number.isNaN(price));
  const ready = $derived(!cargo.busy && !badPrice && (!inIt.length || rest !== "") && (open !== "move" || !!to.into || !!to.place.trim()));

  async function say(action: string) {
    const body: Record<string, unknown> = { action, id: thing.id };
    if (open === "forget") body.still = false;
    else if (open) {
      if (thing.n > 1) body.amount = n;
      if (inIt.length) body.aboard = rest;
      if (action === "move") Object.assign(body, to.into ? { into: to.into } : { place: to.place });
      if (action === "sold" && price !== null) body.price = price;
    }
    const id = await changeCargo(body);
    if (id === undefined) return;
    open = null;
    onchanged(id);
  }
  /** "What about Bag 1 in it?", "What about the 3 things in it?" */
  const restAsk = $derived(inIt.length === 1 ? t("ledger.change.rest.one", { name: title(inIt[0]) }) : t("ledger.change.rest.many", { n: inIt.length }));
  /** What can be said of it that asks something first. A button and the one that answers its
   * question say the same word: `ledger.change.<what>`. */
  const CHOICES = ["move", "used", "sold", "lost"] as const;
  /** On a phone the result line stays over the foot of the page: a question opens clear of it. */
  const clear = (e: Event) => (e.currentTarget as HTMLElement).scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
</script>

<section>
  <div class="acts">
    {#each CHOICES.filter((c) => !(ship && c === "used")) as c (c)}
      <button type="button" class="set-btn small" aria-expanded={open === c} disabled={cargo.busy} onclick={() => ask(c)}>{t(`ledger.change.${c}`)}</button>
    {/each}
    <button type="button" class="set-btn small" title={t("ledger.change.still.title")} disabled={cargo.busy} onclick={() => say("known")}>{t("ledger.change.still.button")}</button>
    {#if thing.removable}<button type="button" class="set-btn small danger" title={t("ledger.change.remove.title")} disabled={cargo.busy} aria-expanded={also ? open === "forget" : undefined} onclick={() => ask("forget")}>{t("ledger.change.remove.button")}</button>{/if}
  </div>
  {#if open === "forget"}
    <div class="still" transition:fold onintroend={clear} role="group" aria-label={t("ledger.change.forget.ask")}>
      <p>{t("ledger.change.forget.ask")} {also}</p>
      <div class="acts end">
        <button type="button" class="set-btn small" onclick={() => (open = null)}>{t("ledger.change.forget.keep")}</button>
        <button type="button" class="set-btn small danger" disabled={cargo.busy} onclick={() => say("forget")}>{t("ledger.change.forget.remove")}</button>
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
        {#if thing.n > 1}<span class="set-field"><span>{t("ledger.count.of", { n: String(thing.n) })}</span><Amount label={t("ledger.count.label")} max={thing.n} bind:value={n} /></span>{/if}
        {#if open === "move"}<WhereTo bind:to ships={others} {places} label={t("ledger.change.where")} />{/if}
        {#if open === "sold"}<label class="set-field"><span>{thing.n > 1 && n > 1 ? t("ledger.change.paid.all", { n: String(n) }) : t("ledger.change.paid.one")}</span><input class="set-input num" inputmode="numeric" placeholder={t("ledger.optional")} bind:value={paid} /></label>{/if}
      </div>
      {#if inIt.length}
        <div class="set-field rest">
          <span>{restAsk}</span>
          <Seg options={[{ id: "along", label: open === "move" ? t("ledger.change.rest.along.move") : open === "sold" ? t("ledger.change.rest.along.sold") : t("ledger.change.rest.along.lost") }, { id: "stay", label: open === "move" ? t("ledger.change.rest.stay.move") : t("ledger.change.rest.stay.kept") }]} bind:value={rest} label={restAsk} />
        </div>
      {/if}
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
    gap: 6px;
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
</style>
