<script lang="ts">
  // A text field that offers matches while a name is typed (decision 416.1). They're only offered:
  // whatever is typed is what the field has, and nothing is picked unless it's picked. The matches
  // lie over what's under the field, so nothing beside or below it moves, and they're part of what
  // scrolls there, so a panel, a dialog or a phone's keyboard can't keep them out of reach.
  import type { Snippet } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { OFFERED, type Choice } from "../../lib/suggest.svelte";

  let {
    value = $bindable(""),
    label,
    bare = false,
    placeholder = "",
    max = 80,
    most = OFFERED,
    focus = false,
    disabled = false,
    find,
    wait = 0,
    onpick,
    onsave,
    mark,
  }: {
    value: string;
    label: string;
    /** The row it's in says the label already: only a screen reader gets it. */
    bare?: boolean;
    placeholder?: string;
    max?: number;
    /** How many matches: few, unless all there are is a short list. */
    most?: number;
    /** It opened to be typed in. */
    focus?: boolean;
    disabled?: boolean;
    /** The matches for what's typed, "" when it's empty. */
    find: (q: string, stop: AbortSignal) => Choice[] | Promise<Choice[]>;
    /** Milliseconds without typing before it's asked, where that means asking the PC. */
    wait?: number;
    /** A match was picked; null: what it was picked for was typed over. */
    onpick?: (c: Choice | null) => void;
    /** It's done with: a match was picked, or the field was left with something else in it. */
    onsave?: (value: string) => void;
    /** Before a match's name: its picture. */
    mark?: Snippet<[Choice]>;
  } = $props();

  const id = $props.id();
  let open = $state(false);
  let offered = $state.raw<Choice[]>([]);
  let at = $state(-1);
  let picked = false;
  /** What was there when it was entered or last saved. */
  let was = "";

  // Only the last thing typed is answered.
  $effect(() => {
    if (!open) return;
    const q = value.trim();
    const stop = new AbortController();
    const ask = async () => {
      try {
        const found = (await find(q, stop.signal)).slice(0, most);
        if (stop.signal.aborted) return;
        // What's there already isn't worth offering.
        offered = found.length === 1 && found[0].label === q ? [] : found;
        at = -1;
      } catch {
        if (!stop.signal.aborted) offered = []; // a plain field, then
      }
    };
    const timer = setTimeout(ask, q ? wait : 0);
    return () => {
      clearTimeout(timer);
      stop.abort();
    };
  });
  const shown = $derived(open && !disabled && offered.length > 0);
  let list: HTMLElement;
  $effect(() => {
    if (shown) list.scrollIntoView({ block: "nearest" });
  });
  function begin(el: HTMLInputElement) {
    if (focus) el.focus();
  }

  function close() {
    open = false;
    offered = [];
    at = -1;
  }
  function save() {
    if (value === was) return;
    was = value;
    onsave?.(value);
  }
  function pick(c: Choice) {
    value = c.label;
    picked = true;
    close();
    onpick?.(c);
    save();
  }
  function typed(e: Event) {
    value = (e.currentTarget as HTMLInputElement).value;
    open = true;
    if (picked) onpick?.(null);
    picked = false;
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.isComposing) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!shown) {
        if (e.key === "ArrowDown") open = true;
        return;
      }
      e.preventDefault();
      // Past either end is the field again, with nothing picked.
      const n = offered.length + 1;
      at = ((at + 1 + (e.key === "ArrowDown" ? 1 : n - 1)) % n) - 1;
    } else if (e.key === "Enter" && shown && at >= 0) {
      e.preventDefault();
      pick(offered[at]);
    } else if (e.key === "Enter") {
      close();
      save(); // and a form around it is sent, as from any field
    } else if (e.key === "Escape" && shown) {
      // Only the matches: a dialog or panel around it stays.
      e.preventDefault();
      e.stopPropagation();
      close();
    }
  }
  $effect(() => {
    if (at >= 0) document.getElementById(`${id}-${at}`)?.scrollIntoView({ block: "nearest" });
  });
</script>

<div class="set-field suggest">
  {#if !bare}<label for={id}>{label}</label>{/if}
  <input
    {id}
    class="set-input"
    aria-label={bare ? label : undefined}
    role="combobox"
    aria-autocomplete="list"
    aria-expanded={shown}
    aria-controls="{id}-list"
    aria-activedescendant={shown && at >= 0 ? `${id}-${at}` : undefined}
    autocomplete="off"
    autocapitalize="off"
    spellcheck="false"
    maxlength={max}
    {placeholder}
    {disabled}
    {value}
    oninput={typed}
    {onkeydown}
    use:begin
    onfocus={() => {
      was = value;
      open = !value;
    }}
    onclick={() => (open = true)}
    onblur={() => {
      close();
      save();
    }}
  />
  <!-- A press on a match mustn't leave the field first: that would save what's half typed. -->
  <ul bind:this={list} id="{id}-list" role="listbox" aria-label={label} hidden={!shown} onmousedown={(e) => e.preventDefault()}>
    {#if shown}
      {#each offered as c, i (`${c.id ?? ""} ${c.label}`)}
        <!-- svelte-ignore a11y_click_events_have_key_events -- the field has the keys -->
        <li id="{id}-{i}" role="option" aria-selected={at === i} class:on={at === i} onclick={() => pick(c)}>
          {@render mark?.(c)}<span class="what"><b>{c.label}</b>{#if c.sub}<span class="sub">{c.sub}</span>{/if}</span>
        </li>
      {/each}
    {/if}
  </ul>
  <span class="says" role="status">{shown ? t("kit.suggest.many", { n: offered.length }) : ""}</span>
</div>

<style>
  .suggest {
    position: relative;
  }
  ul {
    position: absolute;
    z-index: 5;
    top: calc(100% + 4px);
    left: 0;
    right: 0;
    box-sizing: border-box;
    max-height: 24em;
    overflow-y: auto;
    overscroll-behavior: contain;
    scroll-margin: 8px 0 calc(var(--phone-nav-h, 0px) + var(--safe-bottom, 0px) + 8px); /* clear of a phone's bar */
    margin: 0;
    padding: 0;
    list-style: none;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    box-shadow: 0 6px 18px rgb(0 0 0 / 0.35);
  }
  .what {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 10px;
    min-width: 0;
  }
  li {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 10px;
    font-size: 0.86rem;
    color: var(--text);
    overflow-wrap: anywhere;
    cursor: pointer;
  }
  .sub {
    font-size: 0.8rem;
    color: var(--text-2);
  }
  li.on {
    background: var(--panel-2);
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    li:hover {
      background: var(--panel-2);
    }
  }
  @media (pointer: coarse) {
    li {
      box-sizing: border-box;
      min-height: 44px;
    }
  }
  .says {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
</style>
