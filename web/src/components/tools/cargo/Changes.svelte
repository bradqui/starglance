<script lang="ts">
  // What can be said of one thing no other tool runs (decision 356.4): moved, used, sold, lost,
  // still there, entered by mistake. With nothing to ask, a button does it at once: the result
  // line has Undo. Only one question is open at a time.
  import { untrack } from "svelte";
  import { aboard, title, type Spot, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { calm, fold } from "../../../lib/motion";
  import { parsePrice } from "../../../lib/shopping.svelte";
  import { alsoSaid } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Amount from "../shopping/Amount.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { thing, all, ships, places, here, onchanged }: { thing: Thing; all: Thing[]; ships: Thing[]; places: Spot[]; here: string; onchanged: (id: string | null) => void } = $props();

  type What = "move" | "rename" | "used" | "sold" | "lost" | "destroyed" | "forget";
  const ship = $derived(thing.kind === "ship");
  const inIt = $derived(aboard(thing, all));
  /** A list counts on it: removing it asks first, in the words every tool uses (decision 357.1). */
  const also = $derived(alsoSaid({ tools: [], claims: thing.also.claims }));
  /** The ships it can go in: never itself. One it's inside of already is where it is. */
  const others = $derived(ships.filter((s) => s.id !== thing.id && s.id !== thing.in));

  let open = $state<What | null>(null);
  let n = $state(1);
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
    paid = "";
    called = title(thing);
    rest = "";
    to = { into: null, place: thing.place === here ? "" : here };
    if (what === "destroyed" || ((what === "used" || what === "lost") && thing.n === 1 && !inIt.length)) void say(what);
    else if (what === "forget" && !also) void say(what);
    else open = what;
  }
  const price = $derived(parsePrice(paid));
  const badPrice = $derived(open === "sold" && Number.isNaN(price));
  /** What's in it has to go somewhere; a new name asks nothing of it. */
  const asks = $derived(open !== "rename" && inIt.length > 0);
  const ready = $derived(!cargo.busy && !badPrice && (!asks || rest !== "") && (open !== "rename" || (!!called.trim() && called.trim() !== title(thing))) && (open !== "move" || !!to.into || !!to.place.trim()));

  async function say(action: string) {
    const body: Record<string, unknown> = { action, id: thing.id };
    if (open === "forget") body.still = false;
    else if (open) {
      if (thing.n > 1) body.amount = n;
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
  /** A ship isn't used up or lost: one that's destroyed is claimed again (decision 380.2). That can
   * be said of one another tool runs, and nothing else. */
  const choices = $derived(CHOICES.filter((c) => (!thing.free ? c.what === "destroyed" : ship ? c.what !== "used" && c.what !== "lost" && (c.what !== "destroyed" || thing.mine) : c.what !== "rename" && c.what !== "destroyed")));
  /** On a phone the result line stays over the foot of the page: a question opens clear of it. */
  const clear = (e: Event) => (e.currentTarget as HTMLElement).scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
  const go = $derived(CHOICES.find((c) => c.what === open)?.go);
</script>

<section>
  <div class="acts">
    {#each choices as c (c.what)}
      <button type="button" class="set-btn small" title={c.what === "destroyed" ? "You'll claim it again: what was in it is lost, and it's still yours" : undefined} aria-expanded={c.what === "destroyed" ? undefined : open === c.what} disabled={cargo.busy} onclick={() => ask(c.what)}>{c.label}</button>
    {/each}
    {#if thing.free}<button type="button" class="set-btn small" title="You just saw it there" disabled={cargo.busy} onclick={() => say("known")}>Still there</button>{/if}
    {#if thing.removable}<button type="button" class="set-btn small danger" title="Entered by mistake: it's no longer recorded as yours" disabled={cargo.busy} aria-expanded={also ? open === "forget" : undefined} onclick={() => ask("forget")}>Remove</button>{/if}
  </div>
  {#if open === "forget"}
    <div class="still" transition:fold onintroend={clear} role="group" aria-label="Do you still have it?">
      <p>Do you still have it? {also}</p>
      <div class="acts end">
        <button type="button" class="set-btn small" onclick={() => (open = null)}>Yes, keep it</button>
        <button type="button" class="set-btn small danger" disabled={cargo.busy} onclick={() => say("forget")}>No, remove it</button>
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
        {#if thing.n > 1}<span class="set-field"><span>How many, of {thing.n}</span><Amount label="How many" max={thing.n} bind:value={n} /></span>{/if}
        {#if open === "move"}<WhereTo bind:to ships={others} {places} label="Where is it now?" />{/if}
        {#if open === "rename"}<label class="set-field"><span>Your name for it</span><input class="set-input" maxlength="80" autocomplete="off" spellcheck="false" bind:value={called} /></label>{/if}
        {#if open === "sold"}<label class="set-field"><span>Got for {thing.n > 1 && n > 1 ? `all ${n}` : "it"}, aUEC</span><input class="set-input num" inputmode="numeric" placeholder="Optional" bind:value={paid} /></label>{/if}
      </div>
      {#if asks}
        <div class="set-field rest">
          <span>What about {names} in it?</span>
          <Seg options={[{ id: "along", label: open === "move" ? "Goes along" : open === "sold" ? "Sold too" : "Lost too" }, { id: "stay", label: open === "move" ? "Stays there" : "Still have it" }]} bind:value={rest} label="What about {names} in it?" />
        </div>
      {/if}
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
  .rest {
    justify-items: start;
    align-items: flex-start;
  }
  p {
    margin: 0;
  }
</style>
