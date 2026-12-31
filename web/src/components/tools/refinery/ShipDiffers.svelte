<script lang="ts">
  // A refinery's terminal lists what's in the ship: where the records say otherwise, each line is
  // shown as it was and as it is, for the player to update the ship or leave it (decision 51A.1).
  // Nothing changes by itself, and the change has its own Undo, here and in Quarry.
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { didSay, type Sentence } from "../../../lib/didsay";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lineKey, qualityLabel } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { lineName, type RShip, type SetupRead } from "../../../lib/refinery";
  import { scuText } from "../../../lib/scu";
  import { toolCall, when } from "../../../lib/tools.svelte";
  import { whatName } from "../../../lib/toolwords";

  let { read, ship, onchanged }: { read: SetupRead; ship: RShip | undefined; /** The ship's contents aren't what they were. */ onchanged: () => Promise<void> } = $props();

  const lines = $derived(read.differs ?? []);
  /** What was read and left as it is: a capture of anything else asks again. */
  let left = $state.raw<SetupRead | null>(null);
  const missing = $derived(lines.filter((l) => l.was === null && l.kind === "ore"));
  let toSession = $state(true);
  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  let done = $state.raw<{ said: Said; undo: number } | null>(null);

  async function change(body: Record<string, unknown>) {
    busy = true;
    error = null;
    try {
      const got = await toolCall<{ said: string; said_told?: Sentence[]; undo: number | null }>("mining", body);
      done = got.undo === null ? null : { said: didSay(got.said_told, got.said), undo: got.undo };
      left = null;
    } catch (e) {
      error = sayOf(e);
      if (body.action === "undo") done = null; // too late for it
    }
    await onchanged();
    busy = false;
  }
  const update = () =>
    change({
      action: "recount",
      target: read.ship,
      session: toSession ? read.session?.id : undefined,
      lines: lines.map(({ what, kind, quality, was, amount }) => ({ what, kind, quality, was, amount })),
    });
  const amount = (x: number) => scuText(x, 2);
</script>

{#if done}
  <div class="updated" transition:fold role="status">
    <p>{done.said()}</p>
    <button type="button" class="set-btn small" disabled={busy} onclick={() => change({ action: "undo", rev: done!.undo })}>{t("tools.said.undo")}</button>
  </div>
{/if}
{#if error}<p class="set-alert warn" role="alert">{error()}</p>{/if}
{#if lines.length && ship && left !== read}
  <div class="differs" transition:fold role="group" aria-label={t("refinery.differs.title", { ship: ship.name })}>
    <p class="title">{t("refinery.differs.title", { ship: ship.name })}</p>
    <ul>
      {#each lines as l (lineKey(l))}
        <li>
          <span class="nm">{l.kind === "inert" ? t("tools.inert") : whatName(l)} {#if l.kind !== "inert"}<span class="muted num">{qualityLabel(l.quality)}</span>{/if}</span>
          <span class="num"><span class="muted">{l.was === null ? t("refinery.differs.none") : amount(l.was)}</span> → {t("quarryform.amount.scu", { amount: amount(l.amount) })}</span>
        </li>
      {/each}
    </ul>
    {#if read.session}
      <label class="to">
        <input type="checkbox" role="switch" class="set-switch" bind:checked={toSession} />
        {t("refinery.differs.to_session", { when: when(read.session.ended) })}
      </label>
    {/if}
    <span class="btns">
      <button type="button" class="set-btn" disabled={busy} onclick={() => (left = read)}>{t("refinery.differs.leave")}</button>
      <button type="button" class="set-btn primary" disabled={busy} onclick={update}>{t("refinery.differs.update")}</button>
    </span>
  </div>
{:else if missing.length && ship}
  <p class="set-alert warn">{t("refinery.differs.left", { names: missing.map(lineName).join(", "), ship: ship.name })}</p>
{/if}

<style>
  .differs,
  .updated {
    border-left: 3px solid var(--accent);
    background: var(--bg-2);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    padding: 8px 10px;
    font-size: 0.86rem;
    display: grid;
    gap: 8px;
  }
  .updated {
    border-left-color: var(--good);
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
  }
  p {
    margin: 0;
  }
  .title {
    font-weight: 600;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 2px 12px;
    padding: 4px 0;
    border-bottom: 1px solid var(--line);
  }
  .nm {
    overflow-wrap: anywhere;
  }
  .to {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
  }
  .btns {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
  }
</style>
