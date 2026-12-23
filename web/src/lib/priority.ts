// What fits, by importance (spec decision 72): a box with a set height whose children each
// have a rank (`data-p`: 1 is the most important). Every child is shown, then the least
// important are left out, one at a time, until the rest fit. Done again whenever the box
// changes size or a child comes or goes. Every 2 s it looks (reading only) whether what
// shows grew or shrank, and fits again if so; what's left out is tried again every 10 s
// in case it shrank. Fitting makes the browser lay the box out once per child tried, so
// it isn't done when nothing changed.
//
//   <div class="body" use:byPriority> <p data-p="1">…</p> <div data-p="4">…</div> </div>
//
// Children without a rank always show. The box must clip (overflow: hidden).

const OFF = "p-off";

export function fitByPriority(box: HTMLElement): void {
  const kids = [...box.children].filter((k): k is HTMLElement => k instanceof HTMLElement && k.dataset.p != null);
  for (const k of kids) k.classList.remove(OFF);
  // Heights are rounded to whole pixels, and a line under half of one can hide: the last
  // piece's own edge says whether its border still shows.
  const fits = () => box.scrollHeight <= box.clientHeight + 1 && lastEdge(box) <= box.getBoundingClientRect().bottom + 0.5;
  if (fits()) return;
  // Least important first; of equal rank, the later one goes first.
  const order = kids.map((k, i) => ({ k, p: Number(k.dataset.p), i })).sort((a, b) => b.p - a.p || b.i - a.i);
  for (const { k } of order) {
    k.classList.add(OFF);
    if (fits()) return;
  }
}

/** Where the last piece with a rank ends on the screen. */
function lastEdge(box: HTMLElement): number {
  let edge = -Infinity;
  for (const k of box.children) if (k instanceof HTMLElement && k.dataset.p != null && !k.classList.contains(OFF)) edge = Math.max(edge, k.getBoundingClientRect().bottom);
  return edge;
}

/** Where what shows ends (the last child that isn't left out). */
function bottomOf(box: HTMLElement): number {
  for (let k = box.lastElementChild; k; k = k.previousElementSibling)
    if (k instanceof HTMLElement && !k.classList.contains(OFF)) return k.offsetTop + k.offsetHeight;
  return 0;
}

const RETRY_EVERY = 5;

export function byPriority(box: HTMLElement) {
  let frame = 0;
  // As the last fit left things: the check every 2 s compares with these.
  let bottom = -1;
  let room = -1;
  let checks = 0;
  const later = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      fitByPriority(box);
      bottom = bottomOf(box);
      room = box.clientHeight;
    });
  };
  const check = () => {
    checks++;
    const over = box.scrollHeight > box.clientHeight + 1;
    if (!over) {
      // Everything shows and fits.
      if (!box.querySelector(`:scope > .${OFF}`)) return;
      // What shows is as it was: nothing more fits than last time, unless something
      // left out shrank (tried every fifth time).
      if (checks % RETRY_EVERY !== 0 && bottomOf(box) === bottom && box.clientHeight === room) return;
    }
    later();
  };
  let lastW = 0;
  let lastH = 0;
  const ro = new ResizeObserver(() => {
    // Only the box's own size: its children's sizes change when they're left out.
    if (Math.abs(box.clientWidth - lastW) < 1 && Math.abs(box.clientHeight - lastH) < 1) return;
    lastW = box.clientWidth;
    lastH = box.clientHeight;
    later();
  });
  ro.observe(box);
  const mo = new MutationObserver(later);
  mo.observe(box, { childList: true });
  // A child's text can grow (a longer contract) without anything coming or going.
  const timer = setInterval(check, 2000);
  later();
  return {
    destroy() {
      clearInterval(timer);
      cancelAnimationFrame(frame);
      ro.disconnect();
      mo.disconnect();
    },
  };
}
