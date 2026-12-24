<script lang="ts">
  import { prepGroups, prepRuleNote, type PrepLine, type PrepState } from "../../lib/prep";
  import { since } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import type { Op } from "../../lib/types";
  import Seg from "../settings/Seg.svelte";

  // Your prep (spec decision 104): each item its own little card, its words in bold, then
  // Done | Not yet | Can't (the kit's Seg, as the sign-up's Coming? is: one answer of a few,
  // a finger's width each on a touch screen). Can't opens a line for why. A done item folds
  // to a line with Change, so what's still to do stands out; the order never changes. Where
  // the game can see an item and says it isn't so, there's no Done: the game would win.
  let {
    op,
    lines,
    now,
    busy = false,
    readOnly = false,
    name,
    onAnswer,
  }: {
    op: Op;
    lines: PrepLine[];
    now: number;
    busy?: boolean;
    /** A paired device without Full control: the list, no answers. */
    readOnly?: boolean;
    name: (id: string | null) => string | null;
    onAnswer: (item: number, state: "done" | "cant" | null, reason?: string) => unknown;
  } = $props();

  const groups = $derived(prepGroups(op, lines));
  /** Items opened again with Change (they fold once answered done). */
  let open = $state<Record<number, boolean>>({});
  /** Can't picked, its reason not sent yet: the line being written. */
  let why = $state<Record<number, string>>({});
  let writing = $state<Record<number, boolean>>({});

  const OPTIONS = $derived<{ id: PrepState; label: string }[]>([
    { id: "done", label: t("prep.answer.done") },
    { id: "not_yet", label: t("prep.answer.not_yet") },
    { id: "cant", label: t("prep.answer.cant") },
  ]);

  /** An answer sent, shown until the op comes back saying so (else the card would flick
   * back to the old answer in between). Dropped after a few seconds whatever happens: by
   * then the op has come back, or the answer failed and the old one is right. */
  let pending = $state<Record<number, PrepState>>({});
  async function answer(id: number, s: PrepState, reason?: string) {
    pending[id] = s;
    await onAnswer(id, s === "not_yet" ? null : s, reason);
    setTimeout(() => delete pending[id], 3000);
  }
  // The op agrees: nothing pending for that item any more.
  $effect(() => {
    for (const l of lines) if (pending[l.item.id] !== undefined && pending[l.item.id] === l.state) delete pending[l.item.id];
  });

  function pick(l: PrepLine, s: PrepState) {
    const id = l.item.id;
    if (s === "cant") {
      writing[id] = true;
      why[id] = why[id] ?? l.answer?.reason ?? "";
      return;
    }
    writing[id] = false;
    open[id] = false;
    void answer(id, s);
  }
  function send(l: PrepLine) {
    const text = (why[l.item.id] ?? "").trim();
    if (!text) return;
    writing[l.item.id] = false;
    void answer(l.item.id, "cant", text);
  }
  const shown = (l: PrepLine): PrepState => (writing[l.item.id] ? "cant" : (pending[l.item.id] ?? l.state));
</script>

