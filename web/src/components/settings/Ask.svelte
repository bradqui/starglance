<script lang="ts">
  import { zoomOf } from "../../lib/scale";
  import { t } from "../../lib/lang/lang.svelte";

  // A button that asks before it acts, in place (docs/UI.md, "Buttons"; settings.css
  // .set-ask): the question opens beside the button, with the action named again and a way
  // back. Never the browser's confirm(), which in the app's window says "127.0.0.1 says".
  // It opens in the page's top layer (a popover), so a scrolling dialog or a row that
  // can't wrap doesn't cut it off; Esc or a click outside is the way back too.
  // No `question`: it acts at once (for asking only when something applies).
  let {
    label,
    question,
    yes,
    no,
    danger = false,
    class: cls = "set-btn",
    role,
    disabled = false,
    title,
    onyes,
  }: {
    /** The button's text. */
    label: string;
    /** What happens, as a question; empty: no asking. */
    question?: string | null;
    /** The button that does it (the action again, in the question's words). */
    yes?: string;
    /** The way back: "Back" unless it's given. */
    no?: string;
    /** Removes something or can't be undone: the answer is a danger button. */
    danger?: boolean;
    /** The button's classes: a kit button by default, a menu's item with role. */
    class?: string;
    role?: "menuitem";
    disabled?: boolean;
    title?: string;
    onyes: () => unknown;
  } = $props();

  let open = $state(false);
  let btn: HTMLButtonElement;
  let pop: HTMLDivElement | undefined = $state();
  let back: HTMLButtonElement | undefined = $state();
  const popovers = typeof HTMLElement !== "undefined" && "showPopover" in HTMLElement.prototype;

  function ask() {
    if (!question) {
      void onyes();
      return;
    }
    open = true;
  }

  // Shown, then placed: under the button (above it if there's no room below), kept on the
  // screen. On-screen pixels over the page's zoom are the page's own (lib/scale.ts).
  $effect(() => {
    if (!open || !pop) return;
    if (popovers) pop.showPopover();
    const z = zoomOf(btn);
    const b = btn.getBoundingClientRect();
    const p = pop.getBoundingClientRect();
    const left = Math.min(Math.max(8, b.left), innerWidth - p.width - 8);
    const below = b.bottom + 6 + p.height <= innerHeight - 8;
    const top = below ? b.bottom + 6 : Math.max(8, b.top - 6 - p.height);
    pop.style.left = `${left / z}px`;
    pop.style.top = `${top / z}px`;
    back?.focus();
  });

  function done() {
    if (popovers && pop?.matches(":popover-open")) pop.hidePopover();
    open = false;
    btn?.focus();
  }

  function outside(e: PointerEvent) {
    if (open && !popovers && pop && !pop.contains(e.target as Node) && e.target !== btn) open = false;
  }
  function onKey(e: KeyboardEvent) {
    if (open && !popovers && e.key === "Escape") done();
  }
  // The page moving under it: the question would point at the wrong place.
  function onScroll(e: Event) {
    if (open && !(pop && pop.contains(e.target as Node))) done();
  }
</script>

<svelte:document onpointerdown={outside} onkeydown={onKey} />
<svelte:window onscrollcapture={onScroll} onresize={() => open && done()} />

<button
  type="button"
  class={cls}
  {role}
  {disabled}
  {title}
  aria-haspopup={question ? "dialog" : undefined}
  aria-expanded={question ? open : undefined}
  bind:this={btn}
  onclick={ask}>{label}</button
>
{#if open}
  <div
    class="set-ask"
    class:fallback={!popovers}
    popover={popovers ? "auto" : undefined}
    role="alertdialog"
    aria-label={question}
    bind:this={pop}
    ontoggle={(e) => (e as ToggleEvent).newState === "closed" && (open = false)}
  >
    <p>{question}</p>
    <div class="set-ask-btns">
      <button type="button" class={["set-btn", danger ? "danger" : "primary"]} onclick={() => (done(), void onyes())}>{yes ?? label}</button>
      <button type="button" class="set-btn" bind:this={back} onclick={done}>{no ?? t("kit.back")}</button>
    </div>
  </div>
{/if}
