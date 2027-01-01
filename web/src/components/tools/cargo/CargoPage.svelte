<script lang="ts">
  // The Ledger tool's page (id `cargo`, decision 356.2), in the Market's frame: one set of filters
  // (411.1), what they leave, and the picked one, which is changed there if no other tool runs
  // it (356.4). Everything is under them: what isn't a thing in some place has a kind, and what's
  // past is apart.
  import { tick as drawn } from "svelte";
  import { age } from "../../../lib/finder.svelte";
  import { amount, askGone, BLUEPRINTS, byWhat, called, goneSaid, isCommodity, isFitted, kindRow, kindSaid, lookAt, nearSaid, numbered, onMe, outside, pick, placed, REPUTATION, scuIn, SORTS, sortName, thingKinds, wheres, whereSaid, type CargoState, type Known, type Same, type Thing, type Where } from "../../../lib/cargo";
  import { readShips } from "../../../lib/boarded";
  import { askBlueprints, findBlueprints, findUnsure, latest, type Blueprint } from "../../../lib/blueprints";
  import { askBehind, askOlder, boughtKinds, every as everyBought, findBought, inAll, ofKind, joined, newOnes, openBought, idsOf, wayOf, type Learned, type Purchase, type Way } from "../../../lib/bought";
  import { boardedSeen, cargo, changeCargo, salesSeen } from "../../../lib/cargo.svelte";
  import { t, whole as written } from "../../../lib/lang/lang.svelte";
  import { askFactions, findTracks, findUntold, type Faction, type RankRead } from "../../../lib/reputation";
  import { lists, openLists } from "../../../lib/lists.svelte";
  import { qualityLabel } from "../../../lib/mining";
  import { ofAll, ofRow, rowsOf, stuck, tick, ticked } from "../../../lib/many";
  import { leftOff } from "../../../lib/leftoff.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import { asPC, view } from "../../../lib/remote.svelte";
  import { changeShopping, shopping, type ShoppingPart } from "../../../lib/shopping.svelte";
  import type { RefineryState } from "../../../lib/refinery";
  import { categorySaid } from "../../../lib/sections";
  import { everySale } from "../../../lib/sold";
  import { snug } from "../../../lib/snug.svelte";
  import { pickTool, toolName, undoSaid, type ToolHostInfo } from "../../../lib/tools.svelte";
  import { nameSaid } from "../../../lib/twins";
  import "../shop.css";
  import Said from "../Said.svelte";
  import SectionTile from "../SectionTile.svelte";
  import SoldAlone from "../SoldAlone.svelte";
  import OreAsk from "../OreAsk.svelte";
  import SoldAsk from "../SoldAsk.svelte";
  import NameList from "../shopping/NameList.svelte";
  import AddThing from "./AddThing.svelte";
  import BlueprintDetail from "./BlueprintDetail.svelte";
  import Blueprints from "./Blueprints.svelte";
  import Boarded from "./Boarded.svelte";
  import PickedUp from "./PickedUp.svelte";
  import Bought from "./Bought.svelte";
  import BoughtDetail from "./BoughtDetail.svelte";
  import FactionRow from "./FactionRow.svelte";
  import Filters from "./Filters.svelte";
  import Folded from "./Folded.svelte";
  import HowLong from "./HowLong.svelte";
  import Mark from "./Mark.svelte";
  import MoveMany from "./MoveMany.svelte";
  import Reputation from "./Reputation.svelte";
  import ReputationDetail from "./ReputationDetail.svelte";
  import ThingDetail from "./ThingDetail.svelte";
  import TickBar from "./TickBar.svelte";
  import TickRow from "./TickRow.svelte";
  import Tracked from "./Tracked.svelte";

  let { state: part, host }: { state: CargoState | undefined; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  // (Quarry's bags by their number, from Quarry's own part: "Bag 3" is the app's word.)
  const quarry = $derived(host.part("mining"));
  const s = $derived(part ? numbered(part, quarry) : null);
  const all = $derived(s?.things ?? []);
  const by = $derived(new Map(all.map((x) => [x.id, x])));

  // What the price lists on the PC know of them: sections and pictures. Asked again when a
  // thing comes, or the lists do. A device without
  // Full control can't ask, so there the kinds' own tiles stay.
  let known = $state.raw<Record<string, Known>>({});
  const items = $derived(
    all
      .filter((x) => ["item", "ship"].includes(x.kind) || isCommodity(x))
      .map((x) => x.id)
      .join(),
  );
  // The host is made anew on every clock tick: by value, so a tick doesn't ask again.
  const live = $derived(host.socket === "open");
  // A ship you boarded waits for the game's files to say what model it is.
  const unread = $derived(live && asPC() && !!s?.boarded?.unread);
  $effect(() => {
    if (unread) readShips();
  });
  /** This page can ask for more than comes by itself. */
  const asks = $derived(live && asPC());
  const listed = $derived(`${lists.state?.ready} ${lists.state?.uex.fetched}`);
  $effect(() => {
    void listed;
    if (!live || !items || !asPC()) return;
    let left = false;
    lookAt().then(
      (k) => !left && (known = k),
      () => {}, // the tiles say what kind it is
    );
    return () => (left = true);
  });

  // The filters: where, what kind, or something past, which has its kinds too but is in no place.
  let q = $state("");
  let where = $state(""); // a Where's key; everywhere
  let kind = $state(""); // one of SORTS, or of Received's; all
  let way = $state<Way | "">(""); // how it came, in Received
  let past = $state<"" | "bought" | "tracked" | "gone">("");
  let tab = $state<"where" | "what">("where");
  /** The one that's open beside the list, whatever it is. */
  let sel = $state<{ is: "thing" | "add" | "print" | "faction" | "buy"; key: string } | null>(null);
  const picked = (is: NonNullable<typeof sel>["is"]) => (sel?.is === is ? sel.key : null);
  const toggle = (is: NonNullable<typeof sel>["is"], key: string) => (sel = picked(is) === key ? null : { is, key });

  const spots = $derived(s ? wheres(s, host.where) : []);
  const at = $derived(past ? null : (spots.find((x) => x.key === where) ?? null));
  const bps = $derived(s?.blueprints ?? null);
  const reps = $derived(s?.reputation ?? null);
  const shop = $derived(s?.bought ?? null);
  const sales = $derived(everySale(shop?.sold ?? [], (host.part("refinery") as RefineryState | undefined)?.sold ?? []));
  const prints = $derived(!past && kind === BLUEPRINTS && !!bps);
  const stands = $derived(!past && kind === REPUTATION && !!reps);
  const bought = $derived(past === "bought" && !!shop);
  const tracks = $derived(past === "tracked" && !!shop);
  const gone = $derived(past === "gone");
  /** What the page lists itself: things you have, or had. */
  const things = $derived(!prints && !stands && !bought && !tracks);
  /** Everything there is of yours, which has more in it than things. */
  const whole = $derived(!past && !at && !kind);

  // Blueprints (decision 400.2) and reputation (401.3). All there are is asked for when they're
  // looked at, which has the game's files read.
  let every = $state.raw<Blueprint[] | null>(null);
  let everyFailed = $state(false);
  let ticking = $state(false);
  const wanted = $derived((prints || sel?.is === "print") && asks);
  const filesRead = $derived(bps?.read);
  $effect(() => {
    void filesRead; // the files were read, which asking starts
    if (!wanted) return;
    let left = false;
    askBlueprints().then(
      (r) => !left && ((every = r.all), (everyFailed = !r.reads && !r.all.length)),
      () => !left && (everyFailed = true),
    );
    return () => (left = true);
  });
  // Whether the Market has them, and a list can craft them. Asked only: the Ledger needs no price
  // list, so nothing is downloaded for it.
  $effect(() => {
    if (wanted) openLists("cargo").catch(() => {}); // the page stands without
  });
  let factions = $state.raw<Faction[] | null>(null);
  let factionsFailed = $state(false);
  /** The rank read from the game's Rep app, till it's set or left (decision 479.1). */
  let rankRead = $state.raw<RankRead | null>(null);
  const wantFactions = $derived((stands || sel?.is === "faction") && asks);
  const contractsRead = $derived(reps?.read);
  $effect(() => {
    void contractsRead; // the files were read, which asking starts
    if (!wantFactions) return;
    let left = false;
    askFactions().then(
      (r) => !left && ((factions = r.all), (factionsFailed = !r.reads && !r.all.length)),
      () => !left && (factionsFailed = true),
    );
    return () => (left = true);
  });

  // What you received (decisions 408.1 and 492.1): its names are read from the game's files when it's looked at.
  const wantNames = $derived((bought || tracks) && asks);
  $effect(() => {
    if (wantNames) openBought().catch(() => {}); // it all shows without names
  });
  // Only the last of what's past comes by itself. The rest within the days that are shown (411.2)
  // is asked for when it's looked at or searched, and again with every change.
  const searching = $derived(!!q.trim());
  let older = $state.raw<Purchase[]>([]);
  let olderFailed = $state(false);
  let again = $state(0);
  const wantOlder = $derived((bought || searching) && asks);
  $effect(() => {
    void again;
    if (!wantOlder || !shop?.older) {
      older = [];
      return;
    }
    let left = false;
    askOlder(shop).then(
      (r) => !left && ((older = r), (olderFailed = false)),
      () => !left && (olderFailed = true),
    );
    return () => (left = true);
  });
  let goneMore = $state.raw<Thing[] | null>(null);
  let goneFailed = $state(false);
  const wantGone = $derived((gone || searching) && asks);
  const goneN = $derived(s ? s.gone.length + s.gone_older : 0);
  $effect(() => {
    void again;
    if (!wantGone || !s?.gone_older) {
      goneMore = null;
      return;
    }
    let left = false;
    askGone(goneN).then(
      (r) => !left && ((goneMore = r), (goneFailed = false)),
      () => !left && (goneFailed = true),
    );
    return () => (left = true);
  });
  const went = $derived(goneMore ?? s?.gone ?? []);
  const have = $derived(shop ? everyBought(shop, older) : { dated: [], waiting: [] });
  const purchases = $derived([...have.dated, ...have.waiting]);
  const missing = $derived(shop ? Math.max(0, inAll(shop) - purchases.length) : 0);
  const learned = $derived(shop?.prints?.rows ?? []);
  const sections = $derived(new Map((bps?.have ?? []).map((b) => [b.id, b.section])));
  /** One of them waits for an answer. */
  const asked = $derived(purchases.some((p) => p.asks || p.wanted.length));

  const ships = $derived(spots.filter((x) => x.kind === "ship"));
  const rowsIn = (x: Where) => byWhat(pick(x.things, "", kind, all), known).length;
  const spotRows = $derived(spots.map((x) => ({ key: x.key, name: x.name, ship: x.kind === "ship", n: past || !placed(kind) ? byWhat(x.things, known).length : rowsIn(x) })));
  const kinds = $derived.by(() => {
    if (tracks) return [];
    if (bought) return boughtKinds(shop!, way ? purchases.filter((p) => wayOf(p) === way) : purchases, !missing, way ? 0 : learned.length);
    if (gone) return goneKinds;
    const off = !!at;
    return [
      ...thingKinds(at?.things ?? all),
      ...SORTS.filter((x) => x.id === BLUEPRINTS && bps).map((x) => kindRow(x, bps!.have.length, { ask: !!bps!.unsure.length, off })),
      ...SORTS.filter((x) => x.id === REPUTATION && reps).map((x) => kindRow(x, reps!.tracks.length, { ask: !!reps!.unsure.length, off })),
    ];
  });
  // (each one that's gone is a row of its own)
  const goneKinds = $derived(thingKinds([]).map((x) => ({ ...x, n: went.length < goneN ? null : pick(went, "", x.id, went).length })));
  /** The pages of what's past, by their own names. */
  const boughtName = $derived(t("ledger.received.title"));
  const goneName = $derived(t("ledger.where.gone"));
  const history = $derived([
    ...(shop ? [{ id: "bought", label: boughtName, n: (missing ? inAll(shop) : joined(purchases).length) + learned.length, ask: asked, on: bought || tracks }] : []),
    ...(goneN || s?.gone_past ? [{ id: "gone", label: goneName, n: goneN, ask: false, on: gone }] : []),
  ]);
  const kindCalled = $derived(kinds.find((x) => x.id === kind)?.label ?? "");

  const shown = $derived(
    spots.map((x) => ({ ...x, things: pick(x.things, q, kind, all) })).filter((x) => x.things.length), // an empty ship is a row of its place
  );
  const grouped = $derived(!past && !at && tab === "where");
  /** By where: each heading's things, added up there. A row's key says which heading it's under. */
  const heads = $derived(grouped && things ? shown.map((x) => ({ x, rows: byWhat(x.things, known).map((r) => ({ ...r, key: `${x.key} ${r.key}` })) })) : []);
  const flat = $derived(things && !gone ? byWhat(pick(at?.things ?? all, q, kind, all), known) : []);
  const left = $derived(gone ? pick(went, q, kind, all) : []);
  const STEP = 100;
  let mostGone = $state(STEP);

  // Folded under everything else: what you learned and how you stand. A search opens them.
  const FEW = 5;
  const folds = $derived({
    print: { rows: bps ? findBlueprints(bps.have, q) : [], asks: bps ? findUnsure(bps.unsure, q) : [], of: (bps?.have.length ?? 0) + (searching ? (bps?.unsure.length ?? 0) : 0) },
    faction: { rows: reps ? findTracks(reps.tracks, q) : [], asks: reps ? findUntold(reps.unsure, q) : [], of: (reps?.tracks.length ?? 0) + (searching ? (reps?.unsure.length ?? 0) : 0) },
  });
  const inFold = (x: { rows: unknown[]; asks: unknown[] }) => x.rows.length + x.asks.length;
  const nothing = $derived(!(at ? flat : grouped ? heads : flat).length);
  /** What a search would find without a place or a kind. */
  const elsewhere = $derived(searching && things && !past && !whole && nothing ? byWhat(pick(all, q, "", all), known).length + inFold(folds.print) + inFold(folds.faction) : 0);
  /** What a search finds in what's past, where it isn't shown. */
  const also = $derived.by(() => {
    if (!searching || !things || past || at) return [];
    const was = shop ? findBought(shop, [...purchases, ...shop.back], q).filter((p) => ofKind(p, kind)).length : 0;
    return [
      { id: "bought" as const, label: boughtName, n: was, more: missing > 0 },
      { id: "gone" as const, label: goneName, n: pick(went, q, kind, all).length, more: went.length < goneN },
    ].filter((x) => x.n);
  });

  /** The picked one, with the rest of the same: its parts when it was picked by what. */
  const same = $derived.by<Same | null>(() => {
    const chosen = picked("thing");
    if (!chosen) return null;
    const row = gone ? null : grouped ? heads.flatMap((h) => h.rows).find((x) => x.key === chosen) : flat.find((x) => x.key === chosen);
    if (row) return row;
    const one = by.get(chosen) ?? went.find((x) => x.id === chosen);
    return one ? { key: one.id, first: one, n: one.n, parts: [one] } : null;
  });

  // A thing says what it was received as however long ago that was, and it opens.
  let behind = $state.raw<Purchase[]>([]);
  const everyPurchase = $derived.by(() => {
    const here = new Set(purchases.map((p) => p.id));
    return [...purchases, ...behind.filter((p) => !here.has(p.id))];
  });
  const far = $derived.by(() => {
    if (!shop || !asks || !(shop.past || missing)) return "";
    const buy = picked("buy");
    if (buy) return purchases.some((p) => p.id === buy) ? "" : buy;
    return (same?.parts ?? []).filter((x) => by.has(x.id) && !purchases.some((p) => p.entries.includes(x.id))).map((x) => x.id).join(" ");
  });
  $effect(() => {
    void shop;
    if (!far) return;
    let left = false;
    askBehind(far.split(" ")).then(
      (r) => !left && (behind = r),
      () => {}, // the rest of what's known of it stands
    );
    return () => (left = true);
  });
  const bill = $derived(sel?.is === "buy" ? joined([...everyPurchase].sort((a, b) => b.t - a.t)).find((p) => idsOf(p).includes(sel!.key)) : undefined);

  // Changes (decision 356.4): on the PC, and from a device with Full control (356.5).
  const writes = $derived(host.writes);
  // Several picked, to be moved at once (decision 500.1): null while rows open what they are. What's
  // picked stays so through every filter and search, and whatever's gone meanwhile drops out.
  // The question where to is asked beside the list only once Move… is clicked (534.1).
  let many = $state.raw<ReadonlySet<string> | null>(null);
  let moving = $state(false);
  const picks = $derived(many && s && writes && things && !gone ? new Set([...many].filter((id) => by.has(id))) : null);
  const rowsNow = $derived(grouped ? heads.flatMap((h) => h.rows) : flat);
  const allNow = $derived(picks ? ofAll(rowsNow, by) : []);
  const inList = $derived(new Set(picks ? [...rowsNow.flatMap((r) => r.parts.map((x) => x.id)), ...(at?.ship ? [at.ship.id] : [])] : []));
  function select(on: boolean) {
    many = on ? new Set() : null;
    moving = false;
    // Beside the list what's open stays, so the list keeps its width and the rows their places.
    if (single) sel = null;
    cargo.said = null;
  }
  const focusOn = (...css: string[]) => void drawn().then(() => css.map((x) => root?.querySelector<HTMLElement>(x)).find((x) => x)?.focus({ preventScroll: true }));
  function move() {
    moving = true;
    sel = null;
    cargo.said = null;
    focusOn(".many select");
  }
  /** The question is closed, and what's picked stays so. */
  function unmove() {
    moving = false;
    cargo.said = null;
    focusOn(".tickbar .move:enabled", ".selects");
  }
  function moved() {
    many = null;
    moving = false;
    focusOn(".selects");
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "Escape" || !picks || !moving || e.defaultPrevented) return;
    // Esc in a search with something in it clears that first, as search fields do.
    const at = e.target instanceof Element ? e.target : null;
    if (at?.closest("[role=dialog]") || (at instanceof HTMLInputElement && at.type === "search" && at.value)) return;
    unmove();
  }
  const put = (ids: string[], on: boolean) => (many = tick(picks ?? new Set(), ids, on));
  /** Lists are Requisitions' to change (290.6): a blueprint's item goes on one from here. */
  const adds = $derived(host.may("shopping") && !!host.part("shopping"));
  $effect(() => {
    shopping.part = (host.part("shopping") as ShoppingPart | undefined) ?? null;
  });
  // One line says what the last change did, whichever tool it was.
  let spoke = $state("");
  $effect(() => void (cargo.said && (spoke = "cargo")));
  $effect(() => void (shopping.said && (spoke = "shopping")));
  const speaks = $derived(adds && spoke === "shopping" ? shopping : cargo);
  /** Where you are, for something you have on hand: never just the system. */
  const here = $derived(host.where.split("|").slice(0, 2).find(Boolean) ?? "");
  /** The ships things can be put in. */
  const holds = $derived(all.filter((x) => x.kind === "ship"));
  /** What Add starts with: the ship or the place that's shown. */
  const addTo = $derived(at?.ship ? { into: at.ship.id, place: "" } : at?.kind === "place" ? { into: null, place: at.place ?? at.name } : null);
  function openAdd() {
    if (prints) {
      sel = null;
      ticking = true;
    } else ((moving = false), (sel = { is: "add", key: "add" }));
  }
  /** A change was made: what it was about stays picked, wherever it went. */
  const changed = (id: string | null) => void (sel = id ? { is: "thing", key: id } : null);
  /** One picked by itself, after a change or from its parts, lights the row it's in. */
  const lit = (x: Same) => picked("thing") === x.key || x.parts.some((p) => p.id === picked("thing"));

  /** Where a row's parts are: the ship or place, or how many of them. */
  function spread(x: Same): string {
    const all = new Set(x.parts.map((p) => outside(p, by)));
    return all.size > 1 ? t("ledger.row.places", { n: all.size }) : x.parts.length > 1 ? [...all][0] : whereSaid(x.first, by);
  }
  const undo = (rev: number) => void changeCargo({ action: "undo", rev });

  function show(to: { where?: string; kind?: string; past?: typeof past }) {
    if (past !== "bought" || to.past !== "bought") way = "";
    where = to.where ?? "";
    kind = to.kind ?? "";
    past = to.past ?? "";
    sel = null;
    ticking = false;
    if (past || (kind && !placed(kind))) many = null;
    if (!many || single) moving = false;
    mostGone = STEP;
  }
  /** Where always works: a kind that's in no place, or a page of the past, makes way. */
  const toWhere = (key: string) => show({ where: key, kind: past || (key && !placed(kind)) ? "" : kind });
  const toKind = (id: string) => show({ where: past ? "" : where, kind: id, past });
  function toPast(id: string) {
    if (id !== past) show({ past: id as typeof past });
    else if (!aside) show({}); // a button there, pressed again
  }
  function openThing(id: string) {
    show({});
    q = "";
    moving = false;
    sel = { is: "thing", key: id };
  }
  function openPrint(b: Learned) {
    show({ kind: BLUEPRINTS });
    q = "";
    const low = b.name.toLowerCase();
    sel = { is: "print", key: b.print ?? `?${bps?.unsure.find((u) => u.name.toLowerCase() === low)?.name ?? b.name}` };
  }
  function openPurchase(id: string) {
    show({ past: "bought" });
    q = "";
    sel = { is: "buy", key: id };
  }
  const finds = $derived(bought ? t("ledger.search.received") : gone ? t("ledger.search.gone") : prints ? t("ledger.search.blueprint") : stands ? t("ledger.search.faction") : at || kind ? t("ledger.search.here") : t("ledger.search.anything"));
  const about = (x: Where) => (x.ship ? [x.ship.name !== x.ship.what ? x.ship.what : "", x.ship.place ?? "", scuIn(x.things) ? amount({ unit: "SCU" }, scuIn(x.things)) : ""] : [nearSaid(x.ring)]).filter(Boolean).join(" · ");
  /** What the list is of: what left your hands, one ship or place, a kind, or everything. */
  const heading = $derived(gone ? goneName : at ? at.name : kindCalled || t("ledger.everything"));
  const beside = $derived((gone || at) && kind ? kindCalled : at ? about(at) : "");
  /** Why the list is empty: one whole sentence for each case, with where the page looks. */
  const none = $derived.by(() => {
    if (searching || (gone && kind)) {
      if (!at || at.kind === "unsaid") return t("ledger.none.like");
      return at.ship ? t("ledger.none.like_in", { name: at.name }) : onMe(at.place) ? t("ledger.none.like_me") : t("ledger.none.like_at", { name: at.name });
    }
    if (gone) return s?.gone_past ? t("ledger.none.gone_days", { n: s.days }) : t("ledger.none.gone");
    return kind ? t("ledger.none.kind", { kind }) : whole ? t("ledger.none.yet") : t("ledger.none.in");
  });

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const panel = $derived(picks && (single || moving) ? moving : !tracks && (sel?.is === "thing" ? !!same : !!sel));
  const listShown = $derived(!(single && panel));

  // A phone shows one or the other.
  let root = $state<HTMLElement | null>(null);
  leftOff({
    open: () => (single && panel ? (picks ? "many" : sel?.is === "thing" ? same!.key : sel!.key) : null),
    row: (key) => (key === "many" ? root?.querySelector(".item.tick.on") : null) ?? root?.querySelector(`[data-row="${CSS.escape(key)}"]`) ?? root?.querySelector(`[data-ids~="${CSS.escape(key)}"]`),
  });
