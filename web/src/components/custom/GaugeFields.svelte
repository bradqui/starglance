<script lang="ts">
  // The selected part's color, and the pieces of a round gauge (issue 249): its outer, ring,
  // pointer, marks and number, each from any design (lib/parts/gauge.ts). Every choice is a
  // picture of the gauge itself with that one piece changed. One piece is open at a time, so
  // the pictures of the others aren't drawn.
  import type { PanelCtx } from "../../lib/context";
  import type { ReadingPart } from "../../lib/custom/model";
  import { useGauges } from "../../lib/designs";
  import { maybe, t } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import { colored, DISPLAYS, GAUGES, holdsInner, INNER_IDS, innerFor, piecesFor, type InnerId } from "../../lib/parts/displays";
  import { build, cant, COLORS, MARKS, NUMBERS, OUTERS, POINTERS, RINGS, WIDTHS, type Color, type Pieces } from "../../lib/parts/gauge";
  import { readingName } from "../../lib/parts/readings";
  import Part from "../parts/Part.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";

  type Look = Pick<ReadingPart, "pieces" | "color" | "inner">;
  let {
    part,
    ctx,
    onchange,
  }: {
    part: ReadingPart;
    /** What the pictures read. */
    ctx: PanelCtx;
    /** The part's look from now on; what's left out is the design's own. */
    onchange: (look: Look) => void;
  } = $props();

  type Key = keyof Pieces;
  // (A piece's name is `custom.gauge.piece.<key>`, and each choice's `custom.gauge.<key>.<id>`;
  // an outer or a ring that is a design's has that design's name.)
  const PIECES: { key: Key; ids: readonly string[] }[] = [
    { key: "outer", ids: OUTERS },
    { key: "ring", ids: RINGS },
    { key: "width", ids: WIDTHS },
    { key: "pointer", ids: POINTERS },
    { key: "marks", ids: MARKS },
    { key: "number", ids: NUMBERS },
  ];
  const choiceName = (key: Key, v: string): string => maybe(`custom.gauge.${key}.${v}`) ?? maybe(`design.${v}.name`) ?? v;
  const colorName = (c: Color): string => t(`custom.gauge.color.${c}`);

  const design = useGauges();
  const shape = $derived(GAUGES[part.display]);
  const now = $derived(shape ? build(design(), shape, piecesFor(part.reading, part.pieces)) : null);
  const [w, h] = $derived(DISPLAYS[part.display].size);
  const scale = $derived(Math.min(80 / (w * 32), 66 / (h * 32)));
  const holds = $derived(holdsInner(part.display) && (shape !== "ring" || now?.number === "middle"));
  const usual = $derived(innerFor(part.reading, part.display));
  const changed = $derived(!!(part.pieces || part.color || part.inner));

  let open = $state<Key | null>(null);

  function say(p: (typeof PIECES)[number]): string {
    const own = part.pieces?.[p.key];
    const is = now?.[p.key];
    return own ? choiceName(p.key, is ?? own) : is ? t("custom.gauge.auto_is", { name: choiceName(p.key, is) }) : t("custom.gauge.auto");
  }
  /** The pieces with this one changed; undefined when that leaves the design's own. */
  function withPiece(key: Key, v: string | undefined): Pieces | undefined {
    const { [key]: _, ...rest } = part.pieces ?? {};
    const next = (v === undefined ? rest : { ...rest, [key]: v }) as Pieces;
    return Object.keys(next).length ? next : undefined;
  }
  /** The part's look with some of it changed, and nothing written for what's Auto. */
  function set(patch: Look) {
    const all = { pieces: part.pieces, color: part.color, inner: part.inner, ...patch };
    onchange(Object.fromEntries(Object.entries(all).filter(([, v]) => v !== undefined)) as Look);
  }
  const shut = (key: Key, v: string) => !!shape && !!now && cant(shape, now, key, v);
  /** A corner never has room for these, so they aren't offered; a needle in the middle can be
   * changed, so what it's in the way of is only dimmed. */
  const offered = (key: Key, ids: readonly string[]) => ids.filter((v) => !(shape === "quarter" && shut(key, v)));
</script>

