<script lang="ts">
  import type { ShipCtx } from "../../lib/context";
  import { t } from "../../lib/lang/lang.svelte";

  let { ctx }: { ctx: ShipCtx } = $props();

  // The power plant feeds a bus; each system hangs off it. A system that's on is a lit
  // pill with a feed line from the bus; one that's off is a dashed outline with no feed.
  // (Each system's name is the key `power.sys.<system>`.)
  const ORDER = ["engines", "shield_generators", "shield_emitters", "weapons", "coolers", "life_support", "sensors", "gravity_generators"] as const;
  const plant = $derived(ctx.ship.power.powerplants);
  const systems = $derived(ORDER.filter((k) => ctx.ship.power[k] !== undefined));

  // The game has no quantum drive power flag. Its warning light is lit when the
  // drive is available (NAV) and off in SCM; the jump itself is inferred.
  const qdrv = $derived(ctx.ship.lights.qdrv);
  const quantum = $derived(
    ctx.ship.flight.quantum
      ? { on: true, state: "jumping", cls: "jump" }
      : qdrv === undefined
        ? null
        : qdrv === "off"
          ? { on: false, state: "scm", cls: "" }
          : qdrv === "nominal"
            ? { on: true, state: "ready", cls: "" }
            : { on: true, state: "fault", cls: "fault" },
  );
  const total = $derived(systems.length + (plant === undefined ? 0 : 1) + (quantum ? 1 : 0));
  const online = $derived(
    systems.filter((k) => ctx.ship.power[k]).length + (plant ? 1 : 0) + (quantum?.on ? 1 : 0),
  );
</script>

{#if total === 0}
  <p class="muted">{t("power.none")}</p>
{:else}
  <div class="bus" class:live={plant !== false}>
    <div class="top">
      <div class="plant" class:on={plant}>
        <span class="name">{t("power.plant")}</span><em>{plant ? t("power.on") : plant === false ? t("power.off") : "?"}</em>
      </div>
      <div class="summary">
        <span class="count num"><b>{online}</b>/{total}</span>
        <span class="label">{t("power.online")}</span>
      </div>
    </div>
    <div class="feeds">
      {#each systems as key (key)}
        {@const on = ctx.ship.power[key] === true}
        <div class="sys" class:on>
          <span class="name" data-fit="cut">{t(`power.sys.${key}`)}</span><em>{on ? t("power.on") : t("power.off")}</em>
        </div>
      {/each}
      {#if quantum}
        <div class="sys {quantum.cls}" class:on={quantum.on} title={t("power.quantum.title", { state: quantum.state })}>
          <span class="name" data-fit="cut">{t("power.quantum.label")}</span><em>{t("power.quantum.state", { state: quantum.state })}</em>
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    flex-wrap: wrap;
  }
  .summary {
    display: flex;
    align-items: baseline;
    gap: 6px;
  }
  .count {
    font-size: 1.15rem;
    color: var(--text-3);
    font-weight: 600;
  }
  .count b {
    color: var(--text);
    font-weight: 750;
  }
  .bus {
    --feed: var(--accent);
    display: grid;
    gap: 0;
  }
  .plant,
  .sys {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    min-width: 0;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 550;
    color: var(--text-3);
    border: 1px dashed var(--line-2);
  }
  .name {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  em {
    font-style: normal;
    font-size: 0.6rem;
    font-weight: 750;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    flex: none;
  }
  .on {
    color: var(--text);
    border: 1px solid var(--feed);
    background: color-mix(in srgb, var(--feed) 18%, transparent);
  }
  .on em {
    color: var(--feed);
  }
  .plant {
    min-width: 150px;
    height: var(--row);
  }
  /* The bus: a spine down from the power plant, and a rail above each row of systems, so
     every system is fed from the plant directly (never through the one above it). Rows
     are --row tall with --gy between them; each rail sits 4 to 7 px above its row. */
  .bus {
    --row: 22px;
    --gy: 12px;
  }
  .feeds {
    --rail: var(--line-2);
    position: relative;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
    grid-auto-rows: var(--row);
    gap: var(--gy) 6px;
    padding: var(--gy) 0 0 14px;
    margin-top: 6px;
    background: repeating-linear-gradient(
      to bottom,
      transparent 0 calc(var(--gy) - 7px),
      var(--rail) calc(var(--gy) - 7px) calc(var(--gy) - 4px),
      transparent calc(var(--gy) - 4px) calc(var(--row) + var(--gy))
    );
  }
  /* A short panel (the layouts that fill the screen): tighter rows. */
  @container panel (max-height: 240px) {
    .bus {
      --row: 20px;
      --gy: 9px;
    }
    .feeds {
      margin-top: 4px;
    }
  }
  /* Shorter still (Center stage on a 768 px laptop screen). */
  @container panel (max-height: 130px) {
    .bus {
      --row: 18px;
      --gy: 7px;
    }
    .feeds {
      margin-top: 3px;
    }
  }
  /* Narrow (Center stage's side column on a mid-size window): the pills close up so three
     still fit across. */
  @container panel (max-width: 360px) {
    .plant,
    .sys {
      gap: 4px;
      padding: 2px 6px;
      font-size: 0.7rem;
    }
    em {
      font-size: 0.56rem;
      letter-spacing: 0.06em;
    }
    .feeds {
      grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
      gap: var(--gy) 5px;
      padding-left: 12px;
    }
  }
  .bus.live .feeds {
    --rail: var(--feed);
  }
  .feeds::before {
    content: "";
    position: absolute;
    left: 0;
    top: -10px;
    bottom: calc(var(--row) + 4px);
    width: 3px;
    background: var(--rail);
  }
  /* Each powered system's feed from its rail. */
  .sys.on::before {
    content: "";
    position: absolute;
    left: 50%;
    top: -5px;
    width: 2px;
    height: 5px;
    background: var(--feed);
  }
  .sys {
    height: var(--row);
    box-sizing: border-box;
  }
  .sys.jump {
    --feed: var(--nav);
  }
  .sys.fault {
    --feed: var(--bad);
  }
  .muted {
    color: var(--text-3);
  }
</style>
