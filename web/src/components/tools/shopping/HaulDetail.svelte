<script lang="ts">
  // A material as all the open lists that mine it need it (decisions 366.1 and 366.2): what for,
  // where to mine it, and one haul, just got or already yours, split between them.
  import { untrack } from "svelte";
  import { age } from "../../../lib/finder.svelte";
  import { changeShopping, heldAt, much, parseQuality, parseScu, shopping, split, type Dig, type Held } from "../../../lib/shopping.svelte";
  import { pickTool } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Toggle from "../../settings/Toggle.svelte";

  let {
    dig,
    now,
    here,
    writes,
    back,
    enter = $bindable(false),
    onpick,
    onclose,
  }: {
    dig: Dig;
    now: number;
    here: string | null;
    writes: boolean;
    back: boolean;
    /** Opened to say what was got: straight to that. */
    enter?: boolean;
    /** The material on one of its lists. */
    onpick: (list: string, need: string) => void;
    onclose: () => void;
  } = $props();

  const key = $derived(dig.key);
  const weighed = $derived(dig.unit === "SCU");

  // One place for all of them: what they say now, when they agree.
  const places = $derived([...new Set(dig.parts.map((p) => p.m.how?.place ?? ""))]);
  const kept = $derived(places.length === 1 ? places[0] : "");
  let spot = $state("");
  $effect(() => {
    void key;
    spot = kept;
  });
  function setSpot() {
    if (spot.trim() !== kept) void changeShopping({ action: "mine_at", needs: dig.parts.map((p) => p.m.id), place: spot });
  }

  /** Yours, and free for any of the lists. */
  const have = $derived([...new Map(dig.parts.flatMap((p) => p.m.have).map((h) => [h.id, h])).values()]);

  type By = "mined" | "looted";
  const BY: { id: By; label: string }[] = [
    { id: "mined", label: "Mined" },
    { id: "looted", label: "Looted" },
  ];
  let from = $state<string | null>(null);
  const held = $derived<Held | null>(have.find((h) => h.id === from) ?? null);
  let by = $state<By>("mined");
  let n = $state("");
  let quality = $state("");
  let place = $state("");
  let ledger = $state(true);
  /** How much for a list, once it's typed; the rest is worked out. */
  let typed = $state<Record<string, string>>({});
  let amountField = $state<HTMLInputElement>();
  const clear = () => {
    n = quality = "";
    typed = {};
    from = null;
  };
  $effect(() => {
    void key;
    untrack(() => {
      clear();
      by = "mined";
      ledger = true;
      place = here ?? "";
    });
  });
  $effect(() => {
    if (!enter || !amountField) return;
    amountField.focus();
    enter = false;
  });

  const read = (s: string) => (weighed ? parseScu(s) : /^[1-9]\d{0,3}$/.test(s.trim()) ? Number(s) : NaN);
  const amount = $derived(held ? held.n : read(n));
  const grade = $derived(weighed ? parseQuality(quality) : null);
  /** Whether a list can use this: its quality is good enough. */
  const fits = (p: Dig["parts"][number]) => (held ? p.m.have.some((h) => h.id === held.id) : !p.m.quality || (grade ?? 0) >= p.m.quality);
  const said = $derived(new Map(Object.entries(typed).filter(([, v]) => v.trim()).map(([k, v]) => [k, /^0([.,]0*)?$/.test(v.trim()) ? 0 : read(v)])));
  const parts = $derived(split(Number.isNaN(amount) ? 0 : amount, dig.parts.map((p) => ({ need: p.m.id, left: p.m.left, fits: fits(p) })), said));
  const total = $derived(Math.round([...parts.values()].reduce((a, b) => a + b, 0) * 1000) / 1000);
  const over = $derived(Math.max(0, Math.round((amount - total) * 1000) / 1000));
  const wrong = $derived.by(() => {
    if (!held && n.trim() && Number.isNaN(amount)) return weighed ? "How much is in SCU, like 0.42." : "How many is a whole number.";
    if (!held && Number.isNaN(grade)) return "Quality is a number from 0 to 1000, or nothing.";
    for (const p of dig.parts) {
      const x = said.get(p.m.id);
      if (x === undefined || !fits(p)) continue;
      if (Number.isNaN(x)) return `How much for ${p.name} is ${weighed ? "in SCU, like 0.42" : "a whole number"}.`;
      if (x > p.m.left) return `${p.name} needs ${much(p.m.left, dig.unit)} at most.`;
    }
    if (total > amount + 1e-6) return `That's ${much(total, dig.unit)} in all, more than the ${much(amount, dig.unit)} there is.`;
    return !Number.isNaN(amount) && !total ? (dig.parts.some(fits) ? "None of it goes to a list." : "It isn't good enough for any of these lists.") : "";
  });
  async function save() {
    if (wrong || Number.isNaN(amount)) return;
    const was = key;
    const share = [...parts].filter(([, x]) => x > 0).map(([need, x]) => ({ need, amount: x }));
    const out = await changeShopping({ action: "share", parts: share, ...(held ? { holding: held.id } : { amount, by, place, ledger, ...(grade !== null ? { quality: grade } : {}) }) });
    if (out && key === was) clear();
  }
</script>

<div class="top">
  <button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back to what to mine" : "Close"}</button>
</div>
<p class="sub">For all your lists</p>
<h2 class="display">{dig.what}</h2>
<p class="big num">{much(dig.left, dig.unit)} to go</p>

