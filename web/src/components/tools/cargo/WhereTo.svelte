<script lang="ts" module>
  /** Where something goes: a ship's id, or a place by name ("" when nobody says). */
  export interface To {
    into: string | null;
    place: string;
  }
</script>

<script lang="ts">
  // Where it is now: one of your ships, or a place, typed or one you have things at.
  import { title, type Spot, type Thing } from "../../../lib/cargo";
  import { t } from "../../../lib/lang/lang.svelte";

  let { to = $bindable(), ships, places, label, optional = false }: { to: To; ships: Thing[]; places: Spot[]; label: string; optional?: boolean } = $props();
  const id = $props.id();
</script>

<label class="set-field">
  <span>{label}</span>
  <select class="set-select" value={to.into ?? ""} onchange={(e) => (to = { ...to, into: e.currentTarget.value || null })}>
    <option value="">{t("ledger.to.place")}</option>
    {#each ships as s (s.id)}<option value={s.id}>{s.place ? t("ledger.to.ship_at", { ship: title(s), place: s.place }) : t("ledger.to.ship", { ship: title(s) })}</option>{/each}
  </select>
</label>
{#if !to.into}
  <label class="set-field">
    <span>{t("ledger.to.label")}</span>
    <input class="set-input" list={id} maxlength="80" placeholder={optional ? t("ledger.optional") : t("ledger.to.example")} value={to.place} oninput={(e) => (to = { ...to, place: e.currentTarget.value })} />
    <datalist {id}>{#each places as p (p.label)}<option value={p.label}></option>{/each}</datalist>
  </label>
{/if}
