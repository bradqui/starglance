<script lang="ts">
  // Holo's backdrop: a shallow tunnel of frames shrinking to the middle of the screen, with
  // rails from every edge that stop at the innermost frame. Faint, and faded out towards
  // the middle so it never competes with the panels (the Cockpit Explorer's final tunnel).
  let { inside = false }: { inside?: boolean } = $props();
  const VX = 800;
  const VY = 470;
  const W = 900;
  const H = 560;
  const N = 6;
  const STEP = 1.12;
  const zin = STEP ** (N - 1);
  const inner = (x: number, y: number) => [VX + (x - VX) / zin, VY + (y - VY) / zin];
  const frames = Array.from({ length: N }, (_, k) => {
    const z = STEP ** k;
    return { x: VX - W / z, y: VY - H / z, w: (2 * W) / z, h: (2 * H) / z };
  });
  const rails: number[][] = [];
  for (let x = VX - W; x <= VX + W + 1; x += 72) rails.push([x, VY - H], [x, VY + H]);
  for (let y = VY - H + 70; y < VY + H; y += 70) rails.push([VX - W, y], [VX + W, y]);
  const lines = rails.map(([x, y]) => [x, y, ...inner(x, y)].map((n) => n.toFixed(1)));
</script>

<svg class="tunnel" class:inside viewBox="0 0 1600 1000" preserveAspectRatio="none" aria-hidden="true">
  <g>
    {#each frames as f, i (i)}<rect x={f.x} y={f.y} width={f.w} height={f.h} />{/each}
    {#each lines as [x1, y1, x2, y2], i (i)}<line {x1} {y1} {x2} {y2} />{/each}
  </g>
</svg>

<style>
  .tunnel {
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    z-index: -1; /* under the page's content, inside #app */
    pointer-events: none;
    opacity: 0.2;
    -webkit-mask: radial-gradient(ellipse 66% 64% at 50% 47%, transparent 58%, rgb(0 0 0 / 0.45) 82%, #000 100%);
    mask: radial-gradient(ellipse 66% 64% at 50% 47%, transparent 58%, rgb(0 0 0 / 0.45) 82%, #000 100%);
  }
  .tunnel.inside {
    position: absolute;
  }
  g {
    fill: none;
    stroke: var(--accent);
    stroke-width: 1;
    vector-effect: non-scaling-stroke;
  }
  rect,
  line {
    vector-effect: non-scaling-stroke;
  }
</style>
