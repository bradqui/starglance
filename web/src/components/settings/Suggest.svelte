<script lang="ts">
  // A text field that offers matches while a name is typed (decision 416.1). They're only offered:
  // whatever is typed is what the field has, and nothing is picked unless it's picked. The matches
  // are in the page under the field, never over it, so no panel or phone keyboard cuts them off.
  import { t } from "../../lib/lang/lang.svelte";
  import { OFFERED, type Choice } from "../../lib/suggest";

  let {
    value = $bindable(""),
    label,
    bare = false,
    placeholder = "",
    max = 80,
    disabled = false,
    find,
    wait = 0,
    onpick,
    onsave,
  }: {
    value: string;
    label: string;
    /** The row it's in says the label already: only a screen reader gets it. */
    bare?: boolean;
    placeholder?: string;
    max?: number;
    disabled?: boolean;
    /** The matches for what's typed, "" when it's empty. */
    find: (q: string, stop: AbortSignal) => Choice[] | Promise<Choice[]>;
    /** Milliseconds without typing before it's asked, where that means asking the PC. */
    wait?: number;
    /** A match was picked; null: what it was picked for was typed over. */
    onpick?: (c: Choice | null) => void;
    /** It's done with: a match was picked, or the field was left with something else in it. */
    onsave?: (value: string) => void;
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
        const found = (await find(q, stop.signal)).slice(0, OFFERED);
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

<div class="set-field">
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
  <ul id="{id}-list" role="listbox" aria-label={label} hidden={!shown} onmousedown={(e) => e.preventDefault()}>
    {#if shown}
      {#each offered as c, i (`${c.id ?? ""} ${c.label}`)}
        <!-- svelte-ignore a11y_click_events_have_key_events -- the field has the keys -->
        <li id="{id}-{i}" role="option" aria-selected={at === i} class:on={at === i} onclick={() => pick(c)}>
          <b>{c.label}</b>{#if c.sub}<span class="sub">{c.sub}</span>{/if}
        </li>
      {/each}
    {/if}
  </ul>
  <span class="says" role="status">{shown ? t("kit.suggest.many", { n: offered.length }) : ""}</span>
</div>

<style>
  ul {
    margin: 4px 0 0;
    padding: 0;
    list-style: none;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
  }
  li {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 10px;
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
      align-content: center;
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
