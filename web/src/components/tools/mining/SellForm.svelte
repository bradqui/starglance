<script lang="ts">
  // Raw ore and inert sold from a ship, or handed in for a contract (decision 327.1). A line is
  // sold when what it got is typed: its amount starts as all of it. An ore of several qualities has one
  // price, as the game's console has, shared by the SCU.
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { Capturing, COUNTDOWN_S, type How } from "../../../lib/capture.svelte";
  import { didSayAll } from "../../../lib/didsay";
  import { whatAt, whatName, type Named } from "../../../lib/toolwords";
  import { listed, t, when, whole } from "../../../lib/lang/lang.svelte";
  import { lineKey, miningCall, oreColour, qualityLabel, scu, type MLine, type MShip, type OfferRead } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import { shared } from "../../../lib/sales";
  import { hereNow } from "../../../lib/suggest.svelte";
  import { exact, LEAST, slack } from "../../../lib/scu";
  import { parseAmount, typedAmount } from "../../../lib/typed";
  import Seg from "../../settings/Seg.svelte";
  import CaptureButtons from "../CaptureButtons.svelte";
  import PlaceField from "../PlaceField.svelte";

  let {
    ship,
    lines,
    slots,
    dirty = false,
    at,
    onclose,
    onresult,
  }: {
    ship: MShip;
    /** Everything aboard, bags and all. */
    lines: MLine[];
    slots: Record<string, number>;
    /** Update contents has changes not saved: they'd be of what's sold too. */
    dirty?: boolean;
    /** Where it was sold, when the game's log says so. */
    at?: string | null;
    onclose: () => void;
    /** What went wrong, as what to say (it follows the language); null for nothing. */
    onresult: (error: Said | null) => void;
  } = $props();

  let why = $state<"sold" | "handed in">("sold");
  // Where the log says, else where you are: the console's there. It follows you till it's typed in.
  let placed = $state<string | null>(null);
  const place = $derived(placed ?? at ?? (hereNow() || (ship.aboard ? (ship.place ?? "") : "")));
  let typed = $state<Record<string, string>>({});
  const set = (key: string, text: string) => (typed = { ...typed, [key]: text });

  /** The lines of each ore, whatever their quality: the console pays for the ore. */
  const ores = $derived.by(() => {
    const by = new Map<string, MLine[]>();
    for (const l of lines) if (l.amount > LEAST) by.set(`${l.kind}|${l.what}`, [...(by.get(`${l.kind}|${l.what}`) ?? []), l]);
    return [...by].map(([key, own]) => {
      const name = own.length > 1 ? whatName(own[0]) : whatAt(own[0]);
      const got = typed[key] ?? "";
      const price = parseAmount(got);
      const rows = own.map((l) => {
        const k = lineKey(l);
        const amount = typed[k] ?? typedAmount(exact(l.amount));
        const x = parseAmount(amount);
        // One quality of several can stay: 0, or nothing.
        const bad = x == null ? own.length === 1 : Number.isNaN(x) || (x <= LEAST && (own.length === 1 || x !== 0)) || x > l.amount + slack(l.amount);
        return { l, key: k, name: whatAt(l), amount, x: x ?? 0, bad };
      });
      const off = rows.find((r) => r.bad);
      const bad =
        price == null
          ? ""
          : Number.isNaN(price)
            ? t("sell.form.bad.price", { name })
            : off
              ? t("sell.form.bad.amount", { name: off.name, amount: scu(off.l.amount) })
              : rows.every((r) => r.x === 0)
                ? t("sell.form.bad.amount", { name, amount: scu(own.reduce((a, l) => a + l.amount, 0)) })
                : "";
      const parts = shared(price || 0, rows.map((r) => r.x));
      return { key, name, got, price, bad, rows: rows.map((r, n) => ({ ...r, price: parts[n] })) };
    });
  });
  const sold = $derived(ores.filter((o) => o.price != null));
  const going = $derived(sold.flatMap((o) => o.rows.filter((r) => r.x > 0)));
  const wrong = $derived(ores.find((o) => o.bad)?.bad ?? "");
  const says = $derived.by(() => {
    if (capturing.countdown > 0) return t("quarryform.capture.countdown", { s: String(capturing.countdown) });
    if (dirty) return t("quarryform.save_first", { contents: t("quarry.contents.update") });
    if (wrong) return wrong;
    if (!going.length) return why === "sold" ? t("sell.form.hint.sold") : t("sell.form.hint.handed");
    const n = going.reduce((a, r) => a + r.x, 0);
    const sum = going.reduce((a, r) => a + r.price, 0);
    return t("sell.form.sum", { amount: scu(n), price: whole(sum) });
  });

  // The trading console's own screen, read into this form (decision 478.1). It shows an offer:
  // the player confirms the sale here.
  const capturing = new Capturing();
  const captureHelp = $derived({
    pc: t("sell.capture.help.pc", { read: t("quarryform.capture.read"), timed: t("quarryform.capture.timed", { s: String(COUNTDOWN_S) }) }),
    device: t("sell.capture.help.device"),
  });
  let before: unknown = null;
  let readNote = $state.raw<{ taken: number; complete: boolean; notes: Said[]; missing: Named[]; last: (Named & { price: number }) | null } | null>(null);
  async function readScreen(how: How) {
    onresult(null);
    try {
      const r = await capturing.run(how, (body) => miningCall<{ suggestion: OfferRead }>({ ...body, action: body.action === "read" ? "sale_read" : "sale_capture", ship: ship.id, before }));
      if (!r) return;
      const s = r.suggestion;
      before = s.read ?? null;
      why = "sold";
      typed = { ...typed, ...Object.fromEntries(s.prices.map((p) => [`${p.kind}|${p.what}`, String(p.price)])) };
      readNote = { taken: s.taken, complete: s.complete, notes: didSayAll(s.notes, s.notes_told), missing: s.missing ?? [], last: s.worked_out ?? null };
    } catch (e) {
      onresult(sayOf(e));
    }
  }

  let busy = $state(false);
  async function go() {
    busy = true;
    try {
      await miningCall({ action: "sell", ship: ship.id, why, place, lines: going.map((r) => ({ what: r.l.what, kind: r.l.kind, quality: r.l.quality, amount: r.x, price: r.price })) });
      onresult(null);
      onclose();
    } catch (e) {
      onresult(sayOf(e));
    } finally {
      busy = false;
    }
  }
