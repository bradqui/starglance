<script lang="ts">
  // Bags that went missing, a ship that goes off Quarry's list, and one that was destroyed (decisions
  // 308.1 and 380.1). It says exactly what goes before anything does, so its last button is the
  // question; what it does to a ship can be undone from the result line.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { bagName } from "../../../lib/toolwords";
  import { t } from "../../../lib/lang/lang.svelte";
  import { andList, miningCall, scu, sumFill, thingsSaid, type MBag, type MiningState, type MShip } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { hereNow } from "../../../lib/suggest.svelte";
  import { alsoSaid } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import PlaceField from "../PlaceField.svelte";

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
    /** What went wrong, as what to say (it follows the language); null for nothing. */
    onresult: (error: Said | null) => void;
  } = $props();

  type What = "bags" | "all" | "ship";
  const cargo = $derived(!!ship && (bags.length > 0 || ship.fill > 0.0005 || !!ship.things?.length));
  const WHATS = $derived<{ id: What; label: string }[]>([
    ...(bags.length ? [{ id: "bags" as What, label: t("quarryform.remove.what.bags") }] : []),
    ...(ship ? [{ id: "ship" as What, label: t("quarryform.remove.what.off") }] : []),
    ...(ship && cargo ? [{ id: "all" as What, label: t("quarryform.remove.what.destroyed") }] : []),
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
  /** What else uses it. The Ledger has every ship, so it goes without saying. */
  const uses = $derived(ship?.also && { ...ship.also, tools: ship.also.tools.filter((x) => x !== "cargo") });
  const used = $derived(!!uses && uses.tools.length + uses.claims.length > 0);
  const also = $derived(alsoSaid(uses));
  const asks = $derived(mine || used);
  let kept = $state("yes");
  const still = $derived(what === "ship" && asks && kept === "yes");
  let fate = $state("lost");
  let place = $state(untrack(() => hereNow(true)));
  const others = $derived(m.ships.filter((s) => s.id !== ship?.id));
  const own = $derived(ship ? ship.lines.reduce((x, l) => x + l.amount, 0) : 0);
  const refined = $derived(ship?.refined?.reduce((x, l) => x + l.amount, 0) ?? 0);
  /** Whether there are any: a count, never the words for them. */
  const any = (things: { amount: number }[] | undefined) => Math.round((things ?? []).reduce((x, thing) => x + thing.amount, 0)) > 0;
  /** There are things aboard that go with it. */
  const some = $derived(any(ship?.things));
  const things = $derived(thingsSaid(ship?.things));
  /** Your ships in it are never lost with it: you claim those too (380.2). */
  const inside = $derived((ship?.things ?? []).filter((x) => x.kind === "ship").map((x) => x.name));
  /** What's in it that isn't a ship of yours. */
  const rest = $derived(ship?.things?.filter((x) => x.kind !== "ship"));
  const load = $derived(ship?.fill ?? 0);
  const full = $derived(!!ship && (bags.length > 0 || some || load > 0.0005));
  const all = (things: string) => andList([bags.length ? t("quarryform.remove.part.bags", { n: bags.length }) : "", things, load > 0.0005 ? t("quarryform.amount.scu", { amount: scu(load) }) : ""].filter(Boolean));
  const aboard = $derived(all(things));
  const loses = $derived(all(thingsSaid(rest)));
  /** Something is lost with it; with ore among it, what was mined still counts. */
  const lost = $derived(load > 0.0005 ? "counts" : bags.length > 0 || any(rest) ? "yes" : "no");
  /** What a station takes: all but loose ore. */
  const taken = $derived([...(bags.length ? (["bags"] as const) : []), ...(refined > 0.0005 ? (["refined"] as const) : [])]);
  /** The same in words; `lead`: at the start of a sentence. */
  const leaves = (lead: boolean) => andList([...taken.map((id, i) => (lead && i === 0 ? t(`quarryform.remove.leaves.${id}_first`) : t(`quarryform.remove.leaves.${id}`))), things].filter(Boolean));

  const says = $derived.by(() => {
    if (what === "bags") {
      if (!going.length) return t("quarryform.remove.says.pick");
      const n = sumFill(going);
      return n > 0.0005 ? t("quarryform.remove.says.bags_lost", { n: going.length, amount: scu(n) }) : t("quarryform.remove.says.bags_empty", { n: going.length });
    }
    // The ships that stay yours, empty: this one when it's destroyed, and yours inside it.
    const stay = [...(what === "all" && mine ? [ship!.name] : []), ...inside];
    const names = andList(stay);
    // (Sentences one after another: one that isn't said leaves a space at the start.)
    if (what === "all") return t("quarryform.remove.says.destroyed", { lost, things: loses, listed: mine ? "no" : "yes", ship: ship?.name ?? "", n: stay.length, names }).trim();
    const add = t("quarry.have.add_ship");
    if (still) {
      const whose = mine ? "mine" : "other";
      const tool = t("tool.mining.name");
      return full ? t("quarryform.remove.says.still_with", { whose, tool, add, aboard }) : t("quarryform.remove.says.still", { whose, tool, add });
    }
    // Nothing else uses it and it isn't yours; it's gone; it's gone, and a list still counts it.
    const how = !asks ? "none" : ship?.also?.claims.length ? "listed" : "gone";
    if (!full) return t("quarryform.remove.says.nothing", { also: how, add });
    if (fate === "lost") return t("quarryform.remove.says.gone_lost", { how, lost, things: loses, n: stay.length, names }).trim();
    if (fate === "station") return t("quarryform.remove.says.station", { also: how, add, leaves: leaves(false), own: own > 0.0005 ? "yes" : "no", amount: scu(own) });
    return t("quarryform.remove.says.moved", { also: how, add, to: others.find((s) => s.id === fate)?.name ?? "", aboard });
  });
  const yes = $derived(
    what === "bags"
      ? going.length === 1
        ? t("quarryform.remove.yes.named", { name: bagName(going[0]) })
        : going.length
          ? t("quarryform.remove.yes.bags", { n: going.length })
          : t("quarryform.remove.yes.plain")
      : what === "all"
        ? t("quarryform.remove.yes.destroyed")
        : still
          ? t("quarryform.remove.yes.off", { tool: t("tool.mining.name") })
          : t("quarryform.remove.yes.named", { name: ship?.name ?? "" }),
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
      onresult(null);
      onclose();
    } catch (e) {
      onresult(sayOf(e));
    } finally {
      busy = false;
    }
  }
</script>

<div class="remove" transition:fold role="group" aria-label={ship ? t("quarryform.remove.label.ship", { name: ship.name }) : t("quarryform.remove.label.bags")}>
  {#if WHATS.length > 1}
    <div class="set-field gone">{t("quarryform.remove.what.happened")}<Seg options={WHATS} bind:value={() => what, (v) => (picked = v)} label={t("quarryform.remove.what.happened")} /></div>
  {/if}
  {#if what === "bags"}
    <span class="picks">
      {#each bags as b (b.id)}
        <label class="pickb"><input type="checkbox" class="set-check" checked={chosen.includes(b.id)} onchange={() => toggle(b.id)} /> {bagName(b)} <span class="muted num">{b.fill > 0.0005 ? t("quarryform.amount.scu", { amount: scu(b.fill) }) : t("quarryform.remove.bag_empty")}</span></label>
      {/each}
      {#if bags.length > 1}
        <button type="button" class="set-btn small" onclick={() => (chosen = going.length === bags.length ? [] : bags.map((b) => b.id))}>{going.length === bags.length ? t("quarryform.remove.pick.none") : t("quarryform.remove.pick.all")}</button>
      {/if}
    </span>
  {:else if what === "ship" && asks}
    <div class="set-field gone">{used ? t("quarryform.remove.still.ask_also", { also }) : t("quarryform.remove.still.ask")}<Seg options={[{ id: "yes", label: t("quarryform.remove.still.have") }, { id: "no", label: t("quarryform.remove.still.no") }]} bind:value={kept} label={t("quarryform.remove.still.ask")} /></div>
  {/if}
  {#if what === "ship" && full && !still}
    <label class="set-field">
      {t("quarryform.remove.aboard", { aboard })}
      <select class="set-select" bind:value={fate}>
        <option value="lost">{t("quarryform.remove.fate.lost_with")}</option>
        {#each others as s (s.id)}<option value={s.id}>{t("quarryform.remove.fate.moved", { to: s.name })}</option>{/each}
        {#if taken.length || some}<option value="station">{t("quarryform.remove.fate.station", { leaves: leaves(true) })}</option>{/if}
      </select>
    </label>
    {#if fate === "station"}
      <PlaceField bind:value={place} label={t("quarryform.remove.station.label")} />
    {/if}
  {/if}
  <p class="small" class:warn={dirty} aria-live="polite">{dirty ? t("quarryform.save_first", { contents: t("quarry.contents.update") }) : says}</p>
  <span class="acts">
    <button type="button" class="set-btn small" onclick={onclose}>{t("kit.cancel")}</button>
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
    gap: 8px;
  }
</style>
