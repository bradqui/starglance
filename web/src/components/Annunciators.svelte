<script lang="ts">
  import { t } from "../lib/lang/lang.svelte";
  import { LIGHT_KEYS, type Level, type LightKey } from "../lib/types";

  let {
    lights = {},
    items,
    compact = false,
    columns = 5,
  }: {
    lights?: Partial<Record<LightKey, Level>>;
    /** Lamps of the caller's own instead of the ship's ten (a part's: gear, armistice). */
    items?: { key: string; code: string; name: string; level: Level | "lit" }[];
    compact?: boolean;
    columns?: number;
  } = $props();

  // The ship's ten: each one's code as the game's panel writes it (`warn.code.pwr`: PWR) and
  // its short name under it (`warn.name.pwr`).
  const shown = $derived(
    items ?? LIGHT_KEYS.map((key) => ({ key, code: t(`warn.code.${key}`), name: t(`warn.name.${key}`), level: lights[key] ?? ("off" as Level) })),
  );
</script>

<div class="grid annunciators" class:compact class:own={!!items} style:--cols={columns === 5 ? null : columns} role="list" aria-label={items ? undefined : t("warn.lights")}>
  {#each shown as { key, code, name, level } (key)}
    <div class="light {level === 'lit' ? 'minor lit' : level}" role="listitem" title={items ? (name ? t("warn.lamp_title", { code, name }) : code) : t("warn.light_title", { name, level })}>
      <span class="code">{code}</span>
      {#if !compact && name}<span class="name">{name}</span>{/if}
    </div>
  {/each}
</div>

<style>
  .grid {
    display: grid;
    grid-template-columns: repeat(var(--cols, 5), minmax(0, 1fr));
    gap: 4px;
  }
  .own {
    grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
    height: 100%;
  }
  /* On, and nothing wrong: a lit tile as the design draws one, in green. */
  .lit {
    --warn: var(--good);
  }
  .own .light {
    align-content: center;
    overflow: hidden;
    white-space: nowrap;
  }
  .own .light > span {
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* A part's lamp says what it is even while dark, where a design leaves the ship's ten
     warning lights nearly blank (over the designs' own rules, hence the weight). */
  .own.own.own.own .light.off > span.code {
    color: var(--text-2);
  }
  .own.own.own.own .light.off > span.name {
    color: var(--text-3);
    opacity: 1;
  }
  .own.own.own.own .light > span.name {
    font-size: 0.64rem;
  }
  /* A part one cell high: its name and what it says side by side. The name gives way. */
  @container (max-height: 36px) {
    .own .light {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 0.6em;
      padding: 0 5px;
    }
    .own .light > .code {
      min-width: 0;
    }
    .own .light > .name {
      flex: none;
    }
  }
  .light {
    display: grid;
    place-items: center;
    gap: 1px;
    padding: 5px 2px 4px;
    min-height: var(--tile-h, 0px);
    border-radius: var(--radius-sm);
    border: 1px solid var(--line);
    background: var(--bg-2);
    color: var(--text-3);
    transition:
      background var(--quick),
      color var(--quick),
      border-color var(--quick);
  }
  @container panel (max-width: 330px) {
    .name {
      display: none;
    }
    .light {
      padding: 8px 2px;
    }
  }
  .compact .light {
    padding: 7px 2px;
  }
  .code {
    font-family: var(--mono);
    font-weight: 700;
    font-size: var(--tile-code, 0.8rem);
    letter-spacing: 0.06em;
  }
  /* In a language whose words are longer than English's, the lamps under the lights don't
     widen a narrow panel (WarningsPanel.svelte), so there the codes close up to stay inside
     their tiles (spec decision 343.1). English is as it was. */
  @container panel (max-width: 310px) {
    :global(:root:not([lang="en"])) .code {
      font-size: calc(var(--tile-code, 0.8rem) * 0.9);
      letter-spacing: 0;
    }
  }
  .name {
    font-size: 0.54rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    opacity: 0.8;
  }
  .nominal {
    color: var(--good);
    border-color: color-mix(in srgb, var(--good) 25%, transparent);
    background: color-mix(in srgb, var(--good) 7%, transparent);
  }
  .minor,
  .minor_flashing {
    color: var(--bg);
    background: var(--warn);
    border-color: var(--warn);
    box-shadow: 0 0 18px color-mix(in srgb, var(--warn) 33%, transparent);
  }
  .major,
  .major_flashing {
    color: var(--on-bad);
    background: var(--bad);
    border-color: var(--bad);
    box-shadow: 0 0 22px color-mix(in srgb, var(--bad) 40%, transparent);
  }
  .minor_flashing,
  .major_flashing {
    animation: flash var(--alarm) steps(1) infinite;
  }
</style>
