<script lang="ts">
  // Under a "with Discord" button: what this hub does with what Discord's own screen asks
  // for (spec decision 102). Discord's wording covers every server you're in, because it
  // has no narrower permission to offer; the hub only ever asks about the org's own.
  import { t } from "../../lib/lang/lang.svelte";

  let { org, instead }: { org: string; instead: string } = $props();
</script>

<p class="set-note">{t("discord.asks", { org, instead })}</p>
