<script lang="ts">
  import { cleanText } from "../../lib/custom/model";
  import type { DesignId } from "../../lib/designs";
  import { buildTheme } from "../../lib/look/build";
  import { blankTheme, NAME_LEN, newThemeId, parseTheme, type CustomTheme } from "../../lib/look/model";
  import { READY } from "../../lib/look/ready";
  import { themeStore } from "../../lib/look/store.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { themeById, THEMES, type Scheme, type Theme } from "../../lib/themes";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import ThemeThumb from "./ThemeThumb.svelte";

  // Making a theme: what to call it and what to start from. It's made on Make it, and opens
  // in the editor.
  let {
    prefs,
    onMake,
    onClose,
  }: {
    prefs: Prefs;
    /** The new theme, and the side it looks its best on. */
    onMake: (t: CustomTheme, scheme: Scheme) => void;
    onClose: () => void;
  } = $props();

  interface Start {
    id: string;
    name: string;
    blurb: string;
    theme: Theme;
    scheme: Scheme;
    make: () => CustomTheme;
  }
  const now = $derived(themeById(prefs.theme));
  const own = $derived(themeStore.get(now.id));
  const builtIn = (t: Theme, design: DesignId, more?: Partial<Start>): Start => ({ id: t.id, name: t.short, blurb: t.tagline, theme: t, scheme: prefs.scheme, make: () => blankTheme("", t.id, design), ...more });
  const starts = $derived<{ title: string; list: Start[] }[]>([
    {
      title: "Start from",
      list: [
        own
          ? { id: "now", name: "What you have now", blurb: `A copy of ${own.name}`, theme: now, scheme: prefs.scheme, make: () => structuredClone(own) }
          : builtIn(now, prefs.design, { id: "now", name: "What you have now", blurb: now.short }),
        ...READY.map((r): Start => ({ id: r.id, name: r.name, blurb: r.blurb, theme: buildTheme(r), scheme: r.home, make: () => parseTheme(structuredClone(r), false)! })),
      ],
    },
    { title: "Or one of the built-in themes", list: THEMES.map((t) => builtIn(t, t.house ? prefs.design : t.design)) },
  ]);
  let from = $state("now");
  const picked = $derived(starts.flatMap((g) => g.list).find((s) => s.id === from)!);
  let typed = $state<string | null>(null);
  const suggested = $derived(themeStore.freeName(from === "now" ? "My theme" : picked.name));

  function make() {
    const t = { ...picked.make(), id: newThemeId(), name: themeStore.freeName(cleanText(typed) || suggested) };
    themeStore.put(t);
    onMake(t, picked.scheme);
  }
</script>

<Dialog title="New theme" {onClose}>
  <form
    class="set-page"
    onsubmit={(e) => {
      e.preventDefault();
      make();
    }}
  >
    <Group>
      <Row label="Name" stack>
        <input class="set-input" aria-label="Name" maxlength={NAME_LEN} placeholder={suggested} value={typed ?? ""} oninput={(e) => (typed = e.currentTarget.value)} />
      </Row>
    </Group>
    {#each starts as g (g.title)}
      <Group title={g.title} bare>
        <div class="starts" role="radiogroup" aria-label={g.title}>
          {#each g.list as s (s.id)}
            <button type="button" class="start" class:on={from === s.id} role="radio" aria-checked={from === s.id} onclick={() => (from = s.id)}>
              <span class="pic"><ThemeThumb theme={s.theme} scheme={s.scheme} /></span>
              <b>{s.name}</b>
              <span>{s.blurb}</span>
            </button>
          {/each}
        </div>
      </Group>
    {/each}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>Cancel</button>
    <button type="button" class="set-btn primary" onclick={make}>Make it</button>
  {/snippet}
</Dialog>

<style>
  .starts {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(124px, 1fr));
    gap: 6px;
  }
  .start {
    display: grid;
    gap: 3px;
    align-content: start;
    padding: 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .start.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  .start:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .pic {
    height: 58px;
    margin-bottom: 3px;
  }
  b {
    font-size: 0.84rem;
  }
  .start > span:last-child {
    font-size: 0.74rem;
    color: var(--text-3);
  }
</style>
