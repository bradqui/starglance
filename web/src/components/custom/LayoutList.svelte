<script lang="ts">
  import { fold, move } from "../../lib/motion";
  import { AUTO, canSwitch, choices, MAX_LAYOUTS, NAME_LEN, screenOf, SCREENS, type CustomLayout } from "../../lib/custom/model";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import type { Prefs, QuickRow } from "../../lib/prefs.svelte";
  import { pageSize } from "../../lib/fill.svelte";
  import { phone } from "../../lib/phone.svelte";
  import { fleetPick } from "../../lib/fleetpick.svelte";
  import { share } from "../../lib/share/ask";
  import OpenFile from "../share/OpenFile.svelte";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Menu from "../settings/Menu.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import LayoutThumb from "./LayoutThumb.svelte";

  // The player's own layouts (issue 249) in Settings -> Layout: which to show, and, where
  // they can be changed, editing, ordering and deleting them.
  let { prefs, canEdit }: { prefs: Prefs; canEdit: boolean } = $props();

  const screen = $derived(screenOf(pageSize().w, pageSize().h, phone.on));
  const here = $derived(choices(layoutStore.all, screen));
  const others = $derived(layoutStore.all.filter((l) => !here.includes(l)));
  const auto = $derived(canSwitch(here));
  /** What's on show; nothing here while it's Center stage, Grid or the Context deck. */
  const picked = $derived(prefs.layout !== "custom" ? null : here.some((l) => l.id === prefs.custom) ? prefs.custom : auto ? AUTO : (here[0]?.id ?? AUTO));
  const WHEN = { flight: "while you're flying", combat: "in combat", foot: "when you're on foot", ops: "during a live op" };
  const QUICK: { id: QuickRow; label: string; hint: string }[] = [
    { id: "bar", label: "Top bar", hint: "Gives each of your layouts a button in the top bar. If the window is too narrow for that, they move to a bar of their own underneath." },
    { id: "below", label: "Own bar", hint: "Gives each of your layouts a button, on a bar of their own under the top bar." },
    { id: "off", label: "Off", hint: "You can still pick a layout from the Style list." },
  ];

  function show(id: string) {
    prefs.custom = id;
    prefs.layout = "custom";
  }

  // Renaming one, in its row (as a device's: decision 227.1).
  let naming = $state<string | null>(null);
  let newName = $state("");
  let list = $state<HTMLElement>();
  function rename(l: CustomLayout) {
    newName = l.name;
    naming = l.id;
  }
  /** Back to the row's menu, where Rename was picked. */
  function named(save: boolean) {
    const id = naming;
    naming = null;
    if (!id) return;
    if (save) layoutStore.rename(id, newName);
    list?.querySelector<HTMLElement>(`[data-id="${id}"] .set-menu-box > button`)?.focus();
  }
  const focus = (el: HTMLInputElement) => (el.focus(), el.select());

  /** The page opens the editor over everything (App listens). */
  const edit = (id: string | null) => dispatchEvent(new CustomEvent("sg:layout", { detail: id }));
  const about = (l: CustomLayout) => [SCREENS[l.screen].name, l.when && `comes up ${WHEN[l.when]}`, l.private && "kept to yourself"].filter(Boolean).join(", ");
</script>

