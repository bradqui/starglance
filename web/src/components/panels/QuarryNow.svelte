<script lang="ts">
  // Quarry in the cockpit's Tools panel (decision 524.1): how full the ship you mine in is, how long
  // since it was updated, and the ways to do that. A short box keeps those three.
  import { sayOf, type Said } from "../../lib/actions/said";
  import { COUNTDOWN_S } from "../../lib/capture.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { assignSlots, auec, loadSlots, percent, scu } from "../../lib/mining";
  import { asPC, view } from "../../lib/remote.svelte";
  import { contents, miningNow, playing } from "../../lib/toolpanel.svelte";
  import { duration, sessionCall, type ToolsState } from "../../lib/tools.svelte";
  import { isUnknown } from "../../lib/toolwords";
  import Ask from "../settings/Ask.svelte";
  import T from "../T.svelte";
  import OreBar from "../tools/mining/OreBar.svelte";

  let { tools, now }: { tools: ToolsState; now: number } = $props();

  const q = $derived(miningNow(tools));
  /** Changing contents is the PC's and a device's with Full control (280.2); ending a session is any
   * paired device's (271.4). */
  const edits = $derived(asPC() && !tools.newer);
  const ends = $derived(!tools.newer);
  const slots = $derived(assignSlots((q?.lines ?? []).filter((l) => l.kind !== "inert" && !isUnknown(l)).map((l) => l.what), loadSlots()));
  /** How long ago it was updated, in a few words; the time spent mining since, where that's known. */
  const since = $derived.by(() => {
    if (!q?.ship) return "";
    if (q.due) return t("toolpanel.since", { time: duration(q.due) });
    const at = q.ship.updated;
    return at == null ? t("toolpanel.never") : now - at < 60_000 ? t("toolpanel.updated.now") : t("toolpanel.updated.ago", { time: duration(now - at) });
  });
  const facts = $derived(
    !q ? "" : [q.session ? (q.session.value ? t("toolpanel.mined", { ore: scu(q.session.ore), value: auec(q.session.value) }) : t("tools.session.mined", { ore: scu(q.session.ore) })) : "", q.have > 0.0005 ? t("toolpanel.inert", { inert: percent(q.inert) }) : "", t("tools.session.time", { time: duration(playing(tools, now)) })].filter(Boolean).join(" · "),
  );
  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  async function end() {
    busy = true;
    error = null;
    try {
      await sessionCall({ action: "end" });
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
  const open = (capture: boolean) => void (q?.ship && (contents.open = { ship: q.ship.id, capture }));
</script>

{#snippet quiet(words: string)}<small>{words}</small>{/snippet}
{#snippet ending(primary: boolean)}
  {#if ends}<Ask class="set-btn small tap end {primary ? 'primary' : ''}" label={t("quarry.now.end")} question={t("toolpanel.end_ask")} yes={t("quarry.now.end")} no={t("kit.cancel")} disabled={busy} onyes={end} />{/if}
{/snippet}

{#if q}
  <div class="quarry" class:closed={q.closed}>
    {#if q.ship}
      <div class="first">
        <span class="big num display" class:nearly={q.nearly}><T id={q.capacity ? "quarry.fill.of" : "quarry.fill.aboard"} values={{ have: scu(q.have), capacity: scu(q.capacity ?? 0) }} small={quiet} /></span>
        <span class="side" class:due={q.due || q.nearly}>{q.nearly ? [t("toolpanel.nearly"), since].join(" · ") : since}</span>
      </div>
      <OreBar lines={q.lines} capacity={q.capacity ?? q.have} assumed={q.bags.some((b) => !b.entered && b.lines.some((l) => l.basis === "assumed"))} {slots} />
      <p class="fact ship"><T id="quarry.now.ship" values={{ name: q.ship.name, bags: q.bags.length, has_inert: "no", inert: "" }} /></p>
    {:else}
      <p class="fact">{t("toolpanel.no_ship", { tool: t("tool.mining.name") })}</p>
    {/if}
    <p class="fact num">{facts}</p>
    {#if error}<p class="fact bad" role="alert">{error()}</p>{:else if q.closed}<p class="fact due told">{t("quarry.now.game_closed")}</p>{/if}
    <div class="btns">
      {#if q.closed}{@render ending(true)}{/if}
      {#if edits && q.ship}
        <button type="button" class="set-btn small tap" class:primary={!q.closed} onclick={() => open(false)}>{t("quarry.contents.update")}</button>
        {#if !q.closed}<button type="button" class="set-btn small tap" onclick={() => open(true)}>{view.remote ? t("quarry.contents.capture") : t("quarryform.capture.timed", { s: String(COUNTDOWN_S) })}</button>{/if}
      {/if}
      {#if !q.closed}{@render ending(false)}{/if}
    </div>
  </div>
{/if}

<style>
  .quarry {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 0.84rem;
    color: var(--text-2);
  }
  .quarry > * {
    flex-shrink: 0;
  }
  /* For a finger these are as tall as they have to be by themselves. A target that reaches further, as
     `.tap` has, would reach out of the panel, which then never fits and is drawn at its smallest. */
  .btns {
    --tap: 0px;
  }
  .first {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    min-width: 0;
  }
  .big {
    flex: none;
    font-size: 1.5rem;
    line-height: 1.1;
    color: var(--text);
  }
  .big small {
    font-size: 0.85rem;
    font-weight: 400;
    color: var(--text-3);
  }
  .big.nearly {
    color: var(--warn);
  }
  .side {
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .due {
    color: var(--warn);
  }
  .bad {
    color: var(--bad);
  }
  .fact {
    margin: 0;
  }
  .btns {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: auto;
  }
  .btns:empty {
    display: none;
  }
  .btns > :global(:last-child:not(:first-child)) {
    margin-left: auto;
  }
  /* A phone's are for a thumb, and share the row. */
  :global(html.phone) .btns > :global(*) {
    flex: 1 1 auto;
    min-height: 44px;
    justify-content: center;
  }
  :global(html.phone) .quarry:not(.closed) .btns > :global(.end) {
    display: none;
  }
  @container panel (max-height: 150px) {
    .fact {
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
  }
  /* Short boxes (Center stage's bottom row): how full, how long ago and the ways to update are what's
     left; ending it is in Quarry then, which the title bar opens. So it is on a phone. */
  @container panel (max-height: 190px) {
    .ship {
      display: none;
    }
  }
  @container panel (max-height: 103px) {
    .quarry {
      gap: 5px;
    }
    .big {
      font-size: 1.3rem;
    }
    .fact:not(.told):not(.bad),
    .quarry:not(.closed) .btns > :global(.end) {
      display: none;
    }
  }
</style>
