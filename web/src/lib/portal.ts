// Moves a pop-up out of the panel it's opened from, so `position: fixed` means the window
// and not the panel (a panel is a size container, and a fitted one is scaled, and both
// hold fixed children inside them). It goes to the nearest element that wears a theme (a
// member's dashboard on the fleet page wears its own), else the page's body.
export function portal(node: HTMLElement) {
  const themed = node.parentElement?.closest<HTMLElement>("[data-design]");
  const to = !themed || themed === document.documentElement ? document.body : themed;
  to.appendChild(node);
  return {
    destroy() {
      node.remove();
    },
  };
}
