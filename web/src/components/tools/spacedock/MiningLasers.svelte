<script lang="ts">
  // What each mining laser on the ship does with its modules (decision 531.1), under the ship's
  // totals: one block for each, or for several alike. An active module counts while it's pressed.
  import { t } from "../../../lib/lang/lang.svelte";
  import { activeModules, alwaysOn, headChanged, laserRows, lasersSaid, type MiningHead } from "../../../lib/mininglaser";
  import { fold, folds } from "../../../lib/dockfolds.svelte";
  import { kindName, sidesSaid, timesName } from "../../../lib/spacedock";
  import Fold from "./Fold.svelte";

  let { heads }: { heads: MiningHead[] } = $props();
  const spots = $derived(heads.flatMap((h) => h.spots));
  const sides = $derived(sidesSaid(spots));
  /** "Mining laser: Left" where there are several that differ; nothing to tell apart otherwise. */
  const where = (h: MiningHead) => (heads.length < 2 ? kindName("WeaponMining", h.spots.length) : t("spacedock.mounts.with", { mount: kindName("WeaponMining", h.spots.length), name: h.spots.map((s) => sides[spots.indexOf(s)]).join(", ") }));
  /** What's pressed, by the laser's place and the module's in it: another module there starts off. */
  let pressed = $state<string[]>([]);
  const id = (h: MiningHead, i: number) => `${h.spots[0]} ${i} ${h.modules[i]?.cls}`;
  const press = (key: string) => (pressed = pressed.includes(key) ? pressed.filter((k) => k !== key) : [...pressed, key]);
</script>

<div class="whole">
  <Fold label={kindName("WeaponMining", spots.length)} folded={folds.lasers} said={lasersSaid(heads)} changed={heads.some(headChanged)} onfold={() => fold("lasers")}>
    <div class="lasers">
      {#each heads as h (h.spots[0])}
        {@const switched = activeModules(h)}
        {@const rows = laserRows(h, switched.filter((m) => pressed.includes(id(h, m.i))).map((m) => m.i))}
        {@const also = [...alwaysOn(h), ...(h.empty ? [t("spacedock.mining.slots_empty", { n: h.empty })] : [])]}
        <section aria-label={where(h)}>
          {#if heads.length > 1}<p class="sub">{where(h)}</p>{/if}
          <h4>{h.laser ? timesName(h.spots.length, h.laser.name) : t("spacedock.mining.none")}</h4>
          {#if h.laser && also.length}<p class="sub">{also.join(" · ")}</p>{/if}
          {#if rows.length}
            <dl>
              {#each rows as r (r.key)}
                <div>
                  <dt>{r.label}</dt>
                  <dd class="num">{r.value}{#if r.diff}<span class="diff" class:good={r.beside > 0} class:bad={r.beside < 0}>{r.diff}</span>{/if}{#if r.each.length}<span class="each">{t("spacedock.mining.modules", { bonuses: r.each.join(", ") })}</span>{/if}</dd>
                </div>
              {/each}
            </dl>
          {/if}
          {#if rows.some((r) => r.each.length)}<p class="sub">{t("spacedock.mining.no_total")}</p>{/if}
          {#if switched.length}
            <div class="on">
              <span class="sub">{t("spacedock.mining.include")}</span>
              {#each switched as m (m.i)}
                <button type="button" class="set-btn small" class:primary={pressed.includes(id(h, m.i))} aria-pressed={pressed.includes(id(h, m.i))} onclick={() => press(id(h, m.i))}>{m.name}{#if m.said}<span class="said">{m.said}</span>{/if}</button>
              {/each}
            </div>
          {/if}
        </section>
      {/each}
    </div>
  </Fold>
</div>

<style>
  /* Side by side where there's room, so several leave the 3D ship its place. */
  .lasers {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
    gap: 0 20px;
  }
  .whole {
    margin-top: 4px;
    border-top: 1px solid var(--line);
  }
  section {
    padding: 2px 0 8px;
  }
  h4 {
    margin: 0;
    font-size: 0.92rem;
    overflow-wrap: anywhere;
  }
  .sub {
    margin: 0;
    color: var(--text-3);
    font-size: 0.74rem;
  }
  dl {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
    gap: 4px 12px;
    margin: 6px 0;
  }
  dl > div {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  dt {
    color: var(--text-3);
    font-size: 0.7rem;
  }
  dd {
    margin: 0;
    font-size: 0.9rem;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
  }
  .diff {
    margin-left: 5px;
    color: var(--text-3);
    font-size: 0.74rem;
  }
  .good {
    color: var(--good);
  }
  .bad {
    color: var(--warn);
  }
  .each {
    display: block;
    color: var(--text-2);
    font-size: 0.72rem;
  }
  .on {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
    margin-top: 4px;
  }
  .said {
    margin-left: 6px;
    opacity: 0.8;
    font-weight: 400;
  }
</style>
