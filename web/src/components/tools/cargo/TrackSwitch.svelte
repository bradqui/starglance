<script lang="ts">
  // One switch for what's tracked: a kind's or an item's (decision 408.2). It goes back when the
  // change couldn't be made.
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";

  let { label, hint, on, writes, body }: { label: string; hint: string; on: boolean; writes: boolean; /** The change that sets it. */ body: (on: boolean) => Record<string, unknown> } = $props();
  const id = $props.id();
  async function set(field: HTMLInputElement) {
    if ((await changeCargo(body(field.checked))) === undefined) field.checked = on;
  }
</script>

<label class="set-row" class:off={!writes}>
  <span class="set-text"><span class="set-label">{label}</span><span class="set-hint" id="{id}-hint">{hint}</span></span>
  <input class="set-switch" type="checkbox" role="switch" aria-label={label} aria-describedby="{id}-hint" checked={on} disabled={!writes || cargo.busy} onchange={(e) => set(e.currentTarget)} />
</label>

<style>
  .set-row {
    padding: 8px 0;
  }
</style>
