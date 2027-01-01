<script lang="ts">
  // How: a list's steps, one under the other (decision 530.1). Which steps, and in which order, is
  // lib/steps.ts's to say; here each has its number, its activity's icon and color, what to do,
  // and its rows: what, the figures in columns, and the button that completes it. Where there's
  // no room for columns the figures are a line under the name.
  import { price, trust, type Offer } from "../../../lib/finder.svelte";
  import type { CameBy } from "../../../lib/shopping.svelte";
  import { justBought, type Purchase } from "../../../lib/justbought";
  import { t, type Key } from "../../../lib/lang/lang.svelte";
  import { lootPlaceSaid } from "../../../lib/loot";
  import { andList } from "../../../lib/mining";
  import { calm } from "../../../lib/motion";
  import { craftTime, who } from "../../../lib/recipes";
  import { boxesFor, canCraft, changeShopping, comingSaid, forName, heldAt, isGoods, lineCost, lineName, much, oreComing, progress, shopping, stopCost, takesOf, type Held, type Line, type Material, type Stop, type Where } from "../../../lib/shopping.svelte";
  import type { Step } from "../../../lib/steps";
  import { pickTool } from "../../../lib/tools.svelte";
  import T from "../../T.svelte";
  import ActivityIcon from "../ActivityIcon.svelte";
  import JustBought from "./JustBought.svelte";

  let { steps, lines, materials, known, purchases, patch, now, edits, busy, own, onpick, onenter }: {
    steps: Step[];
    /** The list's, for telling goods from a craft's material by the same name. */
    lines: Line[];
    materials: Material[];
    known: Where | null;
    /** What the game's log says you received. */
    purchases: Purchase[];
    patch: string | null | undefined;
    now: number;
    edits: boolean;
    /** The Ledger is changing. */
    busy: boolean;
    /** You have a blueprint, by the game's id; null: that can't be said from here. */
    own: ((id: string) => void) | null;
    /** Opens a line. */
    onpick: (id: string) => void;
    /** Opens one at what you got of it. */
    onenter: (id: string) => void;
  } = $props();

  // The verb is the activity's color; where the place goes is the language's business.
  const TITLES: Record<Step["way"], Key> = { buy: "req.step.buy", rent: "req.step.rent", own: "req.step.own", print: "req.step.print", loot: "req.loot.title", mine: "req.mine.title", craft: "req.craft.title" };
  /** In the row of all steps: a stop by its place, the others by what they are. */
  const short = (s: Step) => s.stop?.place ?? t(s.way === "own" ? "req.use.count" : s.way === "print" ? "ledger.blueprints.title" : TITLES[s.way]);

  let root = $state<HTMLElement>();
  function go(s: Step) {
    const to = root?.querySelector<HTMLElement>(`[data-step="${CSS.escape(s.id)}"]`);
    to?.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
    to?.focus({ preventScroll: true });
  }

  // ------------------------------------------------------------ what a step says beside its title

  const RING_IDS = ["here", "planet", "system", "elsewhere"];
  /** Whereabouts a stop is: its planet and system, and how near. */
  function stopWhere(stop: Stop): string {
    const names = [stop.planet !== stop.place ? stop.planet : "", stop.system].filter(Boolean).join(", ");
    const ring = stop.ring == null ? "unknown" : RING_IDS[stop.ring];
    const where = names ? t("req.stop.where", { ring, names }) : stop.ring == null ? "" : t("req.stop.ring", { ring });
    return stop.away && where ? t("req.step.away", { where, gm: price(stop.away) }) : where;
  }
  function aside(s: Step): string {
    if (s.stop) return stopWhere(s.stop);
    if (s.way === "own") return t("req.yours.note");
    if (s.way === "mine") return known?.priced ? t("req.mine.note.priced") : t("req.mine.note.plain");
    if (s.way !== "craft") return "";
    if (!s.waits) return t("req.craft.ready");
    return s.after.length ? t("req.step.after", { n: s.after.length, steps: andList(s.after.map(String)) }) : "";
  }

  // ------------------------------------------------------------ what a row says

  const GIVERS = 2;
  function givers(l: Line): string {
    const how = known?.gives?.[l.id];
    if (!how) return "";
    const by = how.from.slice(0, GIVERS).map(who).join(" · ");
    if (by) return how.from.length > GIVERS ? t("req.print.givers", { who: by, n: String(how.from.length - GIVERS) }) : by;
    return how.event ? t("market.recipe.event") : t("market.recipe.nowhere");
  }
  /** Something of yours that would do: how much, how good and where. */
  const yoursSaid = (l: Line, h: Held) =>
    t("req.yours.row", { amount: much(h.n, l.unit), has_quality: h.quality != null ? "yes" : "no", quality: String(h.quality), has_where: h.place || h.inside ? "yes" : "no", where: heldAt(h) });
  /** Of yours on its way to it, each in a line of its own while they're few. */
  const FEW = 2;
  const each = (m: Material) => (m.coming.length <= FEW ? m.coming : []);
  const forWhat = (m: Material) => !m.for.length ? "" : t("req.mine.for", { things: m.for.map(forName).join(", "), coming: m.coming.length > FEW ? "yes" : "no", ore: much(oreComing(m), "SCU") });
  /** A craft's material, with goods by its name on the list too: then it says what it's for. */
  const alsoGoods = (l: Line) => l.unit === "SCU" && !isGoods(l) && lines.some((x) => isGoods(x) && x.what === l.what);
  const use = (l: Line) => (alsoGoods(l) ? forWhat(l as Material) : "");
  const sofar = (m: Material) => (m.quality ? t("req.mine.quality", { amount: progress(m), quality: String(m.quality) }) : progress(m));
  const boxes = (l: Line) => (l.unit === "SCU" ? boxesFor(l.offer?.buys ?? 0, l.offer?.boxes) : "");
  const rows = (s: Step) =>
    s.stop ? s.stop.shops.flatMap((at) => at.lines.map((l) => ({ l, at: at.name !== s.stop!.place ? at.name : "" }))) : s.places ? s.places.flatMap(([at, ls]) => ls.map((l) => ({ l, at: s.way === "loot" ? (at ? lootPlaceSaid(at) : t("req.loot.anywhere")) : at }))) : s.lines.map((l) => ({ l, at: "" }));
  const aged = (o: Offer) => trust(o, patch, now);

  // ------------------------------------------------------------ got it

  const here = $derived(known?.here ?? "");
  // Received just now, and the button is pressed as well: is it the same one? (407.2)
  let asks = $state<{ id: string; by: string; more: () => void } | null>(null);
  let asking = $state<number | null>(null);
  function got(l: Line, amount: number, place: string, by?: CameBy) {
    const more = () => void changeShopping({ action: "got", need: l.id, amount, place, ...(by ? { by } : {}) });
    if (justBought(purchases, l.id, now, by)) [asks, asking] = [{ id: l.id, by: by ?? "", more }, amount];
    else more();
  }
  /** It fills up, so how it was got is kept with it. */
  const fills = (l: Line): l is Material => "for" in l || isGoods(l);