{#snippet item(l: CustomLayout, shows: boolean)}
  <div class="item" class:on={shows && picked === l.id} data-id={l.id}>
    <span class="pic"><LayoutThumb layout={l} /></span>
    <span class="who"><b>{l.name}</b><small>{about(l)}</small></span>
    <span class="do">
      {#if shows}
        <button type="button" class="set-btn small" aria-pressed={picked === l.id} disabled={picked === l.id} onclick={() => show(l.id)}>{picked === l.id ? "Picked" : "Show"}</button>
      {/if}
      {#if canEdit}
        <button type="button" class="set-btn small" onclick={() => edit(l.id)}>Edit</button>
        <Menu small label="More for {l.name}">
          {#snippet children(close)}
            <Ask role="menuitem" class="" label="Rename" onyes={() => (close(), rename(l))} />
            <Ask role="menuitem" class="" label="Duplicate" disabled={!layoutStore.room} onyes={() => (close(), layoutStore.duplicate(l.id))} />
            <Ask role="menuitem" class="" label="Share…" onyes={() => (close(), share({ layout: l }))} />
            {#if fleetPick.choices.length || l.private}
              <Ask role="menuitem" class="" label={l.private ? "Stop keeping it to myself" : "Keep it to myself"} onyes={() => (close(), layoutStore.keepPrivate(l.id, !l.private))} />
            {/if}
            <Ask role="menuitem" class="" label="Move up" disabled={layoutStore.all[0]?.id === l.id} onyes={() => (close(), layoutStore.move(l.id, -1))} />
            <Ask role="menuitem" class="" label="Move down" disabled={layoutStore.all.at(-1)?.id === l.id} onyes={() => (close(), layoutStore.move(l.id, 1))} />
            <Ask role="menuitem" class="danger" danger label="Delete" question="Delete {l.name}?" yes="Delete it" onyes={() => (close(), layoutStore.remove(l.id))} />
          {/snippet}
        </Menu>
      {/if}
    </span>
    {#if naming === l.id}
      <form class="set-inline naming" transition:fold onsubmit={(e) => (e.preventDefault(), named(true))}>
        <input
          class="set-input"
          type="text"
          maxlength={NAME_LEN}
          autocomplete="off"
          spellcheck="false"
          aria-label="New name for {l.name}"
          bind:value={newName}
          use:focus
          onkeydown={(e) => {
            if (e.key === "Escape") {
              e.stopPropagation(); // not the drawer too
              named(false);
            }
          }}
        />
        <button class="set-btn primary" type="submit">Save</button>
        <button class="set-btn" type="button" onclick={() => named(false)}>Back</button>
      </form>
    {/if}
  </div>
{/snippet}

<Group title="Your layouts" bare>
  <div class="lists" bind:this={list}>
    <div class="list">
      {#if auto}
        <div class="item" class:on={picked === AUTO}>
          <span class="pic auto" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M13 5.5A5.6 5.6 0 0 0 3 6.2 M3 3v3.3h3.3 M3 10.5a5.6 5.6 0 0 0 10-.7 M13 13V9.7H9.7" /></svg></span>
          <span class="who"><b>Auto</b><small>Shows the layout that matches what you're doing</small></span>
          <span class="do"><button type="button" class="set-btn small" aria-pressed={picked === AUTO} disabled={picked === AUTO} onclick={() => show(AUTO)}>{picked === AUTO ? "Picked" : "Show"}</button></span>
        </div>
      {/if}
      {#each here as l (l.id)}<div animate:move transition:fold>{@render item(l, true)}</div>{/each}
    </div>
    {#if !here.length}
      <p class="set-note">
        {#if !layoutStore.loaded}
          {layoutStore.error ?? "Getting your layouts from the PC…"}
        {:else if canEdit}
          You haven't made one for this screen yet{prefs.layout === "custom" ? `, so you'll see ${phone.on ? "the usual panels" : "Center stage"} until you do` : ""}.
        {:else}
          There isn't one for this screen yet, but you can make one in Starglance on your PC and it'll show up here.
        {/if}
      </p>
    {/if}
    {#if others.length}
      <span class="set-title sub">For other screens</span>
      <div class="list">{#each others as l (l.id)}<div animate:move transition:fold>{@render item(l, false)}</div>{/each}</div>
    {/if}
  </div>
  {#if canEdit}
    <div class="set-inline"><button type="button" class="set-btn" disabled={!layoutStore.room} onclick={() => edit(null)}>New layout</button><OpenFile disabled={!layoutStore.room} /></div>
    {#if !layoutStore.room}<p class="set-note">You already have {MAX_LAYOUTS} layouts, which is the most Starglance keeps, so delete one if you want to make another.</p>{/if}
  {:else if here.length}
    <p class="set-note">You can change your layouts on your PC, or on a device with Full control.</p>
  {/if}
  {#if layoutStore.loaded && layoutStore.error}<p class="set-alert" role="alert">{layoutStore.error}</p>{/if}
</Group>

{#if here.length > 1 && prefs.layout === "custom"}
  <Group title="Switching">
    <Row label="Quick row" hint={QUICK.find((q) => q.id === prefs.quickRow)?.hint} stack>
      <Seg label="Quick row" options={QUICK} bind:value={prefs.quickRow} fill />
    </Row>
  </Group>
{/if}

<style>
  .lists,
  .list {
    display: grid;
    gap: 6px;
  }
  .item {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    padding: 6px 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    transition:
      border-color var(--quick),
      background-color var(--quick);
  }
  .item.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  .pic {
    flex: none;
    display: grid;
    place-items: center;
    width: 58px;
    height: 34px;
  }
  .auto svg {
    width: 22px;
    height: 22px;
    fill: none;
    stroke: var(--text-2);
    stroke-width: 1.4;
  }
  .who {
    flex: 1 1 110px;
    min-width: 0;
    display: grid;
  }
  b {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: 0.86rem;
  }
  small {
    font-size: 0.74rem;
    color: var(--text-3);
  }
  .do {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: auto;
  }
  .naming {
    flex: 1 1 100%;
  }
  .naming .set-input {
    flex: 1 1 120px;
    min-width: 0;
  }
  .sub {
    margin-top: 4px;
  }
</style>
