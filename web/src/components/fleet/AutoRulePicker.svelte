<script lang="ts">
  import { AUTO_KINDS } from "../../lib/ops";

  // How an objective gets ticked (decision 49): by hand, or by one of the rules the hub
  // offers, with its value. The planner's objectives and the Command view's new ones.
  let {
    kind = $bindable(""),
    value = $bindable(""),
    label,
    disabled = false,
  }: {
    kind?: string;
    value?: string | number;
    /** What the choice is for, read out: "Objective 2 ticks itself when". */
    label: string;
    disabled?: boolean;
  } = $props();

  const asks = $derived(AUTO_KINDS.find((x) => x.kind === kind)?.value);
</script>

<span class="rule">
  <select bind:value={kind} aria-label={label} {disabled}>
    <option value="">Ticked by hand</option>
    {#each AUTO_KINDS as a (a.kind)}<option value={a.kind}>Ticks itself: {a.label.toLowerCase()}</option>{/each}
  </select>
  {#if asks === "percent"}<input class="num" type="number" min="1" max="100" bind:value placeholder="90" aria-label="Fuel, percent" {disabled} />%{/if}
  {#if asks === "count"}<input class="num" type="number" min="1" max="999" bind:value placeholder="2" aria-label="How many kills" {disabled} />{/if}
  {#if asks === "text"}<input type="text" maxlength="60" bind:value placeholder="Its name has… (optional)" aria-label="The contract's name has" {disabled} />{/if}
</span>

<style>
  .rule {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  select,
  input {
    min-width: 0;
    padding: 2px 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.75rem;
  }
  input[type="text"] {
    flex: 1;
  }
  .num {
    width: 4.5em;
  }
</style>
