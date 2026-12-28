<script lang="ts">
  import { itemLabel } from "../../lib/actions/defaults";
  import { ICONS, defaultTreatment, fullName, iconFor, noList, shortName, shownLabel } from "../../lib/actions/info";
  import type { DeckItem, Treatment } from "../../lib/actions/model";
  import { asCame, type Said } from "../../lib/actions/said";
  import { stateOf } from "../../lib/actions/state";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import type { Snapshot } from "../../lib/types";

  // One item on a page of Actions: a button, a toggle switch, a rocker or a guarded switch.
  // It presses through the agent (lib/actions/store) and shows what came back: a flash when
  // the key was sent, the reason when it wasn't. Every part's look, per design, is in
  // designs.css (.act-*); this file has only the markup and the pressing.
  let {
    item,
    snap,
    editing = false,
    selected = false,
    span = null,
    room = null,
    off = null,
  }: {
    item: DeckItem;
    snap: Snapshot | null;
    editing?: boolean;
    selected?: boolean;
    /** Placed by the grid's own flow at this size (a docked drawer), not at its x and y. */
    span?: { w: number; h: number } | null;
    /** In a box of its own that it fills (a custom layout), of this many pixels. */
    room?: { w: number; h: number } | null;
    /** Why no button works here (Actions are off for this device, the demo), a whole sentence or
     * word of the caller's own, in the language on show: it's greyed, a tap says why, and
     * nothing is sent. */
    off?: string | null;
  } = $props();
  const alone = $derived(!!room);
  const w = $derived(room?.w ?? span?.w ?? item.w);
  const h = $derived(room?.h ?? span?.h ?? item.h);

  /** Hold to arm, and holding a lifted guard: how long before it fires. */
  const ARM_MS = 600;
  const GUARD_MS = 900;
  /** A lifted guard tapped this quickly is covered again. */
  const QUICK_MS = 250;
  /** A lifted guard left alone covers itself. */
  const GUARD_IDLE_MS = 6000;

  const info = $derived(store.action(item.action));
  const info2 = $derived(store.action(item.action2));
  const st = $derived(stateOf(item.action, snap));
  const guarded = $derived(item.kind === "guarded");
  const treatment = $derived<Treatment>(item.treatment ?? defaultTreatment(item.action, info?.mode));
  const label = $derived(itemLabel(item) || shortName(item.action, info?.label));
  const icon = $derived(st?.on && st.onIcon && !item.icon ? st.onIcon : iconFor(item.action, item.icon));
  // Moving (the gear on its way) is neither on nor off.
  const on = $derived(st?.moving ? null : (st?.on ?? null));
  const word = $derived(st == null || st.on == null ? "" : st.moving ? t("act.state.moving") : st.on ? st.onLabel : st.off);
  // Holo's ring turns while what the button controls is on its way, then coasts to a stop. It
  // may only start to coast where its segments line up again (the end of a step), so it never
  // jumps. The other designs draw nothing for these.
  let ring = $state<"" | "turning" | "coasting">("");
  $effect(() => {
    if (st?.moving) ring = "turning";
  });
  function ringStep(e: AnimationEvent) {
    if (e.animationName === "act-coast") ring = "";
    else if (/^act-(rev|turn)$/.test(e.animationName) && !st?.moving) ring = "coasting";
  }
  // A toggle no wider than it's tall stacks (its words give way to the current one); a
  // rocker wider than it's tall lies across, down on the left.
  const compact = $derived(item.kind === "toggle" && (w <= h || (alone && w < 110 && h > 56)));
  const across = $derived(item.kind === "rocker" && w > h);
  // Lying across a narrow box, its name goes over the two halves instead of between them.
  const over = $derived(across && alone && w < 190 && h > 44);
  // Star Citizen 5.0 says when a menu is open over the game, which turns actions away (and
  // a key would go to the menu): greyed until it closes.
  const menu = $derived(snap?.status?.menu === true);
  // Why it can't be pressed, before you try: a menu open, no list from the game's files, not
  // in this game version, or no key bound.
  const blocked = $derived.by(() => {
    if (off) return off;
    if (!item.action) return t("act.pick");
    if (menu) return t("act.blocked.menu");
    if (!store.catalog) return null;
    if (!info) return noList(store.catalog)?.tag ?? t("act.blocked.version");
    if (!info.pressable) return info.why === "stick" ? t("act.blocked.stick") : info.why === "mouse" ? t("act.blocked.mouse") : t("act.blocked.none");
    return null;
  });
  const title = $derived(
    [item.action ? fullName(item.action, info ? shownLabel(info) : null) : item.action, info?.keys ? t("act.key", { keys: info.keys }) : null, blocked].filter(Boolean).join(" · "),
  );

  type Half = "" | "up" | "down";

  // -- feedback: the flash when the key was sent (on the half that sent it), the reason when not
  let flash = $state<"" | "sent" | "fail">("");
  let flashHalf = $state<Half>("");
  let message = $state.raw<Said | null>(null);
  let busy = $state(false);
  let flashTimer: ReturnType<typeof setTimeout> | undefined;
  function show(kind: "sent" | "fail", text: Said | null = null, half: Half = "") {
    clearTimeout(flashTimer);
    flash = "";
    flashHalf = half;
    // a frame later, so a second press restarts the flash
    requestAnimationFrame(() => {
      flash = kind;
      message = text;
      flashTimer = setTimeout(() => ((flash = ""), (message = null)), kind === "sent" ? 600 : 2600);
    });
  }
  // A ring of light where you pressed (the designs that draw one).
  let point: { x: number; y: number } | null = null;
  let ripple = $state<{ x: number; y: number; n: number; half: Half } | null>(null);
  let rippleN = 0;
  function rippleAt(half: Half) {
    const n = ++rippleN;
    ripple = { x: point?.x ?? -1, y: point?.y ?? -1, n, half };
    setTimeout(() => ripple?.n === n && (ripple = null), 650);
  }
  async function fire(action: string, phase: "tap" | "down" | "up" = "tap", half: Half = "") {
    // Letting go always goes through: a held key is never left down.
    if (menu && phase !== "up") return show("fail", () => t("act.fail.menu"));
    if (phase !== "up") rippleAt(half);
    busy = phase !== "up";
    const r = await store.press(action, phase);
    busy = false;
    if (phase === "up") return;
    if (r.ok) show("sent", null, half);
    else show("fail", r.say ?? (r.message ? asCame(r.message) : () => t("act.fail.not_sent")));
  }

  // -- hold to arm: the button fills from the bottom; let go early and it drains
  let arming = $state(false);
  let armed = $state(false);
  let armTimer: ReturnType<typeof setTimeout> | undefined;
  let armedTimer: ReturnType<typeof setTimeout> | undefined;
  function arm(ms: number, then: () => void) {
    armed = false;
    arming = true;
    clearTimeout(armTimer);
    armTimer = setTimeout(() => {
      arming = false;
      armed = true;
      clearTimeout(armedTimer);
      armedTimer = setTimeout(() => (armed = false), 650);
      then();
    }, ms);
  }
  function disarm(): boolean {
    const was = arming;
    clearTimeout(armTimer);
    arming = false;
    return was;
  }

  // -- a guarded switch: tap lifts the cover, hold fires, a quick tap covers it again
  let open = $state(false);
  let idleTimer: ReturnType<typeof setTimeout> | undefined;
  let downAt = 0;
  function idle() {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => !arming && cover(), GUARD_IDLE_MS);
  }
  function cover() {
    open = false;
    clearTimeout(idleTimer);
  }

  // -- pressing
  let pressed = $state<"" | "face" | "up" | "down">("");
  let holding: string | null = null;
  let held = $state(false);
  let repeat: ReturnType<typeof setTimeout> | undefined;

  function begin(action: string | null | undefined, half: Half = "") {
    if (editing || !action) return;
    // (Said from the prop where it's drawn, so it follows the language as the caller's word does.)
    if (off) return show("fail", () => off ?? "");
    pressed = half || "face";
    if (guarded) {
      if (!open) {
        open = true;
        idle();
        return;
      }
      downAt = performance.now();
      idle();
      arm(GUARD_MS, () => {
        cover();
        void fire(action);
      });
      return;
    }
    switch (treatment) {
      case "hold":
        holding = action;
        held = true;
        void fire(action, "down", half);
        break;
      case "repeat": {
        void fire(action, "tap", half);
        const again = () => {
          void fire(action, "tap", half);
          repeat = setTimeout(again, 250);
        };
        repeat = setTimeout(again, 400);
        break;
      }
      case "arm":
        arm(ARM_MS, () => void fire(action, "tap", half));
        break;
      default:
        void fire(action, "tap", half);
    }
  }
  function finish() {
    pressed = "";
    if (holding) {
      void fire(holding, "up");
      holding = null;
      held = false;
    }
    clearTimeout(repeat);
    const cut = disarm();
    if (guarded && cut && performance.now() - downAt < QUICK_MS) cover();
  }
  function down(e: PointerEvent, action: string | null | undefined, half: Half = "") {
    if (editing || e.button > 0) return;
    e.preventDefault();
    const el = e.currentTarget as HTMLElement;
    try {
      el.setPointerCapture?.(e.pointerId);
    } catch {
      // not a live pointer (a synthetic event): pressing works without the capture
    }
    const r = el.getBoundingClientRect();
    // (In the button's own pixels: a custom layout draws it larger.)
    const z = alone ? r.width / (el.offsetWidth || r.width) : 1;
    point = { x: (e.clientX - r.left) / z, y: (e.clientY - r.top) / z };
    begin(action, half);
  }
  function keydown(e: KeyboardEvent, action: string | null | undefined, half: Half = "") {
    if (editing) return;
    if (e.key === "Escape" && guarded && open) {
      cover();
      return;
    }
    if (e.key !== "Enter" && e.key !== " ") return;
    e.preventDefault();
    if (e.repeat) return;
    point = null;
    begin(action, half);
  }
  function keyup(e: KeyboardEvent) {
    if (e.key === "Enter" || e.key === " ") finish();
  }
  // (The label may be the game's own, so it goes in as it always did: lowercase.)
  const holdLabel = $derived(t("act.guard.hold", { action: label.toLowerCase() }));
  /** What a rocker's lower half does, in the game's words. */
  const lower = $derived(item.action2 ? fullName(item.action2, info2 ? shownLabel(info2) : null) : item.action2);
  const faceLabel = $derived(guarded ? (open ? holdLabel : t("act.guard.covered", { action: label })) : label);
