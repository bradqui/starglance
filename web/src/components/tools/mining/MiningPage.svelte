<script lang="ts">
  // The Mining page (decision 272.3; spaceport product/tools/mining.md, "The Mining tool"):
  // a summary, By ore and quality beside By ship and bag (side by side only with room for
  // both), Update contents in a fixed place beneath the ship cards with one result line
  // under it, bags not in a ship, and your rates.
  import { when } from "../../../lib/tools.svelte";
  import {
    addUp,
    auec,
    bagNames,
    bagRows,
    bandOf,
    miningCall,
    scu,
    type MiningState,
  } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import Ask from "../../settings/Ask.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Toggle from "../../settings/Toggle.svelte";
  import ContentsEditor from "./ContentsEditor.svelte";
  import ShipCard from "./ShipCard.svelte";

  let { m, now, running, writes }: { m: MiningState; now: number; running: boolean; writes: boolean } = $props();

  // ---------------------------------------------------------------- summary
  const held = $derived(addUp([...m.ships.map((s) => s.lines), ...m.bags.map((b) => b.lines)]));
  const aboard = $derived(held.reduce((x, l) => x + l.amount, 0));
  const inert = $derived(held.filter((l) => l.kind === "inert").reduce((x, l) => x + l.amount, 0));
  const heldValue = $derived(held.reduce((x, l) => x + (l.kind === "inert" ? 0 : l.amount * (m.rates[l.what] ?? 0)), 0));
  const unratedHeld = $derived(held.some((l) => l.kind !== "inert" && m.rates[l.what] == null));

  // ---------------------------------------------------------------- by ore and quality
  let unit = $state<"scu" | "auec">("scu");
  const BANDS = $derived([...m.bands.map((b) => b.id as string), "na"]);
  const matrix = $derived.by(() => {
    const ores = [...new Set(held.filter((l) => l.kind !== "inert").map((l) => l.what))].sort();
    const cell = (what: string, band: string) =>
      held.filter((l) => l.what === what && l.kind !== "inert" && bandOf(l.quality, m.bands) === band).reduce((x, l) => x + l.amount, 0);
    return ores.map((what) => ({ what, cells: BANDS.map((b) => cell(what, b)) }));
  });
  const shownBands = $derived(BANDS.filter((_, i) => matrix.some((r) => r.cells[i] > 0.0005)));
  const val = (what: string, amount: number) => (unit === "scu" ? scu(amount) : m.rates[what] != null ? auec(amount * m.rates[what]) : "–");

  // ---------------------------------------------------------------- the editor's pick
  const firstShip = $derived(m.ships.find((s) => s.aboard) ?? m.ships.find((s) => s.role === "mining") ?? m.ships[0]);
  let chosen = $state<{ kind: "ship" | "bag"; id: string } | null>(null);
  const pick = $derived.by(() => {
    const c = chosen;
    if (c && (c.kind === "ship" ? m.ships.some((s) => s.id === c.id) : m.bags.some((b) => b.id === c.id))) return c;
    return firstShip ? { kind: "ship" as const, id: firstShip.id } : null;
  });
  let dirty = $state(false);
  let blocked = $state("");
  function choose(p: { kind: "ship" | "bag"; id: string }) {
    if (pick && pick.kind === p.kind && pick.id === p.id) return;
    if (dirty) {
      blocked = "Save or undo these changes first.";
      return;
    }
    blocked = "";
    chosen = p;
  }
  $effect(() => {
    if (!dirty) blocked = "";
  });
  const pickedBag = $derived(pick?.kind === "bag" ? m.bags.find((b) => b.id === pick.id) : undefined);

  // ---------------------------------------------------------------- actions
  let error = $state("");
  let busy = $state(false);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    error = "";
    try {
      await miningCall(body);
      return true;
    } catch (e) {
      error = (e as Error).message;
      return false;
    } finally {
      busy = false;
    }
  }

  // + Ship
  let addingShip = $state(false);
  let shipName = $state("");
  let shipType = $state("");
  let shipRole = $state<"mining" | "carrier">("mining");
  let shipRack = $state(4);
  let shipBagType = $state("");
  function openShip() {
    const seen = m.seen_ship && !m.ships.some((s) => s.type === m.seen_ship) ? m.seen_ship : "";
    shipType = seen;
    shipName = seen.split(" ").slice(1).join(" ") || seen;
    shipRole = "mining";
    shipRack = 4;
    shipBagType = m.bag_types[0]?.id ?? "";
    addingShip = true;
  }
  async function saveShip() {
    const ok = await call({
      action: "ship_add",
      name: shipName,
      type: shipType,
      role: shipRole,
      rack: shipRole === "mining" ? shipRack : 0,
      bag_type: shipRole === "mining" && shipBagType ? shipBagType : null,
    });
    if (ok) addingShip = false;
  }

  // + Bags: type, how many, where.
  let addingBags = $state(false);
  let bagType = $state("");
  let bagCount = $state(4);
  let bagWhere = $state("");
  let bagHow = $state<"attached" | "stowed">("stowed");
  let bagPlace = $state("");
  let newTypeName = $state("");
  let newTypeCap = $state(12);
  const typeChoices = $derived([
    ...m.bag_types.map((t) => ({ id: t.id, label: `${t.name} · ${t.capacity} SCU` })),
    ...m.bag_presets
      .filter((p) => !m.bag_types.some((t) => t.name === p.name))
      .map((p) => ({ id: `preset:${p.name}`, label: `${p.name} · ${p.capacity} SCU` })),
    { id: "new", label: "Another type…" },
  ]);
  function openBags(shipId?: string) {
    const ship = m.ships.find((s) => s.id === shipId);
    bagWhere = shipId ?? m.ships[0]?.id ?? "station";
    const free = !ship ? 0 : ship.rack == null ? (ship.role === "mining" ? 4 : 0) : ship.rack - m.bags.filter((b) => b.in === ship.id && b.how === "attached").length;
    bagHow = ship && free > 0 ? "attached" : "stowed";
    bagCount = ship && free > 0 ? free : 4;
    bagType = (ship?.bag_type && m.bag_types.some((t) => t.id === ship.bag_type) ? ship.bag_type : typeChoices[0]?.id) ?? "new";
    bagPlace = "";
    addingBags = true;
  }
  async function saveBags() {
    let tid = bagType;
    if (tid === "new" || tid.startsWith("preset:")) {
      const preset = m.bag_presets.find((p) => `preset:${p.name}` === tid);
      const name = preset?.name ?? newTypeName;
      const capacity = preset?.capacity ?? newTypeCap;
      busy = true;
      try {
        const r = (await miningCall({ action: "bag_type", name, capacity })) as { result: { id: string } };
        tid = r.result.id;
      } catch (e) {
        error = (e as Error).message;
        busy = false;
        return;
      }
      busy = false;
    }
    const station = bagWhere === "station";
    const ok = await call({
      action: "bags_add",
      type: tid,
      count: bagCount,
      ship: station ? null : bagWhere,
      how: station ? "station" : bagHow,
      place: station ? bagPlace : null,
    });
    if (ok) addingBags = false;
  }

  // A picked bag's moves.
  let moveTo = $state("");
  let moveHow = $state<"attached" | "stowed">("stowed");
  let movePlace = $state("");
  let moving = $state(false);
  function openMove() {
    moveTo = m.ships.find((s) => s.id !== pickedBag?.in)?.id ?? m.ships[0]?.id ?? "station";
    moveHow = "stowed";
    movePlace = "";
    moving = true;
  }
  async function saveMove() {
    if (!pickedBag) return;
    const station = moveTo === "station";
    const ok = await call({
      action: "bags_move",
      ids: [pickedBag.id],
      to: station ? null : moveTo,
      how: station ? "station" : moveHow,
      place: station ? movePlace : null,
    });
    if (ok) moving = false;
  }

  // Bags not in a ship: in transit, or at a station.
  const loose = $derived(m.bags.filter((b) => b.in == null));

  // Rates: the ores you have or mined, and any with a rate.
  let extra = $state<string[]>([]);
  const rateOres = $derived(
    [
      ...new Set([
        ...held.filter((l) => l.kind !== "inert").map((l) => l.what),
        ...Object.keys(m.rates),
        ...(m.session?.lines.map((l) => l.what) ?? []),
        ...extra,
      ]),
    ].sort(),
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
</script>

<div class="mining">
  <div class="kpis num" aria-label="Summary">
    <div><span class="label">Aboard</span><span class="v">{scu(aboard)} <small>SCU</small></span><span class="sub">{m.ships.length} ship{m.ships.length === 1 ? "" : "s"}, {m.bags.length} bag{m.bags.length === 1 ? "" : "s"}</span></div>
    <div><span class="label">Inert</span><span class="v">{aboard > 0 ? Math.round((inert / aboard) * 100) : 0}<small>%</small></span><span class="sub">{scu(inert)} SCU, no value</span></div>
    <div>
      <span class="label">Mined this session</span>
      {#if m.session}
        <span class="v">{scu(m.session.ore)} <small>SCU</small></span><span class="sub">≈ {auec(m.session.value)} aUEC{m.session.unrated > 0 ? `, ${scu(m.session.unrated)} SCU unrated` : ""}</span>
      {:else}
        <span class="v muted">–</span><span class="sub">No session running</span>
      {/if}
    </div>
    <div><span class="label">Worth now</span><span class="v">≈ {auec(heldValue)}</span><span class="sub">aUEC at your rates{unratedHeld ? ", some unrated" : ""}</span></div>
  </div>

  <div class="split">
    <section class="card" aria-label="By ore and quality">
      <div class="row">
        <span class="label">By ore and quality</span>
        <Seg options={[{ id: "scu", label: "SCU" }, { id: "auec", label: "aUEC" }]} bind:value={unit} label="Show" />
      </div>
      {#if matrix.length}
        <div class="mx">
          <table>
            <thead><tr><th scope="col">Ore</th>{#each shownBands as b (b)}<th scope="col">{b === "na" ? "Not entered" : (m.bands.find((x) => x.id === b)?.label ?? b)}</th>{/each}<th scope="col">Total</th></tr></thead>
            <tbody>
              {#each matrix as r (r.what)}
                <tr>
                  <th scope="row">{r.what}</th>
                  {#each shownBands as b (b)}{@const v = r.cells[BANDS.indexOf(b)]}<td class:z={v < 0.0005}>{v < 0.0005 ? "·" : val(r.what, v)}</td>{/each}
                  <td class="tot">{val(r.what, r.cells.reduce((x, y) => x + y, 0))}</td>
                </tr>
              {/each}
              <tr class="inert"><th scope="row">{m.inert}</th><td colspan={shownBands.length} class="z">no quality, no value</td><td class="tot">{unit === "scu" ? scu(inert) : "–"}</td></tr>
            </tbody>
          </table>
        </div>
      {:else}
        <p class="muted small">No ore aboard yet. Update contents copies it from the game's cargo panel.</p>
      {/if}
      <p class="muted small">What you hold now, in your ships and bags. Moving it changes nothing here; mined is the session's.</p>
    </section>

    <section class="card" aria-label="By ship and bag">
      <div class="row">
        <span class="label">By ship and bag</span>
        {#if writes}
          <span class="btns">
            <button type="button" class="set-btn small" onclick={() => openBags()}>+ Bags</button>
            <button type="button" class="set-btn small" onclick={openShip}>+ Ship</button>
          </span>
        {/if}
      </div>
      {#if addingShip}
        <div class="form" transition:fold>
          <label class="set-field">The game's name for it<input class="set-input" bind:value={shipType} placeholder="MISC Prospector" /></label>
          <label class="set-field">Your name for it<input class="set-input" bind:value={shipName} placeholder="Prospector" /></label>
          <div class="set-field">For<Seg options={[{ id: "mining", label: "Mining" }, { id: "carrier", label: "Carrying bags" }]} bind:value={shipRole} label="What it's for" /></div>
          {#if shipRole === "mining"}
            <label class="set-field">Bag slots<input class="set-input num" type="number" min="1" max="12" bind:value={shipRack} /></label>
            <label class="set-field">
              Bags it takes
              <select class="set-select" bind:value={shipBagType}>
                <option value="">Not set</option>
                {#each m.bag_types as t (t.id)}<option value={t.id}>{t.name} · {t.capacity} SCU</option>{/each}
              </select>
            </label>
          {/if}
          <p class="muted small full">{m.seen_ship ? `The game calls the ship you're in “${m.seen_ship}”. ` : ""}The game's name lets Starglance know when you're in it.</p>
          <span class="btns full">
            <button type="button" class="set-btn" onclick={() => (addingShip = false)}>Cancel</button>
            <button type="button" class="set-btn primary" disabled={busy || !shipName.trim() || !shipType.trim()} onclick={saveShip}>Add ship</button>
          </span>
        </div>
      {/if}
      {#if addingBags}
        <div class="form" transition:fold>
          <label class="set-field">
            Type
            <select class="set-select" bind:value={bagType}>
              {#each typeChoices as t (t.id)}<option value={t.id}>{t.label}</option>{/each}
            </select>
          </label>
          {#if bagType === "new"}
            <label class="set-field">Its name<input class="set-input" bind:value={newTypeName} placeholder="MOLE bag" /></label>
            <label class="set-field">Capacity, SCU<input class="set-input num" type="number" min="1" step="0.5" bind:value={newTypeCap} /></label>
          {/if}
          <label class="set-field">How many<input class="set-input num" type="number" min="1" max="64" bind:value={bagCount} /></label>
          <label class="set-field">
            Where
            <select class="set-select" bind:value={bagWhere}>
              {#each m.ships as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
              <option value="station">At a station</option>
            </select>
          </label>
          {#if bagWhere === "station"}
            <label class="set-field">Which station<input class="set-input" bind:value={bagPlace} placeholder="ARC-L1" /></label>
          {:else if m.ships.find((s) => s.id === bagWhere)?.role === "mining"}
            <div class="set-field">On the ship<Seg options={[{ id: "attached", label: "On the rack" }, { id: "stowed", label: "Stowed" }]} bind:value={bagHow} label="How" /></div>
          {/if}
          <p class="muted small full">Bags you already have that are full: add them, then Update contents of each bag. They're ore you had, not mined.</p>
          <span class="btns full">
            <button type="button" class="set-btn" onclick={() => (addingBags = false)}>Cancel</button>
            <button type="button" class="set-btn primary" disabled={busy || bagCount < 1 || (bagType === "new" && !newTypeName.trim())} onclick={saveBags}>Add bags</button>
          </span>
        </div>
      {/if}
      {#if !m.ships.length && !addingShip}
        <p class="muted small">
          {writes
            ? "Add the ships you mine with and the one you carry bags in. Each has its own hold; bags come after."
            : "No ships yet. They're added on the PC, or from a device with Full control."}
        </p>
      {/if}
      <div class="ships">
        {#each m.ships as s (s.id)}
          <ShipCard {m} ship={s} {now} {pick} {writes} onpick={choose} onaddbags={(id) => openBags(id)} onresult={(e) => (error = e)} />
        {/each}
      </div>
      {#if loose.length}
        <div class="loose">
          <span class="label">Not in a ship</span>
          {#each bagRows(loose) as r (r.kind === "one" ? r.bag.id : r.key)}
            {@const list = r.kind === "one" ? [r.bag] : r.bags}
            <button type="button" class="looseb" class:on={pick?.kind === "bag" && list.some((b) => b.id === pick?.id)} onclick={() => choose({ kind: "bag", id: list[0].id })}>
              <span>{bagNames(list)}{list.length > 1 ? ` ×${list.length}` : ""}</span>
              <span class="muted">{list[0].how === "transit" ? "In transit" : "At"} {list[0].place ?? "an unknown place"}{list[0].last_known ? ` · ${when(list[0].last_known, now)}` : ""}</span>
              <span class="num">{scu(list.reduce((x, b) => x + b.fill, 0))} SCU</span>
            </button>
          {/each}
        </div>
      {/if}

      {#if pick}
        <!-- Always a line here, so the editor under it never moves when the pick changes. -->
        {#if !(pickedBag && writes)}
          <div class="bagacts"><span class="label">{pickedBag ? `${pickedBag.name} · ${pickedBag.type_name}, ${scu(pickedBag.capacity)} SCU` : `${m.ships.find((s) => s.id === pick.id)?.name ?? ""} · the whole ship`}</span></div>
        {:else}
          <div class="bagacts">
            <span class="label">{pickedBag.name} · {pickedBag.type_name}, {scu(pickedBag.capacity)} SCU</span>
            {#if moving}
              <select class="set-select" aria-label="Move to" bind:value={moveTo}>
                {#each m.ships as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
                <option value="station">A station</option>
              </select>
              {#if moveTo === "station"}
                <input class="set-input place" aria-label="Which station" placeholder="ARC-L1" bind:value={movePlace} />
              {:else if m.ships.find((s) => s.id === moveTo)?.role === "mining"}
                <Seg options={[{ id: "attached", label: "On the rack" }, { id: "stowed", label: "Stowed" }]} bind:value={moveHow} label="How" />
              {/if}
              <button type="button" class="set-btn small" onclick={() => (moving = false)}>Cancel</button>
              <button type="button" class="set-btn small primary" disabled={busy || (moveTo === "station" && !movePlace.trim())} onclick={saveMove}>Move</button>
            {:else}
              <button type="button" class="set-btn small" onclick={openMove}>Move…</button>
              {#if pickedBag.in}<button type="button" class="set-btn small" disabled={busy} onclick={() => call({ action: "bags_move", ids: [pickedBag.id], to: null, how: "transit" })}>Detach</button>{/if}
              {#if pickedBag.fill < 0.0005}
                <Ask class="set-btn small danger" label="Remove" question="Remove {pickedBag.name}?" yes="Remove it" no="Keep it" danger onyes={() => call({ action: "bag_remove", id: pickedBag.id })} />
              {/if}
            {/if}
          </div>
        {/if}
        <ContentsEditor {m} target={pick} {running} {writes} bind:dirty {blocked} />
      {/if}
      <!-- Its room is kept so nothing jumps; it's drawn only when it has something to say. -->
      <div class="result" class:said={!!error || !!m.result} aria-live="polite">
        {#key error || m.result?.lines.join("\n")}
          {#if error}
            <p class="warn">{error}</p>
          {:else if m.result}
            {#each m.result.lines as l, i (i)}<p>{l}</p>{/each}
          {/if}
        {/key}
      </div>
    </section>
  </div>

  {#if m.captures}
    <!-- Capture Cargo's own screenshots (decision 280.3): the game keeps every one, so here's
         how many are left and a way to delete them, never the player's own. -->
    <section class="card" aria-label="Screenshots">
      <div class="row">
        <span class="label">Screenshots</span>
        <span class="muted small">Only the ones Capture Cargo had the game take; never your own.</span>
      </div>
      <div class="shots">
        <span>
          {#if m.captures.count}
            <span class="num">{m.captures.count}</span> screenshot{m.captures.count === 1 ? "" : "s"} in the game's folder,
            <span class="num">{(m.captures.bytes / 1_048_576).toFixed(1)}</span> MB{#if m.captures.session}, {m.captures.session} this session{/if}.
          {:else}
            None kept. Capture Cargo's screenshots stay in the game's screenshots folder until you delete them here, or switch on deleting them once read.
          {/if}
        </span>
        {#if writes && m.captures.count}
          <Ask class="set-btn small" label="Delete them" question="Delete {m.captures.count} screenshot{m.captures.count === 1 ? '' : 's'}?" yes="Delete them" no="Keep them" danger onyes={() => call({ action: "captures_delete" })} />
        {/if}
      </div>
      {#if writes}
        <Toggle label="Delete each one once it's read" hint="Off: they stay in the game's screenshots folder until you delete them here." checked={m.captures.auto_delete} onchange={(on) => call({ action: "captures_auto", on })} />
      {/if}
    </section>
  {/if}

  <section class="card" aria-label="Rates">
    <div class="row"><span class="label">Your rates</span><span class="muted small">aUEC per SCU of raw ore: what a run is worth until you sell</span></div>
    <div class="rates">
      {#each rateOres as what (what)}
        <label class="rate">
          <span>{what}</span>
          <input
            class="set-input num"
            inputmode="numeric"
            placeholder="No rate"
            readonly={!writes}
            value={rateDraft[what] ?? (m.rates[what] != null ? String(m.rates[what]) : "")}
            oninput={(e) => (rateDraft = { ...rateDraft, [what]: (e.currentTarget as HTMLInputElement).value })}
            onchange={() => saveRate(what)}
          />
        </label>
      {/each}
      {#if writes}
        <span class="rate">
          <input class="set-input" list="sg-rate-ores" placeholder="Another ore" aria-label="Another ore" bind:value={newRateOre} />
          <datalist id="sg-rate-ores">{#each m.ores as o (o)}<option value={o}></option>{/each}</datalist>
          <button
            type="button"
            class="set-btn small"
            disabled={!newRateOre.trim()}
            onclick={() => {
              extra = [...extra, newRateOre.trim()];
              newRateOre = "";
            }}>Add</button
          >
        </span>
      {/if}
    </div>
    <p class="muted small">A mined line keeps the rate it was valued at, so changing one never rewrites a run.</p>
  </section>
</div>

<style>
  .mining {
    display: flex;
    flex-direction: column;
    gap: 12px;
    container-type: inline-size;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px 12px;
    flex-wrap: wrap;
  }
  .btns {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  .warn {
    color: var(--warn);
  }
  .kpis {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px 14px;
  }
  @container (max-width: 640px) {
    .kpis {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  .kpis > div {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .v {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.3rem;
  }
  .v small {
    font-size: 0.75rem;
    color: var(--text-3);
    font-weight: 400;
  }
  .sub {
    font-size: 0.76rem;
    color: var(--text-3);
  }
  .split {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
    align-items: start;
  }
  @container (min-width: 1180px) {
    .split {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
    }
  }
  .mx {
    overflow-x: auto;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    font-size: 0.84rem;
    font-variant-numeric: tabular-nums;
  }
  th,
  td {
    padding: 5px 8px;
    border-bottom: 1px solid var(--line);
    text-align: right;
    white-space: nowrap;
  }
  thead th {
    font-size: 0.66rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
    font-weight: 600;
  }
  thead th:first-child,
  tbody th {
    text-align: left;
  }
  tbody th {
    font-weight: 500;
  }
  td.z {
    color: var(--text-3);
  }
  td.tot {
    font-weight: 600;
  }
  tr.inert td.z {
    text-align: left;
    font-style: italic;
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 8px 10px;
    padding: 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
  }
  .form .full {
    grid-column: 1 / -1;
  }
  .ships {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .loose {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .looseb {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: 9em minmax(0, 1fr) auto;
    gap: 10px;
    padding: 4px 6px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    font-size: 0.82rem;
    transition: background-color var(--quick);
  }
  @media (hover: hover) {
    .looseb:hover {
      background: var(--bg-2);
    }
  }
  .looseb.on {
    background: var(--accent-dim);
    outline: 1px solid var(--accent);
  }
  .looseb:focus-visible {
    outline: 2px solid var(--accent);
  }
  .bagacts {
    min-height: 28px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .bagacts .place {
    width: 10em;
  }
  .result {
    min-height: 1.6em;
    border-left: 3px solid transparent;
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    padding: 6px 10px;
    font-size: 0.84rem;
  }
  .result.said {
    border-left-color: var(--good);
    background: var(--bg-2);
  }
  .result p {
    margin: 0;
    animation: appear var(--quick) var(--come);
  }
  .shots {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
  }
  .rates {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 6px 14px;
  }
  .rate {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 8em;
    gap: 8px;
    align-items: center;
    font-size: 0.84rem;
  }
  .rate .set-input {
    text-align: right;
  }
</style>
