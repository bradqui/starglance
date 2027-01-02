<script lang="ts">
  // The active list in the cockpit's Tools panel (decision 533.1): what to do next for it, with the
  // button that completes it. The steps, their order, and their words are How's (lib/steps.ts,
  // lib/stepwords.ts). A box with room has several steps, one under the other; a short one has one
  // at a time, with arrows, and where it fits all of them as icons at its foot.
  import { untrack } from "svelte";
  import { actColor } from "../../lib/activities";
  import { countFor, gotSome, listNow, notForList, openHow } from "../../lib/activelist.svelte";
  import { cargo, changeCargo } from "../../lib/cargo.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { asPC } from "../../lib/remote.svelte";
  import { LOW } from "../../lib/toolpanel.svelte";
  import { boxesFor, canCraft, changeShopping, fillsUp, heldAt, lineName, much, parseQuality, parseScu, progress, shopping, takesOf, type CameBy, type Line, type Material } from "../../lib/shopping.svelte";
  import type { Step } from "../../lib/steps";
  import { costSaid, forWhat, givers, inTitle, near, plainTitle, rowsOf, sofar, tagged, TITLES, yoursSaid } from "../../lib/stepwords";
  import type { ToolsState } from "../../lib/tools.svelte";
  import T from "../T.svelte";
  import ActivityIcon from "../tools/ActivityIcon.svelte";
  import JustBought from "../tools/shopping/JustBought.svelte";

  let { tools, now, set = false }: {
    tools: ToolsState;
    now: number;
    /** The box has a set size, which this fills; else it's as tall as it needs. */
    set?: boolean;
  } = $props();

  const on = $derived(listNow(tools));
  const list = $derived(on?.list ?? null);
  const steps = $derived(on?.steps ?? []);
  const edits = $derived(asPC() && !tools.newer);
  const here = $derived(on?.known?.here ?? "");
  const met = $derived(list?.met ?? 0);
  const of = $derived(list?.lines.length ?? 0);

  // ------------------------------------------------------------ what was done, and what's asked

  let page = $state(0);
  /** The step the arrows went to: it stays while it's there, whatever was done in it. */
  let stay: string | null = null;
  function turn(to: number) {
    quiet();
    page = to;
    stay = to ? pages[to].s.id : null;
    edit = null;
  }
  let edit = $state<{ id: string; n: string; quality: string; got: { place: string; by?: CameBy } } | null>(null);
  let asks = $state<{ line: Line; by: string; more: () => void } | null>(null);
  let asking = $state<number | null>(null);
  const said = $derived(shopping.said ? shopping : cargo.said ? cargo : null);
  const quiet = () => (shopping.said = cargo.said = null);
  // Something was done: on with the same step, if there's more of it, else with what comes first. And
  // what can be done where you are, once you're there, comes before the one that was looked at.
  const over = $derived(JSON.stringify([list?.id, list?.lines.map((l) => l.left), list?.materials.map((l) => l.left)]));
  const arrived = $derived(steps[0]?.now ? steps[0].id : "");
  $effect(() => {
    if (arrived) stay = null;
  });
  $effect(() => {
    void [over, arrived];
    page = Math.max(0, untrack(() => pages).findIndex((p) => p.s.id === stay));
    edit = asks = asking = null;
  });
  // What was done makes room again after a while; why it couldn't be stays until the next press.
  const SAID_MS = 20_000;
  $effect(() => {
    if (!said?.said || said.said.error) return;
    const later = setTimeout(quiet, SAID_MS);
    return () => clearTimeout(later);
  });
  function undo(rev: number) {
    const tool = said;
    if (tool === cargo) void changeCargo({ action: "undo", rev });
    else void changeShopping({ action: "undo", rev });
  }

  function got(l: Line, amount: number, place: string, by?: CameBy, quality?: number | null) {
    if (on) gotSome(on.received, now, l, { amount, place, ...(by ? { by } : {}), ...(quality != null ? { quality } : {}) }, (more) => ([asks, asking] = [{ line: l, by: by ?? "", more }, amount]));
  }
  /** How it was got, where that's kept, and where it is now. */
  const way = (s: Step, l: Line): { place: string; by?: CameBy } =>
    s.stop ? { place: s.stop.place, ...(fillsUp(l) ? { by: "bought" as const } : {}) } : s.way === "mine" ? { place: here, by: l.how?.t === "mine" || l.unit === "SCU" ? "mined" : "looted" } : { place: here };
  function open(s: Step, l: Line) {
    quiet();
    // (How much was mined is never filled in: it's hardly ever just what the list wants.)
    edit = { id: l.id, n: s.way === "mine" && l.unit === "SCU" ? "" : String(s.stop ? (l.offer?.buys ?? l.left) : l.left), quality: "", got: way(s, l) };
  }
  const amount = $derived(edit ? edit.n.trim() : "");
  function wrong(l: Line): string {
    if (!edit) return "";
    const n = l.unit === "SCU" ? parseScu(edit.n) : /^[1-9]\d{0,3}$/.test(amount) ? Number(amount) : NaN;
    if (amount && Number.isNaN(n)) return l.unit === "SCU" ? t("req.wrong.scu") : t("req.wrong.count");
    return Number.isNaN(parseQuality(edit.quality)) ? t("req.wrong.quality") : "";
  }
  function save(e: SubmitEvent, l: Line) {
    e.preventDefault();
    if (!edit || !amount || wrong(l)) return;
    got(l, l.unit === "SCU" ? parseScu(edit.n) : Number(amount), edit.got.place, edit.got.by, parseQuality(edit.quality));
  }

  // ------------------------------------------------------------ what fits

  let w = $state(0);
  let h = $state(0);
  const fixed = $derived(set && h > 0);
  const tall = $derived(!fixed || h >= LOW);
  /** Something above the rows: what was done, or what the log asks. */
  const note = $derived(!!said?.said || !!on?.asks.length);
  const single = $derived(!tall && h < 112);
  const TITLE = 31, ROW = 41, LINE = 29, FOOT = 27, NOTE = 34;
  const foot = $derived(!single && !note);
  const fit = $derived(Math.max(1, Math.floor((h - TITLE - (foot ? FOOT : 0) - (note ? NOTE : 0)) / (single ? LINE : ROW))));
  type Row = { l: Line; at: string };
  /** One step at a time; one with more rows than fit has more pages. */
  const pages = $derived(
    steps.flatMap((s) => {
      const rows = rowsOf(s);
      return Array.from({ length: Math.ceil(rows.length / fit) }, (_, i) => ({ s, rows: rows.slice(i * fit, (i + 1) * fit) }));
    }),
  );
  const at = $derived(Math.min(page, Math.max(0, pages.length - 1)));
  /** So much of a list and no more on a page that scrolls: the ship is under it. */
  const MOST = 9;
  const stack = $derived.by(() => {
    let room = fixed ? (h - FOOT - (note ? NOTE : 0)) / ROW : MOST * 1.4;
    const out: { s: Step; rows: Row[] }[] = [];
    let more = on?.nowhere ?? 0;
    for (const s of steps) {
      const rows = rowsOf(s);
      const take = room < 2 && out.length ? 0 : Math.min(rows.length, Math.max(1, Math.floor(room - 1)));
      if (take) out.push({ s, rows: rows.slice(0, take) });
      room -= take ? take + 1 : room;
      more += rows.length - take;
    }
    return { out, more };
  });

  /** A row's facts, in one line. */
  function facts(s: Step, { l, at }: Row): string {
    const some = l.amount > 1 || l.met ? progress(l) : "";
    if (s.way === "own") return l.have.length ? yoursSaid(l, l.have[0]) : "";
    if (s.stop) return [l.unit === "SCU" ? (l.met ? progress(l) : boxesFor(l.offer?.buys ?? 0, l.offer?.boxes)) : some, at, costSaid(l)].filter(Boolean).join(" · ");
    if (s.way === "print") return givers(l, on?.known ?? null);
    if (s.way === "loot") return [some, at].filter(Boolean).join(" · ");
    if (s.way === "mine") return [sofar(l as Material), at, forWhat(l as Material)].filter(Boolean).join(" · ");
    return [l.blueprint ? t("req.print.missing") : "", ...takesOf(l, on?.materials ?? []).map((x) => `${x.what} ${progress(x)}`)].filter(Boolean).join(" · ");
  }