</script>

<div class="sell" transition:fold role="group" aria-label={t("sell.form.label", { name: ship.name })}>
  <div class="top">
    <div class="set-field how">{t("sell.form.why")}<Seg options={[{ id: "sold", label: t("sell.why.sold") }, { id: "handed in", label: t("sell.why.handed") }]} bind:value={why} label={t("sell.form.why")} /></div>
    <PlaceField bind:value={() => place, (v) => (placed = v)} label={t("sell.where")} placeholder={t("sell.not_entered")} />
  </div>
  <div class="capture"><CaptureButtons {capturing} label={t("sell.capture.button")} help={captureHelp} onread={readScreen} /></div>
  {#if readNote}
    <div class="readnote" transition:fold class:partial={!readNote.complete || !!readNote.notes.length} role="status">
      <p>{t("sell.capture.read_at", { complete: readNote.complete ? "yes" : "no", time: when(readNote.taken, { hour: "2-digit", minute: "2-digit" }) })}</p>
      {#each readNote.notes as n, i (i)}<p class="small">{n()}</p>{/each}
      {#if readNote.missing.length}<p class="small">{t("sell.capture.missing", { lines: listed(readNote.missing.map(whatName)) })}</p>{/if}
      {#if readNote.last}<p class="small">{t("sell.capture.worked_out", { name: whatName(readNote.last), price: whole(readNote.last.price) })}</p>{/if}
    </div>
  {/if}
  <div class="ln head"><span>{t("sell.form.head.aboard")}</span><span class="r">{t("quarryform.unit.scu")}</span><span class="r">{why === "sold" ? t("sell.form.head.got") : t("sell.form.head.paid")}</span></div>
  {#snippet paid(o: (typeof ores)[number])}
    <input class="set-input num got" inputmode="numeric" aria-label={t("sell.form.line.auec", { name: o.name })} placeholder="–" value={o.got} oninput={(e) => set(o.key, e.currentTarget.value)} />
  {/snippet}
  {#each ores as o (o.key)}
    {#if o.rows.length > 1}
      <div class="ln ore">
        <span class="nm"><i class="sw" style:background={oreColour(o.rows[0].l, slots)}></i><span>{o.name} <span class="muted q">{t("sell.form.qualities", { n: o.rows.length })}</span></span></span>
        {@render paid(o)}
      </div>
    {/if}
    {#each o.rows as r (r.key)}
      <div class="ln" class:one={o.rows.length > 1}>
        {#if o.rows.length > 1}
          <span class="nm num muted">{qualityLabel(r.l.quality)}</span>
        {:else}
          <span class="nm"><i class="sw" style:background={oreColour(r.l, slots)}></i><span>{whatName(r.l)}{#if r.l.kind !== "inert"} <span class="muted num q">{qualityLabel(r.l.quality)}</span>{/if}</span></span>
        {/if}
        <input class="set-input num" inputmode="decimal" aria-label={t("sell.form.line.scu", { name: r.name })} value={r.amount} oninput={(e) => set(r.key, e.currentTarget.value)} />
        {#if o.rows.length === 1}{@render paid(o)}{/if}
      </div>
    {/each}
  {/each}
  <p class="small" class:warn={dirty || !!wrong} aria-live="polite">{says}</p>
  <span class="acts">
    <button type="button" class="set-btn small" onclick={onclose}>{t("kit.cancel")}</button>
    <button type="button" class="set-btn small primary" disabled={busy || dirty || !!wrong || !going.length} onclick={go}>{why === "sold" ? t("sell.why.sold") : t("sell.why.handed")}</button>
  </span>
</div>

<style>
  .sell {
    margin: 6px 0;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    display: flex;
    flex-direction: column;
    gap: 6px;
    container-type: inline-size;
  }
  .top {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 14px;
  }
  .capture {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .readnote {
    border-left: 3px solid var(--good);
    background: var(--bg-2);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    padding: 6px 10px;
    font-size: 0.84rem;
  }
  .readnote.partial {
    border-left-color: var(--warn);
  }
  .readnote p {
    margin: 0;
  }
  .top > :global(.suggest) {
    flex: 1 1 9em;
  }
  .how {
    justify-items: start;
    align-items: flex-start;
  }
  .ln {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 5em 7em;
    gap: 8px;
    align-items: center;
    font-size: 0.86rem;
  }
  .ln.head {
    font-size: 0.74rem; /* not a .label: its capitals would make aUEC AUEC */
    color: var(--text-3);
  }
  .got {
    grid-column: 3;
  }
  .ore .nm {
    grid-column: 1 / 3;
  }
  .one .nm {
    padding-left: 16px; /* under its ore's name, past the color */
  }
  .r,
  .ln .set-input {
    text-align: right;
  }
  .nm {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .sw {
    width: 9px;
    height: 9px;
    border-radius: 2px;
    flex: none;
  }
  .q {
    margin-left: 0.35em;
  }
  .muted {
    color: var(--text-3);
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  p.small {
    color: var(--text-2);
    min-height: 1.3em;
  }
  p.warn {
    color: var(--warn);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
  }
  /* A phone: the name has a line of its own, over its numbers. */
  @container (max-width: 320px) {
    .ln:not(.head, .one, .ore) .nm {
      grid-column: 1 / -1;
    }
    .ln:not(.head, .one, .ore) .nm + .set-input {
      grid-column: 2;
    }
  }
  @media (pointer: coarse) {
    .set-input,
    .acts .set-btn {
      min-height: 44px;
    }
  }
</style>