<section>
  <h3>For</h3>
  {#each dig.parts as p (p.m.id)}
    <button type="button" class="pickway" title="Open it on {p.name}" onclick={() => onpick(p.list, p.m.id)}>
      <span class="at"><b>{p.name}</b><span class="sub">{[p.m.for.map((f) => f.what).join(", "), p.m.quality ? `quality ${p.m.quality}+` : "", places.length > 1 ? p.m.how?.place || "place not said" : ""].filter(Boolean).join(" · ")}</span></span>
      <span class="num">{much(p.m.left, dig.unit)}</span>
    </button>
  {/each}
  <label class="set-field spot"
    ><span>Where to mine it{dig.parts.length > 1 ? ", for all of them" : ""}</span><input class="set-input" maxlength="80" placeholder={places.length > 1 ? "Several places" : "Optional"} disabled={!writes || shopping.busy} bind:value={spot} onchange={setSpot} /></label
  >
  <button type="button" class="set-btn small" onclick={() => pickTool("mining")}>Open Quarry</button>
</section>

{#if dig.coming.length}
  <section>
    <h3>On its way</h3>
    {#each dig.coming as c (c.id)}
      <p class="ore">{much(c.n, "SCU")} of ore{c.quality != null ? `, quality ${c.quality}` : ""} <span class="sub">{c.refining ? "being refined" : `not refined yet, ${heldAt(c)}`}</span></p>
    {/each}
    <p class="sub">It counts once it's refined, and that gives less than the ore.</p>
    <button type="button" class="set-btn small" onclick={() => pickTool("refinery")}>Open the Refinery</button>
  </section>
{/if}

{#if writes && have.length}
  <section>
    <h3>Use what I have</h3>
    {#each have as h (h.id)}
      <div class="held">
        <span>{much(h.n, dig.unit)}{h.quality != null ? `, quality ${h.quality},` : ""} {heldAt(h)} <span class="sub">· {age(h.t, now)}</span></span>
        <button type="button" class="set-btn small" aria-pressed={from === h.id} onclick={() => ((from = from === h.id ? null : h.id), (typed = {}))}>{from === h.id ? "Not this" : "Split it"}</button>
      </div>
    {/each}
  </section>
{/if}

{#if writes}
  <section>
    {#if held}
      <h3>Split {much(held.n, dig.unit)}{held.quality != null ? `, quality ${held.quality}` : ""}</h3>
    {:else}
      <h3>Enter what I got</h3>
      <Seg label="How I got it" options={BY} value={by} disabled={shopping.busy} fill onchange={(to) => (by = to)} />
      <div class="form">
        <label class="set-field"><span>{weighed ? "SCU in all" : "How many in all"}</span><input bind:this={amountField} class="set-input num" inputmode="decimal" maxlength="9" placeholder="{much(dig.left, 'count')} to go" bind:value={n} /></label>
        {#if weighed}<label class="set-field"><span>Quality</span><input class="set-input num" inputmode="numeric" maxlength="4" placeholder="Optional" bind:value={quality} /></label>{/if}
        <label class="set-field"><span>Where it is</span><input class="set-input" maxlength="80" placeholder="Optional" bind:value={place} /></label>
      </div>
      {#if weighed}<p class="sub">Enter it as refined material, not ore.</p>{/if}
    {/if}
    {#if held || n.trim()}
      <div class="split">
        <p class="label">How it's split</p>
        {#each dig.parts as p (p.m.id)}
          {@const ok = fits(p)}
          <label class="share" class:off={!ok}>
            <span>{p.name} <span class="sub">{ok ? `needs ${much(p.m.left, dig.unit)}` : `wants quality ${p.m.quality}+`}</span></span>
            <input
              class="set-input num"
              inputmode="decimal"
              maxlength="9"
              aria-label="How much for {p.name}"
              disabled={!ok}
              value={typed[p.m.id] ?? (ok ? String(parts.get(p.m.id) ?? 0) : "")}
              oninput={(e) => (typed[p.m.id] = e.currentTarget.value)}
              onblur={() => {
                if (!typed[p.m.id]?.trim()) delete typed[p.m.id];
              }}
            />
          </label>
        {/each}
        {#if dig.parts.length > 1}<p class="sub">Your first list fills up first. Move a list up or down in its … menu.</p>{/if}
      </div>
    {/if}
    {#if !held}
      <div class="keep"><Toggle label="Add to Ledger" hint={ledger ? "Recorded as yours, and what's over is free for another list." : "Counts for these lists only, and what's over isn't kept."} bind:checked={ledger} /></div>
    {/if}
    {#if wrong}<p class="set-alert warn">{wrong}</p>{/if}
    <div class="enter">
      <button type="button" class="set-btn primary" disabled={shopping.busy || !!wrong || Number.isNaN(amount)} onclick={save}>{held ? "Use it" : "Enter it"}</button>
      {#if over && !wrong}<span class="sub">{much(over, dig.unit)} {held || ledger ? "stays yours" : "isn't kept"}.</span>{/if}
    </div>
  </section>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.92rem;
  }
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .sub {
    margin: 6px 0 4px;
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .top + .sub {
    margin: 0;
  }
  .big {
    margin: 4px 0 10px;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .spot {
    margin: 10px 0 8px;
  }
  .ore {
    margin: 4px 0;
    font-size: 0.85rem;
  }
  .held,
  .share {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 10px;
    padding: 5px 0;
    font-size: 0.85rem;
  }
  .share {
    flex-wrap: nowrap;
  }
  .share > span {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .share.off {
    color: var(--text-3);
  }
  .share input {
    flex: none;
    width: 6.5em;
  }
  .split {
    margin: 10px 0 4px;
  }
  .split .label {
    margin: 0;
  }
  .form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
    align-items: end;
    gap: 8px 10px;
    margin: 10px 0 4px;
  }
  /* The switch's row brings its own margin: in line with the fields above it. */
  .keep {
    margin: 0 -12px;
  }
  .enter {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
    margin-top: 8px;
  }
</style>
