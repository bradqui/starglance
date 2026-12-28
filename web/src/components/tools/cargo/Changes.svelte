<script lang="ts">
  // What can be said of one thing no other tool runs (decision 356.4): moved, used, sold, lost,
  // still there, entered by mistake; and of any ship of yours, whichever tool added it (380.4):
  // moved, renamed, destroyed, still there, removed. What you bought has the same, on its own page and
  // the purchase's (410.4), and its likely places are one press each (408.1): the game's log doesn't say
  // where it went. With nothing to ask, a button does it at once: the result
  // line has Undo. Only one question is open at a time.
  import { untrack } from "svelte";
  import { likely, type Place } from "../../../lib/bought";
  import { aboard, amount, holds, inside, onMe, samePlace, title, weighed, whereSaid, type Spot, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { andList } from "../../../lib/mining";
  import { calm, fold } from "../../../lib/motion";
  import { parsePrice, parseScu } from "../../../lib/shopping.svelte";
  import { alsoSaid } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Amount from "../shopping/Amount.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { thing, all, ships, places, here, from, onchanged }: { thing: Thing; all: Thing[]; ships: Thing[]; places: Spot[]; here: string; /** Where it was bought, null when nobody knows; left out when it wasn't. */ from?: string | null; onchanged: (id: string | null) => void } = $props();

  type What = "move" | "rename" | "used" | "sold" | "lost" | "destroyed" | "forget";
  const ship = $derived(thing.kind === "ship");
  const inIt = $derived(aboard(thing, all));
  /** A list counts on it, or another tool runs the ship: removing it asks first, in the words every
   * tool uses (decision 357.1). */
  const also = $derived(alsoSaid({ tools: ship ? thing.also.tools.filter((t) => t !== "shopping") : [], claims: thing.also.claims }));
  /** A ship that goes: everything in it, at any depth, is asked about. */
  const load = $derived(inside(thing, all));
  const full = $derived(holds(load));
  const loose = $derived(load.some((x) => x.in === thing.id && x.unit === "SCU"));
  const lost = $derived(holds(load.filter((x) => x.kind !== "ship")));
  const kept = $derived(load.filter((x) => x.kind === "ship").map(title));
  /** The ships it can go in: never itself. One it's inside of already is where it is. */
  const others = $derived(ships.filter((s) => s.id !== thing.id && s.id !== thing.in));

  /** What was bought says where it is with one press, so it has no Move beside that. */
  const bought = $derived(from !== undefined);
  const spots = $derived(bought ? likely(thing, from ?? null, ships.filter((s) => s.id !== thing.id)) : []);
  const elsewhere = $derived(bought && !spots.some((x) => x.on) && !!(thing.place || thing.in));
  const unsaid = $derived(!!from && !thing.in && samePlace(thing.place, from));

  let open = $state<What | null>(null);
  let n = $state(1);
  /** Of a commodity, how much by the SCU; empty for all of it. */
  let some = $state("");
  const bySCU = $derived(weighed(thing));
  const much = $derived(some.trim() ? parseScu(some) : thing.n);
  const badMuch = $derived(bySCU && !(much > 0 && much <= thing.n));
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
    rest = "";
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
  const names = $derived(inIt.length === 1 ? title(inIt[0]) : `the ${inIt.length} things`);
  const CHOICES: { what: What; label: string; go: string }[] = [
    { what: "move", label: "Move", go: "Move" },
    { what: "rename", label: "Rename", go: "Rename" },
    { what: "used", label: "Used", go: "Used" },
    { what: "sold", label: "Sold", go: "Sold" },
    { what: "lost", label: "Lost", go: "Lost" },
    { what: "destroyed", label: "Destroyed", go: "Destroyed" },
  ];
  /** The game has no way to sell a ship, and one that's destroyed is claimed again (decision 380.2). */
  const choices = $derived(CHOICES.filter((c) => !(bought && c.what === "move") && (ship ? c.what === "move" || c.what === "rename" || (c.what === "destroyed" && thing.mine) : c.what !== "rename" && c.what !== "destroyed")));
  const removing = $derived(ship ? "It's gone in every tool: you no longer have it, or it was entered by mistake" : bought ? "It's no longer in the Ledger. The purchase stays in Bought" : "Entered by mistake: it's no longer recorded as yours");
  const goes = $derived(
    rest === "along"
      ? [lost && `${lost} lost.`, kept.length && `${andList(kept)} ${kept.length > 1 ? "stay" : "stays"} yours, empty.`].filter(Boolean).join(" ")
      : rest === "stay"
        ? loose
          ? "Material loose in its hold can't stay behind. In Quarry, Remove… can move it to another ship."
          : `You still have ${full}${thing.place ? `, at ${thing.place}` : ""}.`
        : "",
  );
  /** On a phone the result line stays over the foot of the page: a question opens clear of it. */
  const clear = (e: Event) => (e.currentTarget as HTMLElement).scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
  const go = $derived(CHOICES.find((c) => c.what === open)?.go);
</script>

{#snippet mover()}
  <button type="button" class="set-btn small" class:primary={elsewhere} aria-expanded={open === "move"} disabled={cargo.busy} onclick={() => ask("move")}>{elsewhere ? whereSaid(thing, new Map(all.map((t) => [t.id, t]))) : bySCU ? "Some of it, or somewhere else…" : thing.n > 1 ? "Some of them, or somewhere else…" : "Somewhere else…"}</button>
{/snippet}

<section>
  {#if bought}
    <p class="sub">{unsaid ? "Where is it? The game doesn't say, so this is where you bought it." : "Where is it?"}</p>
    <div class="acts spots" role="group" aria-label="Where is it?">
      {#each spots as x (x.label)}
        <button type="button" class="set-btn small" class:primary={x.on} aria-pressed={x.on} disabled={cargo.busy} onclick={() => void put(x)}>{x.label}</button>
      {/each}
      {@render mover()}
    </div>
  {/if}
  <div class="acts">
    {#each choices as c (c.what)}
      <button type="button" class="set-btn small" title={c.what === "destroyed" ? "You'll claim it again: what was in it is lost, and it's still yours" : undefined} aria-expanded={c.what === "destroyed" ? undefined : open === c.what} disabled={cargo.busy} onclick={() => ask(c.what)}>{c.label}</button>
    {/each}
    <button type="button" class="set-btn small" title="You just saw it there" disabled={cargo.busy} onclick={() => say("known")}>Still there</button>
    {#if thing.removable}<button type="button" class="set-btn small danger" title={removing} disabled={cargo.busy} aria-expanded={also || full ? open === "forget" : undefined} onclick={() => ask("forget")}>{bought && !ship ? "Remove from the Ledger" : "Remove"}</button>{/if}
  </div>
  {#if open === "forget"}
    <div class="still" transition:fold onintroend={clear} role="group" aria-label="Do you still have it?">
      <p>Do you still have it? {also}</p>
      {#if full}
        <div class="set-field rest">
          <span>If not, what about {full} in it?</span>
          <Seg options={[{ id: "along", label: "Gone too" }, { id: "stay", label: "Still have it" }]} bind:value={rest} label="What about {full} in it?" />
        </div>
        {#if goes}<p class="sub" class:warn={rest === "stay" && loose} aria-live="polite">{goes}</p>{/if}
      {/if}
      <div class="acts end">
        <button type="button" class="set-btn small" onclick={() => (open = null)}>Yes, keep it</button>
        <button type="button" class="set-btn small danger" disabled={cargo.busy || (!!full && (!rest || (rest === "stay" && loose)))} onclick={() => say("forget")}>No, remove it</button>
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
          <label class="set-field"><span>SCU, of {amount(thing, thing.n)}</span><input class="set-input num" inputmode="decimal" maxlength="9" placeholder="All of it" bind:value={some} /></label>
        {:else if thing.n > 1}<span class="set-field"><span>How many, of {thing.n}</span><Amount label="How many" max={thing.n} bind:value={n} /></span>{/if}
        {#if open === "move"}<WhereTo bind:to ships={others} {places} label="Where is it now?" carried={!ship && !onMe(thing.place)} />{/if}
        {#if open === "rename"}<label class="set-field"><span>Your name for it</span><input class="set-input" maxlength="80" autocomplete="off" spellcheck="false" bind:value={called} /></label>{/if}
        {#if open === "sold"}<label class="set-field"><span>Got for {bySCU ? "all of that" : thing.n > 1 && n > 1 ? `all ${n}` : "it"}, aUEC</span><input class="set-input num" inputmode="numeric" placeholder="Optional" bind:value={paid} /></label>{/if}
      </div>
      {#if asks}
        <div class="set-field rest">
          <span>What about {names} in it?</span>
          <Seg options={[{ id: "along", label: "Goes along" }, { id: "stay", label: "Stays there" }]} bind:value={rest} label="What about {names} in it?" />
        </div>
      {/if}
      {#if badMuch}<p class="set-alert warn">You have {amount(thing, thing.n)} of it.</p>{/if}
      {#if badPrice}<p class="set-alert warn">What you got is a whole number, or nothing.</p>{/if}
      <div class="acts end">
        <button type="button" class="set-btn small" onclick={() => (open = null)}>Cancel</button>
        <button type="submit" class="set-btn small primary" disabled={!ready}>{go}</button>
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
