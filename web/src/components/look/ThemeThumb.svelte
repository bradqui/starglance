<script lang="ts">
  import type { Scheme, Theme } from "../../lib/themes";
  import { palette } from "../../lib/themes";
  // A theme at a glance: its page, a panel on it, and its colors on that.
  let { theme, scheme }: { theme: Theme; scheme: Scheme } = $props();
  const p = $derived(palette(theme, scheme));
  const worn = $derived(theme.mine?.[scheme] ?? null);
  const page = $derived([worn?.page?.pattern?.css, worn?.page?.fill, `linear-gradient(${p.bg} 0 0)`].filter(Boolean).join(", "));
  const panel = $derived(worn?.vars["--my-panel"]?.replace(/var\([^)]*\)/g, p.panel) ?? `linear-gradient(180deg, ${p.panel2}, ${p.panel})`);
</script>

<span class="thumb" style:background={page} aria-hidden="true">
  <span class="panel-bit" style:background={panel} style:border-color={p.line2} style:border-radius="min({theme.house ? "6px" : theme.radius.split(" ")[0]}, 9px)">
    <i class="ring" style:border-color="{p.accent} {p.accent} {p.line2} {p.accent}"></i>
    <i class="bar" style:background={p.text}></i>
    <i class="bar short" style:background={p.data}></i>
  </span>
</span>

<style>
  .thumb {
    display: grid;
    place-items: center;
    width: 100%;
    height: 100%;
    border-radius: 4px;
    overflow: hidden;
  }
  .panel-bit {
    display: grid;
    grid-template: 1fr 1fr / auto 1fr;
    align-items: center;
    gap: 2px 6px;
    width: 78%;
    height: 70%;
    padding: 4px 8px;
    border: 1px solid;
    box-sizing: border-box;
  }
  .ring {
    grid-row: 1 / -1;
    height: min(100%, 24px);
    aspect-ratio: 1;
    border: 3px solid;
    border-radius: 50%;
    box-sizing: border-box;
  }
  .bar {
    align-self: end;
    height: 3px;
    border-radius: 2px;
  }
  .short {
    align-self: start;
    width: 60%;
  }
</style>
