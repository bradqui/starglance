<script lang="ts">
  import { ICONS, defaultTreatment, iconFor, shortName, shownLabel } from "../../lib/actions/info";
  import { KINDS, TREATMENTS, type ItemKind, type Treatment } from "../../lib/actions/model";
  import type { Button, Half } from "../../lib/actions/pick";
  import { hasState } from "../../lib/actions/state";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import ActionPicker from "./ActionPicker.svelte";

  // A button's own settings: its action (both, for a rocker), its type, how it behaves and
  // its label. Rows for a settings Group, in the Actions editor and the layout editor.
  let {
    button,
    picking = $bindable(null),
    onAction,
    onKind,
    onTreatment,
    onLabel,
  }: {
    button: Button;
    /** The action being picked, if one is. */
    picking?: Half | null;
    onAction: (half: Half, name: string) => void;
    onKind: (kind: ItemKind) => void;
    /** Null: the suggested one. */
    onTreatment: (t: Treatment | null) => void;
    onLabel: (text: string) => void;
  } = $props();

  const info = $derived(store.action(button.action));
  const info2 = $derived(store.action(button.action2));
  /** What the chosen press does (or the suggested one). */
  const pressHint = $derived.by(() => {
    const id = button.treatment ?? defaultTreatment(button.action, info?.mode);
    return TREATMENTS.find((t) => t.id === id)?.blurb ?? "";
  });
</script>

{#snippet choice(half: Half, name: string | null, i: typeof info)}
  <button type="button" class="action" onclick={() => (picking = half)}>
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[iconFor(name)]} /></svg>
    <span class="set-text">
      <span class="set-label">{name ? shortName(name, i?.label) : "Pick an action"}</span>
      {#if i}<span class="set-hint">{shownLabel(i)} · {i.api ? "through the game" : i.pressable ? i.keys : "not bound to a key"}</span>{/if}
    </span>
    <span class="set-btn">Change</span>
  </button>
{/snippet}

<Row label={button.kind === "rocker" ? "Up" : "Action"} stack>{@render choice("action", button.action, info)}</Row>
{#if button.kind === "rocker"}
  <Row label="Down" stack>{@render choice("action2", button.action2 ?? null, info2)}</Row>
{/if}
<Row
  label="Type"
  hint={button.kind === "toggle" && button.action && !hasState(button.action)
    ? "The game doesn't say whether this is on, so the switch doesn't show a side."
    : KINDS.find((k) => k.kind === button.kind)?.blurb}
  stack
>
  <Seg label="Type" fill value={button.kind} options={KINDS.map((k) => ({ id: k.kind, label: k.short, title: k.name }))} onchange={(kind) => onKind(kind)} />
</Row>
{#if button.kind !== "guarded"}
  <Row label="Behavior" hint={pressHint} stack>
    <select class="set-select" aria-label="Behavior" value={button.treatment ?? ""} onchange={(e) => onTreatment((e.currentTarget.value || null) as Treatment | null)}>
      <option value="">Suggested: {TREATMENTS.find((t) => t.id === defaultTreatment(button.action, info?.mode))?.name}</option>
      {#each TREATMENTS as t (t.id)}
        <option value={t.id}>{t.name}</option>
      {/each}
    </select>
  </Row>
{:else}
  <Row label="Behavior" hint="Tap to lift the cover, then hold to use it. A quick tap puts the cover back, and it closes by itself after 6 seconds." />
{/if}
<Row label="Label" hint="Leave it empty to use the action's own name." stack>
  <input class="set-input" aria-label="Label" value={button.label ?? ""} placeholder={shortName(button.action, info?.label)} maxlength="40" oninput={(e) => onLabel(e.currentTarget.value)} />
</Row>

{#if picking}
  {@const half = picking}
  <ActionPicker
    current={half === "action2" ? button.action2 : button.action}
    title={half === "action2" ? "Pick the down action" : button.kind === "rocker" ? "Pick the up action" : "Pick an action"}
    onPick={(name) => {
      picking = null;
      onAction(half, name);
    }}
    onClose={() => (picking = null)}
  />
{/if}

<style>
  .set-select {
    width: 100%;
  }
  .action {
    display: grid;
    grid-template-columns: 22px minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    width: 100%;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .action svg {
    width: 20px;
    height: 20px;
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
