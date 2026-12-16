<script lang="ts">
  // Under a "with Discord" button: what this hub does with what Discord's own screen asks
  // for (spec decision 102). Discord's wording covers every server you're in, because it
  // has no narrower permission to offer; the hub only ever asks about the org's own.
  let { org, instead }: { org: string; instead: string } = $props();
</script>

<p class="set-note">
  Discord will ask to share your member info. This hub uses it for one thing: your name, avatar and roles in {org}'s Discord server, to
  keep your membership in step with your role there. It never sees your messages and can't list your servers. {instead}
</p>
