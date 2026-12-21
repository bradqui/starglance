<script lang="ts">
  import { wingVar } from "../../lib/safe";
  import type { Wing } from "../../lib/types";

  // A wing's tag in its colour: in roster headers, beside names, in the alarms.
  let { wing, title = true }: { wing: Pick<Wing, "tag" | "colour" | "name">; title?: boolean } = $props();
</script>

<span class="wtag" style:--w={wingVar(wing.colour)} title={title ? wing.name : undefined}>{wing.tag}</span>

<style>
  .wtag {
    display: inline-grid;
    place-items: center;
    height: 16px;
    padding: 0 4px;
    border-radius: var(--radius-chip);
    background: var(--w);
    color: var(--bg);
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    line-height: 1;
    flex: none;
  }
</style>