</script>

{#snippet verb(words: string)}<span class="verb">{words}</span>{/snippet}
{#snippet mark(s: Step, first: boolean)}<span class="mark" class:first={first && !s.waits} class:waits={s.waits}><ActivityIcon way={s.way} size={14} /></span>{/snippet}

{#snippet title(s: Step, first: boolean)}
  {@render mark(s, first)}
  <b class="what" class:first><span class="nr num">{s.n}.</span> {#if tagged(s)}<T id={TITLES[s.way]} values={inTitle(s)} v={verb} />{:else}{@render verb(t(TITLES[s.way]))}{/if}</b>
  <span class="near" class:here={s.now}>{near(s)}</span>
{/snippet}

{#snippet act(s: Step, l: Line)}
  {@const more = l.unit === "SCU" || l.left > 1}
  {#if s.way === "own"}
    <button type="button" class="set-btn small tap" disabled={shopping.busy} onclick={() => changeShopping({ action: "use", need: l.id, holding: l.have[0].id })}>{t("req.use.count", { n: l.have[0].n })}</button>
  {:else if s.way === "print"}
    <button type="button" class="set-btn small tap" disabled={cargo.busy} onclick={() => void changeCargo({ action: "learned", ids: [l.ref] })}>{t("ledger.blueprints.mine.yes")}</button>
  {:else if s.way === "craft"}
    {@const n = canCraft(l, on?.materials ?? [])}
    {#if n}<button type="button" class="set-btn small tap" class:primary={s.now} disabled={shopping.busy} onclick={() => changeShopping({ action: "crafted", need: l.id, amount: n, place: here })}>{t("req.craft.did", { n: String(n) })}</button>{/if}
  {:else if s.way === "mine" && (l.unit === "SCU" || (l as Material).quality)}
    <button type="button" class="set-btn small tap" onclick={() => open(s, l)}>{t("req.got.some")}</button>
  {:else}
    {@const n = s.way === "mine" ? 1 : (l.offer?.buys ?? l.left)}
    {@const g = way(s, l)}
    <button type="button" class="set-btn small tap" class:primary={s.now} disabled={shopping.busy} onclick={() => got(l, n, g.place, g.by)}>{fillsUp(l) ? t("req.step.add", { amount: much(n, l.unit) }) : t("req.got.it")}</button>
    {#if more}<button type="button" class="set-btn small tap dots" title={t("req.step.other")} aria-label={t("req.step.other")} onclick={() => open(s, l)}>…</button>{/if}
  {/if}
{/snippet}

{#snippet bar()}<span class="bar" aria-hidden="true"><span style:width="{of ? (met / of) * 100 : 0}%"></span></span>{/snippet}

{#snippet row(s: Step, r: Row)}
  {@const l = r.l}
  {#if edit?.id === l.id}
    <form class="edit" onsubmit={(e) => save(e, l)}>
      <span class="name">{wrong(l) || lineName(l)}</span>
      <!-- svelte-ignore a11y_autofocus -->
      <label>{l.unit === "SCU" ? t("req.unit.scu") : t("req.form.got")} <input class="set-input num" inputmode="decimal" maxlength="9" autofocus bind:value={edit.n} /></label>
      {#if (l as Material).quality}<label>{t("req.form.quality")} <input class="set-input num" inputmode="numeric" maxlength="4" placeholder="{(l as Material).quality}+" bind:value={edit.quality} /></label>{/if}
      <button type="submit" class="set-btn small tap primary" disabled={shopping.busy || !amount || !!wrong(l)}>{t("req.enter.button")}</button>
      <button type="button" class="set-btn small tap dots" title={t("kit.cancel")} aria-label={t("kit.cancel")} onclick={() => (edit = null)}>✕</button>
    </form>
  {:else}
    <div class="row">
      <button type="button" class="name" title={facts(s, r)} onclick={() => list && openHow(list.id, l.id)}><span>{lineName(l)}</span>{#if !single || tall}<small class="num">{facts(s, r)}</small>{/if}</button>
      {#if edits}<span class="acts">{@render act(s, l)}</span>{/if}
    </div>
  {/if}
{/snippet}

<div class="list" class:single class:tall class:narrow={w > 0 && w < 300} bind:clientWidth={w} bind:clientHeight={h}>
  {#if on && list}
    {#if asks}
      <JustBought question need={asks.line.id} unit={asks.line.unit} by={asks.by} rows={on.received} {now} writes={edits} bind:asking={() => asking, (v) => ((asking = v), v === null && (asks = null))} onmore={asks.more} />
    {:else}
      {#if tall}
        <!-- Its own name, since the title bar only says it's a list (decision TAB.1). -->
        <div class="own"><b title={list.name}>{list.name}</b>{@render bar()}<span class="num">{t("req.lists.met", { met: String(met), lines: String(of) })}</span></div>
      {/if}
      {#if said?.said}
        <div class="said" class:bad={said.said.error} role="status"><span>{said.said.say()}</span>{#if said.said.undo != null}<button type="button" class="set-btn small tap" disabled={said.busy} onclick={() => undo(said.said!.undo!)}>{t("tools.said.undo")}</button>{/if}</div>
      {:else if on.asks.length}
        {@const a = on.asks[0]}
        <div class="said ask"><span>{lineName(a.line)}: {t("req.received.said", { amount: much(a.what.n, a.line.unit), where: heldAt(a.what) })}{#if edits}{" "}{t("req.bought.offer.ask")}{/if}</span>
          {#if edits}<button type="button" class="set-btn small tap primary" disabled={shopping.busy} onclick={() => countFor(a.line.id, a.what)}>{t("req.bought.offer.count")}</button><button type="button" class="set-btn small tap" disabled={shopping.busy} onclick={() => notForList(a.what)}>{t("req.bought.offer.not")}</button>{/if}</div>
      {/if}
      {#if !on.known}
        {#if !asPC()}<p class="fact">{t("req.plan.pc_only")}</p>{/if}
      {:else if met === of && of}
        <p class="done"><b class="what first">{t("req.all_met")}</b></p>
        {#if edits}<div><button type="button" class="set-btn small tap primary" disabled={shopping.busy} onclick={() => changeShopping({ action: "list_done", list: list.id, done: true })}>{t("req.list.finish")}</button></div>{/if}
      {:else if tall}
        {#each stack.out as { s, rows }, i (s.id)}
          <section class="step" class:waits={s.waits} style:--way={actColor(s.way)}>
            <header>{@render title(s, !i)}</header>
            {#each rows as r (r.l.id)}{@render row(s, r)}{/each}
          </section>
        {/each}
        {#if stack.more}<p class="fact">{t("toolpanel.list.more", { n: stack.more })}</p>{/if}
      {:else if pages.length}
        {@const { s, rows } = pages[at]}
        {@const next = pages[at + 1]?.s}
        <div class="step" class:waits={s.waits} style:--way={actColor(s.way)}>
          <header>
            {@render title(s, true)}
            {#if pages.length > 1}
              <span class="turn">
                <button type="button" class="set-btn small tap dots" disabled={!at} title={t("toolpanel.list.back")} aria-label={t("toolpanel.list.back")} onclick={() => turn(at - 1)}>‹</button>
                <button type="button" class="set-btn small tap dots next" disabled={!next} style:--way={next ? actColor(next.way) : null} title={next ? t("toolpanel.list.next", { step: plainTitle(next) }) : undefined} aria-label={next ? t("toolpanel.list.next", { step: plainTitle(next) }) : t("toolpanel.list.last")} onclick={() => turn(at + 1)}>{#if next}<ActivityIcon way={next.way} size={13} />{/if}›</button>
              </span>
            {/if}
          </header>
          {#each rows as r (r.l.id)}{@render row(s, r)}{/each}
        </div>
      {:else if on.nowhere}<p class="fact">{t("toolpanel.list.more", { n: on.nowhere })}</p>{/if}
      {#if !tall && foot && !edit}
        <div class="foot">
          {#if steps.length > 1}
            <nav class="all" aria-label={t("req.step.nav")}>
              {#each steps as s (s.id)}<button type="button" class="to" style:--way={actColor(s.way)} title={plainTitle(s)} aria-label="{s.n}. {plainTitle(s)}" aria-current={pages[at]?.s.id === s.id ? "step" : undefined} onclick={() => turn(pages.findIndex((p) => p.s.id === s.id))}>{@render mark(s, pages[at]?.s.id === s.id)}</button>{/each}
            </nav>
          {:else}{@render bar()}{/if}
          <span class="num">{t("req.lists.met", { met: String(met), lines: String(of) })}</span>
        </div>
      {/if}
    {/if}
  {/if}
</div>

<style>
  .list {
    flex: 1;
    min-height: 0;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
    overflow: hidden;
    font-size: 0.86rem;
    color: var(--text-2);
  }
  .list.single {
    gap: 1px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 27px;
  }
  .mark {
    flex: none;
    box-sizing: border-box;
    width: 24px;
    height: 24px;
    display: grid;
    place-items: center;
    border: 1.5px solid color-mix(in srgb, var(--way) 45%, var(--panel));
    border-radius: min(var(--radius), 6px);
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
  .what {
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-weight: 600;
    color: var(--text);
  }
  .what.first {
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.12rem;
  }
  .narrow .what.first {
    font-size: 0.95rem;
  }
  .verb {
    color: var(--way);
  }
  .nr {
    color: var(--text-3);
  }
  .near {
    flex: 0 50 auto;
    min-width: 0;
    margin-left: auto;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 0.78rem;
  }
  .near.here {
    color: var(--good);
  }
  .turn {
    flex: none;
    display: flex;
    gap: 4px;
  }
  .next {
    display: inline-flex;
    align-items: center;
    gap: 3px;
  }
  .next > :global(svg) {
    color: var(--way);
  }
  .row,
  .edit {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 40px;
    border-top: 1px solid var(--line);
  }
  .single .row,
  .single .edit {
    min-height: 28px;
  }
  header + .row,
  header + .edit {
    border-top: 0;
  }
  .row > .name {
    all: unset;
    flex: 1;
    min-width: 0;
    cursor: pointer;
    color: var(--text);
  }
  .row > .name:focus-visible,
  .to:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .name > span,
  .name > small,
  .edit > .name {
    display: block;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .name > small {
    font-size: 0.76rem;
    color: var(--text-3);
  }
  .waits .name,
  .waits .what {
    color: var(--text-2);
  }
  .acts {
    flex: none;
    display: flex;
    gap: 5px;
  }
  .row .set-btn,
  .edit .set-btn,
  .said .set-btn,
  .turn .set-btn {
    min-height: 25px;
    padding-block: 0;
  }
  .dots {
    min-width: 26px;
    padding-inline: 5px;
  }
  .edit {
    flex-wrap: wrap;
    padding: 3px 0;
  }
  .edit > .name {
    flex: 1 1 90px;
    min-width: 0;
  }
  .edit label {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 0.78rem;
  }
  .edit input {
    width: 62px;
    min-height: 25px;
    padding-block: 0;
  }
  /* Room for several: each step beside the line to the next. */
  .tall:not(.narrow) .step {
    position: relative;
    padding-left: 34px;
  }
  .tall:not(.narrow) .step .mark {
    position: absolute;
    left: 0;
    top: 1px;
  }
  .tall:not(.narrow) .step:not(:last-of-type)::before {
    content: "";
    position: absolute;
    left: 11px;
    top: 29px;
    bottom: -3px;
    width: 2px;
    border-radius: 1px;
    background: var(--line-2);
  }
  .said {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 30px;
    padding: 1px 8px;
    border-left: 3px solid var(--good);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    background: var(--bg-2);
    font-size: 0.8rem;
  }
  .said.ask {
    border-left-color: var(--accent);
    color: var(--text);
  }
  .said.bad {
    border-left-color: var(--warn);
    color: var(--text);
  }
  .said > span {
    flex: 1;
    min-width: 0;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  .fact,
  .done {
    margin: 0;
  }
  .own {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 22px;
    font-size: 0.8rem;
  }
  .own > b {
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-weight: 600;
    color: var(--text);
  }
  .own > .bar {
    flex: 1 1 24px;
    min-width: 24px;
  }
  .own > .num {
    flex: none;
  }
  .foot {
    margin-top: auto;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 10px;
    font-size: 0.78rem;
  }
  .all {
    margin-right: auto;
    min-width: 0;
    display: flex;
    overflow: hidden;
  }
  .to {
    all: unset;
    display: flex;
    align-items: center;
    cursor: pointer;
  }
  .to + .to::before {
    content: "";
    width: 7px;
    height: 2px;
    margin: 0 1px;
    background: var(--line-2);
  }
  .to .mark {
    width: 21px;
    height: 21px;
  }
  .narrow .to + .to::before {
    width: 3px;
    margin: 0;
  }
  .narrow .to .mark {
    width: 20px;
  }
  .foot > .num {
    flex: none;
  }
  .bar {
    flex: 1;
    height: 4px;
    border-radius: 2px;
    background: var(--line);
    overflow: hidden;
  }
  .bar > span {
    display: block;
    height: 100%;
    background: var(--good);
  }
  /* For a thumb. */
  :global(html.phone) .list .set-btn {
    min-height: 44px;
    min-width: 44px;
  }
  :global(html.phone) .list .row {
    min-height: 54px;
    padding: 4px 0;
  }
  /* Longer words than English's: the buttons are under the name (343.1). */
  :global(html.phone:not([lang="en"])) .list .row {
    flex-wrap: wrap;
  }
  :global(html.phone:not([lang="en"])) .list .row > .name {
    flex: 1 0 55%;
  }
  :global(html.phone) .list .name > span,
  :global(html.phone) .list .name > small {
    white-space: normal;
  }
  :global(html.phone) .list .edit input {
    min-height: 44px;
  }
</style>