</script>

<svelte:window {onkeydown} />

{#snippet allOrNone(on: ReadonlySet<string>)}
  <button type="button" class="set-btn small" disabled={ticked(allNow, on) === "all" || !allNow.length} title={t("ledger.many.group.title")} onclick={() => put(allNow, true)}>{t("ledger.many.all")}</button>
  <button type="button" class="set-btn small" disabled={!on.size} onclick={() => (many = new Set())}>{t("ledger.many.clear")}</button>
{/snippet}
{#snippet cells(x: Same, there: boolean)}
  {@const it = x.first}
  <Mark thing={it} known={known[it.id]} />
  <span class="what">
    <span class="name">{nameSaid(called(x), categorySaid(known[it.id]?.section ?? "", known[it.id]?.category ?? ""), known[it.id]?.twin)}</span>
    <span class="sub">{[it.kind === "inert" ? "" : isCommodity(it) ? kindSaid(it) : (known[it.id]?.category ?? kindSaid(it)), it.quality !== null ? t("ledger.row.quality", { q: qualityLabel(it.quality) }) : "", !gone && x.parts.every(isFitted) ? t("ledger.row.fitted") : "", gone && it.t ? age(it.t, now) : ""].filter(Boolean).join(" · ")}</span>
    {#if there}<span class="sub">{spread(x)}</span>{/if}
  </span>
  <span class="cost">
    {#if it.name === null || x.parts.length > 1}<span class="price num">{amount(it, x.n)}</span>{/if}
    {#if gone}<span class="chip">{goneSaid(it.state)}</span>{:else if x.parts.some((p) => p.counted)}<span class="chip waychip listed">{t("ledger.row.listed")}</span>{/if}
  </span>
{/snippet}

{#snippet row(x: Same, there: boolean)}
  {#if picks}
    {@const ids = ofRow(x, by)}
    <TickRow key={x.key} state={ticked(ids, picks)} why={ids.length ? "" : stuck(x.first, by)} ontick={(on) => put(ids, on)}>{@render cells(x, there)}</TickRow>
  {:else}
    <button type="button" class="item pictured" data-row={x.key} data-ids={x.parts.length < 20 ? x.parts.map((p) => p.id).join(" ") : null} class:on={lit(x)} aria-pressed={lit(x)} onclick={() => (sel = picked("thing") === x.key || (lit(x) && x.parts.length === 1) ? null : { is: "thing", key: x.key })}>
      {@render cells(x, there)}
    </button>
  {/if}
{/snippet}

{#snippet unsaid(is: "print" | "faction", name: string, sub: string)}
  <button type="button" class="item" data-row="?{name}" class:on={picked(is) === `?${name}`} aria-pressed={picked(is) === `?${name}`} onclick={() => toggle(is, `?${name}`)}>
    <span class="what"><span class="name">{name}</span><span class="sub">{sub}</span></span><span class="chip">{t("ledger.fold.pick")}</span>
  </button>
{/snippet}

{#snippet rest(to: string, n: number)}
  <div class="more"><button type="button" class="set-btn small" onclick={() => toKind(to)}>{n > FEW ? t("ledger.fold.all", { n: String(n) }) : t("ledger.fold.open", { name: sortName(to) })}</button></div>
{/snippet}

{#snippet boarded()}{#if s?.boarded}<Boarded s={s.boarded} {now} {writes} busy={cargo.busy} onsay={(body) => void changeCargo(body)} onseen={(id) => void boardedSeen(id)} />{/if}{/snippet}

<div class="shop cargo panels" class:single class:page={host.framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{host.socket === "open" ? t("tools.wait.agent") : view.remote ? t("tools.wait.pc") : t("tools.wait.none")}</p>
  {:else if things && !past && !kind && !sel && !all.length && !goneN && !s.gone_past && !bps?.have.some((b) => b.by !== "start") && !bps?.unsure.length && !reps?.tracks.length && !reps?.unsure.length && !(shop && inAll(shop) + learned.length + shop.past + shop.back.length)}
    {@render boarded()}
    <div class="wait">
      <p>{t("ledger.empty", { mining: toolName("mining"), refinery: toolName("refinery"), shopping: toolName("shopping") })}</p>
      {#if writes}<button type="button" class="set-btn" onclick={openAdd}>{t("ledger.add.title")}</button>{/if}
      {#if shop}<button type="button" class="set-btn" onclick={() => toPast("bought")}>{boughtName}</button>{/if}
      {#if bps}<button type="button" class="set-btn" onclick={() => toKind(BLUEPRINTS)}>{sortName(BLUEPRINTS)}</button>{/if}
      {#if reps}<button type="button" class="set-btn" onclick={() => toKind(REPUTATION)}>{sortName(REPUTATION)}</button>{/if}
    </div>
  {:else}
    {#snippet filters()}<Filters {aside} spots={spotRows} where={past ? null : (at?.key ?? "")} {kinds} {kind} past={history} onwhere={toWhere} onkind={toKind} onpast={toPast} />{/snippet}
    {#if listShown}
      <div class="bar">
        {#if !tracks}<input class="set-input search" type="search" placeholder={finds} aria-label={finds} autocomplete="off" spellcheck="false" bind:value={q} />{/if}
        {#if !aside}{@render filters()}{/if}
        <span class="does">
          {#if writes && !(picks && single)}
            {#if !past && !stands && !(prints && ticking)}<button type="button" class="set-btn" aria-label={prints ? t("ledger.add.blueprints") : null} onclick={openAdd}>{prints && !single ? t("ledger.add.blueprints") : t("ledger.add.button")}</button>{/if}
            <button type="button" class="set-btn" disabled={!s.undo || cargo.busy} title={s.undo ? undoSaid(s.undo) : t("ledger.undo.none")} onclick={() => s.undo && undo(s.undo.rev)}>{t("ledger.undo.button")}</button>
          {/if}
          {#if !aside && history.length}
            <span class="does past" role="group" aria-label={t("ledger.past.label")}>
              {#each history as x (x.id)}<button type="button" class="set-btn" class:primary={x.on} aria-pressed={x.on} onclick={() => toPast(x.id)}>{x.label}{#if x.ask}<span class="ask" title={t("ledger.asks.one")}>?</span>{/if}</button>{/each}
            </span>
          {/if}
        </span>
      </div>
    {/if}
    {#if listShown && !prints && !stands && !tracks}
      {@render boarded()}
      {#if shop?.sold_ore}
        {@const ore = shop.sold_ore}
        <OreAsk seen={ore} {now} {writes} busy={cargo.busy} say={t("ledger.detail.open", { tool: toolName("mining") })} onsay={() => pickTool("mining")} onno={() => void changeCargo({ action: "not_sold", id: ore.id }, "mining")} />
      {/if}
      <PickedUp rows={newOnes(purchases)} {now} {writes} busy={cargo.busy} onsay={(body) => void changeCargo(body)} />
      <SoldAsk seen={sales.seen} {now} {writes} {all} auto={shop?.sales === "auto"} busy={cargo.busy} onsay={(body) => void changeCargo(body, sales.asker(String(body.id)))} />
      <SoldAlone sales={shop?.by_itself ?? []} {now} {writes} busy={cargo.busy} onundo={(id) => void changeCargo({ action: "sale_back", id })} onseen={(id) => void salesSeen(id)} />
    {/if}
    <div class="cols panels" class:aside class:open={panel && !single}>
      {#if aside}{@render filters()}{/if}

      {#if listShown && tracks}
        <section class="card panel-frame results" aria-label={t("ledger.tracked.title")}>
          <Tracked s={shop!} boards={s.boarded?.auto} {writes} onclose={() => show({ past: "bought" })} />
        </section>
      {:else if listShown && bought}
        <section class="card panel-frame results" aria-label={boughtName}>
          <Bought s={shop!} rows={have.dated} waiting={have.waiting} prints={learned} sectionOfPrint={(id) => (id ? sections.get(id) : undefined)} more={missing} failed={olderFailed} days={s.days} {by} {q} {way} {kind} called={kindCalled} {now} {writes} {asks} chosen={picked("buy")} onpick={(id) => toggle("buy", id)} onprint={openPrint} onway={(w) => ((way = w), (sel = null))} onkind={toKind} ontracked={() => show({ past: "tracked" })} onagain={() => again++} />
        </section>
      {:else if listShown && stands}
        <section class="card panel-frame results" aria-label={sortName(REPUTATION)}>
          <Reputation s={reps!} all={factions} failed={factionsFailed} {q} {now} chosen={picked("faction")} {writes} onpick={(k) => toggle("faction", k)} onread={(r) => ((rankRead = r), (sel = { is: "faction", key: r.track }))} />
        </section>
      {:else if listShown && prints}
        <section class="card panel-frame results" aria-label={sortName(BLUEPRINTS)}>
          <Blueprints s={bps!} all={every} failed={everyFailed} {q} {now} {writes} lists={asPC()} chosen={picked("print")} bind:ticking onpick={(k) => toggle("print", k)} />
        </section>
      {:else if listShown}
        <section class="card panel-frame results" aria-label={heading}>
          <div class="head">
            <div class="row">
              <h2 class="title">{heading}{#if beside}<span class="muted about">{beside}</span>{/if}</h2>
              {#if gone}
                <HowLong days={s.days} {writes} />
              {:else}
              <span class="does">
              {#if !at}
                <span class="view-tabs small" role="radiogroup" aria-label={t("ledger.group.label")} use:snug>
                  <button type="button" role="radio" class="tap" class:on={tab === "where"} aria-checked={tab === "where"} onclick={() => ((tab = "where"), (sel = null))}>{t("ledger.group.where")}</button>
                  <button type="button" role="radio" class="tap" class:on={tab === "what"} aria-checked={tab === "what"} onclick={() => ((tab = "what"), (sel = null))}>{t("ledger.group.what")}</button>
                </span>
              {/if}
              {#if picks || (writes && !nothing)}<button type="button" class="set-btn small selects" onclick={() => select(!picks)}>{picks ? t("kit.done") : t("ledger.many.select")}</button>{/if}
              </span>
              {/if}
            </div>
            {#if picks && single}<div class="does">{@render allOrNone(picks)}</div>{/if}
            {#if also.length}
              <div class="does">
                {#each also as x (x.id)}<button type="button" class="set-btn small" onclick={() => show({ past: x.id, kind })}>{x.more ? t("ledger.also.more", { page: x.label, n: String(x.n) }) : t("ledger.also.some", { page: x.label, n: String(x.n) })}</button>{/each}
              </div>
            {/if}
          </div>
          <div class="list">
            {#if grouped}
              {#each heads as { x, rows } (x.key)}
                {@const ids = picks ? ofAll(rows, by) : []}
                <h3 class="group">
                  {#if picks && ids.length}<label class="all" title={t("ledger.many.group.title")}><input class="set-check" type="checkbox" aria-label={t("ledger.many.group.label", { name: x.name })} checked={ticked(ids, picks) === "all"} indeterminate={ticked(ids, picks) === "some"} onchange={(e) => put(ids, e.currentTarget.checked)} /></label>{/if}
                  <button type="button" class="link" onclick={() => toWhere(x.key)}>{x.name}</button><span class="note">{about(x)}</span>
                </h3>
                {#each rows as r (r.key)}{@render row(r, false)}{/each}
              {/each}
            {:else if gone}
              {#each left.slice(0, mostGone) as x (x.id)}{@render row({ key: x.id, first: x, n: x.n, parts: [x] }, false)}{:else}<p class="none">{none}</p>{/each}
              {#if left.length > mostGone}<div class="more"><button type="button" class="set-btn" onclick={() => (mostGone += STEP)}>{left.length - mostGone > STEP ? t("ledger.more.show", { n: written(STEP), of: written(left.length - mostGone) }) : t("ledger.more.rest", { n: written(left.length - mostGone) })}</button></div>{/if}
              {#if went.length < goneN}
                <p class="note full" class:late={goneFailed}>
                  {#if goneFailed}{t("ledger.older.failed")}<button type="button" class="set-btn small again" onclick={() => again++}>{t("ledger.again")}</button>
                  {:else if asks}{t("ledger.older.getting")}
                  {:else}{t("ledger.older.on_pc", { n: goneN - went.length })}{/if}
                </p>
              {/if}
              {#if s.gone_past}<p class="note full">{t("ledger.older.gone_past", { n: s.gone_past })}</p>{/if}
            {:else}
              {#if at?.ship && !searching && !kind}{@render row({ key: at.ship.id, first: at.ship, n: 1, parts: [at.ship] }, true)}{/if}
              {#each flat as x (x.key)}{@render row(x, !at)}{/each}
            {/if}
            {#if whole && !picks}
              {#if searching ? inFold(folds.print) : folds.print.of || folds.print.asks.length}
                <Folded label={sortName(BLUEPRINTS)} n={inFold(folds.print)} of={folds.print.of} asks={bps!.unsure.length} {searching} onanswer={() => ((q = ""), toKind(BLUEPRINTS))}>
                  {#if searching}{#each folds.print.asks.slice(0, FEW) as u (u.name)}{@render unsaid("print", u.name, t("ledger.fold.print_ask"))}{/each}{/if}
                  {#each latest(searching ? folds.print.rows : folds.print.rows.filter((b) => b.by !== "start"), FEW) as b (b.id)}
                    <button type="button" class="item pictured" data-row={b.id} class:on={picked("print") === b.id} aria-pressed={picked("print") === b.id} onclick={() => toggle("print", b.id)}>
                      <SectionTile section={b.section} />
                      <span class="what"><span class="name">{nameSaid(b.name, b.category, b.twin)}</span><span class="sub">{b.category}</span></span>
                      <span class="chip">{t("ledger.fold.blueprint")}</span>
                    </button>
                  {/each}
                  {@render rest(BLUEPRINTS, inFold(folds.print))}
                </Folded>
              {/if}
              {#if searching ? inFold(folds.faction) : folds.faction.of || folds.faction.asks.length}
                <Folded label={sortName(REPUTATION)} n={inFold(folds.faction)} of={folds.faction.of} asks={reps!.unsure.length} {searching} onanswer={() => ((q = ""), toKind(REPUTATION))}>
                  {#if searching}{#each folds.faction.asks.slice(0, FEW) as u (u.title)}{@render unsaid("faction", u.title, t("ledger.fold.faction_ask"))}{/each}{/if}
                  {#each folds.faction.rows.slice(0, FEW) as x (x.id)}<FactionRow {x} {now} on={picked("faction") === x.id} onpick={() => toggle("faction", x.id)} />{/each}
                  {@render rest(REPUTATION, inFold(folds.faction))}
                </Folded>
              {/if}
            {/if}
            {#if !past && nothing && !(whole && searching && inFold(folds.print) + inFold(folds.faction))}
              <div class="none">
                <p>{none}</p>
                {#if elsewhere}<button type="button" class="set-btn" onclick={() => show({})}>{t("ledger.none.everywhere", { n: String(elsewhere) })}</button>
                {:else if at && kind && !searching}<button type="button" class="set-btn" onclick={() => toKind("")}>{t("ledger.none.all_kinds")}</button>{/if}
              </div>
            {/if}
          </div>
          {#if picks && !single}<TickBar n={rowsOf(s, picks).length} {moving} onmove={move}>{@render allOrNone(picks)}</TickBar>{/if}
        </section>
      {/if}

      {#if panel}
        {#if picks && moving}
          <section class="card panel-frame detail many" aria-label={t("ledger.many.title", { n: 0 })}>
            <MoveMany {s} picked={picks} shown={inList} ships={holds} {here} back={single} onmoved={moved} onclose={unmove} />
          </section>
        {:else if sel?.is === "buy"}
          <section class="card panel-frame detail" aria-label={t("ledger.picked")}>
            <BoughtDetail p={bill} s={shop!} rows={everyPurchase} {all} {now} back={single} {writes} ships={holds} {here} onthing={openThing} onclose={() => (sel = null)} />
          </section>
        {:else if sel?.is === "faction" && reps}
          <section class="card panel-frame detail" aria-label={t("ledger.pick.faction")}>
            <ReputationDetail of={sel.key} read={rankRead?.track === sel.key ? rankRead : null} onleave={() => (rankRead = null)} s={reps} all={factions} {now} back={single} {writes} onpick={(key) => (sel = { is: "faction", key })} onclose={() => (sel = null)} />
          </section>
        {:else if sel?.is === "print" && bps}
          <section class="card panel-frame detail" aria-label={t("ledger.pick.blueprint")}>
            <BlueprintDetail of={sel.key} s={bps} all={every} {now} prefs={host.prefs} back={single} {writes} {adds} onpick={(key) => (sel = { is: "print", key })} onclose={() => (sel = null)} />
          </section>
        {:else if sel?.is === "add"}
          <section class="card panel-frame detail" aria-label={t("ledger.add.title")}>
            <AddThing ships={holds} models={s.models} first={kind === "ship" || kind === "material" ? kind : "item"} {here} into={addTo} back={single} onadded={changed} onclose={() => (sel = null)} />
          </section>
        {:else if same}
          <section class="card panel-frame detail" aria-label={t("ledger.picked")}>
            <ThingDetail {same} {all} known={known[same.first.id]} {now} prefs={host.prefs} back={single} {writes} ships={holds} {here} bought={everyPurchase.filter((p) => same.parts.some((x) => p.entries.includes(x.id)))} onbought={openPurchase} onchanged={changed} onpick={(x: Thing) => (sel = { is: "thing", key: x.id })} onclose={() => (sel = null)} />
          </section>
        {/if}
      {/if}
    </div>
  {/if}
  {#if s && picks && single && !moving}<TickBar n={rowsOf(s, picks).length} onmove={move} />{/if}
  <!-- One for every view: the first thing added swaps an empty page for the list, and says so. -->
  {#if s && (writes || adds)}<Said tool={speaks} onundo={(rev) => void (speaks === cargo ? undo(rev) : changeShopping({ action: "undo", rev }))} />{/if}
  {#if adds && shopping.naming}<NameList />{/if}
</div>

<style>
  .cargo {
    scroll-margin-top: 72px; /* the top bar stays over the page */
  }
  .does {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .full {
    grid-column: 1 / -1;
    padding: 10px 8px 0;
  }
  .again {
    margin-left: 8px;
  }
  .about {
    margin-left: 10px;
    font-size: 0.78rem;
  }
  .group {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
    margin: 14px 8px 2px;
    font-size: 0.9rem;
  }
  .all {
    align-self: center;
    display: inline-grid;
    place-items: center;
  }
  @media (pointer: coarse) {
    .all {
      min-width: 44px;
      min-height: 44px;
      margin-left: -7px;
    }
  }
  .ask {
    color: var(--warn);
    font-weight: 700;
  }
  .primary .ask {
    color: inherit;
  }
  .link {
    all: unset;
    cursor: pointer;
    overflow-wrap: anywhere;
  }
  .link:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  @media (hover: hover) {
    .link:hover {
      color: var(--accent);
    }
  }
  @media (pointer: coarse) {
    .link {
      min-height: 44px;
      display: inline-flex;
      align-items: center;
    }
  }
  /* There can be hundreds: rows out of sight aren't laid out. */
  .cargo :global(.item) {
    content-visibility: auto;
    contain-intrinsic-size: auto 68px;
  }
</style>
