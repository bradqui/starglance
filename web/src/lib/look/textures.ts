// The pictures some patterns (patterns.ts) are made of, worked out here from numbers: a woven
// carbon cloth, brushed and satin metal, lit pixel by pixel, a cloud of gas, and a hill's contour
// lines. Each repeats without a seam. Nothing is loaded and nothing here is random: the same
// numbers always make the same picture.

/** The same "random" numbers every time, so a theme's stars stay where they are. */
export function dice(seed: number): () => number {
  let s = seed;
  return () => {
    s = (s * 48271) % 2147483647;
    return s / 2147483647;
  };
}

const mod = (a: number, b: number) => ((a % b) + b) % b;
const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const step = (a: number, b: number, v: number) => {
  const t = clamp((v - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const hash = (() => {
  const roll = dice(4242);
  return Float32Array.from({ length: 4096 }, roll);
})();
const at = (x: number, y: number, seed: number) => hash[(Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(seed, 1274126177)) >>> 20];

/** Smooth noise, 0 to 1, that repeats every `w` across and `h` down. */
export function noise(x: number, y: number, w: number, h: number, seed: number): number {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const fx = step(0, 1, x - xi);
  const fy = step(0, 1, y - yi);
  const [x0, x1, y0, y1] = [mod(xi, w), mod(xi + 1, w), mod(yi, h), mod(yi + 1, h)];
  const top = at(x0, y0, seed) * (1 - fx) + at(x1, y0, seed) * fx;
  return top * (1 - fy) + (at(x0, y1, seed) * (1 - fx) + at(x1, y1, seed) * fx) * fy;
}
/** The same in several sizes at once, each half as big and half as strong as the last. */
export function cloud(x: number, y: number, w: number, h: number, seed: number, sizes = 5): number {
  let sum = 0;
  let of = 0;
  for (let i = 0, k = 1, f = 1; i < sizes; i++, k /= 2, f *= 2) {
    sum += k * noise(x * f, y * f, w * f, h * f, seed + i);
    of += k;
  }
  return sum / of;
}

/** How a surface is lit at a spot: 1 the brightest, 0 its plain color, -1 the darkest. */
export type Lit = (x: number, y: number) => number;

/** Carbon cloth, `tow` pixels to a bundle of fibers: each goes over two and under two, one
 * further along in each row, which makes the slanted steps (a 2 by 2 twill). It repeats every
 * eight bundles. */
export function carbonLit(tow: number): Lit {
  const fibers = Math.max(3, Math.round(tow / 1.4));
  return (x, y) => {
    const u = x / tow;
    const v = y / tow;
    const i = mod(Math.floor(u), 8);
    const j = mod(Math.floor(v), 8);
    const fu = u - Math.floor(u);
    const fv = v - Math.floor(v);
    const k = mod(i - j, 4);
    const up = k < 2; // the bundle running down is on top here
    const along = up ? (1 - k + fv) / 2 : (k - 2 + fu) / 2;
    const across = up ? fu : fv;
    // It curves up out of the weave and back down into it: lit where it faces the light, in
    // shade as it goes under. The two directions catch the light differently, which is what
    // makes the slanted ribs.
    const arch = step(-0.02, 0.2, along) * (1 - step(0.76, 1.02, along));
    const facing = 1 - 0.5 * along;
    const round = step(-0.08, 0.2, across) * (1 - step(0.8, 1.08, across));
    const name = up ? i + 8 * mod(j + k, 8) : 64 + j + 8 * mod(i - k + 2, 8);
    const fiber = at(Math.floor(across * fibers), name, 3) - 0.5;
    const bundle = at(name, 5, 9) - 0.5;
    const lit = (up ? 0.78 : 0.42) * arch * facing * round;
    return clamp(lit * (1 + 0.25 * bundle + 0.3 * fiber) - 0.42 * (1 - arch * round) - (up ? 0.1 : 0.2) + 0.08 * fiber, -1, 1);
  };
}

/** Brushed metal on a tile this many pixels a side: long fine scratches of every width, one
 * way (0: across, 1: slanting down, 2: down, 3: slanting up). */
export function brushedLit(tile: number, way: number): Lit {
  const [p, q] = [[1, 0], [1, 1], [0, 1], [-1, 1]][mod(way, 4)];
  const one = tile / Math.hypot(p, q); // it comes round again after this many, along and across
  const kinds = [
    [1.05, 90, 0.42],
    [1.05, 34, 0.26],
    [2.1, 190, 0.2],
    [4.5, 300, 0.1],
    [21, 500, 0.08],
  ].map(([wide, long, k], seed) => ({ n: Math.max(4, Math.round(one / wide)), l: Math.max(1, Math.round(one / long)), k, seed }));
  return (x, y) => {
    const a = (p * x + q * y) / tile;
    const b = (-q * x + p * y) / tile;
    let v = 0;
    // (each scratch starts somewhere else along it)
    for (const { n, l, k, seed } of kinds) v += k * (noise(a * l + at(mod(Math.floor(b * n), n), 1, seed) * l, b * n, l, n, 20 + seed) - 0.5);
    return clamp(v * 1.9, -1, 1);
  };
}

/** Smooth satin metal on a tile this many pixels a side: a grain so fine and faint that you
 * see it as a soft finish and not as a texture. It also keeps the shine from showing steps. */
export function satinLit(tile: number): Lit {
  return (x, y) => 0.075 * (at(mod(Math.floor(x), tile), mod(Math.floor(y), tile), 50) - 0.5) + 0.05 * (noise(x / 2, y / 2, tile / 2, tile / 2, 51) - 0.5);
}

/** The contour lines of a made-up hill country, on a tile of 1000: smooth, never crossing,
 * and every fifth heavier, as on a map. */
export function contourPaths(levels = 14, cells = 52): { fine: string; heavy: string } {
  const n = cells + 1;
  const T = 1000;
  const h = new Float32Array(n * n);
  // Hills and hollows of every size, long ones lying every which way. (One near an edge
  // shows on the other side too, so the tile repeats.)
  const roll = dice(97);
  const hills = Array.from({ length: 26 }, (_, i) => {
    const wide = i < 8 ? 0.13 + 0.09 * roll() : 0.05 + 0.06 * roll();
    const turn = roll() * Math.PI;
    return { x: roll(), y: roll(), cos: Math.cos(turn) / wide, sin: Math.sin(turn) / wide, long: 0.45 + 0.5 * roll(), high: (i < 8 ? 1 : 0.45) * (roll() < 0.62 ? 1 : -0.8) };
  });
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++)
      for (const q of hills)
        for (const dx of [-1, 0, 1])
          for (const dy of [-1, 0, 1]) {
            const [u, v] = [x / cells - q.x + dx, y / cells - q.y + dy];
            h[y * n + x] += q.high * Math.exp(-0.5 * (((u * q.cos + v * q.sin) * q.long) ** 2 + (v * q.cos - u * q.sin) ** 2));
          }
  const [lo, hi] = [Math.min(...h), Math.max(...h)];
  const out = ["", ""];
  for (let l = 1; l <= levels; l++) {
    const z = lo + ((hi - lo) * (l - 0.5)) / levels;
    // Where the line crosses each edge between two spots; an edge's number is its name.
    const point = (edge: number): [number, number] => {
      const [k, down] = [edge >> 1, edge & 1];
      const [x, y] = [k % n, Math.floor(k / n)];
      const [a, b] = [h[k], h[down ? k + n : k + 1]];
      const t = (z - a) / (b - a);
      return [((x + (down ? 0 : t)) / cells) * T, ((y + (down ? t : 0)) / cells) * T];
    };
    const next = new Map<number, number[]>();
    const join = (a: number, b: number) => {
      next.set(a, [...(next.get(a) ?? []), b]);
      next.set(b, [...(next.get(b) ?? []), a]);
    };
    for (let y = 0; y < cells; y++)
      for (let x = 0; x < cells; x++) {
        const k = y * n + x;
        const [a, b, c, d] = [h[k], h[k + 1], h[k + n + 1], h[k + n]].map((v) => v > z);
        const [top, right, bottom, left] = [k * 2, (k + 1) * 2 + 1, (k + n) * 2, k * 2 + 1];
        const cut = [a !== b && top, b !== c && right, c !== d && bottom, d !== a && left].filter((e) => e !== false) as number[];
        if (cut.length === 2) join(cut[0], cut[1]);
        else if (cut.length === 4) {
          const mid = (h[k] + h[k + 1] + h[k + n] + h[k + n + 1]) / 4 > z;
          if (mid === a) (join(top, right), join(bottom, left));
          else (join(top, left), join(right, bottom));
        }
      }
    const seen = new Set<number>();
    const walk = (from: number) => {
      const line = [from];
      seen.add(from);
      for (let e: number | undefined = from; (e = next.get(e)!.find((o) => !seen.has(o))) !== undefined; ) {
        seen.add(e);
        line.push(e);
      }
      return line;
    };
    let d = "";
    const draw = (line: number[], closed: boolean) => {
      if (line.length < 5) return;
      const pts = line.map(point);
      const half = (i: number): [number, number] => {
        const [a, b] = [pts[i % pts.length], pts[(i + 1) % pts.length]];
        return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      };
      const say = ([x, y]: [number, number]) => `${Math.round(x)} ${Math.round(y)}`;
      if (closed) {
        d += `M${say(half(0))}`;
        for (let i = 1; i <= pts.length; i++) d += `Q${say(pts[i % pts.length])} ${say(half(i))}`;
        return;
      }
      d += `M${say(pts[0])}L${say(half(0))}`;
      for (let i = 1; i < pts.length - 1; i++) d += `Q${say(pts[i])} ${say(half(i))}`;
      d += `L${say(pts[pts.length - 1])}`;
    };
    for (const [e, to] of next) if (to.length === 1 && !seen.has(e)) draw(walk(e), false); // (from the tile's edge)
    for (const e of next.keys()) if (!seen.has(e)) draw(walk(e), true);
    out[l % 5 === 3 ? 1 : 0] += d;
  }
  return { fine: out[0], heavy: out[1] };
}

// -- drawn

function canvas(w: number, h: number, paint: (px: Uint8ClampedArray, w: number, h: number) => void): HTMLCanvasElement | null {
  if (typeof document === "undefined") return null;
  const c = document.createElement("canvas");
  [c.width, c.height] = [w, h];
  const g = c.getContext("2d");
  if (!g) return null;
  const img = g.createImageData(w, h);
  paint(img.data, w, h);
  g.putImageData(img, 0, 0);
  return c;
}

const kept = new Map<string, string>();
/** A lit surface as a picture that repeats every `size` pixels: white where it's lit, black
 * where it's in shade, as strong as `k` (in steps, smaller ones where it's faint, so there are only so many to keep).
 * Empty where nothing can be drawn (the tests). */
export function litTile(name: string, size: number, k: number, lit: (px: number) => Lit, most = 512): string {
  const sharp = typeof devicePixelRatio === "number" && devicePixelRatio * (parseFloat(document.documentElement.style.getPropertyValue("--z")) || 1) > 1.1 ? 2 : 1;
  const px = Math.min(most, Math.round(size * sharp));
  const steps = k < 0.4 ? 50 : 20;
  const force = Math.max(1, Math.round(k * steps)) / steps;
  const key = `${name} ${px} ${force}`;
  let url = kept.get(key);
  if (url === undefined) {
    const c = canvas(px, px, (d) => {
      const f = lit(px);
      for (let y = 0, o = 0; y < px; y++)
        for (let x = 0; x < px; x++, o += 4) {
          const v = f(x + 0.5, y + 0.5) * force;
          d[o] = d[o + 1] = d[o + 2] = v > 0 ? 255 : 0;
          d[o + 3] = force < 0.4 || Math.abs(v) < 0.1 ? Math.round(Math.abs(v) * 255) : Math.round((Math.abs(v) * 255) / 4) * 4;
        }
    });
    url = "";
    if (c) {
      const raw = atob(c.toDataURL("image/png").split(",")[1]);
      url = URL.createObjectURL(new Blob([Uint8Array.from(raw, (ch) => ch.charCodeAt(0))], { type: "image/png" }));
    }
    kept.set(key, url);
  }
  return url;
}

/** Light that isn't quite even over a smooth surface: big soft patches, some a little lighter
 * and some a little darker. A small picture that's drawn as big as what
 * it's on, so it never repeats. */
export function patches(k: number): string {
  const [W, H] = [160, 100];
  const force = Math.max(1, Math.round(k * 20)) / 20;
  const key = `patches ${force}`;
  let url = kept.get(key);
  if (url === undefined) {
    const c = canvas(W, H, (d) => {
      for (let y = 0, o = 0; y < H; y++)
        for (let x = 0; x < W; x++, o += 4) {
          const [u, v] = [(x / W) * 3.2, (y / H) * 2];
          const bend = cloud(u, v, 64, 64, 61, 3);
          const t = cloud(u + 1.6 * bend, v + 1.2 * bend, 64, 64, 71, 2) - 0.5;
          d[o] = d[o + 1] = d[o + 2] = t > 0 ? 255 : 0;
          d[o + 3] = 255 * clamp(Math.abs(t) * 0.35) * force;
        }
    });
    kept.set(key, (url = c?.toDataURL("image/png") ?? ""));
  }
  return url;
}

/** A cloud of gas in this color, hotter in the middle of it: a small picture that's drawn as
 * big as the page. `size`: how big the clouds are, 100 the usual. */
export function gasPicture([r, g, b]: [number, number, number], alpha: number, size: number): string {
  const [W, H] = [240, 150];
  const f = 300 / size;
  const c = canvas(W, H, (d) => {
    for (let y = 0, o = 0; y < H; y++)
      for (let x = 0; x < W; x++, o += 4) {
        const [u, v] = [(x / W) * 1.6 * f, (y / H) * f];
        const bend = cloud(u, v, 64, 64, 11, 4);
        const bend2 = cloud(u + 5.2, v + 1.3, 64, 64, 15, 4);
        const gas = cloud(u + 2.1 * bend, v + 2.1 * bend2, 64, 64, 31, 6);
        const lane = cloud(u * 1.7 + 1.4 * bend2, v * 1.7 + 1.4 * bend, 64, 64, 41, 5); // dust in front of it
        const much = step(0.34, 0.82, gas) * (0.25 + 0.75 * step(0.32, 0.62, lane));
        const hot = step(0.5, 1, much) * 0.28;
        const turn = (bend - 0.5) * 1.5; // some of it leans to the colors beside this one
        const lean = (own: number, prev: number, next: number) => own + clamp(turn) * (prev - own) * 0.8 + clamp(-turn) * (next - own) * 0.8;
        const [R, G, B] = [lean(r, g, b), lean(g, b, r), lean(b, r, g)];
        d[o] = R + (255 - R) * hot;
        d[o + 1] = G + (255 - G) * hot;
        d[o + 2] = B + (255 - B) * hot;
        d[o + 3] = 255 * alpha * much;
      }
  });
  return c?.toDataURL("image/png") ?? "";
}
