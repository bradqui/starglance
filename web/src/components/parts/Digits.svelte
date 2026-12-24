<script lang="ts">
  // A number in seven-segment digits, as a digital clock's (issue 249). The unlit segments
  // show faintly, so a digit's place never moves.
  let { text, unit = "", longest = "", color = "var(--accent)", label }: { text: string; unit?: string; longest?: string; color?: string; label: string } = $props();
  let w = $state(0);
  let h = $state(0);
  // a, b, c, d, e, f, g: the top, then clockwise, then the middle.
  const ON: Record<string, string> = { 0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg", "-": "g", " ": "" };
  const S: Record<string, string> = {
    a: "M3 0H13L11 3H5Z", b: "M14 1V11L12.6 12L11 10.4V4Z", c: "M14 15V25L11 22V15.6L12.6 14Z", d: "M3 26H13L11 23H5Z",
    e: "M2 15V25L5 22V15.6L3.4 14Z", f: "M2 1V11L3.4 12L5 10.4V4Z", g: "M4.4 13L6 11.5H10L11.6 13L10 14.5H6Z",
  };
  const SMALL = /[.,:/]/;
  const split = $derived.by(() => {
    const t = text.replace(/[−–—]/g, "-");
    const m = /^([-\d.,:/ ]+)(.*)$/.exec(t);
    return m ? { digits: m[1].trim(), rest: m[2].trim() } : { digits: "--", rest: "" };
  });
  const room = $derived(/^[-\d.,:/]+/.exec(longest.replace(/[−–—]/g, "-"))?.[0] ?? "");
  const W = (c: string) => (c === "/" ? 13 : SMALL.test(c) ? 7 : 18);
  const wide = (s: string) => [...s].reduce((n, c) => n + W(c), 0);
  const full = (s: string) => [...s].filter((c) => !SMALL.test(c)).length;
  const span = $derived(Math.max(wide(split.digits), wide(" ".repeat(Math.max(0, full(room) - full(split.digits))) + split.digits), wide(room)));
  const placed = $derived.by(() => {
    // As many unlit places before it as it could still fill, its last digit always at the end.
    const s = " ".repeat(Math.max(0, full(room) - full(split.digits))) + split.digits;
    let x = Math.max(0, span - wide(s));
    return [...s].map((c) => { const at = x; x += W(c); return { c, at }; });
  });
  const rest = $derived([split.rest, unit].filter(Boolean).join(" "));
  const fits = (beside: number) => Math.min((w - beside) / (span + 4), (h * 0.86) / 26, 5);
  // Its unit is left out where the digits would be small because of it.
  const beside = $derived(rest ? rest.length * 7.4 + 8 : 0);
  const tail = $derived(fits(beside) < Math.min(0.9, fits(0) * 0.7) ? "" : rest);
  const k = $derived(fits(tail ? beside : 0));
</script>

<div class="digits" style:--c={color} style:--half="{13 * k}px" bind:clientWidth={w} bind:clientHeight={h} role="img" aria-label="{label} {text} {unit}">
  {#if k > 0}
    <svg viewBox="0 0 {span + 4} 26" width={(span + 4) * k} height={26 * k} aria-hidden="true">
      <g transform="skewX(-6) translate(3 0)">
        {#each placed as p, i (i)}
          {#if p.c === ":"}<path d="M{p.at + 1} 7h3v3h-3ZM{p.at + 1} 16h3v3h-3Z" class="on" />
          {:else if p.c === "/"}<path d="M{p.at + 1} 26L{p.at + 8} 0h2.4L{p.at + 3.4} 26Z" class="on" />
          {:else if SMALL.test(p.c)}<path d="M{p.at + 1} 23h3v3h{p.c === ',' ? -4 : -3}Z" class="on" />
          {:else}
            <g transform="translate({p.at} 0)">
              {#each Object.keys(S) as s (s)}<path d={S[s]} class={ON[p.c]?.includes(s) ? "on" : "off"} />{/each}
            </g>
          {/if}
        {/each}
      </g>
    </svg>
    {#if tail}<small class:high={tail.startsWith("°")}>{tail}</small>{/if}
  {/if}
</div>

<style>
  .digits {
    display: flex;
    align-items: center;
    justify-content: var(--digits-at, center);
    gap: 6px;
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  svg {
    flex: none;
    overflow: visible;
  }
  .on {
    fill: var(--c);
  }
  .off {
    fill: var(--c);
    opacity: 0.09;
  }
  small {
    white-space: nowrap;
    /* (On the digits' own line, wherever they are in the box.) */
    align-self: center;
    transform: translateY(calc(var(--half) - 0.75em));
    font: 500 0.72rem var(--mono);
    color: var(--text-3);
  }
  small.high {
    align-self: center;
    font-size: 1rem;
    transform: translateY(calc(0.45em - var(--half)));
  }
  :global(html.fx) .on {
    filter: drop-shadow(0 0 1.2px var(--c));
  }
</style>
