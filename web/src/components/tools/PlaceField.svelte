<script lang="ts">
  // A field that asks for a place, with the ones the PC knows (decision 416.1).
  import { askPlaces, findPlaces } from "../../lib/suggest";
  import Suggest from "./Suggest.svelte";

  let { value = $bindable(""), label, placeholder = "Station or city", here = "", disabled = false, onsave }: { value: string; label: string; placeholder?: string; /** Where you are, as the page has it: "landing|body|system". */ here?: string; disabled?: boolean; onsave?: (value: string) => void } = $props();
</script>

<Suggest bind:value {label} {placeholder} {disabled} {onsave} find={async (q) => findPlaces(await askPlaces(), q, here)} />
