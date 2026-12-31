<script lang="ts">
  // The screenshots the game took for Starglance, for every tool that reads one (decisions 280.3 and
  // 50A.1): the game keeps each, so here's how many there are and a way to delete them. Never the
  // player's own.
  import { sayOf, type Said } from "../../lib/actions/said";
  import { didSayAll } from "../../lib/didsay";
  import { fixed, t } from "../../lib/lang/lang.svelte";
  import { shotsCall, type Captures } from "../../lib/tools.svelte";
  import Ask from "./Ask.svelte";
  import Group from "./Group.svelte";
  import Row from "./Row.svelte";
  import Toggle from "./Toggle.svelte";

  let { captures: c, writes }: { captures: Captures; writes: boolean } = $props();

  let busy = $state(false);
  /** What came of it, or why it couldn't be done. */
  let said = $state.raw<Said[]>([]);
  let failed = $state(false);
  async function call(body: Parameters<typeof shotsCall>[0]) {
    busy = true;
    said = [];
    try {
      const out = await shotsCall(body);
      failed = false;
      if (body.action === "delete") said = didSayAll(out.lines, out.lines_told);
    } catch (e) {
      failed = true;
      said = [sayOf(e)];
    } finally {
      busy = false;
    }
  }
</script>

<Group title={t("agent.shots.title")} note={t("agent.shots.note")}>
  <Row label={c.count ? t("agent.shots.count", { n: c.count, size: fixed(c.bytes / 1_048_576, 1) }) : t("agent.shots.none")} hint={t("agent.shots.where")}>
    {#if writes && c.count}
      <Ask class="set-btn" label={t("agent.shots.delete")} question={t("agent.shots.delete_ask", { n: c.count })} yes={t("agent.shots.delete")} no={t("agent.shots.keep")} danger disabled={busy} onyes={() => call({ action: "delete" })} />
    {/if}
    {#snippet more()}
      {#each said as line, i (i)}<p class={failed ? "set-alert" : "set-note"} role="status">{line()}</p>{/each}
    {/snippet}
  </Row>
  <Toggle label={t("agent.shots.auto.label")} hint={t("agent.shots.auto.hint")} checked={c.auto_delete} disabled={busy || !writes} onchange={(on) => call({ action: "auto", on })} />
</Group>
