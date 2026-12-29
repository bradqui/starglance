<script lang="ts">
  import { provideDesign, type DesignId } from "../lib/designs";
  import { t } from "../lib/lang/lang.svelte";
  import Dial from "./gauges/Dial.svelte";

  // A small dial drawn in one design, for the design picker (Settings → Look).
  let { design }: { design: DesignId } = $props();
  provideDesign(() => design);
</script>

<Dial label={t("part.example")} value={62} max={100} labels={4} display="62" unit={t("unit.ms")} format={() => ""} color="var(--accent)" />
