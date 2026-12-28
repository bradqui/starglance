<script lang="ts">
  import { ease } from "../lib/motion";
  // The Focus strip (Settings → Flight phases): one fixed band at the top of the dashboard
  // with the numbers that matter in this phase. It never moves; only its content changes.
  import { alertLights } from "../lib/alerts";
  import type { PanelCtx } from "../lib/context";
  import { altitude, destinationName, lightName, pct, placeText, speedIn } from "../lib/format";
  import { namesFor } from "../lib/gamenames.svelte";
  import { fixed, t } from "../lib/lang/lang.svelte";
  import type { Phase } from "../lib/phase";

  let { ctx, phase }: { ctx: PanelCtx; phase: Phase } = $props();

  /** What a number in the strip is: its label is the key `strip.label.<id>`. */
  type Item = "health" | "oxygen" | "where" | "agl" | "vsi" | "gear" | "speed" | "altitude" | "hydrogen" | "route" | "quantum_to" | "quantum_fuel" | "shields" | "warnings" | "guns" | "decoys";
  /** A number with its unit: "212 m/s". */
  const reading = (value: string, unit: string) => t("strip.reading", { value, unit });

  const items = $derived.by((): [Item, string, string?][] => {
    const s = ctx.snap;
    const ship = s.ship;
    const f = ship?.flight;
    const v = s.vitals;
    const named = namesFor(ctx);
    const to = s.location?.route?.destination;
    const dest = to ? destinationName(named(to)) : null; // (the game's own name for it, in your game's language)
    const spd = speedIn(f?.speed ?? null, ctx.prefs.speedUnit);
    const place = placeText(s.location, { locomotion: s.status?.locomotion, landed: ship?.landed, quantum: f?.quantum }, named);
    switch (phase) {
      case "foot":
        return [
          ["health", pct(v?.health ?? null), v?.health != null && v.health < 0.5 ? "bad" : ""],
          ["oxygen", pct(v?.oxygen ?? null), v?.oxygen != null && v.oxygen < 0.3 ? "bad" : ""],
          ["where", place ?? "—"],
        ];
      case "landing": {
        const agl = f?.radar_alt;
        return [
          ["agl", agl == null ? "—" : reading(String(Math.round(agl)), t("unit.m")), agl != null && agl < 20 ? "warn" : ""],
          ["vsi", f?.vsi == null ? "—" : reading(`${f.vsi > 0 ? "+" : ""}${fixed(f.vsi, 1)}`, t("unit.ms")), f?.vsi != null && f.vsi < -10 ? "warn" : ""],
          // (A state this page doesn't know shows as its own name, capitalized.)
          ["gear", ship?.gear ? t("strip.gear", { state: ship.gear, name: ship.gear[0].toUpperCase() + ship.gear.slice(1) }) : "—", ship?.gear === "retracted" ? "warn" : ""],
          ["speed", reading(spd.value, spd.unit)],
        ];
      }
      case "cruise": {
        const alt = altitude(f?.alt ?? null);
        return [
          ["speed", reading(spd.value, spd.unit)],
          ["altitude", alt.unit ? reading(alt.value, alt.unit) : alt.value],
          ["hydrogen", pct(f?.h2_fuel ?? null), f?.h2_fuel != null && f.h2_fuel < 0.25 ? "warn" : ""],
          [dest ? "route" : "where", dest ?? place ?? "—"],
        ];
      }
      case "quantum":
        return [
          ["quantum_to", dest ?? "—"],
          ["quantum_fuel", f?.qt_fuel == null ? "—" : pct(f.qt_fuel)],
          ["hydrogen", pct(f?.h2_fuel ?? null)],
        ];
      case "combat": {
        const lights = Object.keys(alertLights(ship?.lights ?? {}, ship?.master_mode)).map((k) => lightName(k));
        const w = s.weapons;
        const decoys = w?.countermeasures.find((c) => c.type.toLowerCase().includes("decoy"));
        return [
          ["shields", ship?.shields.powered === false ? t("strip.shields.down") : ship?.shields.powered ? t("strip.shields.up") : "—", ship?.shields.powered === false ? "bad" : ""],
          ["warnings", lights.length ? lights.join(" · ") : t("strip.warnings.none"), lights.length ? "warn" : ""],
          ["guns", w ? `${w.guns.filter((g) => g.ready).length} / ${w.guns.length}` : "—"],
          ["decoys", decoys ? String(decoys.count) : "—", decoys?.count === 0 ? "bad" : ""],
        ];
      }
    }
  });
</script>

<section class="strip focus-strip" in:ease aria-label={t("strip.focus", { phase: t(`phase.${phase}`) })}>
  <span class="phase">{t(`phase.${phase}`)}</span>
  <div class="items">
    {#each items as [id, value, tone] (id)}
      <div class="item">
        <span class="label">{t(`strip.label.${id}`)}</span>
        <b class="num {tone ?? ''}">{value}</b>
      </div>
    {/each}
  </div>
</section>

<style>
  .strip {
    display: flex;
    align-items: center;
    gap: 16px;
    min-height: 36px;
    padding: 4px 12px;
    border: var(--border-w, 1px) solid var(--accent);
    border-radius: var(--radius);
    background: linear-gradient(90deg, color-mix(in srgb, var(--accent) 12%, var(--panel)), var(--panel));
    overflow: hidden;
  }
  .phase {
    flex: none;
    font-family: var(--font-display);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--bg);
    background: var(--accent);
    border-radius: var(--radius-chip);
    padding: 2px 8px;
  }
  .items {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 26px;
    min-width: 0;
  }
  .item {
    display: flex;
    align-items: baseline;
    gap: 7px;
    min-width: 0;
  }
  .item .label {
    font-size: 0.6rem;
  }
  .item b {
    font-size: 1.05rem;
    font-weight: 700;
    line-height: 1.15;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .warn {
    color: var(--warn);
  }
  .bad {
    color: var(--bad);
  }
</style>
