<script lang="ts">
  // One faction's kind of work: your rank or your reputation as you say it, about how far each
  // rank ahead is, and what your contracts gave (402.1, 402.2). Or a title whose faction the player has to say (401.2).
  import { age, days } from "../../../lib/finder.svelte";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { didSayAll } from "../../../lib/didsay";
  import { t, when } from "../../../lib/lang/lang.svelte";
  import HowMany from "./HowMany.svelte";
  import { between, cameTo, count, findTracks, nothing, parseRep, rankAt, signed, toGo, toNext, way, type Faction, type RankRead, type ReputationState } from "../../../lib/reputation";
  import { typedExample } from "../../../lib/typed";

  let { of, read = null, onleave, s, all, now, back, writes, onpick, onclose }: { of: string; /** What the game's own screen said (479.1). */ read?: RankRead | null; onleave?: () => void; s: ReputationState; all: Faction[] | null; now: number; back: boolean; writes: boolean; onpick: (key: string) => void; onclose: () => void } = $props();

  const untold = $derived(of.startsWith("?") ? s.unsure.find((u) => u.title === of.slice(1)) : undefined);
  const other = $derived(all?.find((f) => f.id === of));
  const x = $derived(s.tracks.find((k) => k.id === of) ?? (other ? nothing(other) : undefined));
  const at = $derived(x?.standing);
  /** What you said yourself: a guess is neither your rank nor your reputation. */
  const said = $derived(at?.guess ? null : at);
  const ranks = $derived(x?.ranks ?? []);
  const part = $derived(at ? way(ranks, at) : null);
  const setRank = (rank: number | null) => void changeCargo({ action: "rank", track: of, rank });
  const readAs = $derived(read?.rank == null || !ranks[read.rank] ? "unclear" : said?.rank === read.rank ? "same" : "new");
  async function setRead() {
    if (read?.rank != null && (await changeCargo({ action: "rank", track: of, rank: read.rank })) !== undefined) onleave?.();
  }
  /** The bar's own estimate, where it says more than what's here already. */
  const bar = $derived.by(() => {
    const e = readAs === "unclear" ? null : (read?.estimate ?? null);
    return e && readAs === "same" && at?.now != null && Math.abs(at.now - e.rep) <= e.off ? null : e;
  });
  /** What was entered to the point isn't what an estimate should replace. */
  const sure = $derived(readAs === "same" && !!at?.exact);
  async function setBar() {
    if (bar && (await changeCargo({ action: "rank", track: of, amount: bar.rep, off: bar.off })) !== undefined) onleave?.();
  }
  /** The rank was read and its bar wasn't, where there is one to read (529.2). */
  const dark = $derived(readAs !== "unclear" && !read!.estimate && read!.rank! < ranks.length - 1 && ranks[read!.rank!].min >= 0);
  /** What the rank alone would count from: what's counted here, when that fits it, else its start. */
  const alone = $derived(readAs !== "new" || read!.estimate || ranks[read!.rank!].min < 0 ? "" : at?.now != null && rankAt(ranks, at.now) === read!.rank ? t("ledger.reputation.capture.keeps", { rep: count(at.now) }) : t("ledger.reputation.capture.starts", { rank: ranks[read!.rank!].name, min: count(ranks[read!.rank!].min) }));
  /** What's wrong with a typed reputation; "" when nothing is. */
  const wrongRep = (n: number | null) => (n === null ? "" : Number.isNaN(n) ? t("ledger.reputation.rep.bad", { example: typedExample(1360) }) : n < ranks[0].min ? t("ledger.reputation.rep.low", { n: count(ranks[0].min) }) : "");
  let told = $state("");
  const toldRep = $derived(parseRep(told));
  const toldWrong = $derived(wrongRep(toldRep));
  async function setTold(e: SubmitEvent) {
    e.preventDefault();
    if (toldRep === null || toldWrong) return;
    if ((await changeCargo({ action: "rank", track: of, amount: toldRep })) !== undefined) onleave?.();
  }
  // The contract whose number of people is being said.
  let splitting = $state<string | null>(null);
  // The reputation, as it's typed; null: as it's counted.
  let typing = $state<string | null>(null);
  $effect(() => {
    void of;
    typing = null;
    splitting = null;
    told = "";
  });
  const go = $derived(toGo(ranks, at));
  const known = $derived(said && said.now !== null ? count(said.now) : "");
  const typed = $derived(typing === null || typing.trim() === known ? null : parseRep(typing));
  const wrong = $derived(wrongRep(typed));
  async function setRep(e: SubmitEvent) {
    e.preventDefault();
    if (typed === null || wrong) return;
    if ((await changeCargo({ action: "rank", track: of, amount: typed })) !== undefined) typing = null;
  }
  const today = (at: number) => days(at, now) < 1;
  const ago = (at: number) => (today(at) ? age(at, now) : t("ledger.reputation.ago", { age: age(at, now) }));
  // What the game's log has of a title: how many, since when, and what the tag said it gives.
  const logged = (u: { n: number; t: number; rep: number | null }) => {
    if (u.rep) return today(u.t) ? t("ledger.reputation.untold.said_rep.today", { n: u.n, rep: count(u.rep) }) : t("ledger.reputation.untold.said_rep.ago", { n: u.n, rep: count(u.rep), age: age(u.t, now) });
    return today(u.t) ? t("ledger.reputation.untold.said.today", { n: u.n }) : t("ledger.reputation.untold.said.ago", { n: u.n, age: age(u.t, now) });
  };
  // What came since the rank or the reputation was said.
  const since = (st: { n: number; gained: number; t: number }) => {
    if (!st.n && !st.gained) return today(st.t) ? t("ledger.reputation.set.today") : t("ledger.reputation.set.ago", { age: age(st.t, now) });
    return today(st.t) ? t("ledger.reputation.since.today", { n: st.n, gained: signed(st.gained) }) : t("ledger.reputation.since.ago", { n: st.n, gained: signed(st.gained), age: age(st.t, now) });
  };

  let q = $state("");
  const choices = $derived(untold?.which.length ? untold.which : q.trim().length > 1 ? findTracks(all ?? [], q).slice(0, 12) : []);
  async function pick(title: string, track: string) {
    if ((await changeCargo({ action: "faction", title, track })) === undefined) return;
    if (track) onpick(track);
    else onclose();
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
{#if untold}
  <h2 class="display">{untold.title}</h2>
  <p>
    {logged(untold)}
    {!s.read ? t("ledger.reputation.untold.why.unread") : untold.which.length ? t("ledger.reputation.untold.why.several") : t("ledger.reputation.untold.why.none")}
  </p>
  {#if writes && s.read}
    {#if !untold.which.length}
      <input class="set-input" type="search" placeholder={t("ledger.reputation.untold.find")} aria-label={t("ledger.reputation.untold.find")} autocomplete="off" spellcheck="false" bind:value={q} />
    {/if}
    <div role="group" aria-label={t("ledger.reputation.unsure.title")}>
      {#each choices as c (c.id)}
        <button type="button" class="choice" disabled={cargo.busy} onclick={() => pick(untold.title, c.id)}><b>{c.by}</b><span class="sub">{c.work}</span></button>
      {:else}
        {#if q.trim().length > 1}<p class="sub">{t("ledger.reputation.none.like")}</p>{/if}
      {/each}
    </div>
  {/if}
  {#if writes}<div class="does"><button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => pick(untold.title, "")}>{t("ledger.reputation.untold.leave")}</button></div>{/if}
{:else if x}
  <p class="sub">{x.work}</p>
  <h2 class="display">{x.by}</h2>
  {#if read}
    <div class="ask" role="status">
      <b>{t("ledger.reputation.capture.read", { as: readAs, rank: readAs === "unclear" ? "" : ranks[read.rank!].name, time: when(read.taken, { hour: "2-digit", minute: "2-digit" }) })}</b>
      {#each didSayAll(read.notes, read.notes_told) as n, i (i)}<p>{n()}</p>{/each}
      {#if read.estimate && readAs !== "unclear"}
        <p>{t("ledger.reputation.capture.bar", { rep: count(read.estimate.rep), off: count(read.estimate.off) })}{#if at && at.now !== null}{" "}{t("ledger.reputation.capture.here", { exact: at.exact ? "yes" : "no", rep: count(at.now) })}{/if}</p>
      {/if}
      {#if dark || alone}<p>{[dark ? t("ledger.reputation.capture.no_bar") : "", writes ? alone : ""].filter(Boolean).join(" ")}</p>{/if}
      {#if dark && writes}
        <form class="field" onsubmit={setTold}>
          <label class="label" for="rep-told">{t("ledger.reputation.rep.label")}</label>
          <div class="rep">
            <input id="rep-told" class="set-input num" inputmode={ranks[0].min < 0 ? "text" : "numeric"} maxlength="14" autocomplete="off" spellcheck="false" bind:value={told} />
            <button class="set-btn" disabled={cargo.busy || toldRep === null || !!toldWrong}>{t("ledger.reputation.capture.set_rep")}</button>
          </div>
        </form>
        {#if toldWrong}<p class="sub">{toldWrong}</p>{/if}
      {/if}
      <div class="does">
        {#if bar && writes}<button type="button" class="set-btn" class:primary={!sure} disabled={cargo.busy} onclick={setBar}>{t("ledger.reputation.capture.set_rep")}</button>{/if}
        {#if readAs === "new" && writes}<button type="button" class="set-btn" class:primary={!bar} disabled={cargo.busy} onclick={setRead}>{bar ? t("ledger.reputation.capture.set_only") : t("ledger.reputation.capture.set")}</button>{/if}
        <button type="button" class="set-btn" onclick={onleave}>{readAs === "new" ? t("kit.cancel") : t("kit.close")}</button>
      </div>
    </div>
  {:else if at?.guess}
    <div class="ask">
      <b>{t("ledger.reputation.should.title", { rank: ranks[at.rank].name })}</b>
      <p>{t("ledger.reputation.guess.why", { rep: count(at.now!) })}{writes ? ` ${t("ledger.reputation.guess.fix")}` : ""}</p>
      {#if writes}<div class="does"><button type="button" class="set-btn" disabled={cargo.busy} onclick={() => setRank(at!.rank)}>{t("ledger.reputation.should.yes", { rank: ranks[at.rank].name })}</button></div>{/if}
    </div>
  {:else if at && at.should !== null}
    <div class="ask">
      <b>{t("ledger.reputation.should.title", { rank: ranks[at.should].name })}</b>
      <p>{t("ledger.reputation.should.ask")}</p>
      {#if writes}
        <div class="does">
          <button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => setRank(at!.should)}>{t("ledger.reputation.should.yes", { rank: ranks[at.should].name })}</button>
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => setRank(at!.rank)}>{t("ledger.reputation.should.no")}</button>
        </div>
      {/if}
    </div>
  {/if}
  {#if x.ask && !read}
    <div class="ask">
      <b>{t("ledger.reputation.shared.title", { n: x.ask.ids.length })}{" · "}{ago(x.ask.t)}</b>
      {#if at?.most != null}<p>{t("ledger.reputation.shared.range", { low: count(at.now!), high: count(at.most) })}{#if between(ranks, at)}{" "}<b>{between(ranks, at)}</b>{/if}</p>{/if}
      {#if writes}{#key x.ask.ids[0]}<HowMany ids={x.ask.ids} last={s.people} hint={t("ledger.reputation.shared.note")} />{/key}{/if}
    </div>
  {/if}
  {#if ranks.length}
    <label class="field">
      <span class="label">{t("ledger.reputation.rank.label")}</span>
      <select class="set-select" disabled={!writes || cargo.busy} value={said ? String(said.rank) : ""} onchange={(e) => setRank(e.currentTarget.value === "" ? null : Number(e.currentTarget.value))}>
        <option value="">{t("ledger.reputation.rank.unset")}</option>
        {#each ranks as r, i (i)}<option value={String(i)}>{r.name}</option>{/each}
      </select>
    </label>
    {#if writes || known}
      <form class="field" onsubmit={setRep}>
        <label class="label" for="rep-now">{t("ledger.reputation.rep.label")}</label>
        <div class="rep">
          <!-- A phone's number keys have no minus. -->
          <input id="rep-now" class="set-input num" inputmode={ranks[0].min < 0 ? "text" : "numeric"} maxlength="14" autocomplete="off" spellcheck="false" placeholder={t("ledger.reputation.rep.unknown")} disabled={!writes} value={typing ?? known} oninput={(e) => (typing = e.currentTarget.value)} />
          {#if typed !== null}<button class="set-btn primary" disabled={cargo.busy || !!wrong}>{t("kit.save")}</button>{/if}
        </div>
      </form>
      {#if wrong}<p class="sub">{wrong}</p>
      {:else if said && !said.typed}<p class="sub">{said.now === null ? t("ledger.reputation.rep.below") : said.off ? t("ledger.reputation.rep.bar", { off: count(said.off) }) : said.start ? t("ledger.reputation.rep.start", { rank: ranks[said.rank].name }) : t("ledger.reputation.rep.counted")}{writes ? ` ${t("ledger.reputation.rep.type")}` : ""}</p>{/if}
    {/if}
  {/if}
  {#if at}
    {#if part !== null}<div class="way" aria-hidden="true"><i style:width="{part * 100}%"></i></div>{/if}
    {#if at.should === null && toNext(ranks, at)}<p class="next"><b>{toNext(ranks, at)}</b></p>{/if}
    {#if said}<p class="sub">{since(said)}</p>{/if}
    {#if at.split}<p class="sub">{t("ledger.reputation.shared.split")}</p>{/if}
  {:else if ranks.length}
    <p class="sub">{t("ledger.reputation.unset")}</p>
  {/if}
  {#if ranks.length}<section>
    <h3>{t("ledger.reputation.ranks.title")}</h3>
    <p class="sub">{t("ledger.reputation.ranks.hint")}</p>
    {#each ranks as r, i (i)}
      <div class="part rank" class:here={at?.rank === i} class:past={at && i < at.rank} aria-current={at?.rank === i ? "step" : undefined}>
        <span class="at"><b>{r.name}</b>{#if at?.rank === i}<span class="sub">{at.guess ? t("ledger.reputation.ranks.guess") : t("ledger.reputation.ranks.here")}</span>{/if}</span>
        <span class="n num">{count(r.min)}{#if go[i]}<span class="sub">{go[i]}</span>{/if}</span>
      </div>
    {/each}
  </section>{/if}
  {#if x.contracts.length}<p class="much num">{signed(x.gained)}<span class="sub">{t("ledger.reputation.gained.from", { n: x.n, all: said ? "yes" : "no" })}</span></p>{/if}
  {#if x.shared}<p class="sub">{t("ledger.reputation.gained.shared", { rep: signed(x.shared) })}</p>{/if}
  {#if x.contracts.length}<section>
    <h3>{t("ledger.reputation.over.title")}</h3>
    {#each x.contracts as c (c.id)}
      <div class="part"><span class="at"><b>{c.title || t("ledger.reputation.over.untitled")}</b><span class="sub">{ago(c.t)}</span></span>{#if writes && c.how === "complete" && c.rep > 0 && c.yours !== undefined}<button type="button" class="n num came" aria-expanded={splitting === c.id} title={t("ledger.reputation.shared.change")} onclick={() => (splitting = splitting === c.id ? null : c.id)}>{cameTo(c)}</button>{:else}<span class="n num">{cameTo(c)}</span>{/if}</div>
      {#if splitting === c.id}<HowMany ids={[c.id]} was={c.people} hint={c.shared ? t("ledger.reputation.shared.unknown") : t("ledger.reputation.shared.alone")} onclose={() => (splitting = null)} />{/if}
    {/each}
  </section>{/if}
{:else}
  <p class="sub">{t("ledger.reputation.gone")}</p>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.92rem;
  }
  p {
    margin: 6px 0;
    font-size: 0.86rem;
  }
  .ask {
    margin: 10px 0;
    padding: 10px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
  }
  .ask .does {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 0;
  }
  .way {
    height: 8px;
    margin: 10px 0 6px;
    border-radius: 4px;
    background: var(--line);
    overflow: hidden;
  }
  .way i {
    display: block;
    height: 100%;
    background: var(--accent);
  }
  .next {
    font-size: 0.98rem;
  }
  .field {
    margin-top: 10px;
  }
  .much {
    display: flex;
    align-items: baseline;
    gap: 10px;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .much .sub {
    font-family: var(--font-body, inherit);
    font-weight: 400;
  }
  section {
    margin-top: 12px;
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .part {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    padding: 6px 0;
    font-size: 0.86rem;
  }
  .rank {
    padding-left: 10px;
    border-left: 3px solid var(--line);
  }
  .rank.past {
    border-left-color: var(--accent);
    color: var(--text-2);
  }
  .rank.here {
    border-left-color: var(--accent);
    background: var(--panel-2);
  }
  .n {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
  }
  .came {
    all: unset;
    padding: 4px 0;
    text-align: right;
    text-decoration: underline dotted var(--text-3);
    text-underline-offset: 3px;
    cursor: pointer;
  }
  .came:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .rep {
    display: flex;
    gap: 8px;
  }
  .rep .set-input {
    flex: 1;
    min-width: 0;
    margin: 0;
  }
  .at {
    display: flex;
    flex-direction: column;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .does {
    margin: 10px 0;
  }
  .choice {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    padding: 6px 8px;
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
    cursor: pointer;
  }
  .choice .sub {
    display: block;
  }
  .choice:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .set-input {
    width: 100%;
    margin: 6px 0;
  }
  @media (hover: hover) {
    .choice:hover {
      background: var(--panel-2);
    }
  }
</style>
