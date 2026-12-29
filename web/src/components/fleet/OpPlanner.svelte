<script lang="ts">
  import { sayOf, type Said } from "../../lib/actions/said";
  import { onMount, tick, untrack } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { opCalls, type OpAct } from "../../lib/opcalls";
  import { autoRule, fromLocalInput, gameShips, kindName, knownShips, LENGTHS, lengthText, OP_KINDS, planProblems, regionName, REGIONS, slotForHub, toLocalInput } from "../../lib/ops";
  import { WING_COLOURS, type Account, type MemberSummary, type Op, type OpKind, type ShipKind, type Wing, type WingColour } from "../../lib/types";
  import { catalogValues, fits, kindSpec, matchModel, ownersOf, parseKind, type Hangar } from "../../lib/fleetyards";
  import { prepRule } from "../../lib/prep";
  import AutoRulePicker from "./AutoRulePicker.svelte";
  import PrepRulePicker from "./PrepRulePicker.svelte";
  import Dialog from "./Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import WingTag from "./WingTag.svelte";

  // Plan an op, or change one (spec decision 36): when and where, who it's for, who commands
  // it (and their deputy, decision 42), its prep (decision 104: for everyone, a team or a
  // slot), and its teams with their slots: a role, the ship it asks for, how many. Crew slots
  // hang under a ship. The page calls an op's groups teams; the API still calls them wings.
  let {
    op = null,
    ops,
    wings,
    rows,
    me,
    hangar = { on: false },
    onClose,
    onSaved,
    act,
  }: {
    op?: Op | null;
    ops: Op[];
    wings: Wing[];
    rows: MemberSummary[];
    me: Account;
    officerCan?: string[];
    hangar?: Hangar;
    onClose: () => void;
    onSaved: (id: number) => void;
    /** The app's fleet view: saved through this PC (spec decision 84). */
    act?: OpAct;
  } = $props();

  interface WingDraft {
    key: string;
    name: string;
    tag: string;
    colour: WingColour;
    lead: string;
    standing: number | null;
    /** Its places are for the wing's members until then (datetime-local), or "". */
    held: string;
  }
  interface SlotDraft {
    key: string;
    wing: string;
    parent: string;
    role: string;
    ship_kind: ShipKind;
    ship: string;
    count: number;
  }
  interface ObjectiveDraft {
    key: string;
    wing: string;
    text: string;
    /** Ticks itself on (decision 49), "" for by hand, and its value. */
    auto: string;
    value: string;
  }
  interface PrepDraft {
    key: string;
    /** "" for everyone, else a team's key; slot: "" for the whole team, else a slot's key. */
    wing: string;
    slot: string;
    text: string;
    /** Ticks itself on a reading (decision 104), "" for by hand, and its value. */
    auto: string;
    value: string;
  }
  interface Form {
    title: string;
    kind: OpKind;
    starts: string;
    length: number;
    meeting: string;
    region: string;
    commander: string;
    deputy: string;
    reserve: boolean;
    audience: number[];
    everyone: string;
    notes: string;
    wings: WingDraft[];
    slots: SlotDraft[];
    objectives: ObjectiveDraft[];
    prep: PrepDraft[];
  }

  let n = 0;
  const fresh = () => `n${++n}`;
  const nextHour = () => Math.ceil((Date.now() + 3600_000) / 3600_000) * 3600_000;

  function fromOp(o: Op, copy: boolean): Form {
    const key = (id: number) => (copy ? `c${id}` : String(id));
    return {
      title: o.title,
      kind: o.kind,
      starts: toLocalInput(copy ? nextHour() : o.starts_at),
      length: o.length_min,
      meeting: o.meeting ?? "",
      region: o.region ?? "",
      commander: o.commander ?? "",
      deputy: o.deputy ?? "",
      reserve: o.reserve ?? true,
      audience: [...o.audience],
      everyone: o.everyone_at && !copy ? toLocalInput(o.everyone_at) : "",
      notes: o.notes ?? "",
      wings: o.wings.map((w) => ({
        key: key(w.id),
        name: w.name,
        tag: w.tag,
        colour: w.colour,
        lead: w.lead ?? "",
        standing: w.standing,
        held: w.held_until && !copy ? toLocalInput(w.held_until) : "",
      })),
      slots: o.slots.map((s) => ({
        key: key(s.id),
        wing: key(s.wing),
        parent: s.parent !== null ? key(s.parent) : "",
        role: s.role,
        ship_kind: s.ship_kind,
        ship: s.ship ?? "",
        count: s.count,
      })),
      objectives: (o.objectives ?? []).map((x) => ({
        key: key(x.id),
        wing: key(x.wing),
        text: x.text,
        auto: x.auto?.kind ?? "",
        value: x.auto?.value != null ? String(x.auto.value) : "",
      })),
      prep: (o.prep ?? []).map((x) => ({
        key: key(x.id),
        wing: x.wing !== null ? key(x.wing) : "",
        slot: x.slot !== null ? key(x.slot) : "",
        text: x.text,
        auto: x.auto?.kind ?? "",
        value: x.auto?.value != null ? String(x.auto.value) : "",
      })),
    };
  }
  function blank(): Form {
    const w = fresh();
    return {
      title: "",
      kind: "cargo",
      starts: toLocalInput(nextHour()),
      length: 120,
      meeting: "",
      region: "",
      commander: me.id,
      deputy: "",
      reserve: true,
      audience: [],
      everyone: "",
      notes: "",
      // (The first team's name and its slot's role, to type over, in the planner's language.
      // The tag is a code: 2 to 4 capital letters or digits, whatever the language.)
      wings: [{ key: w, name: t("planner.first.team"), tag: "OP", colour: "cyan", lead: "", standing: null, held: "" }],
      slots: [{ key: fresh(), wing: w, parent: "", role: t("role.pilot"), ship_kind: "any", ship: "", count: 4 }],
      objectives: [],
      prep: [],
    };
  }
  let form = $state<Form>(untrack(() => (op ? fromOp(op, false) : blank())));
  let copyFrom = $state("");
  function copy() {
    const src = ops.find((o) => String(o.id) === copyFrom);
    if (src) form = fromOp(src, true);
    copyFrom = "";
  }

  const standing = $derived(wings.filter((w) => w.kind === "standing"));
  const pickups = $derived(wings.filter((w) => w.kind === "pickup"));
  const orgWing = (id: number | null) => (id === null ? undefined : wings.find((w) => w.id === id));
  // Everyone the page knows by name: the roster, wings' members (PC or not), sign-ups, you.
  const people = $derived.by(() => {
    const all = new Map<string, string>([[me.id, me.name]]);
    for (const r of rows) all.set(r.id, r.name);
    for (const w of wings) for (const m of w.members) all.set(m.id, m.name);
    for (const o of ops) for (const s of o.signups) all.set(s.member, s.name);
    return [...all].map(([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name));
  });
  let game = $state<string[]>([]);
  onMount(() => void gameShips().then((s) => (game = s)));
  const ships = $derived(knownShips(rows, ops, game));
  const meetings = $derived(
    [...new Set(rows.map((r) => r.location?.landing ?? r.location?.last_arrived?.destination).filter((x): x is string => !!x))].sort(),
  );

  // -- FleetYards: kinds of ship, and who owns one
  const values = $derived(catalogValues(hangar));
  function setKind(s: SlotDraft, part: "cls" | "size" | "cargo", value: string) {
    const k = parseKind(s.ship);
    if (part === "cargo") k.cargo = value ? Math.max(0, Math.round(Number(value))) || null : null;
    else k[part] = value;
    s.ship = kindSpec(k);
  }
  function owners(s: SlotDraft): string | null {
    if (!hangar.on) return null;
    const models = hangar.models ?? [];
    const o =
      s.ship_kind === "kind"
        ? ownersOf(hangar, (m) => fits(m, s.ship))
        : s.ship_kind === "model" && s.ship
          ? ownersOf(hangar, (m) => matchModel(s.ship, [m]) !== undefined || m === matchModel(s.ship, models))
          : null;
    if (!o) return null;
    return o.people ? t("planner.owners.some", { n: o.people, names: o.names.slice(0, 3).join(", ") }) : t("planner.owners.none");
  }

  // -- teams and slots
  /** Bring a wing (decision 43): its name, tag, colour and lead; its places held for its
   * members until a day before (if that's still ahead); its members invited once posted. */
  function addWing(from: Wing | null = null) {
    const starts = fromLocalInput(form.starts);
    const hold = starts !== null && starts - 86_400_000 > Date.now() ? toLocalInput(starts - 86_400_000) : "";
    form.wings.push({
      key: fresh(),
      name: from?.name ?? "",
      tag: from?.tag ?? "",
      colour: from?.colour ?? WING_COLOURS[form.wings.length % WING_COLOURS.length],
      lead: from?.lead ?? "",
      standing: from?.id ?? null,
      held: from ? hold : "",
    });
    if (from && !form.slots.some((s) => s.wing === form.wings[form.wings.length - 1].key)) {
      addSlot(form.wings[form.wings.length - 1].key);
    }
  }
  let fromStanding = $state("");
  function addStanding() {
    const w = wings.find((x) => String(x.id) === fromStanding);
    if (w) addWing(w);
    fromStanding = "";
  }
  function removeWing(key: string) {
    form.wings = form.wings.filter((w) => w.key !== key);
    form.slots = form.slots.filter((s) => s.wing !== key);
    form.objectives = form.objectives.filter((o) => o.wing !== key);
    form.prep = form.prep.filter((p) => p.wing !== key);
  }
  /** Prep (decision 104): everyone's (wing ""), or a team's, its own after its others. */
  const prepOf = (wing: string) => form.prep.filter((p) => p.wing === wing);
  function addPrep(wing: string) {
    const last = Math.max(-1, ...form.prep.map((p, i) => (p.wing === wing ? i : -1)));
    form.prep.splice(last >= 0 ? last + 1 : form.prep.length, 0, { key: fresh(), wing, slot: "", text: "", auto: "", value: "" });
  }
  const objectivesOf = (wing: string) => form.objectives.filter((o) => o.wing === wing);
  function addObjective(wing: string) {
    const last = Math.max(-1, ...form.objectives.map((o, i) => (o.wing === wing ? i : -1)));
    form.objectives.splice(last >= 0 ? last + 1 : form.objectives.length, 0, { key: fresh(), wing, text: "", auto: "", value: "" });
  }
  function addSlot(wing: string, parent: SlotDraft | null = null) {
    const slot: SlotDraft = {
      key: fresh(),
      wing,
      parent: parent?.key ?? "",
      role: parent ? t("planner.first.crew") : "",
      ship_kind: parent ? "crew" : "any",
      ship: "",
      count: 1,
    };
    // A crew slot goes right after its ship and its other crew.
    const after = parent
      ? Math.max(...form.slots.map((s, i) => (s.key === parent.key || s.parent === parent.key ? i : -1)))
      : form.slots.length - 1;
    form.slots.splice(after + 1, 0, slot);
  }
  function removeSlot(key: string) {
    const gone = new Set(form.slots.filter((s) => s.key === key || s.parent === key).map((s) => s.key));
    form.slots = form.slots.filter((s) => !gone.has(s.key));
    // Its prep stays, for the whole team: the planner removes it if it's no longer wanted.
    for (const p of form.prep) if (gone.has(p.slot)) p.slot = "";
  }
  const slotsOf = (wing: string) => form.slots.filter((s) => s.wing === wing);

  // -- saving
  let error = $state.raw<Said | null>(null);
  let busy = $state(false);
  /** What's missing, by where to say so (shown once you try to save). */
  let checked = $state(false);
  const problems = $derived(checked ? planProblems(form) : new Map<string, string>());
  /** Changed since it opened: closing asks first. */
  const opened = untrack(() => JSON.stringify($state.snapshot(form)));
  let done = $state(false);
  const dirty = $derived(!done && JSON.stringify($state.snapshot(form)) !== opened);
  async function save(post: boolean) {
    checked = true;
    if (planProblems(form).size) {
      error = () => t("planner.fix");
      await tick(); // then show the first one, wherever it is
      document.querySelector(".plan .set-alert")?.scrollIntoView({ block: "center", behavior: "smooth" });
      return;
    }
    const starts = fromLocalInput(form.starts);
    if (starts === null) return;
    const everyone = form.audience.length && form.everyone ? fromLocalInput(form.everyone) : null;
    const body = {
      title: form.title,
      kind: form.kind,
      starts_at: starts,
      length_min: form.length,
      meeting: form.meeting,
      region: form.region || null,
      notes: form.notes,
      commander: form.commander || null,
      deputy: form.deputy && form.deputy !== form.commander ? form.deputy : null,
      reserve: form.reserve,
      audience: form.audience,
      everyone_at: everyone,
      wings: form.wings.map(({ held, ...w }) => ({
        ...w,
        lead: w.lead || null,
        held_until: w.standing !== null && held ? fromLocalInput(held) : null,
      })),
      slots: form.slots.map(slotForHub),
      objectives: form.objectives
        .filter((o) => o.text.trim())
        .map(({ auto, value, ...o }) => ({ ...o, auto: autoRule(auto, value) })),
      prep: form.prep
        .filter((p) => p.text.trim())
        .map(({ auto, value, ...p }) => ({ ...p, wing: p.wing || null, slot: p.slot || null, auto: prepRule(auto, value) })),
      post,
    };
    error = null;
    busy = true;
    try {
      const calls = opCalls(act);
      const saved = op ? await calls.change(op.id, body) : await calls.plan(body);
      done = true;
      onSaved(saved.id);
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title={op ? t("planner.title.change", { op: op.title }) : t("planner.title.new")} wide {onClose} unsaved={() => dirty}>
  {#snippet footer()}
    {#if error}<p class="set-alert foot-error" role="alert">{error()}</p>{/if}
    <span class="grow"></span>
    {#if op}
      <button class="set-btn primary" disabled={busy} onclick={() => save(false)}>{t("kit.save")}</button>
    {:else}
      <button class="set-btn" disabled={busy} onclick={() => save(false)}>{t("planner.save_draft")}</button>
      <button class="set-btn primary" disabled={busy} onclick={() => save(true)}>{t("planner.post")}</button>
    {/if}
  {/snippet}

  <div class="plan set-page">
    {#if !op && ops.length}
      <Group>
        <Row label={t("planner.copy.label")} hint={t("planner.copy.hint")}>
          <select class="set-select" bind:value={copyFrom} onchange={copy} aria-label={t("planner.copy.pick")}>
            <option value="">{t("planner.copy.choose")}</option>
            {#each ops as o (o.id)}<option value={String(o.id)}>{o.title}</option>{/each}
          </select>
        </Row>
      </Group>
    {/if}

    <Group title={t("planner.op.title")}>
      <Row label={t("planner.op.name")} stack>
        <input class="set-input" type="text" bind:value={form.title} maxlength="60" placeholder={t("planner.op.name_example")} aria-label={t("planner.op.name")} />
        {#snippet more()}{#if problems.get("title")}<p class="set-alert">{problems.get("title")}</p>{/if}{/snippet}
      </Row>
      <Row label={t("planner.op.kind")}>
        <select class="set-select" bind:value={form.kind} aria-label={t("planner.op.kind")}>
          {#each OP_KINDS as k (k)}<option value={k}>{kindName(k)}</option>{/each}
        </select>
      </Row>
      <Row label={t("planner.op.starts")} hint={t("planner.op.starts_hint")}>
        <input class="set-input when" type="datetime-local" bind:value={form.starts} aria-label={t("planner.op.starts")} />
        {#snippet more()}{#if problems.get("starts")}<p class="set-alert">{problems.get("starts")}</p>{/if}{/snippet}
      </Row>
      <Row label={t("planner.op.length")}>
        <select class="set-select" bind:value={form.length} aria-label={t("planner.op.length")}>
          {#each LENGTHS as l (l)}<option value={l}>{lengthText(l)}</option>{/each}
        </select>
      </Row>
      <Row label={t("planner.op.meeting")} stack>
        <input class="set-input" type="text" list="op-meetings" bind:value={form.meeting} maxlength="80" placeholder={t("planner.op.meeting_example")} aria-label={t("planner.op.meeting")} />
      </Row>
      <Row label={t("planner.op.region")} stack>
        <Seg label={t("planner.op.region")} fill bind:value={form.region} options={[{ id: "", label: t("planner.op.region_any") }, ...REGIONS.map((r) => ({ id: r, label: regionName(r) }))]} />
      </Row>
    </Group>
    <datalist id="op-meetings">{#each meetings as m (m)}<option value={m}></option>{/each}</datalist>

    <Group title={t("planner.command.title")}>
      <Row label={t("planner.command.commander")}>
        <select class="set-select" bind:value={form.commander} aria-label={t("planner.command.commander")}>
          {#if op?.state !== "live"}<option value="">{t("planner.command.nobody")}</option>{/if}
          {#each people as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
        </select>
      </Row>
      <Row label={t("planner.command.deputy")} hint={t("planner.command.deputy_hint")}>
        <select class="set-select" bind:value={form.deputy} aria-label={t("planner.command.deputy")}>
          <option value="">{t("planner.command.none")}</option>
          {#each people.filter((p) => p.id !== form.commander) as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
        </select>
      </Row>
    </Group>

    <Group
      title={t("planner.sees.title")}
      note={!standing.length ? t("planner.sees.fleet") : form.audience.length ? t("planner.sees.wings") : t("planner.sees.fleet_or")}
    >
      {#each standing as w (w.id)}
        <label class="set-row">
          <span class="set-text"
            ><span class="set-label wingname"><WingTag wing={w} /> {w.name}</span><span class="set-hint"
              >{t("planner.sees.members", { n: w.members.length })}</span
            ></span
          >
          <input
            class="set-switch"
            type="checkbox"
            role="switch"
            checked={form.audience.includes(w.id)}
            onchange={(e) =>
              (form.audience = e.currentTarget.checked ? [...form.audience, w.id] : form.audience.filter((x) => x !== w.id))}
          />
        </label>
      {/each}
      {#if form.audience.length}
        <Row label={t("planner.sees.everyone")} hint={t("planner.sees.everyone_hint")}>
          <input class="set-input when" type="datetime-local" bind:value={form.everyone} aria-label={t("planner.sees.everyone")} />
        </Row>
      {/if}
      <Toggle
        label={t("planner.reserve.label")}
        hint={form.reserve ? t("planner.reserve.on") : t("planner.reserve.off")}
        bind:checked={form.reserve}
      />
    </Group>

    <Group title={t("planner.notes.title")}>
      <Row label={t("planner.notes.label")} stack>
        <textarea class="set-input" bind:value={form.notes} rows="3" maxlength="1000" placeholder={t("planner.notes.example")} aria-label={t("planner.notes.title")}></textarea>
      </Row>
    </Group>

    <section class="set-group">
      <h3 class="set-title">{t("planner.prep.title")}</h3>
      <p class="set-note">{t("planner.prep.note")}</p>
      <div class="set-card">
        <Row label={t("planner.prep.everyone")} hint={t("planner.prep.everyone_hint")} />
        {#each prepOf("") as p, i (p.key)}
          <Row label={t("planner.prep.item", { n: i + 1 })} stack>
            <div class="set-inline">
              <input class="set-input" type="text" bind:value={p.text} maxlength="80" placeholder={t("planner.prep.item_example")} aria-label={t("planner.prep.item_label", { n: i + 1 })} />
              <button class="set-btn icon" onclick={() => (form.prep = form.prep.filter((x) => x.key !== p.key))} aria-label={t("planner.prep.item_remove")} title={t("planner.prep.item_remove")}>×</button>
            </div>
            {#snippet more()}<PrepRulePicker bind:kind={p.auto} bind:value={p.value} label={t("planner.prep.item_answered", { n: i + 1 })} />{/snippet}
          </Row>
        {/each}
        <div class="set-row">
          <div class="set-control left"><button class="set-btn" onclick={() => addPrep("")}>{t("planner.prep.item_add")}</button></div>
        </div>
      </div>
    </section>

    <section class="set-group">
      <h3 class="set-title">{t("planner.teams.title")}</h3>
      <p class="set-note">{t("planner.teams.note")}</p>
      {#each form.wings as w (w.key)}
        {@const from = w.standing !== null ? orgWing(w.standing) : null}
        <div class="set-card team">
          <Row label={t("planner.team.label")} stack>
            <div class="set-inline head">
              <WingTag wing={{ tag: w.tag || "—", colour: w.colour, name: w.name }} />
              <input class="set-input tag" type="text" value={w.tag} oninput={(e) => (w.tag = e.currentTarget.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4))} placeholder={t("planner.team.tag_example")} aria-label={t("planner.team.tag")} />
              <input class="set-input" type="text" bind:value={w.name} maxlength="32" placeholder={t("planner.team.name")} aria-label={t("planner.team.name")} />
            </div>
            {#snippet more()}{#if problems.get(`team:${w.key}`)}<p class="set-alert">{problems.get(`team:${w.key}`)}</p>{/if}{/snippet}
          </Row>
          <Row label={t("planner.team.colour_lead")}>
            <select class="set-select" bind:value={w.colour} aria-label={t("planner.team.colour")}>
              {#each WING_COLOURS as c (c)}<option value={c}>{t(`wingcolor.${c}`)}</option>{/each}
            </select>
            <select class="set-select" bind:value={w.lead} aria-label={t("wings.form.lead")}>
              <option value="">{t("planner.team.no_lead")}</option>
              {#each people as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
            </select>
          </Row>
          {#if w.standing !== null}
            <Row
              label={from ? t("planner.brought.from", { wing: from.name }) : t("planner.brought.from_gone")}
              hint={from ? (op && op.state !== "draft" ? t("planner.brought.on_save") : t("planner.brought.on_post", { n: from.members.length })) : undefined}
            >
              <input class="set-input when" type="datetime-local" bind:value={w.held} aria-label={t("planner.brought.held")} />
            </Row>
          {/if}
          {#each slotsOf(w.key) as s (s.key)}
            <Row label={s.ship_kind === "crew" ? t("planner.slot.crew") : t("planner.slot.label")} hint={owners(s) ?? undefined} stack>
              <div class="set-inline slot" class:crew={s.ship_kind === "crew"}>
                <input class="set-input role" type="text" bind:value={s.role} maxlength="40" placeholder={t("planner.slot.role")} aria-label={t("planner.slot.role")} />
                {#if s.ship_kind === "crew"}
                  <select class="set-select" data-fit="cut" bind:value={s.parent} aria-label={t("planner.slot.crew_on")}>
                    {#each slotsOf(w.key).filter((p) => p.ship_kind === "model" || p.ship_kind === "kind" || p.ship_kind === "any") as p (p.key)}
                      <option value={p.key}>{p.role ? t("planner.slot.on", { role: p.role }) : t("planner.slot.on_a_ship")}</option>
                    {/each}
                  </select>
                {:else}
                  <select class="set-select" bind:value={s.ship_kind} onchange={() => (s.ship = s.ship_kind === "kind" ? "//" : "")} aria-label={t("planner.slot.ship")}>
                    <option value="model">{t("planner.slot.model")}</option>
                    {#if hangar.on}<option value="kind">{t("planner.slot.kind")}</option>{/if}
                    <option value="any">{t("ops.ship.any")}</option>
                    <option value="foot">{t("ops.ship.foot")}</option>
                  </select>
                {/if}
                <input class="set-input count" type="number" min="1" max="20" bind:value={s.count} aria-label={t("planner.slot.count")} title={t("planner.slot.count")} />
                <button class="set-btn icon" onclick={() => removeSlot(s.key)} aria-label={t("planner.slot.remove")} title={t("planner.slot.remove")}>×</button>
              </div>
              {#snippet more()}
                {#if s.ship_kind === "model"}
                  <input class="set-input" type="text" list="op-plan-ships" bind:value={s.ship} maxlength="60" placeholder={t("ops.search_ships")} aria-label={t("planner.slot.which")} />
                {:else if s.ship_kind === "kind"}
                  {@const k = parseKind(s.ship)}
                  <div class="kindpick">
                    <select class="set-select" value={k.cls} onchange={(e) => setKind(s, "cls", e.currentTarget.value)} aria-label={t("planner.kind.type")}>
                      <option value="">{t("planner.kind.any_type")}</option>
                      {#each values.classes as c (c)}<option value={c}>{c.replaceAll("_", " ")}</option>{/each}
                    </select>
                    <select class="set-select" value={k.size} onchange={(e) => setKind(s, "size", e.currentTarget.value)} aria-label={t("planner.kind.size")}>
                      <option value="">{t("planner.kind.any_size")}</option>
                      {#each values.sizes as z (z)}<option value={z}>{z.replaceAll("_", " ")}</option>{/each}
                    </select>
                    <input class="set-input" type="number" min="0" value={k.cargo ?? ""} oninput={(e) => setKind(s, "cargo", e.currentTarget.value)} placeholder={t("planner.kind.cargo")} aria-label={t("planner.kind.cargo_label")} />
                  </div>
                {/if}
                {#if problems.get(`slot:${s.key}`)}<p class="set-alert">{problems.get(`slot:${s.key}`)}</p>{/if}
                {#if s.ship_kind === "model" || s.ship_kind === "kind" || s.ship_kind === "any"}
                  <button class="set-btn add" onclick={() => addSlot(w.key, s)}>{t("planner.slot.add_crew")}</button>
                {/if}
              {/snippet}
            </Row>
          {/each}
          {#each objectivesOf(w.key) as o, i (o.key)}
            <Row label={t("planner.objective.label", { n: i + 1 })} stack>
              <div class="set-inline">
                <input class="set-input" type="text" bind:value={o.text} maxlength="80" placeholder={t("planner.objective.example")} aria-label={t("planner.objective.label", { n: i + 1 })} />
                <button class="set-btn icon" onclick={() => (form.objectives = form.objectives.filter((x) => x.key !== o.key))} aria-label={t("planner.objective.remove")} title={t("planner.objective.remove")}>×</button>
              </div>
              {#snippet more()}<AutoRulePicker bind:kind={o.auto} bind:value={o.value} label={t("planner.objective.auto", { n: i + 1 })} />{/snippet}
            </Row>
          {/each}
          {#each prepOf(w.key) as p, i (p.key)}
            <Row label={t("planner.team_prep.label", { n: i + 1 })} stack>
              <div class="set-inline prep">
                <select class="set-select" bind:value={p.slot} aria-label={t("planner.team_prep.for", { n: i + 1 })}>
                  <option value="">{t("planner.team_prep.team")}</option>
                  {#each slotsOf(w.key).filter((x) => x.role.trim()) as x (x.key)}<option value={x.key}>{t("planner.team_prep.only", { role: x.role.trim().toLowerCase() })}</option>{/each}
                </select>
                <input class="set-input" type="text" bind:value={p.text} maxlength="80" placeholder={t("planner.team_prep.example")} aria-label={t("planner.team_prep.label", { n: i + 1 })} />
                <button class="set-btn icon" onclick={() => (form.prep = form.prep.filter((x) => x.key !== p.key))} aria-label={t("planner.team_prep.remove")} title={t("planner.team_prep.remove")}>×</button>
              </div>
              {#snippet more()}<PrepRulePicker bind:kind={p.auto} bind:value={p.value} label={t("planner.team_prep.answered", { n: i + 1 })} />{/snippet}
            </Row>
          {/each}
          <div class="set-row">
            <div class="set-control left">
              <button class="set-btn" onclick={() => addSlot(w.key)}>{t("planner.add.slot")}</button>
              <button class="set-btn" onclick={() => addObjective(w.key)}>{t("planner.add.objective")}</button>
              <button class="set-btn" onclick={() => addPrep(w.key)}>{t("planner.add.prep")}</button>
            </div>
            <div class="set-control">
              {#if form.wings.length > 1}<button class="set-btn danger" onclick={() => removeWing(w.key)}>{t("planner.team.remove")}</button>{/if}
            </div>
          </div>
        </div>
      {/each}
      <datalist id="op-plan-ships">{#each ships as s (s)}<option value={s}></option>{/each}</datalist>
      <div class="set-card">
        <Row label={t("planner.another.label")} hint={t("planner.another.hint")}>
          <button class="set-btn" onclick={() => addWing()}>{t("ops.add_team")}</button>
          {#if wings.length}
            <select class="set-select" bind:value={fromStanding} onchange={addStanding} aria-label={t("planner.another.bring")}>
              <option value="">{t("planner.another.bring_pick")}</option>
              <optgroup label={t("planner.another.standing")}>
                {#each standing as w (w.id)}<option value={String(w.id)}>{w.tag} · {w.name}</option>{/each}
              </optgroup>
              {#if pickups.length}
                <optgroup label={t("planner.another.pickup")}>
                  {#each pickups as w (w.id)}<option value={String(w.id)}>{w.tag} · {w.name}</option>{/each}
                </optgroup>
              {/if}
            </select>
          {/if}
        </Row>
      </div>
    </section>
  </div>
</Dialog>

<style>
  /* The settings kit (settings.css, docs/THEMES.md): the op's settings as groups of rows,
     then a card per team. */
  .plan {
    max-width: 720px;
    margin: 0 auto;
  }
  .when {
    width: auto;
  }
  textarea.set-input {
    resize: vertical;
    font-family: inherit;
  }
  /* A row of fields under a row's label takes the row's width. */
  .plan :global(.set-control > .set-inline) {
    flex: 1;
    min-width: 0;
  }
  .wingname {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .team {
    margin-bottom: 10px;
  }
  .head .tag {
    flex: 0 0 7ch;
    font-family: var(--mono);
    text-transform: uppercase;
  }
  .head :global(.wingtag),
  .head > :first-child {
    flex: none;
    align-self: center;
  }
  .slot.crew {
    padding-left: 14px;
    border-left: 2px solid var(--line-2);
  }
  .slot .role {
    flex: 1 1 140px;
  }
  .slot .set-select {
    flex: 0 1 150px;
    min-width: 0;
  }
  .slot .count {
    flex: 0 0 7ch;
  }
  /* On a phone the role gets a line of its own, so it isn't cut to a word; its ship (or
     the ship it crews), how many and remove share the next. */
  :global(html.phone) .slot {
    flex-wrap: wrap;
  }
  :global(html.phone) .slot .role {
    flex-basis: 100%;
  }
  :global(html.phone) .slot .set-select {
    flex: 1 1 0;
  }
  /* Who a prep is for gives way to what it is: long words left that no room to type in. */
  .prep .set-input {
    min-width: 110px;
  }
  .set-btn.icon {
    flex: none;
    width: 30px;
    padding-inline: 0;
  }
  .set-btn.add {
    justify-self: start;
    border-style: dashed;
    padding: 3px 10px;
    font-size: 0.76rem;
    color: var(--text-2);
  }
  .kindpick {
    display: grid;
    grid-template-columns: 1fr 1fr 9ch;
    gap: 6px;
  }
  .set-control.left {
    justify-content: flex-start;
  }
  .grow {
    flex: 1;
  }
  .foot-error {
    flex: 1 1 260px;
  }
  @media (max-width: 560px) {
    .kindpick {
      grid-template-columns: 1fr 1fr;
    }
  }
</style>
