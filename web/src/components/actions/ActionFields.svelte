<script lang="ts">
  import { itemLabel } from "../../lib/actions/defaults";
  import { ICONS, defaultTreatment, fullName, iconFor, shortName, shownLabel } from "../../lib/actions/info";
  import { KINDS, TREATMENTS, type ItemKind, type Treatment } from "../../lib/actions/model";
  import type { Button, Half } from "../../lib/actions/pick";
  import { hasState } from "../../lib/actions/state";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import { t } from "../../lib/lang/lang.svelte";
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
    onTreatment: (how: Treatment | null) => void;
    onLabel: (text: string) => void;
  } = $props();

  const info = $derived(store.action(button.action));
  const info2 = $derived(store.action(button.action2));
  /** The one suggested for this action. */
  const suggested = $derived(defaultTreatment(button.action, info?.mode));
  /** What the chosen behavior does (or the suggested one). */
  const pressHint = $derived(t(`act.behavior.${button.treatment ?? suggested}.blurb`));
</script>

{#snippet choice(half: Half, name: string | null, i: typeof info)}
  <button type="button" class="action" onclick={() => (picking = half)}>
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[iconFor(name)]} /></svg>
    <span class="set-text">
      <span class="set-label">{name ? shortName(name, i?.label) : t("act.pick")}</span>
      {#if i}<span class="set-hint">{t("actions.fields.how", { action: name ? fullName(name, shownLabel(i)) : shownLabel(i), how: i.api ? "game" : i.pressable ? "keys" : "none", keys: i.keys ?? "" })}</span>{/if}
    </span>
    <span class="set-btn">{t("actions.fields.change")}</span>
  </button>
{/snippet}

<Row label={button.kind === "rocker" ? t("actions.fields.up") : t("actions.fields.action")} stack>{@render choice("action", button.action, info)}</Row>
{#if button.kind === "rocker"}
  <Row label={t("actions.fields.down")} stack>{@render choice("action2", button.action2 ?? null, info2)}</Row>
{/if}
<Row
  label={t("actions.fields.type.label")}
  hint={button.kind === "toggle" && button.action && !hasState(button.action) ? t("actions.fields.type.no_state") : t(`act.kind.${button.kind}.blurb`)}
  stack
>
  <Seg
    label={t("actions.fields.type.label")}
    fill
    value={button.kind}
    options={KINDS.map((k) => ({ id: k.kind, label: t(`act.kind.${k.kind}.short`), title: t(`act.kind.${k.kind}.name`) }))}
    onchange={(kind) => onKind(kind)}
  />
</Row>
{#if button.kind !== "guarded"}
  <Row label={t("actions.fields.behavior.label")} hint={pressHint} stack>
    <select class="set-select" aria-label={t("actions.fields.behavior.label")} value={button.treatment ?? ""} onchange={(e) => onTreatment((e.currentTarget.value || null) as Treatment | null)}>
      <option value="">{t("actions.fields.behavior.suggested", { name: t(`act.behavior.${suggested}.name`) })}</option>
      {#each TREATMENTS as how (how.id)}
        <option value={how.id}>{t(`act.behavior.${how.id}.name`)}</option>
      {/each}
    </select>
  </Row>
{:else}
  <Row label={t("actions.fields.behavior.label")} hint={t("actions.fields.behavior.guarded")} />
{/if}
<Row label={t("actions.fields.name.label")} hint={t("actions.fields.name.hint")} stack>
  <input class="set-input" aria-label={t("actions.fields.name.label")} value={itemLabel(button) ?? ""} placeholder={shortName(button.action, info?.label)} maxlength="40" oninput={(e) => onLabel(e.currentTarget.value)} />
</Row>

{#if picking}
  {@const half = picking}
  <ActionPicker
    current={half === "action2" ? button.action2 : button.action}
    title={half === "action2" ? t("actions.picker.title_down") : button.kind === "rocker" ? t("actions.picker.title_up") : undefined}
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
