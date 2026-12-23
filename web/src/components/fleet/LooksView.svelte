<script lang="ts">
  // The Looks tab (decision 307.1): everybody who lets the fleet take copies of their layouts
  // and themes, and what they made.
  import type { CardLook } from "../../lib/look/card";
  import type { Prefs } from "../../lib/prefs.svelte";
  import type { Scheme } from "../../lib/themes";
  import type { MemberSummary } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import LooksOf from "./LooksOf.svelte";

  let {
    rows,
    looks,
    hub,
    prefs,
    scheme,
    mayAdd,
  }: { rows: MemberSummary[]; looks: Record<string, CardLook>; hub: string | null; prefs: Prefs; scheme: Scheme; mayAdd: boolean } = $props();

  // (By name, so the page stays put while people come and go.)
  const from = $derived(rows.filter((r) => looks[r.id]?.save).sort((a, b) => a.name.localeCompare(b.name)));
</script>

<div class="set-page looks">
  <p class="set-note">
    These are layouts and themes people in your fleet made and don't mind sharing. {mayAdd ? "Add one, and it's yours to change however you like." : "Save one as a file, and open it in Starglance on your PC to use it."}
  </p>
  {#each from as m (m.id)}
    <Group title={m.name} bare><LooksOf member={m} look={looks[m.id]} {hub} {prefs} {scheme} {mayAdd} /></Group>
  {/each}
</div>

<style>
  .looks {
    max-width: 1100px;
  }
</style>
