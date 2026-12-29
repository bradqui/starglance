<script lang="ts">
  // A field that asks for a place, with the ones the PC knows (decision 416.1).
  import { t } from "../../lib/lang/lang.svelte";
  import { askPlaces, findPlaces, nowAt } from "../../lib/suggest.svelte";
  import Suggest from "../settings/Suggest.svelte";

  let { value = $bindable(""), label, bare = false, placeholder, first = [], disabled = false, onsave }: { value: string; label: string; bare?: boolean; placeholder?: string; /** Offered before those you've used, with nothing typed. */ first?: string[]; disabled?: boolean; onsave?: (value: string) => void } = $props();
</script>

<Suggest bind:value {label} {bare} placeholder={placeholder ?? t("ledger.to.example")} {disabled} {onsave} find={async (q) => findPlaces(await askPlaces(), q, nowAt.where, first)} />
