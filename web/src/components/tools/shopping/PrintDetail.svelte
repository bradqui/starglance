<script lang="ts">
  // A blueprint to get, picked on a list (decision 453.1): whether you have it, and who gives it.
  import { t } from "../../../lib/lang/lang.svelte";
  import type { Recipe } from "../../../lib/recipes";
  import { changeShopping, lineName, shopping, type Line } from "../../../lib/shopping.svelte";
  import SectionTile from "../SectionTile.svelte";
  import Sources from "../finder/Sources.svelte";

  let { line, how, writes, onown, back, onclose }: {
    line: Line;
    /** Who gives it; undefined while the game's files aren't read. */
    how: Recipe["how"] | undefined;
    writes: boolean;
    /** You have it; null: that can't be said from here. */
    onown: (() => void) | null;
    back: boolean;
    onclose: () => void;
  } = $props();
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("req.back") : t("kit.close")}</button></div>
<header>
  <SectionTile section={line.section} big />
  <div>
    <p class="sub">{line.section}{line.category !== line.section ? ` › ${line.category}` : ""}</p>
    <h2 class="display">{lineName(line)}</h2>
  </div>
</header>
<p class="state"><span class="chip" class:on={!line.left} class:good={!line.left}>{line.left ? t("req.print.to_get") : t("req.status.have")}</span></p>
{#if line.left && onown}<button type="button" class="set-btn primary" onclick={onown}>{t("ledger.blueprints.mine.yes")}</button>{/if}
{#if line.left && how}
  <section>
    <h3>{t("req.how.get_it")}</h3>
    <Sources {how} />
  </section>
{/if}
{#if writes}<div class="foot"><button type="button" class="set-btn small danger" disabled={shopping.busy} onclick={() => changeShopping({ action: "remove", need: line.id })}>{t("req.remove")}</button></div>{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 0 0 12px;
  }
  header > div {
    min-width: 0;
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
  section {
    margin-top: 12px;
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .sub {
    margin: 0;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .state {
    margin: 0 0 10px;
  }
  .foot {
    display: flex;
    justify-content: flex-end;
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
</style>