{#snippet choice(key: Key, v: string | undefined, name: string, on: boolean)}
  {@const off = v !== undefined && shut(key, v)}
  <button type="button" class="pick" class:on role="radio" aria-checked={on} disabled={off} onclick={() => set({ pieces: withPiece(key, v) })}>
    <span class="pic" aria-hidden="true">
      <span class="live" style:width="{w * 32}px" style:height="{h * 32}px" style:transform="translate(-50%, -50%) scale({scale})">
        <Part {ctx} reading={part.reading} display={part.display} named={false} pieces={withPiece(key, v) ?? {}} color={part.color} inner={part.inner} />
      </span>
    </span>
    <span>{name}</span>
  </button>
{/snippet}

{#if shape || colored(part.display)}
  <Group title={shape ? t("custom.gauge.title") : undefined} note={shape ? t("custom.gauge.note") : undefined}>
    {#if shape}
      {#each PIECES as p (p.key)}
        {#if p.key !== "width" || now?.ring !== "none"}
          <div class="set-row piece" class:open={open === p.key}>
            <button type="button" class="head" aria-expanded={open === p.key} onclick={() => (open = open === p.key ? null : p.key)}>
              <span class="set-label">{t(`custom.gauge.piece.${p.key}`)}</span>
              <span class="is" class:own={part.pieces?.[p.key]}>{say(p)}</span>
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 4l4 4-4 4" /></svg>
            </button>
            {#if open === p.key}
              <div class="wrap" transition:fold>
                <div class="picks" role="radiogroup" aria-label={t(`custom.gauge.piece.${p.key}`)}>
                  {@render choice(p.key, undefined, t("custom.gauge.auto"), !part.pieces?.[p.key])}
                  {#each offered(p.key, p.ids) as v (v)}{@render choice(p.key, v, choiceName(p.key, v), part.pieces?.[p.key] === v)}{/each}
                </div>
                {#if p.key === "number" && shut("number", "middle")}<p class="set-hint">{t("custom.gauge.number_shut")}</p>{/if}
              </div>
            {/if}
          </div>
        {/if}
      {/each}
    {/if}
    {#if colored(part.display)}
      <Row label={part.color ? t("custom.gauge.colored.is", { color: colorName(part.color) }) : t("custom.gauge.colored.label")} hint={t("custom.gauge.colored.hint")} stack>
        <div class="colors" role="radiogroup" aria-label={t("custom.gauge.colored.label")}>
          <button type="button" class="color auto" class:on={!part.color} role="radio" aria-checked={!part.color} onclick={() => set({ color: undefined })}>{t("custom.gauge.auto")}</button>
          {#each COLORS as c (c)}
            <button type="button" class="color" class:on={part.color === c} role="radio" aria-checked={part.color === c} aria-label={colorName(c)} title={colorName(c)} onclick={() => set({ color: c })}>
              <i style:background="var(--{c})"></i>
            </button>
          {/each}
        </div>
      </Row>
    {/if}
    {#if holds}
      <Row label={t("custom.gauge.inner.label")} hint={t("custom.gauge.inner.hint")} stack>
        <select class="set-select" aria-label={t("custom.gauge.inner.label")} value={part.inner ?? usual ?? "none"} onchange={(e) => { const v = e.currentTarget.value as InnerId | "none"; set({ inner: v === (usual ?? "none") ? undefined : v }); }}>
          <option value="none">{t("custom.gauge.inner.none")}</option>
          {#each INNER_IDS.filter((i) => i !== part.reading) as i (i)}<option value={i}>{readingName(i)}</option>{/each}
        </select>
      </Row>
    {/if}
    {#if shape && changed}
      <Row label={t("custom.gauge.reset.label")} hint={t("custom.gauge.reset.hint")}><button type="button" class="set-btn" onclick={() => set({ pieces: undefined, color: undefined, inner: undefined })}>{t("custom.gauge.reset.button")}</button></Row>
    {/if}
  </Group>
{/if}

<style>
  .piece {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
    padding: 0;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 9px 12px;
    border: 0;
    background: none;
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .is {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    text-align: right;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  .is.own {
    color: var(--accent);
  }
  svg {
    flex: none;
    width: 12px;
    height: 12px;
    fill: none;
    stroke: var(--text-3);
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
    transition: transform var(--usual);
  }
  .open svg {
    transform: rotate(90deg);
  }
  .picks {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(80px, 1fr));
    gap: 6px;
    padding: 2px 10px 12px;
  }
  .wrap .set-hint {
    margin: 0;
    padding: 0 12px 12px;
  }
  .pick {
    display: grid;
    gap: 3px;
    justify-items: center;
    align-content: start;
    min-width: 0;
    padding: 4px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--panel);
    color: var(--text-2);
    font: inherit;
    font-size: 0.7rem;
    line-height: 1.25;
    cursor: pointer;
    transition:
      border-color var(--quick),
      background-color var(--quick);
  }
  .pick.on {
    border-color: var(--accent);
    background: var(--accent-dim);
    color: var(--text);
  }
  .pick:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .pic {
    position: relative;
    width: 100%;
    height: 68px;
    overflow: hidden;
  }
  .live {
    position: absolute;
    left: 50%;
    top: 50%;
    pointer-events: none;
  }
  .colors {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .color {
    display: grid;
    place-items: center;
    width: 26px;
    height: 26px;
    padding: 0;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text-2);
    font: inherit;
    font-size: 0.74rem;
    cursor: pointer;
    transition: border-color var(--quick);
  }
  .auto {
    width: auto;
    padding: 0 9px;
  }
  .color.on {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
    color: var(--text);
  }
  i {
    width: 14px;
    height: 14px;
    border-radius: 50%;
  }
  .set-select {
    flex: 1;
    width: 100%;
  }
  .head:focus-visible,
  .pick:focus-visible,
  .color:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }
  @media (hover: hover) {
    .pick:not(:disabled):hover,
    .color:hover {
      border-color: var(--accent);
    }
    .head:hover .is {
      color: var(--text);
    }
  }
  @media (pointer: coarse) {
    .head,
    .color {
      min-height: 44px;
      min-width: 44px;
    }
    i {
      width: 22px;
      height: 22px;
    }
  }
</style>