</script>

{#snippet rippleOf(half: Half)}
  {#if ripple && ripple.half === half}
    {#key ripple.n}
      <span
        class="act-ripple"
        style:left={ripple.x < 0 ? "50%" : `${ripple.x}px`}
        style:top={ripple.y < 0 ? "50%" : `${ripple.y}px`}
        aria-hidden="true"
      ></span>
    {/key}
  {/if}
{/snippet}

{#snippet emitter(name: string)}
  <span class="act-emit"><svg class="act-icon" viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[name]} /></svg></span>
{/snippet}

<div
  class="act act-{item.kind}"
  class:compact
  class:across
  class:over
  class:lit={on === true || held}
  class:off={on === false}
  class:moving={!!st?.moving}
  class:turning={ring === "turning"}
  class:coasting={ring === "coasting"}
  class:sent={flash === "sent" && !flashHalf}
  class:fail={flash === "fail"}
  class:busy
  class:arming
  class:armed
  class:open
  class:blocked={!!blocked}
  class:editing
  class:selected
  style:grid-column={alone ? null : span ? `span ${w}` : `${item.x + 1} / span ${w}`}
  style:grid-row={alone ? null : span ? `span ${h}` : `${item.y + 1} / span ${h}`}
  style:--arm="{guarded ? GUARD_MS : ARM_MS}ms"
  {title}
  onanimationiteration={ringStep}
  onanimationend={ringStep}
>
  <span class="act-glow" aria-hidden="true"></span>
  {#if item.kind === "rocker"}
    <button
      type="button"
      class="act-face act-half up"
      class:pressed={pressed === "up"}
      class:sent={flash === "sent" && flashHalf === "up"}
      aria-label={t("act.rocker.half", { name: label, action: item.action ? fullName(item.action, info ? shownLabel(info) : null) : "" })}
      onpointerdown={(e) => down(e, item.action, "up")}
      oncontextmenu={(e) => e.preventDefault()}
      onpointerup={finish}
      onpointercancel={finish}
      onlostpointercapture={finish}
      onkeydown={(e) => keydown(e, item.action, "up")}
      onkeyup={keyup}
      tabindex={editing ? -1 : 0}
    >
      <span class="act-key">{@render emitter(iconFor(item.action, item.icon))}</span>
      {@render rippleOf("up")}
    </button>
    <span class="act-label act-rocker-label">{label}</span>
    <button
      type="button"
      class="act-face act-half down"
      class:pressed={pressed === "down"}
      class:sent={flash === "sent" && flashHalf === "down"}
      aria-label={lower == null ? t("act.rocker.none", { name: label }) : t("act.rocker.half", { name: label, action: lower })}
      onpointerdown={(e) => down(e, item.action2, "down")}
      oncontextmenu={(e) => e.preventDefault()}
      onpointerup={finish}
      onpointercancel={finish}
      onlostpointercapture={finish}
      onkeydown={(e) => keydown(e, item.action2, "down")}
      onkeyup={keyup}
      tabindex={editing ? -1 : 0}
    >
      <span class="act-key">{@render emitter(iconFor(item.action2 ?? null))}</span>
      {@render rippleOf("down")}
    </button>
  {:else}
    <button
      type="button"
      class="act-face"
      class:pressed={pressed === "face"}
      aria-label={faceLabel}
      aria-pressed={item.kind === "toggle" || item.kind === "button" ? (st?.on ?? undefined) : undefined}
      onpointerdown={(e) => down(e, item.action)}
      oncontextmenu={(e) => e.preventDefault()}
      onpointerup={finish}
      onpointercancel={finish}
      onlostpointercapture={finish}
      onkeydown={(e) => keydown(e, item.action)}
      onkeyup={keyup}
      tabindex={editing ? -1 : 0}
    >
      <span class="act-key">
        <span class="act-fill" aria-hidden="true"></span>
        <span class="act-led" aria-hidden="true"></span>
        {#if item.kind === "toggle"}
          <span class="act-leg">
            <svg class="act-icon" viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[icon]} /></svg>
            <span class="act-label" data-fit="cut">{label}</span>
          </span>
          <span class="act-switch" class:on={on === true} class:unknown={st?.on == null}>
            <span class="act-side side-off" data-fit="cut">{st?.off ?? t("act.state.off")}</span>
            <span class="act-track"><span class="act-lever"></span></span>
            <span class="act-side side-on" data-fit="cut">{st?.onLabel ?? t("act.state.on")}</span>
          </span>
          {#if word}<span class="act-state">{word}</span>{/if}
        {:else}
          {#if word && item.kind === "button"}<span class="act-state">{word}</span>{/if}
          <span class="act-leg">
            {@render emitter(icon)}
            {#if guarded}
              <span class="act-label" data-fit="cut">{open ? holdLabel : label}</span>
            {:else}
              <span class="act-label" data-fit="cut">{label}</span>
            {/if}
          </span>
          {#if guarded && open}<span class="act-hint">{t("act.guard.cover")}</span>{/if}
        {/if}
      </span>
      {@render rippleOf("")}
    </button>
    {#if guarded}
      <span class="act-cover" aria-hidden="true">
        <svg class="act-lock" viewBox="0 0 16 16"><path d={ICONS.lock} /></svg>
      </span>
    {/if}
  {/if}

  {#if message}<span class="act-msg">{message()}</span>{/if}
  {#if blocked && !off && !editing && !message}<span class="act-tag">{blocked}</span>{/if}
</div>
