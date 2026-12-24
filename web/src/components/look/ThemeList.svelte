<script lang="ts">
  import { fold, move } from "../../lib/motion";
  import { t } from "../../lib/lang/lang.svelte";
  import { buildTheme } from "../../lib/look/build";
  import { MAX_THEMES, NAME_LEN, type CustomTheme } from "../../lib/look/model";
  import { themeStore } from "../../lib/look/store.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { fleetPick } from "../../lib/fleetpick.svelte";
  import { share } from "../../lib/share/ask";
  import OpenFile from "../share/OpenFile.svelte";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Menu from "../settings/Menu.svelte";
  import ThemeThumb from "./ThemeThumb.svelte";

  // The player's own themes (issue 252) in Settings -> Look: which to wear, and, where they
  // can be changed, editing, ordering and deleting them.
  let { prefs, canEdit }: { prefs: Prefs; canEdit: boolean } = $props();

  // Renaming one, in its row (as a layout's).
  let naming = $state<string | null>(null);
  let newName = $state("");
  let list = $state<HTMLElement>();
  function rename(th: CustomTheme) {
    newName = th.name;
    naming = th.id;
  }
  function named(save: boolean) {
    const id = naming;
    naming = null;
    if (!id) return;
    if (save) themeStore.rename(id, newName);
    list?.querySelector<HTMLElement>(`[data-id="${id}"] .set-menu-box > button`)?.focus();
  }
  const focus = (el: HTMLInputElement) => (el.focus(), el.select());

  /** The page opens the editor over everything (App listens). */
  const edit = (id: string | null) => dispatchEvent(new CustomEvent("sg:theme", { detail: id }));
  /** Its style, its gauges where they're another's, and whether it's kept to yourself. */
  const about = (th: CustomTheme) =>
    t("lookedit.list.about", {
      design: t(`design.${th.design}.name`),
      gauges: th.gauge && th.gauge !== th.design ? "own" : "same",
      gauge: t(`design.${th.gauge ?? th.design}.name`),
      private: th.private ? "yes" : "no",
    });
</script>

<Group title={t("lookedit.list.title")} bare>
  {#if themeStore.all.length}
    <div class="list" bind:this={list}>
      {#each themeStore.all as th (th.id)}
        {@const on = prefs.theme === th.id}
        <div class="item" class:on data-id={th.id} animate:move transition:fold>
          <span class="pic"><ThemeThumb theme={buildTheme(th)} scheme={prefs.scheme} /></span>
          <span class="who"><b>{th.name}</b><small>{about(th)}</small></span>
          <span class="do">
            <button type="button" class="set-btn small" aria-pressed={on} disabled={on} onclick={() => (prefs.theme = th.id)}>{on ? t("lookedit.list.picked") : t("lookedit.list.use")}</button>
            {#if canEdit}
              <button type="button" class="set-btn small" onclick={() => edit(th.id)}>{t("lookedit.list.edit")}</button>
              <Menu small label={t("lookedit.list.more", { name: th.name })}>
                {#snippet children(close)}
                  <Ask role="menuitem" class="" label={t("lookedit.list.rename")} onyes={() => (close(), rename(th))} />
                  <Ask role="menuitem" class="" label={t("lookedit.list.duplicate")} disabled={!themeStore.room} onyes={() => (close(), themeStore.duplicate(th.id))} />
                  <Ask role="menuitem" class="" label={t("lookedit.list.share")} onyes={() => (close(), share({ theme: th }))} />
                  {#if fleetPick.choices.length || th.private}
                    <Ask role="menuitem" class="" label={th.private ? t("lookedit.list.stop_private") : t("lookedit.list.keep_private")} onyes={() => (close(), themeStore.keepPrivate(th.id, !th.private))} />
                  {/if}
                  <Ask role="menuitem" class="" label={t("lookedit.list.up")} disabled={themeStore.all[0]?.id === th.id} onyes={() => (close(), themeStore.move(th.id, -1))} />
                  <Ask role="menuitem" class="" label={t("lookedit.list.down")} disabled={themeStore.all.at(-1)?.id === th.id} onyes={() => (close(), themeStore.move(th.id, 1))} />
                  <Ask role="menuitem" class="danger" danger label={t("lookedit.list.delete")} question={t("lookedit.list.delete_ask", { name: th.name })} yes={t("lookedit.list.delete_yes")} onyes={() => (close(), themeStore.remove(th.id))} />
                {/snippet}
              </Menu>
            {/if}
          </span>
          {#if naming === th.id}
            <form class="set-inline naming" transition:fold onsubmit={(e) => (e.preventDefault(), named(true))}>
              <input
                class="set-input"
                type="text"
                maxlength={NAME_LEN}
                autocomplete="off"
                spellcheck="false"
                aria-label={t("lookedit.list.new_name", { name: th.name })}
                bind:value={newName}
                use:focus
                onkeydown={(e) => {
                  if (e.key === "Escape") {
                    e.stopPropagation(); // not the drawer too
                    named(false);
                  }
                }}
              />
              <button class="set-btn primary" type="submit">{t("lookedit.list.save")}</button>
              <button class="set-btn" type="button" onclick={() => named(false)}>{t("lookedit.list.back")}</button>
            </form>
          {/if}
        </div>
      {/each}
    </div>
  {:else}
    <p class="set-note">{themeStore.loaded ? t("lookedit.list.none") : (themeStore.error ?? t("lookedit.list.loading"))}</p>
  {/if}
  {#if canEdit}
    <div class="set-inline"><button type="button" class="set-btn" disabled={!themeStore.room} onclick={() => edit(null)}>{t("lookedit.list.new")}</button><OpenFile disabled={!themeStore.room} /></div>
    {#if !themeStore.room}<p class="set-note">{t("lookedit.list.full", { n: MAX_THEMES })}</p>{/if}
  {:else if themeStore.all.length}
    <p class="set-note">{t("lookedit.list.pc_only")}</p>
  {/if}
  {#if themeStore.loaded && themeStore.error}<p class="set-alert" role="alert">{themeStore.error}</p>{/if}
</Group>

<style>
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
    width: 58px;
    height: 36px;
  }
  .who {
    flex: 1 1 100px;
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
    gap: 6px;
    margin-left: auto;
  }
  .naming {
    flex: 1 1 100%;
  }
  .naming .set-input {
    flex: 1 1 120px;
    min-width: 0;
  }
</style>
