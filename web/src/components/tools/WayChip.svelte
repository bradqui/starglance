<script lang="ts">
  // How to get something, as a chip: the activity's icon, color, and word (decision 528.1).
  // Drawn by shop.css.
  import type { Activity } from "../../lib/activities";
  import ActivityIcon from "./ActivityIcon.svelte";

  let { way, word }: { way: Activity; word: string } = $props();
</script>

<span class="chip waychip act-{way}"><ActivityIcon {way} size={13} />{word}</span>
