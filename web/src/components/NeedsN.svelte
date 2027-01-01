<script lang="ts">
  // How much is waiting in Tools (decision 523.1): a small number beside a name, which says what it
  // is when it's pointed at or read out.
  import type { Needing } from "../lib/needs.svelte";

  let { needs, said = false }: { needs: Needing; /** The line stands beside it, so it isn't read out twice. */ said?: boolean } = $props();
</script>

<span class="needs-n num" role={said ? undefined : "img"} aria-hidden={said || undefined} aria-label={said ? undefined : needs.line} title={said ? undefined : needs.line}>{needs.n}</span>

<style>
  .needs-n {
    display: inline-grid;
    place-items: center;
    box-sizing: border-box;
    min-width: 16px;
    height: 16px;
    padding: 0 4px;
    border-radius: 8px;
    background: var(--warn);
    color: var(--bg);
    font-size: 10.5px;
    font-weight: 700;
    line-height: 1;
    vertical-align: middle;
  }
</style>
