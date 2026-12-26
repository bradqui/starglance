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

  let { to = $bindable(), ships, places, label, optional = false }: { to: To; ships: Thing[]; places: Spot[]; label: string; optional?: boolean } = $props();
  const id = $props.id();
</script>

<label class="set-field">
  <span>{label}</span>
  <select class="set-select" value={to.into ?? ""} onchange={(e) => (to = { ...to, into: e.currentTarget.value || null })}>
    <option value="">At a place</option>
    {#each ships as s (s.id)}<option value={s.id}>In {title(s)}{s.place ? `, ${s.place}` : ""}</option>{/each}
  </select>
</label>
{#if !to.into}
  <label class="set-field">
    <span>Place</span>
    <input class="set-input" list={id} maxlength="80" placeholder={optional ? "Optional" : "Station or city"} value={to.place} oninput={(e) => (to = { ...to, place: e.currentTarget.value })} />
    <datalist {id}>{#each places as p (p.label)}<option value={p.label}></option>{/each}</datalist>
  </label>
{/if}
