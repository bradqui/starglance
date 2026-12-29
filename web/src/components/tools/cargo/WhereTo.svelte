<script lang="ts" module>
  /** Where something goes: a ship's id, or a place by name ("" when nobody says). */
  export interface To {
    into: string | null;
    place: string;
  }
</script>

<script lang="ts">
  // Where it is now: one of your ships, on you, or a place, typed or picked from those the PC knows.
  import { ME, onMe, title, type Thing } from "../../../lib/cargo";
  import { t } from "../../../lib/lang/lang.svelte";
  import PlaceField from "../PlaceField.svelte";

  let { to = $bindable(), ships, label, optional = false, carried = true }: { to: To; ships: Thing[]; label: string; optional?: boolean; /** It can be on you: never a ship. */ carried?: boolean } = $props();
  const me = $derived(carried && !to.into && onMe(to.place));
  /** An option's value: a ship's id, or one of these, which no id is. */
  function pick(v: string) {
    if (v === "me") to = { into: null, place: ME };
    else to = { into: v || null, place: onMe(to.place) ? "" : to.place };
  }
</script>

<label class="set-field">
  <span>{label}</span>
  <select class="set-select" value={me ? "me" : (to.into ?? "")} onchange={(e) => pick(e.currentTarget.value)}>
    <option value="">{t("ledger.to.place")}</option>
    {#if carried}<option value="me">{t("ledger.me")}</option>{/if}
    {#each ships as s (s.id)}<option value={s.id}>{s.place ? t("ledger.to.ship_at", { ship: title(s), place: s.place }) : t("ledger.to.ship", { ship: title(s) })}</option>{/each}
  </select>
</label>
{#if !to.into && !me}
  <PlaceField bind:value={() => to.place, (place) => (to = { ...to, place })} label={t("ledger.to.label")} placeholder={optional ? t("ledger.optional") : undefined} />
{/if}
