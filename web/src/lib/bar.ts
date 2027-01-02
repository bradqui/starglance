/** How wide a scrolling column's own scrollbar is, as `--bar` on it: the column takes that much of the
 * gap beside it, so its panels keep their edge (components/tools/panels.css). 0 where the browser
 * draws it over the page. */
export function bar(node: HTMLElement) {
  const measure = () => node.style.setProperty("--bar", `${node.offsetWidth - node.clientWidth}px`);
  const seen = new ResizeObserver(measure);
  seen.observe(node);
  measure();
  return { destroy: () => seen.disconnect() };
}
