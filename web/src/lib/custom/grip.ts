// Where a finger takes hold of the picked part's corners in the layout editor (decision
// 283.4). A corner answers to a finger 20 px around it, which on a small part would leave
// nowhere to take hold of the part itself: there, the corners reach less far in and further
// out, and sit outside it, so its middle always moves it.
const REACH = 20;
/** What's left to move it by, along its longer side. */
const MIDDLE = 30;
/** Half a corner's square, and the same inside its border. */
const HALF = 6;
const INNER = 4;

const along = (size: number) => Math.max(0, Math.min(REACH, (size - MIDDLE) / 2));
const across = (size: number) => Math.min(REACH, size / 2);

/** How far in from its corner a part this many pixels large is held to resize it. */
export const reachIn = (w: number, h: number): { x: number; y: number } => (w >= h ? { x: along(w), y: across(h) } : { x: across(w), y: along(h) });

/** A corner's place and the area it answers to, as styles. */
export function grip(w: number, h: number, left: boolean, top: boolean): string {
  const reach = reachIn(w, h);
  const side = (into: number) => {
    const push = Math.max(0, HALF - into);
    return { push, inner: -(into + push - INNER), outer: -(REACH + (REACH - into) / 2 - push - INNER) };
  };
  const x = side(reach.x);
  const y = side(reach.y);
  const px = (v: number) => `${Math.round(v * 10) / 10}px`;
  return (
    `--push-x: ${px(left ? -x.push : x.push)}; --push-y: ${px(top ? -y.push : y.push)}; ` +
    `--reach: ${px(top ? y.outer : y.inner)} ${px(left ? x.inner : x.outer)} ${px(top ? y.inner : y.outer)} ${px(left ? x.outer : x.inner)}`
  );
}