</script>

{#snippet mark(s: Step, first: boolean)}<span class="mark act-{s.way}" class:first={first && !s.waits} class:waits={s.waits}><ActivityIcon way={s.way} /></span>{/snippet}

{#snippet verb(words: string)}<span class="verb">{words}</span>{/snippet}

{#snippet other(l: Line)}<button type="button" class="set-btn small other" title={t("req.step.other")} aria-label={t("req.step.other")} onclick={() => (fills(l) ? onenter(l.id) : onpick(l.id))}>…</button>{/snippet}

{#snippet name(l: Line, notes: string[])}
  <button type="button" class="link" onclick={() => onpick(l.id)}>{lineName(l)}{#each notes.filter(Boolean) as n, i (i)}<span class="note">{n}</span>{/each}</button>
{/snippet}

{#snippet question(l: Line)}
  {#if asks?.id === l.id}<div class="asks"><JustBought question need={l.id} unit={l.unit} by={asks.by} rows={purchases} {now} writes={edits} bind:asking onmore={asks.more} /></div>{/if}
{/snippet}

<div class="steps" bind:this={root}>
  {#if steps.length > 1}
    <nav class="all" aria-label={t("req.step.nav")}>
      {#each steps as s, i (s.id)}
        <button type="button" class="to" title="{s.n}. {short(s)}" aria-label="{s.n}. {short(s)}" onclick={() => go(s)}>{@render mark(s, !i)}<span class="word">{short(s)}</span></button>
      {/each}
    </nav>
  {/if}
  {#each steps as s, i (s.id)}
    <section class="step {s.way}" class:lead={!i} class:waits={s.waits} data-step={s.id} tabindex="-1">
      {@render mark(s, !i)}
      <header class="act-{s.way}">
        <h3><span class="nr num">{s.n}.</span> {#if s.stop || s.way === "own"}<T id={TITLES[s.way]} values={{ place: s.stop?.place ?? "" }} v={verb} />{:else}{@render verb(t(TITLES[s.way]))}{/if}</h3>
        <span class="note" class:here={s.now}>{aside(s)}</span>
        {#if s.stop && stopCost(s.stop)}<span class="sum num">{price(stopCost(s.stop))}</span>{/if}
        {#if s.way === "mine"}<button type="button" class="set-btn small sum" title={t("req.mine.all", { tool: t("tool.mining.name") })} onclick={() => pickTool("mining")}>{t("req.open.mining", { tool: t("tool.mining.name") })}</button>{/if}
      </header>
      <div class="rows" class:priced={!!s.stop}>
        {#if s.stop}<div class="row heads" aria-hidden="true"><span></span><span>{t("req.col.n")}</span><span class="each">{t("req.col.each")}</span><span>{t("req.col.total")}</span><span>{t("req.col.reported")}</span><span></span></div>{/if}
        {#if s.way === "own"}
          {#each s.lines as l (l.id)}
            {#each l.have as h (h.id)}
              <div class="row">
                {@render name(l, [use(l), yoursSaid(l, h)])}
                <span class="acts">{#if edits}<button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => changeShopping({ action: "use", need: l.id, holding: h.id })}>{l.unit === "SCU" ? t("req.use.amount", { amount: much(Math.min(h.n, l.left), "SCU") }) : t("req.use.count", { n: h.n })}</button>{/if}</span>
              </div>
            {/each}
          {/each}
        {:else}
          {#each rows(s) as { l, at } (l.id)}
            {#if s.stop}
              {@const o = l.offer!}
              {@const n = o.buys ?? l.left}
              {@const rent = o.way === "rent" ? "yes" : "no"}
              {@const box = boxes(l)}
              {#snippet late(words: string)}<span class:late={o.old}>{words}</span>{/snippet}
              <div class="row">
                <button type="button" class="link" onclick={() => onpick(l.id)}
                  >{lineName(l)}{#if at || box}<span class="note">{[at, box ? t("req.boxes.buy", { boxes: box }) : ""].filter(Boolean).join(" · ")}</span>{/if}{#if use(l)}<span class="note">{use(l)}</span>{/if}{#if l.met}<span class="note num">{t("req.takes.so_far", { met: much(l.met, "count"), amount: much(l.amount, l.unit) })}</span>{/if}<span class="note num slim"
                    >{#if l.unit === "SCU"}<T id="req.stop.scu" values={{ amount: much(n, "SCU"), boxes: n > l.left ? "yes" : "no", needs: much(l.left, "count"), cost: price(lineCost(l)), rent, age: aged(o) }} w={late} />{:else}<T id="req.stop.count" values={{ n: String(l.left), price: price(o.price), rent, age: aged(o) }} w={late} />{/if}</span
                  ></button
                >
                <span class="fig num"><span class="said">{t("req.col.n")} </span>{much(n, l.unit)}</span>
                <span class="fig num each dim"><span class="said">{t("req.col.each")} </span>{price(o.price)}</span>
                <span class="fig num"><span class="said">{t("req.col.total")} </span>{rent === "yes" ? t("req.rent.a_day", { price: price(o.price * l.left) }) : price(lineCost(l))}</span>
                <span class="fig num dim"><span class="said">{t("req.col.reported")} </span>{@render late(aged(o))}</span>
                <span class="acts">
                  {#if edits}
                    <button type="button" class="set-btn small" class:primary={s.now} disabled={shopping.busy} title={l.unit === "SCU" ? undefined : t("req.got.here", { n: l.left, count: String(l.left) })} onclick={() => got(l, n, s.stop!.place, fills(l) ? "bought" : undefined)}>{l.unit === "SCU" ? t("req.step.add", { amount: much(n, "SCU") }) : t("req.got.it")}</button>
                    {#if l.unit === "SCU" || l.left > 1}{@render other(l)}{/if}
                  {/if}
                </span>
              </div>
            {:else if s.way === "print"}
              <div class="row">
                {@render name(l, [givers(l)])}
                <span class="acts">{#if own && edits}<button type="button" class="set-btn small" disabled={busy} onclick={() => own(l.ref)}>{t("ledger.blueprints.mine.yes")}</button>{/if}</span>
              </div>
            {:else if s.way === "loot"}
              <div class="row">
                {@render name(l, [at])}
                <span class="fig num wide dim">{t("req.loot.left", { n: String(l.left) })}</span>
                <span class="acts">
                  {#if edits}
                    <button type="button" class="set-btn small" disabled={shopping.busy} title={t("req.loot.got", { n: l.left, count: String(l.left) })} onclick={() => got(l, l.left, here)}>{t("req.got.it")}</button>
                    {#if l.left > 1}{@render other(l)}{/if}
                  {/if}
                </span>
              </div>
            {:else if s.way === "mine"}
              {@const m = l as Material}
              <div class="row">
                <button type="button" class="link" onclick={() => onpick(l.id)}
                  >{m.what}{#if at}<span class="note">{at}</span>{/if}{#if forWhat(m)}<span class="note">{forWhat(m)}</span>{/if}{#each each(m) as c (c.id)}<span class="note num coming">{much(c.n, "SCU")} {comingSaid(c, now)}</span>{/each}</button
                >
                <span class="fig num wide"><span class="bar" aria-hidden="true"><span style:width="{Math.min(100, (m.met / m.amount) * 100)}%"></span></span>{sofar(m)}</span>
                <span class="acts">
                  {#if edits && m.unit === "count" && !m.quality}
                    <button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => got(l, 1, here, m.how?.t === "mine" ? "mined" : "looted")}>{t("req.step.add", { amount: much(1, "count") })}</button>
                    {#if m.left > 1}{@render other(l)}{/if}
                  {:else if edits}<button type="button" class="set-btn small" onclick={() => onenter(l.id)}>{t("req.got.some")}</button>{/if}
                </span>
              </div>
            {:else}
              {@const n = canCraft(l, materials)}
              <div class="row">
                <button type="button" class="link" onclick={() => onpick(l.id)}
                  >{lineName(l)}{#if l.blueprint}<span class="note">{t("req.print.missing")}</span>{/if}<span class="parts"
                    >{#each takesOf(l, materials) as x (x.unit + x.what)}<span class="part num" class:have={x.met >= x.amount}>{x.what} {progress(x)}<span class="bar act-mine" aria-hidden="true"><span style:width="{(x.met / x.amount) * 100}%"></span></span></span>{/each}</span
                  ></button
                >
                <span class="fig num wide dim">{t("req.craft.left", { n: String(l.left) })}{#if l.craft?.s}<span class="note">{t("req.craft.each", { time: craftTime(l.craft.s) })}</span>{/if}</span>
                <span class="acts">{#if n && edits}<button type="button" class="set-btn small" class:primary={s.now} disabled={shopping.busy} onclick={() => changeShopping({ action: "crafted", need: l.id, amount: n, place: here })}>{t("req.craft.did", { n: String(n) })}</button>{/if}</span>
              </div>
            {/if}
            {@render question(l)}
          {/each}
        {/if}
      </div>
    </section>
  {/each}
</div>

<style>
  .steps {
    container: steps / inline-size;
    padding: 0 6px;
  }
  /* All the steps in one row, above them. */
  .all {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 0;
    padding: 8px 0;
    border-bottom: 1px solid var(--line);
  }
  .to {
    all: unset;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    gap: 7px;
    cursor: pointer;
    font-size: 0.8rem;
    color: var(--text-2);
    white-space: nowrap;
  }
  .to + .to::before {
    content: "";
    width: 12px;
    height: 2px;
    margin: 0 1px 0 8px;
    background: var(--line-2);
  }
  @media (hover: hover) {
    .to:hover,
    .link:hover {
      color: var(--accent);
    }
  }
  .to:focus-visible,
  .link:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  /* What a step is: filled for the one that comes first, dashed for one that waits. */
  .mark {
    flex: none;
    box-sizing: border-box;
    width: 32px;
    height: 32px;
    display: grid;
    place-items: center;
    border: 1.5px solid color-mix(in srgb, var(--way) 45%, var(--panel));
    border-radius: min(var(--radius), 9px);
    background: color-mix(in srgb, var(--way) 15%, var(--panel));
    color: var(--way);
  }
  .mark.first {
    background: var(--way);
    border-color: var(--way);
    color: var(--panel);
  }
  .mark.waits {
    border-style: dashed;
    background: none;
  }
  .to .mark {
    width: 24px;
    height: 24px;
    border-radius: min(var(--radius), 6px);
  }
  .to .mark :global(svg) {
    width: 14px;
    height: 14px;
  }
  /* A step beside the line that leads to the next one. */
  .step {
    position: relative;
    padding: 12px 0 8px 46px;
    scroll-margin-top: 4px;
  }
  .step:focus {
    outline: none;
  }
  .step > .mark {
    position: absolute;
    left: 0;
    top: 12px;
  }
  .step:not(:last-child)::before {
    content: "";
    position: absolute;
    left: 15px;
    top: 48px;
    bottom: -8px;
    width: 2px;
    border-radius: 1px;
    background: var(--line-2);
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 2px 12px;
    min-height: 32px;
  }
  h3 {
    margin: 0;
    font-size: 1rem;
    overflow-wrap: anywhere;
  }
  .lead h3 {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.24rem;
  }
  .waits h3,
  .waits .link {
    color: var(--text-2);
  }
  .verb {
    color: var(--way);
  }
  .nr {
    color: var(--text-3);
  }
  .note.here {
    color: var(--good);
  }
  .sum {
    margin-left: auto;
    font-weight: 600;
  }
  /* The rows share their columns, so the figures line up however wide a language's buttons are. */
  .rows {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(150px, 280px) minmax(168px, auto);
    column-gap: 16px;
  }
  .rows.priced {
    grid-template-columns: minmax(0, 1fr) minmax(64px, auto) minmax(70px, auto) minmax(84px, auto) 136px minmax(168px, auto);
  }
  .row {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: subgrid;
    align-items: center;
    min-height: 46px;
    padding: 5px 0;
    box-sizing: border-box;
    border-top: 1px solid var(--line);
  }
  .heads {
    min-height: 0;
    padding: 0 0 3px;
    border: 0;
    font-size: 0.72rem;
    color: var(--text-3);
    text-align: right;
  }
  .heads + .row {
    border-top: 1px solid var(--line);
  }
  .fig {
    text-align: right;
    font-size: 0.86rem;
    color: var(--text);
  }
  .fig.dim {
    color: var(--text-2);
  }
  .fig .note {
    display: block;
  }
  .acts {
    grid-column: -2 / -1;
    display: flex;
    justify-content: flex-end;
    gap: 6px;
  }
  .other {
    min-width: 30px;
  }
  .asks {
    grid-column: 1 / -1;
  }
  .link {
    all: unset;
    cursor: pointer;
    font-size: 0.9rem;
    font-weight: 500;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  .link .note {
    display: block;
    font-weight: 400;
  }
  .slim {
    display: none !important;
  }
  .coming::before {
    content: "";
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-right: 6px;
    border: 1.5px solid var(--act-mine);
    border-radius: 50%;
  }
  .bar {
    display: block;
    height: 5px;
    border-radius: 3px;
    background: var(--line);
    overflow: hidden;
  }
  .bar > span {
    display: block;
    height: 100%;
    background: var(--act-mine);
  }
  .fig > .bar {
    margin-bottom: 5px;
  }
  .parts {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 5px;
  }
  .part {
    display: grid;
    gap: 4px;
    padding: 3px 8px 5px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--panel-2);
    font-size: 0.78rem;
    font-weight: 400;
    color: var(--text-2);
  }
  .part.have {
    color: var(--good);
    border-color: color-mix(in srgb, var(--good) 40%, var(--line));
  }
  .part.have .bar > span {
    background: var(--good);
  }
  /* A column's name, for who hears the page. */
  .said {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
  @container steps (max-width: 860px) {
    .rows.priced {
      grid-template-columns: minmax(0, 1fr) minmax(56px, auto) minmax(76px, auto) 110px minmax(150px, auto);
    }
    .each {
      display: none;
    }
  }
  /* No room for columns: the figures are under the name. */
  @container steps (max-width: 660px) {
    .word {
      display: none;
    }
    .to {
      gap: 0;
    }
    .to + .to::before {
      width: 8px;
      margin: 0 2px;
    }
    .step {
      padding-left: 40px;
    }
    .step > .mark {
      width: 28px;
      height: 28px;
    }
    .step:not(:last-child)::before {
      left: 13px;
      top: 44px;
    }
    header {
      padding-bottom: 4px;
    }
    .rows,
    .rows.priced {
      grid-template-columns: minmax(0, 1fr) auto;
      column-gap: 10px;
    }
    .heads,
    .priced .fig {
      display: none;
    }
    .slim {
      display: block !important;
    }
    .fig.wide {
      grid-column: 1;
      grid-row: 2;
      text-align: left;
      font-size: 0.78rem;
      color: var(--text-2);
    }
    .acts {
      grid-column: 2;
      grid-row: 1 / span 2;
    }
  }
  /* A narrow phone: the buttons are under it all. */
  @container steps (max-width: 330px) {
    .acts {
      grid-column: 1 / -1;
      grid-row: auto;
      justify-content: flex-start;
      margin-top: 4px;
    }
  }
  /* Longer words than English's leave the name too little beside them sooner (343.1). */
  @container steps (max-width: 440px) {
    :global(:root:not([lang="en"])) .acts {
      grid-column: 1 / -1;
      grid-row: auto;
      justify-content: flex-start;
      margin-top: 4px;
    }
  }
  @media (pointer: coarse) {
    .link {
      min-height: 44px;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .to {
      min-height: 44px;
    }
    .other {
      min-width: 44px;
    }
  }
</style>
