<script lang="ts">
  // Bags that went missing, a ship that goes off Quarry's list, and one that was destroyed (decisions
  // 308.1 and 380.1). It says exactly what goes before anything does, so its last button is the
  // question; what it does to a ship can be undone from the result line.
  import { andList, miningCall, scu, sumFill, thingsSaid, type MBag, type MiningState, type MShip } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { alsoSaid } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";

  let {
    m,
    ship,
    bags,
    dirty = false,
    onclose,
    onresult,
  }: {
    m: MiningState;
    /** Its card's form; none: bags that aren't in a ship. */
    ship?: MShip;
    bags: MBag[];
    /** Update contents has changes not saved: they'd be counted against what's removed. */
    dirty?: boolean;
    onclose: () => void;
    /** What went wrong, "" for nothing. */
    onresult: (error: string) => void;
  } = $props();

  type What = "bags" | "all" | "ship";
  const cargo = $derived(!!ship && (bags.length > 0 || ship.fill > 0.0005 || !!ship.things?.length));
  const WHATS = $derived<{ id: What; label: string }[]>([
    ...(bags.length ? [{ id: "bags" as What, label: "Some bags" }] : []),
    ...(ship ? [{ id: "ship" as What, label: "Off list" }] : []),
    ...(ship && cargo ? [{ id: "all" as What, label: "Destroyed" }] : []),
  ]);
  let picked = $state<What | null>(null);
  const what = $derived(WHATS.some((w) => w.id === picked) ? picked! : (WHATS[0]?.id ?? "bags"));

  // Some bags
  let chosen = $state<string[]>([]);
  const going = $derived(bags.filter((b) => chosen.includes(b.id)));
  const toggle = (id: string) => (chosen = chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id]);

  // Off the list: whether you still have it, asked of any ship of yours, as it stays yours with all
  // that's in it (decision 380.1). One you no longer have is gone in every tool, so what became of
  // what's aboard is asked.
  const mine = $derived(!!ship && !ship.whose);
  /** The Ledger has every ship, so it goes without saying. */
  const also = $derived(alsoSaid(ship?.also && { ...ship.also, tools: ship.also.tools.filter((t) => t !== "cargo") }));
  const asks = $derived(mine || !!also);
  let kept = $state("yes");
  const still = $derived(what === "ship" && asks && kept === "yes");
  let fate = $state("lost");
  let place = $state("");
  const others = $derived(m.ships.filter((s) => s.id !== ship?.id));
  const own = $derived(ship ? ship.lines.reduce((x, l) => x + l.amount, 0) : 0);
  const refined = $derived(ship?.refined?.reduce((x, l) => x + l.amount, 0) ?? 0);
  const things = $derived(thingsSaid(ship?.things));
  /** Your ships in it are never lost with it: you claim those too (380.2). */
  const inside = $derived((ship?.things ?? []).filter((x) => x.kind === "ship").map((x) => x.name));
  const load = $derived(ship?.fill ?? 0);
  const full = $derived(!!ship && (bags.length > 0 || !!things || load > 0.0005));
  const all = (things: string) => andList([bags.length ? `${bags.length} bag${bags.length === 1 ? "" : "s"}` : "", things, load > 0.0005 ? `${scu(load)} SCU` : ""].filter(Boolean));
  const aboard = $derived(all(things));
  const loses = $derived(all(thingsSaid(ship?.things?.filter((x) => x.kind !== "ship"))));
  /** What a station takes: all but loose ore. */
  const leaves = $derived(andList([bags.length ? "bags" : "", refined > 0.0005 ? "refined material" : "", things].filter(Boolean)));
  const upper = (x: string) => x.charAt(0).toUpperCase() + x.slice(1);

  const COUNTS = "What you mined still counts.";
  const says = $derived.by(() => {
    if (what === "bags") {
      if (!going.length) return "Pick the bags that are gone.";
      const n = sumFill(going);
      return n > 0.0005 ? `${scu(n)} SCU in ${going.length === 1 ? "it" : "them"} is lost. ${COUNTS}` : going.length === 1 ? "It's empty." : "They're empty.";
    }
    const counts = load > 0.0005 ? ` ${COUNTS}` : "";
    const lost = loses ? `${loses} lost.${counts} ` : "";
    const names = [...(what === "all" && mine ? [ship!.name] : []), ...inside];
    const stay = names.length ? `${andList(names)} ${names.length > 1 ? "stay" : "stays"} yours, empty.` : "";
    if (what === "all") return `${lost}${mine ? "" : `${ship?.name} stays on the list, empty. `}${stay}`;
    if (still) return `${mine ? "It stays yours" : "It's only off Quarry"}${aboard ? `, with ${aboard} in it` : ""}. + Ship offers it again.`;
    const it = asks ? `It's gone in every tool.${ship?.also?.claims.length ? " Your list still counts it." : ""} ` : "";
    if (!full) return it || "Nothing is aboard.";
    if (fate === "lost") return `${it}${lost}${stay}`;
    if (fate === "station") return `${it}Left at the station: ${leaves}.${own > 0.0005 ? ` The ${scu(own)} SCU in its own hold is lost.` : ""}`;
    return `${it}Moved to ${others.find((s) => s.id === fate)?.name}: ${aboard}.`;
  });
  const yes = $derived(
    what === "bags" ? (going.length === 1 ? `Remove ${going[0].name}` : going.length ? `Remove ${going.length} bags` : "Remove") : what === "all" ? "Record it as destroyed" : still ? "Take off Quarry" : `Remove ${ship?.name}`,
  );
  const ready = $derived(!dirty && (what === "bags" ? going.length > 0 : what === "ship" && !still && full && fate === "station" ? !!place.trim() : true));

  let busy = $state(false);
  async function go() {
    if (!ready || busy) return;
    busy = true;
    try {
      if (what === "bags") await miningCall({ action: "bags_remove", ids: going.map((b) => b.id) });
      else if (what === "all") await miningCall({ action: "ship_lost", id: ship!.id });
      else {
        const to = fate !== "lost" && fate !== "station" ? fate : null;
        await miningCall({ action: "ship_remove", id: ship!.id, ...(asks ? { still } : {}), ...(full && !still ? { aboard: to ? "ship" : fate, to, place: fate === "station" ? place : null } : {}) });
      }
      onresult("");
      onclose();
    } catch (e) {
      onresult((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<div class="remove" transition:fold role="group" aria-label="Remove{ship ? `: ${ship.name}` : ' bags'}">
  {#if WHATS.length > 1}
    <div class="set-field gone">What happened?<Seg options={WHATS} bind:value={() => what, (v) => (picked = v)} label="What happened?" /></div>
  {/if}
  {#if what === "bags"}
    <span class="picks">
      {#each bags as b (b.id)}
        <label class="pickb"><input type="checkbox" class="set-check" checked={chosen.includes(b.id)} onchange={() => toggle(b.id)} /> {b.name} <span class="muted num">{b.fill > 0.0005 ? `${scu(b.fill)} SCU` : "empty"}</span></label>
      {/each}
      {#if bags.length > 1}
        <button type="button" class="set-btn small" onclick={() => (chosen = going.length === bags.length ? [] : bags.map((b) => b.id))}>{going.length === bags.length ? "None" : "All of them"}</button>
      {/if}
    </span>
  {:else if what === "ship" && asks}
    <div class="set-field gone">Do you still have it?{also ? ` ${also}` : ""}<Seg options={[{ id: "yes", label: "Yes" }, { id: "no", label: "No, it's gone" }]} bind:value={kept} label="Do you still have it?" /></div>
  {/if}
  {#if what === "ship" && full && !still}
    <label class="set-field">
      What's aboard ({aboard})
      <select class="set-select" bind:value={fate}>
        <option value="lost">Lost with it</option>
        {#each others as s (s.id)}<option value={s.id}>Moved to {s.name}</option>{/each}
        {#if leaves}<option value="station">{upper(leaves)} left at a station</option>{/if}
      </select>
    </label>
    {#if fate === "station"}
      <label class="set-field">Which station<input class="set-input" bind:value={place} placeholder="ARC-L1" /></label>
    {/if}
  {/if}
  <p class="small" class:warn={dirty} aria-live="polite">{dirty ? "Save or clear your changes in Update contents first." : says}</p>
  <span class="acts">
    <button type="button" class="set-btn small" onclick={onclose}>Cancel</button>
    <button type="button" class="set-btn small {still ? 'primary' : 'danger'}" disabled={!ready || busy} onclick={go}>{yes}</button>
  </span>
</div>

<style>
  .remove {
    margin: 6px 0;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .gone {
    justify-items: start;
    align-items: flex-start;
  }
  /* The narrowest phones: the choices' words, not the room around them. */
  @media (max-width: 350px) {
    .gone :global(.set-seg button) {
      padding-inline: 5px;
      font-size: 0.76rem;
    }
  }
  .picks {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
    font-size: 0.82rem;
  }
  .pickb {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  @media (pointer: coarse) {
    .pickb {
      min-height: 44px;
    }
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  p.small {
    color: var(--text-2);
  }
  p.warn {
    color: var(--warn);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 6px;
  }
</style>
