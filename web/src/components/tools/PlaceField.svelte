<script lang="ts">
  // A field that asks for a place, with the ones the PC knows (decision 416.1).
  import { t } from "../../lib/lang/lang.svelte";
  import { askPlaces, findPlaces } from "../../lib/suggest";
  import Suggest from "../settings/Suggest.svelte";

  let { value = $bindable(""), label, bare = false, placeholder, here = "", disabled = false, onsave }: { value: string; label: string; bare?: boolean; placeholder?: string; /** Where you are, as the page has it: "landing|body|system". */ here?: string; disabled?: boolean; onsave?: (value: string) => void } = $props();
</script>

<Suggest bind:value {label} {bare} placeholder={placeholder ?? t("ledger.to.example")} {disabled} {onsave} find={async (q) => findPlaces(await askPlaces(), q, here)} />
