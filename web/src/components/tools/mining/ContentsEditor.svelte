<script lang="ts">
  // Update contents (decision 272.2; spaceport product/tools.md, "Entering"): copy what the
  // game's cargo panel shows, only what changed. It starts from what the app thinks is there,
  // marks changed lines, and sums the change by Save. A ship is updated as a whole (what's
  // new is split across its attached bags); one bag is entered exactly. Each line is an ore at
  // the quality the game shows (Bexalite 382), as it's kept: bands are only for showing.
  import {
    bagNames,
    bandOf,
    parseQuality,
    qualityLabel,
    lineKey,
    lineOrder,
    miningCall,
    oreColour,
    scu,
    shipLines,
    type MiningState,
    type MLine,
    type ReadSuggestion,
  } from "../../../lib/mining";
  import { tick } from "svelte";
  import { fold } from "../../../lib/motion";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { duration } from "../../../lib/tools.svelte";

  let {
    m,
    target,
    running,
    writes,
    dirty = $bindable(false),
    blocked = "",
    slots = {},
    onpick,
    capture = false,
    onsaved,
    said = [],
    failed = "",
  }: {
    /** Capture Cargo as soon as it opens (the Now card's button on a phone). */
    capture?: boolean;
    /** A save went through (a sheet closes). */
    onsaved?: () => void;
    /** What the last save wrote (decision 272.3's one result line). */
    said?: string[];
    /** Something else in the panel that went wrong (a bag's move). */
    failed?: string;
    /** Each ore's colour slot (decision 289.1). */
    slots?: Record<string, number>;
    /** Pick another ship or bag (the chips over the lines); absent: no chips. */
    onpick?: (p: { kind: "ship" | "bag"; id: string }) => void;
    m: MiningState;
    target: { kind: "ship" | "bag"; id: string };
    /** A mining session runs: what's new is mined. */
    running: boolean;
    writes: boolean;
    dirty?: boolean;
    /** Why the pick didn't change (unsaved changes here). */
    blocked?: string;
  } = $props();

  const ship = $derived(target.kind === "ship" ? m.ships.find((s) => s.id === target.id) : undefined);
  const bag = $derived(target.kind === "bag" ? m.bags.find((b) => b.id === target.id) : undefined);
  const name = $derived(ship?.name ?? bag?.name ?? "");
  const attached = $derived(ship ? m.bags.filter((b) => b.in === ship.id && b.how === "attached") : []);
  const base = $derived<MLine[]>(ship ? shipLines(m, ship) : (bag?.lines ?? []));

  // What's being updated, as chips (decision 289.1): the whole ship, then each bag on its
  // rack, entered exactly; for a bag out of a ship, just the bag.
  const home = $derived(ship ?? (bag?.in ? m.ships.find((s) => s.id === bag.in) : undefined));
  const scopes = $derived(
    home
      ? [
          { kind: "ship" as const, id: home.id, label: `${home.name} · whole ship` },
          ...m.bags.filter((b) => b.in === home.id && b.how === "attached").map((b) => ({ kind: "bag" as const, id: b.id, label: b.name })),
        ]
      : bag
        ? [{ kind: "bag" as const, id: bag.id, label: bag.name }]
        : [],
  );
  let clock = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (clock = Date.now()), 30000);
    return () => clearInterval(t);
  });
  const saved = $derived(ship?.updated ?? bag?.entered ?? null);

  /** Typed amounts by line, and lines added here; reset when the target or its contents change. */
  let draft = $state<Record<string, string>>({});
  let added = $state<MLine[]>([]);
  let baseSig = "";
  $effect(() => {
    const sig = `${target.kind}:${target.id}:${base.map((l) => `${lineKey(l)}=${l.amount}`).join(";")}`;
    if (sig !== baseSig) {
      baseSig = sig;
      reset();
    }
  });
  function reset() {
    draft = {};
    added = [];
    readNote = null;
  }
  $effect(() => {
    void target.id;
    footRoom = 0;
  });

  const inertLine: MLine = $derived({ what: m.inert, kind: "inert", quality: null, amount: 0 });
  const rows = $derived.by(() => {
    const list = [...base, ...added.filter((a) => !base.some((b) => lineKey(b) === lineKey(a)))];
    if (!list.some((l) => l.kind === "inert")) list.push(inertLine);
    return list.sort(lineOrder);
  });
  function was(l: MLine): number {
    return base.find((b) => lineKey(b) === lineKey(l))?.amount ?? 0;
  }
  function value(l: MLine): number {
    const k = lineKey(l);
    if (k in draft) {
      const v = parseFloat(draft[k]);
      return Number.isFinite(v) && v >= 0 ? v : NaN;
    }
    return was(l);
  }
  function shown(l: MLine): string {
    const k = lineKey(l);
    return k in draft ? draft[k] : scu(was(l)).replace(/\.?0+$/, "") || "0";
  }
  function set(l: MLine, v: string) {
    draft = { ...draft, [lineKey(l)]: v };
  }
  function step(l: MLine, by: number) {
    const v = value(l);
    set(l, String(Math.max(0, Math.round(((Number.isNaN(v) ? 0 : v) + by) * 100) / 100)));
  }
  const delta = (l: MLine) => value(l) - was(l);
  const changed = (l: MLine) => Number.isNaN(value(l)) || Math.abs(delta(l)) >= 0.005;
  const bad = $derived(rows.some((l) => Number.isNaN(value(l))));
  $effect(() => {
    dirty = rows.some(changed) || added.length > 0;
  });

  const summary = $derived.by(() => {
    let ore = 0,
      inert = 0;
    for (const l of rows) {
      if (Number.isNaN(value(l))) continue;
      if (l.kind === "inert") inert += delta(l);
      else ore += delta(l);
    }
    const sign = (x: number) => (x >= 0 ? "+" : "−") + scu(Math.abs(x));
    const parts = [];
    if (Math.abs(ore) >= 0.005) parts.push(`ore ${sign(ore)}`);
    if (Math.abs(inert) >= 0.005) parts.push(`inert ${sign(inert)}`);
    return parts.length ? parts.join(" · ") : "No changes yet";
  });

  /** More than it can hold: a typo, most likely (never refused: the bags' sizes are entered too). */
  const over = $derived.by(() => {
    const total = rows.reduce((x, l) => x + (Number.isNaN(value(l)) ? 0 : value(l)), 0);
    if (bag) return total > bag.capacity + 0.005 ? `More than ${bag.name} holds (${scu(bag.capacity)} SCU): check the numbers.` : "";
    if (!ship || ship.role !== "mining") return "";
    const inShip = m.bags.filter((b) => b.in === ship.id);
    const cap = inShip.reduce((x, b) => x + b.capacity, 0);
    return inShip.length && total > cap + 0.005 ? `More than its bags hold (${scu(cap)} SCU): check the numbers.` : "";
  });

  const note = $derived.by(() => {
    if (bag) {
      const mates = m.bags.filter((b) => bag.mates.includes(b.id) && !b.entered);
      return mates.length
        ? `Entered exactly. What it gained comes from ${bagNames(mates)} first (they shared its splits); only the rest is new.`
        : "Entered exactly.";
    }
    if (!attached.length)
      return ship?.role === "mining"
        ? running
          ? "No bags attached: what's new goes in its own hold, and is mined."
          : "No bags attached: what's new goes in its own hold. No session is running, so it isn't counted as mined."
        : "A carrier: what's new goes in its own hold, as ore you already had, not mined.";
    const split = attached.length > 1 ? `split across ${bagNames(attached)} by capacity` : `into ${attached[0].name}`;
    return running
      ? `The whole ship, as the game's cargo panel shows it. What's new is ${split}, and mined.`
      : `The whole ship. What's new is ${split}. No session is running, so it isn't counted as mined.`;
  });

  /** A typed name as the game spells it, when it's one of its ores or inert. */
  function canonical(what: string): string {
    const w = what.trim();
    return [...m.ores, m.inert].find((o) => o.toLowerCase() === w.toLowerCase()) ?? w;
  }
  const unknown = (l: MLine) => l.kind !== "inert" && l.what.startsWith("Unknown ore");

  // Renaming a line (an ore or quality Capture Cargo got wrong, or a typo): its amount
  // moves to the line it becomes. A line that's new here is replaced; one the ship has goes
  // to 0, so saving takes it off and puts the other on.
  let renaming = $state<string | null>(null);
  let renWhat = $state("");
  let renQuality = $state("");
  const renInert = $derived(canonical(renWhat) === m.inert);
  const renQ = $derived(renInert ? null : parseQuality(renQuality));
  const renBad = $derived(
    !renWhat.trim() ? "Which ore?" : Number.isNaN(renQ) ? "Quality is a whole number, 0 to 1000, or empty." : "",
  );
  function startRename(l: MLine) {
    renaming = lineKey(l);
    renWhat = unknown(l) ? "" : l.what;
    renQuality = l.quality == null ? "" : String(l.quality);
  }
  function applyRename(l: MLine) {
    if (renBad) return;
    const what = canonical(renWhat);
    const to: MLine = renInert
      ? { what: m.inert, kind: "inert", quality: null, amount: 0 }
      : { what, kind: "ore", quality: renQ as number | null, amount: 0 };
    const from = lineKey(l);
    const toKey = lineKey(to);
    if (toKey !== from) {
      const moved = shown(l);
      const next = { ...draft };
      if (base.some((b) => lineKey(b) === from)) next[from] = "0";
      else {
        added = added.filter((a) => lineKey(a) !== from);
        delete next[from];
      }
      if (!rows.some((r) => lineKey(r) === toKey) && !added.some((a) => lineKey(a) === toKey)) added = [...added, to];
      next[toKey] = moved;
      draft = next;
    }
    renaming = null;
  }

  // + Add a line: an ore at a quality not listed, as the panel shows it (name, quality, SCU).
  let adding = $state(false);
  let newWhat = $state("");
  let newQuality = $state("");
  let newAmount = $state("");
  const newInert = $derived(newWhat.trim().toLowerCase() === m.inert.toLowerCase());
  const newQ = $derived(newInert ? null : parseQuality(newQuality));
  const newBad = $derived.by(() => {
    if (!newWhat.trim()) return "";
    if (Number.isNaN(newQ)) return "Quality is a whole number, 0 to 1000, as the panel shows it.";
    const a = newAmount.trim();
    if (a && !(Number.isFinite(parseFloat(a)) && parseFloat(a) >= 0)) return "SCU is a number.";
    return "";
  });
  function addLine() {
    const what = newWhat.trim();
    if (!what || newBad) return;
    const l: MLine = newInert
      ? { what: m.inert, kind: "inert", quality: null, amount: 0 }
      : { what: canonical(what), kind: "ore", quality: newQ as number | null, amount: 0 };
    if (!rows.some((r) => lineKey(r) === lineKey(l))) added = [...added, l];
    if (newAmount.trim()) set(l, newAmount.trim()); // a line that's there already takes the amount
    newWhat = newQuality = newAmount = "";
    adding = false;
    void show(lineKey(l));
  }
  // The form is above the list and the line goes in the panel's order: bring it into view,
  // clear of what's pinned, ringed for a moment.
  let fresh = $state<string | null>(null);
  let freshTimer: ReturnType<typeof setTimeout> | undefined;
  let linesEl = $state<HTMLElement>();
  async function show(key: string) {
    fresh = key;
    clearTimeout(freshTimer);
    freshTimer = setTimeout(() => (fresh = null), 2000);
    await tick();
    linesEl?.querySelector(".ln.fresh")?.scrollIntoView({ block: "nearest" });
  }
  $effect(() => () => clearTimeout(freshTimer));

  /** A phone keeps Undo and Save at the bottom, under the thumb; elsewhere they're over the
   * list with the rest (decision 293.3). */
  const low = $derived(phone.on);
  // A long result makes its room; the next tap on a line mustn't take it back, moving the
  // list under the finger. So over the list the room only grows, until what's updated changes.
  let footH = $state(0);
  let footRoom = $state(0);
  $effect(() => {
    if (footH > footRoom) footRoom = footH;
  });

  // Capture Cargo (decision 280.1): the game takes its own screenshot (Print Screen, pressed
  // through Actions) and the agent reads its cargo panel, as unsaved changes here. A
  // suggestion only: the player checks every line against the game and saves.
  // A phone or tablet presses the game's key while the game is in front on the PC: one tap.
  // On the PC itself, clicking puts Starglance in front, so the key can't go to the game: it
  // reads the newest screenshot, or counts down while you switch back (decision 280.3).
  const onPC = !view.remote;
  const CAPTURE_HELP = onPC
    ? "Reads the cargo list in a screenshot from the game, with OCR, to suggest updates to your cargo. You check them and save. Read last screenshot: press Print Screen in your mining ship's mining view first. Capture in 5 s: click it, switch back to the game, and the screenshot is taken when the countdown ends. No data leaves your PC. For best results, have a black background (empty space) behind the cargo list."
    : "Uses the game's own screenshot to capture the cargo list shown in your mining ship's mining view, and reads it with OCR to suggest updates to your cargo. You check them and save. No data leaves your PC. For best results, have a black background (empty space) behind the cargo list.";
  const COUNTDOWN_S = 5;
  let countdown = $state(0);
  let reading = $state(false);
  let readNote = $state<{ taken: number; complete: boolean; notes: string[] } | null>(null);
  async function readScreen(how: "capture" | "read" | "countdown" = "capture") {
    if (!ship || reading) return;
    reading = true;
    error = "";
    let tick: ReturnType<typeof setInterval> | undefined;
    if (how === "countdown") {
      countdown = COUNTDOWN_S;
      tick = setInterval(() => (countdown = Math.max(0, countdown - 1)), 1000);
    }
    try {
      const body = how === "read" ? { action: "read", ship: ship.id } : { action: "capture", ship: ship.id, ...(how === "countdown" ? { delay: COUNTDOWN_S } : {}) };
      const r = (await miningCall(body)) as unknown as { suggestion: ReadSuggestion };
      const s = r.suggestion;
      const keys = new Set<string>();
      const more: MLine[] = [];
      const next: Record<string, string> = {};
      const place = (l: MLine, amount: string) => {
        const k = lineKey(l);
        keys.add(k);
        if (!rows.some((x) => lineKey(x) === k) && !more.some((x) => lineKey(x) === k)) more.push(l);
        next[k] = amount;
      };
      for (const l of s.lines) place({ what: l.what, kind: l.kind, quality: l.quality, amount: 0 }, String(l.amount));
      for (const l of s.unread) place({ what: l.what, kind: l.kind, quality: l.quality, amount: 0 }, "");
      // Everything was read and adds up: what the panel no longer shows is gone. Otherwise
      // lines that weren't read keep what they had.
      if (s.complete) for (const l of rows) if (!keys.has(lineKey(l))) next[lineKey(l)] = "0";
      added = [...added, ...more];
      draft = next;
      readNote = { taken: s.taken, complete: s.complete, notes: s.notes };
    } catch (e) {
      error = (e as Error).message;
    } finally {
      clearInterval(tick);
      countdown = 0;
      reading = false;
    }
  }

  // Opened by the Now card's Capture Cargo (a phone): capture straight away, once.
  let captured = false;
  $effect(() => {
    if (capture && !captured && ship) {
      captured = true;
      readScreen(onPC ? "read" : "capture");
    }
  });

  let busy = $state(false);
  let error = $state("");
  async function save() {
    if (bad || busy) return;
    busy = true;
    error = "";
    try {
      const lines = rows
        .map((l) => ({ what: l.what, kind: l.kind, quality: l.quality, amount: Math.round(value(l) * 100) / 100 }))
        .filter((l) => l.amount > 0);
      await miningCall({ action: "update", target: target.id, lines });
      // The new state arrives in the live feed and resets the draft.
      onsaved?.();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

{#snippet saves()}
  <span class="btns">
    <button type="button" class="set-btn" disabled={!dirty || busy} onclick={reset}>Undo</button>
    <button type="button" class="set-btn primary" disabled={!dirty || bad || busy} onclick={save}>Save</button>
  </span>
{/snippet}

<!-- One place, beside Save, for what would be saved, what's wrong, and what was. -->
{#snippet says()}
  <div class="foot" class:said={!dirty && !!said.length && !blocked && !error && !failed} aria-live="polite" bind:offsetHeight={footH} style:min-height={!low && footRoom ? `${footRoom}px` : undefined}>
    {#if countdown > 0}<span>Switch to the game now: the screenshot is taken in {countdown} s.</span>
    {:else if blocked}<span class="warn">{blocked}</span>
    {:else if bad}<span class="warn">A line's amount isn't a number.</span>
    {:else if dirty}<span>{summary}</span>
    {:else if said.length && !error && !failed}
      {#key said.join("\n")}{#each said as l, i (i)}<p>{l}</p>{/each}{/key}
    {:else if !error && !failed}<span>{summary}</span>{/if}
    {#if over && !bad}<span class="warn">{over}</span>{/if}
    {#if error || failed}<span class="warn">{error || failed}</span>{/if}
  </div>
{/snippet}

<div class="editor" class:low role="group" aria-label="Update contents: {name}">
  <div class="ed-top">
    {#if onpick && scopes.length > 1}
      <span class="scopes" role="group" aria-label="What to update">
        {#each scopes as s (s.id)}
          <button type="button" class="scope" data-label={s.label} class:on={s.kind === target.kind && s.id === target.id} aria-pressed={s.kind === target.kind && s.id === target.id} onclick={() => onpick({ kind: s.kind, id: s.id })}>{s.label}</button>
        {/each}
      </span>
    {/if}
    {#if saved}<span class="muted small saved">last saved {clock - saved < 60000 ? "just now" : `${duration(clock - saved)} ago`}</span>{/if}
  </div>
  <p class="muted small">{note}</p>
  {#if writes}
    <!-- Over the list (decision 293.3): a tablet reaches all of it without scrolling. -->
    <div class="bar">
      <div class="tools">
        <button type="button" class="set-btn" aria-expanded={adding} onclick={() => (adding = !adding)}>+ Add a line</button>
        {#if ship}
          {#if onPC}
            <button type="button" class="set-btn" disabled={reading} onclick={() => readScreen("read")}>Read last screenshot</button>
            <button type="button" class="set-btn num keeps" data-label="Capture in {COUNTDOWN_S} s" disabled={reading} onclick={() => readScreen("countdown")}
              >{countdown > 0 ? `Capture in ${countdown} s` : reading ? "Capturing…" : `Capture in ${COUNTDOWN_S} s`}</button
            >
          {:else}
            <button type="button" class="set-btn keeps" data-label="Capture Cargo" disabled={reading} onclick={() => readScreen("capture")}>{reading ? "Capturing…" : "Capture Cargo"}</button>
          {/if}
          <span class="help" role="note" title={CAPTURE_HELP} aria-label="How Capture Cargo works: {CAPTURE_HELP}">?</span>
        {/if}
        {#if !low}{@render saves()}{/if}
      </div>
      {#if adding}
        <div class="adder" transition:fold>
          <input class="set-input" list="sg-ores" placeholder="Ore" aria-label="Ore" bind:value={newWhat} />
          <input
            class="set-input num q"
            inputmode="numeric"
            placeholder={newInert ? "–" : "Quality"}
            aria-label="Quality, 0 to 1000"
            disabled={newInert}
            bind:value={newQuality}
          />
          <input class="set-input num a" inputmode="decimal" placeholder="SCU" aria-label="SCU" bind:value={newAmount} onkeydown={(e) => e.key === "Enter" && addLine()} />
          <button type="button" class="set-btn" onclick={() => (adding = false)}>Cancel</button>
          <button type="button" class="set-btn" disabled={!newWhat.trim() || !!newBad} onclick={addLine}>Add</button>
          {#if newBad}<span class="warn small">{newBad}</span>{/if}
        </div>
      {/if}
      {#if !low}{@render says()}{/if}
    </div>
  {/if}
  <div class="scroll">
  {#if readNote}
    <div class="readnote" transition:fold class:partial={!readNote.complete} role="status">
      <p>
        Read from the screenshot taken {new Date(readNote.taken).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}.
        {readNote.complete ? "Every line adds up to the panel's total." : "Not every line could be read."}
        Check each line against the game, then save.
      </p>
      {#each readNote.notes as n, i (i)}<p class="small">{n}</p>{/each}
    </div>
  {/if}
  <div class="lines" role="group" aria-label="Lines" bind:this={linesEl}>
    {#each rows as l (lineKey(l))}
      <div class="ln" class:fresh={fresh === lineKey(l)} class:ch={changed(l)} class:unknown={unknown(l)}>
        {#if writes}
          <button type="button" class="nm nmb" title="Rename: another ore or quality" aria-expanded={renaming === lineKey(l)} onclick={() => (renaming === lineKey(l) ? (renaming = null) : startRename(l))}
            ><i class="sw" style:background={oreColour(l, slots)}></i>{l.what}</button
          >
        {:else}
          <span class="nm"><i class="sw" style:background={oreColour(l, slots)}></i>{l.what}</span>
        {/if}
        <span class="band num" class:na={l.kind !== "inert" && l.quality == null} title={l.kind === "inert" ? undefined : l.quality == null ? "No quality entered" : `Shown in ${m.bands.find((b) => b.id === bandOf(l.quality, m.bands))?.label ?? ""}`}
          >{l.kind === "inert" ? "" : qualityLabel(l.quality)}</span
        >
        <span class="step">
          {#if writes}<button type="button" class="sb" aria-label="Less {l.what}" onclick={() => step(l, -0.1)}>−</button>{/if}
          <input
            class="set-input num"
            inputmode="decimal"
            aria-label="{l.what} {l.kind === 'inert' ? '' : `quality ${qualityLabel(l.quality)}`}, SCU"
            value={shown(l)}
            readonly={!writes}
            oninput={(e) => set(l, (e.currentTarget as HTMLInputElement).value)}
          />
          {#if writes}<button type="button" class="sb" aria-label="More {l.what}" onclick={() => step(l, 0.1)}>+</button>{/if}
        </span>
        <span class="dl num">{#if changed(l) && !Number.isNaN(value(l))}{delta(l) >= 0 ? "+" : "−"}{scu(Math.abs(delta(l)))}{/if}</span>
      </div>
      {#if renaming === lineKey(l)}
        <div class="rename" transition:fold>
          <input class="set-input" list="sg-ores" placeholder={unknown(l) ? l.what : "Ore"} aria-label="Ore" bind:value={renWhat} />
          <input class="set-input num q" inputmode="numeric" placeholder={renInert ? "–" : "Quality"} aria-label="Quality, 0 to 1000, or empty" disabled={renInert} bind:value={renQuality} onkeydown={(e) => e.key === "Enter" && applyRename(l)} />
          <button type="button" class="set-btn" onclick={() => (renaming = null)}>Cancel</button>
          <button type="button" class="set-btn primary" disabled={!!renBad} onclick={() => applyRename(l)}>Rename</button>
          {#if renBad && renWhat.trim()}<span class="warn small">{renBad}</span>{/if}
        </div>
      {/if}
    {/each}
  </div>
  </div>
  {#if writes}
    <datalist id="sg-ores">
      {#each m.ores as o (o)}<option value={o}></option>{/each}
      <option value={m.inert}></option>
    </datalist>
    {#if low}
      <div class="ed-foot">
        {@render says()}
        {@render saves()}
      </div>
    {/if}
  {/if}
</div>

<style>
  .editor {
    container-type: inline-size;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .saved {
    margin-left: auto;
  }
  .ed-top {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    align-items: center;
  }
  .scopes {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .scope {
    border: 1px solid var(--line-2);
    background: var(--panel-2);
    color: var(--text-2);
    border-radius: 999px;
    padding: 2px 10px;
    font: inherit;
    font-size: 0.78rem;
    cursor: pointer;
    transition:
      color var(--quick),
      background-color var(--quick),
      border-color var(--quick),
      transform var(--quick);
  }
  /* Room for the bold words, so a pick never moves the chips beside it. */
  .scope::after {
    content: attr(data-label);
    display: block;
    height: 0;
    overflow: hidden;
    visibility: hidden;
    font-weight: 600;
  }
  .scope:active {
    transform: scale(0.96);
  }
  @media (hover: hover) {
    .scope:hover {
      border-color: var(--accent);
    }
  }
  .scope.on {
    border-color: var(--accent);
    background: var(--accent-dim);
    color: var(--accent);
    font-weight: 600;
  }
  @media (pointer: coarse) {
    .scope {
      min-height: 44px;
    }
  }
  .sw {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
    margin-right: 7px;
    flex: none;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  /* One column, whatever the width: beside 44 px controls two would cut the names. */
  .lines {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
  }
  .ln {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto 3.4em;
    gap: 6px 8px;
    align-items: center;
    padding: 4px 6px;
    border-bottom: 1px solid var(--line);
    font-size: 0.86rem;
    scroll-margin: 8px 0;
    transition:
      background-color var(--quick),
      box-shadow var(--usual);
  }
  .low .ln {
    scroll-margin: calc(var(--ptop, 0px) + 8px) 0 72px; /* clear of a phone's pinned top and foot */
  }
  /* Just added: where it went in the list. */
  .ln.fresh {
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  /* A tablet's column: the quality's room goes to the name, which wraps rather than cuts. */
  @container (max-width: 520px) {
    .ln .band {
      min-width: 2.6em;
    }
    .nm {
      white-space: normal;
    }
  }
  /* Narrow: the name and change on one line, quality and stepper under them. */
  @container (max-width: 400px) {
    .ln {
      grid-template-columns: minmax(0, 1fr) auto;
      grid-template-areas: "nm nm" "band step";
    }
    .nm {
      grid-area: nm;
      white-space: normal; /* the whole first line is the name's, the change at its end */
      padding-right: 4em;
    }
    .band {
      grid-area: band;
      justify-self: start;
      text-align: left;
    }
    .step {
      grid-area: step;
    }
    .dl {
      grid-area: nm;
      justify-self: end;
    }
  }
  .ln.ch {
    background: var(--accent-dim);
  }
  .nm {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .band {
    font-size: 0.76rem;
    color: var(--text-2);
    min-width: 5.2em;
    text-align: center;
  }
  .band.na {
    color: var(--warn);
  }
  .step {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .step input {
    width: 4.6em;
    text-align: right;
    padding: 3px 6px;
  }
  .sb {
    width: 26px;
    height: 26px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    cursor: pointer;
    font: inherit;
    line-height: 1;
    transition: transform var(--quick);
  }
  .sb:active {
    transform: scale(0.96);
  }
  @media (pointer: coarse) {
    .sb,
    .step input {
      min-width: 44px;
      min-height: 44px;
    }
  }
  .dl {
    text-align: right;
    color: var(--accent);
    font-weight: 600;
    font-size: 0.8rem;
  }
  .nmb {
    display: inline-flex;
    align-items: center;
    background: none;
    border: 0;
    padding: 0;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
    text-decoration: underline dotted var(--text-3);
    text-underline-offset: 3px;
  }
  @media (pointer: coarse) {
    .nmb {
      min-height: 44px;
    }
  }
  .ln.unknown .nm {
    color: var(--warn);
  }
  .rename {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
    padding: 6px 8px 8px;
    border-bottom: 1px solid var(--line);
  }
  .rename .set-input {
    width: 12em;
  }
  .rename .set-input.q {
    width: 6.5em;
    text-align: right;
  }
  .help {
    display: inline-grid;
    place-items: center;
    width: 1.5em;
    height: 1.5em;
    border-radius: 50%;
    border: 1px solid var(--line);
    color: var(--text-2);
    font-size: 0.8rem;
    cursor: help;
  }
  @media (pointer: coarse) {
    .help {
      width: 44px;
      height: 44px;
    }
  }
  .bar {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .editor:not(.low) .bar {
    padding: 4px 0;
    border-bottom: 1px solid var(--line);
  }
  /* Only the list scrolls, so nothing passes behind the buttons and they need no background
     of their own (a player's theme may be see-through). A phone scrolls the whole sheet. */
  .editor:not(.low) {
    min-height: 0;
    padding-bottom: max(12px, env(safe-area-inset-bottom));
  }
  .editor:not(.low) .scroll {
    flex: 0 1 auto;
    min-height: 9rem;
    overflow-y: auto;
  }
  .scroll {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .scroll > :global(*) {
    flex: none;
  }
  .tools {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .tools .set-btn {
    padding-inline: 9px;
  }
  .tools .btns {
    margin-left: auto;
  }
  /* The room of its usual words, so what it says while it works moves nothing beside it. */
  .keeps {
    flex-direction: column;
    gap: 0;
  }
  .keeps::after {
    content: attr(data-label);
    height: 0;
    overflow: hidden;
    visibility: hidden;
  }
  .readnote {
    border-left: 3px solid var(--good);
    background: var(--bg-2);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    padding: 6px 10px;
    font-size: 0.84rem;
  }
  .readnote.partial {
    border-left-color: var(--warn);
  }
  .readnote p {
    margin: 0;
  }
  .adder {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .adder .set-input {
    width: 12em;
  }
  .adder .set-input.q,
  .adder .set-input.a {
    width: 6.5em;
    text-align: right;
  }
  /* A phone: what changed and Save stay at the bottom of the screen (decision 293.1). */
  .ed-foot {
    position: sticky;
    bottom: 0;
    z-index: 1;
    background: var(--bg);
    padding-bottom: max(10px, env(safe-area-inset-bottom));
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px 12px;
    flex-wrap: wrap;
    border-top: 1px solid var(--line);
    padding-top: 8px;
  }
  /* Room for two lines always, so the list under it (or Save beside it) doesn't jump. */
  .foot {
    flex: 1 1 160px;
    min-height: 2.4em;
    font-size: 0.84rem;
    color: var(--text-2);
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-sizing: border-box;
    border-left: 3px solid transparent;
  }
  .bar .foot {
    flex: none;
  }
  .foot.said {
    border-left-color: var(--good);
    padding-left: 8px;
  }
  .foot p {
    margin: 0;
    animation: appear var(--quick) var(--come);
  }
  .warn {
    color: var(--warn);
  }
  .btns {
    display: flex;
    gap: 6px;
  }
</style>
