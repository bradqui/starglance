<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { t } from "../../lib/lang/lang.svelte";
  import Bar from "../Bar.svelte";
  import { keyed } from "../../lib/keys";

  let { ctx }: { ctx: PanelCtx } = $props();
  const w = $derived(ctx.snap.weapons);
  const ready = $derived(w ? w.guns.filter((g) => g.ready).length : 0);
  const total = $derived(w?.guns.length ?? 0);

  // Every gun on its own row: two of the same gun can be in different states.
  const guns = $derived(
    (w?.guns ?? []).map((g) => ({
      name: g.name.replace(/_/g, " "),
      ready: g.ready,
      powered: g.powered,
    })),
  );

  // Countermeasures as bars that empty, drawn like Hull. The game sends how many are left,
  // not a capacity, so each is measured against the most seen on this ship this session.
  const most = new Map<string, number>();
  const cms = $derived(
    (w?.countermeasures ?? []).map((cm) => {
      const key = `${ctx.snap.ship?.id ?? "?"}:${cm.type}`;
      const top = Math.max(most.get(key) ?? 0, cm.count);
      most.set(key, top);
      const frac = top ? cm.count / top : 0;
      return {
        type: cm.type,
        count: cm.count,
        frac,
        tone: (cm.count === 0 ? "bad" : frac < 0.25 ? "warn" : "accent") as "bad" | "warn" | "accent",
      };
    }),
  );
</script>

{#if !w}
  <p class="muted">{t("weapons.none")}</p>
{:else}
  <div class="top">
    <span class="count" role="img" aria-label={t("weapons.ready.label", { ready, total })}>
      <span class="big num" class:warn={total > 0 && ready < total}>{ready}<small>/{total}</small></span>
      <span class="label">{t("weapons.ready.word")}</span>
    </span>
    {#if w.group != null}<span class="chip group">{w.group_name ?? t("weapons.group", { n: w.group + 1 })}</span>{/if}
    <span class="chip" class:on={w.gimbals_locked} class:off={!w.gimbals_locked}>
      {t("weapons.gimbals", { state: w.gimbals_locked ? "locked" : w.gimbals_locked === false ? "free" : "unknown" })}
    </span>
  </div>
  {#if total}
    <ul class="guns" class:fill={ctx.fill}>
      {#each guns as gun, i (i)}
        <li class="guns-li" class:ready={gun.ready} class:off={!gun.powered}>
          <span class="led"></span>
          <span class="gname" data-fit="cut">{gun.name}</span>
          <span class="gstate">{t(!gun.powered ? "weapons.gun.off" : gun.ready ? "weapons.gun.ready" : "weapons.gun.not_ready")}</span>
        </li>
      {/each}
    </ul>
  {/if}
  {#if cms.length}
    <div class="cms">
      {#each keyed(cms, (c) => c.type) as { e: cm, key } (key)}
        <Bar label={t("weapons.cm", { type: cm.type })} value={cm.frac} text={String(cm.count)} tone={cm.tone} />
      {/each}
    </div>
  {/if}
{/if}

<style>
  .top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 6px 10px;
  }
  /* The weapon group (5.0) sits with the gimbals, at the right. */
  .top .group {
    margin-left: auto;
  }
  .count {
    display: flex;
    align-items: baseline;
    gap: 6px;
  }
  .big {
    font-size: 1.4rem;
    font-weight: 750;
    line-height: 1;
  }
  .big small {
    font-size: 0.55em;
    color: var(--text-3);
  }
  .big.warn {
    color: var(--warn);
  }
  .guns {
    list-style: none;
    padding: 0;
    margin: 8px 0 0;
    display: grid;
    gap: 2px;
  }
  /* A set box: a wide panel puts the guns side by side, so a long list still fits. */
  .guns.fill {
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
    column-gap: 4px;
  }
  .guns li {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 2px 7px;
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    font-size: 0.78rem;
    color: var(--text-2);
    min-width: 0;
  }
  .led {
    width: 6px;
    height: 6px;
    background: var(--warn);
    flex: none;
  }
  .ready .led {
    background: var(--good);
    box-shadow: 0 0 7px var(--good);
  }
  .off {
    color: var(--text-3);
  }
  .off .led {
    background: var(--line-2);
    box-shadow: none;
  }
  .gname {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-family: var(--mono);
    font-size: 0.76rem;
  }
  .gstate {
    flex: none;
    font-size: 0.68rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .cms {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
    gap: 6px 14px;
    margin-top: 8px;
  }
  /* A short panel: closer rows. */
  @container panel (max-height: 200px) {
    .guns,
    .cms {
      margin-top: 6px;
    }
    .guns {
      gap: 1px;
    }
    .guns li {
      padding: 1px 7px;
      line-height: 1.3;
    }
    .big {
      font-size: 1.2rem;
    }
    .top .chip {
      padding-block: 1px;
    }
  }
  .muted {
    color: var(--text-3);
    margin: 0;
  }
</style>
