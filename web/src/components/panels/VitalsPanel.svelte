<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { num, temp } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import Ring from "../gauges/Ring.svelte";

  let { ctx }: { ctx: PanelCtx } = $props();
  const v = $derived(ctx.snap.vitals);
  const bpm = $derived(v?.heart_rate ?? null);
  const where = $derived(t("vitals.state.value", { state: ctx.snap.status?.locomotion ?? "foot" }));
</script>

{#if !v}
  <p class="muted">{t("vitals.none")}</p>
{:else}
  <div class="rings">
    <Ring label={t("vitals.health")} value={v.health} />
    <Ring label={t("vitals.oxygen")} value={v.oxygen} />
    <Ring label={t("vitals.hunger")} value={v.hunger} />
    <Ring label={t("vitals.thirst")} value={v.thirst} />
  </div>
  <div class="stats">
    <div class="stat">
      <span class="label">{t("vitals.heart")}</span>
      <span class="val num" class:warn={bpm != null && bpm > 150}>{num(bpm, 0)}<small>{t("unit.bpm")}</small></span>
    </div>
    <div class="stat">
      <span class="label">{t("vitals.body")}</span>
      <span class="val num">{temp(v.body_temp)}</span>
    </div>
    <div class="stat">
      <span class="label">{t("vitals.state.label")}</span>
      <span class="val">{where}</span>
    </div>
    {#if v.intoxication}
      <div class="stat">
        <span class="label">{t("vitals.intox")}</span>
        <span class="val num warn">{v.intoxication}</span>
      </div>
    {/if}
  </div>
  {#if v.injuries?.length}
    <div class="injuries" aria-label={t("vitals.injuries")}>
      {#each v.injuries as inj (inj.part)}
        <span class="inj {inj.severity}" title={t("vitals.injury.title", { severity: inj.severity, tier: inj.tier })}>
          {inj.part}<b>{t("vitals.injury.severity", { severity: inj.severity })}</b><em>{t("vitals.injury.tier", { tier: inj.tier })}</em>
        </span>
      {/each}
    </div>
  {/if}
{/if}

<style>
  .injuries {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
    margin-top: 6px;
  }
  .inj {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 6px;
    border-radius: var(--radius-sm);
    font-size: 0.72rem;
    font-weight: 650;
    border: 1px solid var(--c);
    background: color-mix(in srgb, var(--c) 12%, transparent);
    --c: var(--warn);
  }
  .inj.moderate {
    --c: color-mix(in srgb, var(--warn) 50%, var(--bad));
  }
  .inj.severe {
    --c: var(--bad);
  }
  .inj b {
    font-size: 0.6rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--c);
  }
  .inj em {
    font-style: normal;
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--text-3);
  }
  .rings {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6px;
  }
  .stats {
    display: flex;
    gap: 4px;
    margin-top: 8px;
  }
  .stat {
    flex: 1;
    display: grid;
    gap: 1px;
    padding: 4px 7px;
    border: 1px solid var(--line);
    background: var(--bg-2);
    border-radius: var(--radius-sm);
    min-width: 0;
  }
  .val {
    font-weight: 700;
    font-size: 0.9rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .val small {
    font-size: 0.65em;
    color: var(--text-3);
    margin-left: 3px;
  }
  .warn {
    color: var(--warn);
  }
  .muted {
    color: var(--text-3);
    margin: 0;
  }
  /* A short, wide panel: each reading on one line. */
  @container panel (max-height: 170px) and (min-width: 400px) {
    .stats {
      margin-top: 6px;
    }
    .stat {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 6px;
      padding: 3px 7px;
    }
  }
</style>
