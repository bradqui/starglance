// What fits, by importance (spec decision 72): a box with a set height whose children each
// have a rank (`data-p`: 1 is the most important). Every child is shown, then the least
// important are left out, one at a time, until the rest fit. Done again whenever the box
// changes size or a child comes or goes, and every 2 s for text that grew.
//
//   <div class="body" use:byPriority> <p data-p="1">…</p> <div data-p="4">…</div> </div>
//
// Children without a rank always show. The box must clip (overflow: hidden).

const OFF = "p-off";

export function fitByPriority(box: HTMLElement): void {
  const kids = [...box.children].filter((k): k is HTMLElement => k instanceof HTMLElement && k.dataset.p != null);
  for (const k of kids) k.classList.remove(OFF);
  const fits = () => box.scrollHeight <= box.clientHeight + 1;
  if (fits()) return;
  // Least important first; of equal rank, the later one goes first.
  const order = kids.map((k, i) => ({ k, p: Number(k.dataset.p), i })).sort((a, b) => b.p - a.p || b.i - a.i);
  for (const { k } of order) {
    k.classList.add(OFF);
    if (fits()) return;
  }
}

export function byPriority(box: HTMLElement) {
  let frame = 0;
  const later = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => fitByPriority(box));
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
  const timer = setInterval(later, 2000);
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