{#each groups as g (g.id)}
  <small class="label from" data-fit="cut">{g.title}</small>
  <ol class="items">
    {#each g.lines as l (l.item.id)}
      {@const id = l.item.id}
      {@const st = shown(l)}
      {#if st === "done" && !open[id]}
        <li class="done">
          <span class="ok" aria-hidden="true">✓</span>
          <span class="b"
            ><span class="t">{l.item.text}</span>{#if l.byGame && l.reading}<small><span class="game">{t("prep.by_game")}</span> · {l.reading.text}</small>{/if}</span
          >
          {#if !readOnly && !l.byGame}<button type="button" class="set-btn small tap" disabled={busy} onclick={() => (open[id] = true)}>{t("prep.change")}</button>{/if}
        </li>
      {:else}
        <li class:cant={st === "cant"}>
          <span class="b">
            <span class="t">{l.item.text}</span>
            {#if l.item.auto}
              <small>{prepRuleNote(l)}</small>
            {/if}
          </span>
          {#if !readOnly}
            <span class="seg {st}">
              <Seg
                label={l.item.text}
                fill
                value={st}
                disabled={busy}
                options={l.reading && !l.reading.ok ? OPTIONS.filter((o) => o.id !== "done") : OPTIONS}
                onchange={(s) => pick(l, s)}
              />
            </span>
          {/if}
          {#if st === "cant"}
            {#if writing[id] && !readOnly}
              <form
                class="why"
                onsubmit={(e) => {
                  e.preventDefault();
                  send(l);
                }}
              >
                <input class="set-input" type="text" maxlength="120" placeholder={t("prep.why.example")} aria-label={t("prep.why.label", { item: l.item.text })} bind:value={why[id]} />
                <button class="set-btn small tap" type="submit" disabled={busy || !why[id]?.trim()}>{t("prep.why.send")}</button>
              </form>
              <small>{t("prep.why.seen")}</small>
            {:else if l.answer?.reason}
              <span class="said"
                ><small>{t("ops.quote", { text: l.answer.reason })}</small>{#if !readOnly}<button
                    type="button"
                    class="set-btn small tap"
                    disabled={busy}
                    onclick={() => ((writing[id] = true), (why[id] = l.answer?.reason ?? ""))}>{t("prep.why.change")}</button
                  >{/if}</span
              >
            {/if}
            {#if l.answer?.ack_by && !writing[id]}
              {@const by = name(l.answer.ack_by)}
              <small class="ackd"><b>✓</b> {by != null ? t("prep.acked.by", { name: by }) : t("prep.acked.commander")}{l.answer.ack_at ? ` · ${since(l.answer.ack_at, now)}` : ""}</small>
            {/if}
          {/if}
        </li>
      {/if}
    {/each}
  </ol>
{/each}

<style>
  .from {
    display: block;
    margin: 8px 0 2px;
    color: var(--text-3);
    font-size: 0.66rem;
  }
  .items {
    list-style: none;
    margin: 4px 0 2px;
    padding: 0;
    display: grid;
    gap: 6px;
  }
  /* Each ask its own little card: a bold title, then the choice. */
  .items li {
    display: grid;
    gap: 6px;
    min-width: 0;
    padding: 8px 10px 10px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--text) 4%, transparent);
  }
  .b {
    display: grid;
    gap: 1px;
    min-width: 0;
  }
  .t {
    font-size: 0.9rem;
    font-weight: 650;
    color: var(--text);
    line-height: 1.25;
    overflow-wrap: anywhere;
  }
  small {
    color: var(--text-3);
    font-size: 0.72rem;
  }
  li.cant {
    border-color: color-mix(in srgb, var(--bad) 60%, var(--line-2));
  }
  /* Done: a line (tick, title, Change), quieter than what's left. */
  li.done {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 6px 4px 10px;
    border-color: var(--line);
    background: none;
  }
  li.done .b {
    flex: 1;
  }
  li.done .t {
    font-size: 0.82rem;
    font-weight: 400;
    color: var(--text-2);
  }
  li.done .set-btn {
    flex: none;
  }
  .ok {
    flex: none;
    color: var(--good);
    font-weight: 800;
    font-size: 0.85rem;
  }
  .game {
    color: var(--good);
  }
  /* The lit answer takes its state's colour. */
  .seg.done :global(button.on) {
    background: color-mix(in srgb, var(--good) 24%, var(--bg-2));
  }
  .seg.cant :global(button.on) {
    background: color-mix(in srgb, var(--bad) 24%, var(--bg-2));
  }
  .why {
    display: flex;
    gap: 6px;
    min-width: 0;
  }
  .why .set-input {
    flex: 1;
    min-width: 0;
  }
  .said {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .said small {
    flex: 1;
    color: var(--text-2);
    overflow-wrap: anywhere;
  }
  .said .set-btn {
    flex: none;
  }
  .ackd {
    color: var(--text-2);
  }
  .ackd b {
    color: var(--good);
  }
</style>
