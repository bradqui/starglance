<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { api } from "../../lib/api";
  import { AUTO_KINDS, fromLocalInput, gameShips, knownShips, LENGTHS, lengthText, OP_KINDS, REGIONS, toLocalInput } from "../../lib/ops";
  import { WING_COLOURS, type Account, type MemberSummary, type Op, type OpKind, type ShipKind, type Wing, type WingColour } from "../../lib/types";
  import { catalogValues, fits, kindSpec, matchModel, ownersOf, parseKind, type Hangar } from "../../lib/fleetyards";
  import Dialog from "./Dialog.svelte";
  import WingTag from "./WingTag.svelte";

  // Plan an op, or change one (spec decision 36): when and where, who it's for, who commands
  // it (and their deputy, decision 42), and its teams with their slots: a role, the ship it
  // asks for, how many. Crew slots hang under a ship. The page calls an op's groups teams;
  // the API still calls them wings.
  let {
    op = null,
    ops,
    wings,
    rows,
    me,
    hangar = { on: false },
    onClose,
    onSaved,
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
      wings: [{ key: w, name: "Main", tag: "OP", colour: "cyan", lead: "", standing: null, held: "" }],
      slots: [{ key: fresh(), wing: w, parent: "", role: "Pilot", ship_kind: "any", ship: "", count: 4 }],
      objectives: [],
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
    return o.people ? `${o.people} own${o.people === 1 ? "s" : ""} one: ${o.names.slice(0, 3).join(", ")}` : "nobody owns one";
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
      role: parent ? "Turret gunner" : "",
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
    form.slots = form.slots.filter((s) => s.key !== key && s.parent !== key);
  }
  const slotsOf = (wing: string) => form.slots.filter((s) => s.wing === wing);

  // -- saving
  let error = $state("");
  let busy = $state(false);
  async function save(post: boolean) {
    const starts = fromLocalInput(form.starts);
    if (starts === null) {
      error = "Pick when it starts.";
      return;
    }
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
      slots: form.slots.map((s) => ({
        ...s,
        parent: s.ship_kind === "crew" ? s.parent || null : null,
        ship: s.ship_kind === "model" ? s.ship : null,
        count: Number(s.count),
      })),
      objectives: form.objectives
        .filter((o) => o.text.trim())
        .map(({ auto, value, ...o }) => {
          const k = AUTO_KINDS.find((x) => x.kind === auto);
          if (!k) return { ...o, auto: null };
          const v = k.value === "text" ? value.trim() || null : k.value ? Number(value) || (k.value === "percent" ? 50 : 1) : undefined;
          return { ...o, auto: { kind: k.kind, value: v } };
        }),
      post,
    };
    error = "";
    busy = true;
    try {
      const saved = op ? await api<Op>("PUT", `/api/ops/${op.id}`, body) : await api<Op>("POST", "/api/ops", body);
      onSaved(saved.id);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title={op ? `Change ${op.title}` : "Plan an op"} wide {onClose}>
  <div class="planner">
    <section class="fields">
      <label>Title<input type="text" bind:value={form.title} maxlength="60" placeholder="Cargo night" /></label>
      <div class="lbl">Kind</div>
      <div class="kinds" role="radiogroup" aria-label="Kind">
        {#each OP_KINDS as k (k)}
          <button role="radio" aria-checked={form.kind === k} class:on={form.kind === k} onclick={() => (form.kind = k)}>{k}</button>
        {/each}
      </div>
      <div class="two">
        <label>Starts<input type="datetime-local" bind:value={form.starts} /></label>
        <label
          >Length<select bind:value={form.length}>
            {#each LENGTHS as l (l)}<option value={l}>{lengthText(l)}</option>{/each}
          </select></label
        >
      </div>
      <small class="hint">Your time. Everyone sees it in their own.</small>
      <label
        >Meeting point<input type="text" list="op-meetings" bind:value={form.meeting} maxlength="80" placeholder="Seraphim Station" /></label
      >
      <datalist id="op-meetings">{#each meetings as m (m)}<option value={m}></option>{/each}</datalist>
      <div class="two">
        <label
          >Server region<select bind:value={form.region}>
            <option value="">Any</option>
            {#each REGIONS as r (r)}<option value={r}>{r}</option>{/each}
          </select></label
        >
        <label
          >Commander<select bind:value={form.commander}>
            {#if op?.state !== "live"}<option value="">Nobody yet</option>{/if}
            {#each people as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
          </select></label
        >
      </div>
      <label
        >Deputy<select bind:value={form.deputy}>
          <option value="">None</option>
          {#each people.filter((p) => p.id !== form.commander) as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
        </select></label
      >
      <small class="hint">Can do everything the commander can, and steps in if they drop.</small>
      <div class="lbl">Who sees it</div>
      {#if standing.length}
        <div class="checks">
          {#each standing as w (w.id)}
            <label class="check"
              ><input
                type="checkbox"
                checked={form.audience.includes(w.id)}
                onchange={(e) =>
                  (form.audience = e.currentTarget.checked ? [...form.audience, w.id] : form.audience.filter((x) => x !== w.id))}
              />
              <WingTag wing={w} /> {w.name}</label
            >
          {/each}
        </div>
        {#if form.audience.length}
          <label>Everyone else from (optional)<input type="datetime-local" bind:value={form.everyone} /></label>
          <small class="hint">Empty: only these wings. Set it to give them a head start.</small>
        {:else}
          <small class="hint">Whole fleet. Tick standing wings to show it to them only, or first.</small>
        {/if}
      {:else}
        <small class="hint">Whole fleet.</small>
      {/if}
      <label class="check"
        ><input type="checkbox" bind:checked={form.reserve} /> Reserve</label
      >
      <small class="hint"
        >{form.reserve
          ? "People can sign up without a slot; the commander sends them where they're needed."
          : "Everyone picks a slot to sign up."}</small
      >
      <label>Notes<textarea bind:value={form.notes} rows="4" maxlength="1000" placeholder="Hauling from Seraphim to Area18. Comms on #ops."></textarea></label>
    </section>

    <section class="slots">
      <div class="lbl">Teams and slots</div>
      {#each form.wings as w (w.key)}
        <div class="wing">
          <div class="wrow">
            <WingTag wing={{ tag: w.tag || "—", colour: w.colour, name: w.name }} />
            <input class="tag" type="text" value={w.tag} oninput={(e) => (w.tag = e.currentTarget.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4))} placeholder="TAG" aria-label="Tag" />
            <input class="name" type="text" bind:value={w.name} maxlength="32" placeholder="Team name" aria-label="Team name" />
            <select bind:value={w.colour} aria-label="Colour">
              {#each WING_COLOURS as c (c)}<option value={c}>{c}</option>{/each}
            </select>
            <select bind:value={w.lead} aria-label="Lead">
              <option value="">Lead: nobody yet</option>
              {#each people as p (p.id)}<option value={p.id}>Lead: {p.name}</option>{/each}
            </select>
            <button class="x" onclick={() => removeWing(w.key)} aria-label="Remove the team">×</button>
          </div>
          {#if w.standing !== null}
            {@const from = orgWing(w.standing)}
            <div class="brought">
              <span
                >Brought from <b>{from?.name ?? "a wing"}</b>{#if from}: {op && op.state !== "draft"
                    ? "its members who haven't signed up are invited when you save"
                    : `its ${from.members.length} member${from.members.length === 1 ? " is" : "s are"} invited when the op is posted`}{/if}.</span
              >
              <label class="held"
                >Its members only until<input type="datetime-local" bind:value={w.held} aria-label="Places held for the wing until" /></label
              >
            </div>
          {/if}
          {#each slotsOf(w.key) as s (s.key)}
            <div class="srow" class:crew={s.ship_kind === "crew"}>
              <input type="text" bind:value={s.role} maxlength="40" placeholder="Role" aria-label="Role" />
              {#if s.ship_kind === "crew"}
                <select bind:value={s.parent} aria-label="Crew on">
                  {#each slotsOf(w.key).filter((p) => p.ship_kind === "model" || p.ship_kind === "kind" || p.ship_kind === "any") as p (p.key)}
                    <option value={p.key}>Crew on: {p.role || "a ship"}</option>
                  {/each}
                </select>
              {:else}
                <select bind:value={s.ship_kind} onchange={() => (s.ship = s.ship_kind === "kind" ? "//" : "")} aria-label="Ship">
                  <option value="model">A ship:</option>
                  {#if hangar.on}<option value="kind">A kind of ship:</option>{/if}
                  <option value="any">Any ship</option>
                  <option value="foot">On foot</option>
                </select>
              {/if}
              <input class="count" type="number" min="1" max="20" bind:value={s.count} aria-label="How many" />
              <span class="sbtn">
                {#if s.ship_kind === "model" || s.ship_kind === "kind" || s.ship_kind === "any"}<button class="mini" onclick={() => addSlot(w.key, s)} title="Add crew for this ship">+ crew</button>{/if}
                <button class="x" onclick={() => removeSlot(s.key)} aria-label="Remove the slot">×</button>
              </span>
              {#if s.ship_kind === "model"}
                <input class="line" type="text" list="op-plan-ships" bind:value={s.ship} maxlength="60" placeholder="Search ships" aria-label="Which ship" />
              {:else if s.ship_kind === "kind"}
                {@const k = parseKind(s.ship)}
                <span class="kindpick line">
                  <select value={k.cls} onchange={(e) => setKind(s, "cls", e.currentTarget.value)} aria-label="Type">
                    <option value="">Any type</option>
                    {#each values.classes as c (c)}<option value={c}>{c.replaceAll("_", " ")}</option>{/each}
                  </select>
                  <select value={k.size} onchange={(e) => setKind(s, "size", e.currentTarget.value)} aria-label="Size">
                    <option value="">Any size</option>
                    {#each values.sizes as z (z)}<option value={z}>{z.replaceAll("_", " ")}</option>{/each}
                  </select>
                  <input type="number" min="0" value={k.cargo ?? ""} oninput={(e) => setKind(s, "cargo", e.currentTarget.value)} placeholder="At least … SCU" aria-label="At least this much cargo, SCU" />
                </span>
              {/if}
              {#if owners(s)}<small class="owners">{owners(s)}</small>{/if}
            </div>
          {/each}
          <button class="mini" onclick={() => addSlot(w.key)}>+ Slot</button>
          <div class="objs">
            {#each objectivesOf(w.key) as o, i (o.key)}
              <div class="orow">
                <span class="on">{i + 1}</span>
                <input type="text" bind:value={o.text} maxlength="80" placeholder="Load 96 SCU at Seraphim" aria-label="Objective {i + 1}" />
                <button class="x" onclick={() => (form.objectives = form.objectives.filter((x) => x.key !== o.key))} aria-label="Remove the objective">×</button>
                <span class="auto">
                  <select bind:value={o.auto} aria-label="Objective {i + 1} ticks itself when">
                    <option value="">Ticked by hand</option>
                    {#each AUTO_KINDS as a (a.kind)}<option value={a.kind}>Ticks itself: {a.label.toLowerCase()}</option>{/each}
                  </select>
                  {#if AUTO_KINDS.find((x) => x.kind === o.auto)?.value === "percent"}<input class="num" type="number" min="1" max="100" bind:value={o.value} placeholder="90" aria-label="Fuel, percent" />%{/if}
                  {#if AUTO_KINDS.find((x) => x.kind === o.auto)?.value === "count"}<input class="num" type="number" min="1" max="999" bind:value={o.value} placeholder="2" aria-label="How many kills" />{/if}
                  {#if AUTO_KINDS.find((x) => x.kind === o.auto)?.value === "text"}<input type="text" maxlength="60" bind:value={o.value} placeholder="Its name has… (optional)" aria-label="The contract's name has" />{/if}
                </span>
              </div>
            {/each}
            <button class="mini" onclick={() => addObjective(w.key)}>+ Objective</button>
          </div>
        </div>
      {/each}
      <datalist id="op-plan-ships">{#each ships as s (s)}<option value={s}></option>{/each}</datalist>
      <div class="row">
        <button class="btn" onclick={() => addWing()}>+ Team</button>
        {#if wings.length}
          <select bind:value={fromStanding} onchange={addStanding} aria-label="Bring a wing">
            <option value="">+ Bring a wing…</option>
            <optgroup label="Standing wings">
              {#each standing as w (w.id)}<option value={String(w.id)}>{w.tag} · {w.name}</option>{/each}
            </optgroup>
            {#if pickups.length}
              <optgroup label="Pick-up wings">
                {#each pickups as w (w.id)}<option value={String(w.id)}>{w.tag} · {w.name}</option>{/each}
              </optgroup>
            {/if}
          </select>
        {/if}
      </div>
    </section>
  </div>
  {#if error}<p class="error">{error}</p>{/if}
  <div class="foot">
    {#if !op && ops.length}
      <select bind:value={copyFrom} onchange={copy} aria-label="Copy an earlier op">
        <option value="">Copy an earlier op…</option>
        {#each ops as o (o.id)}<option value={String(o.id)}>{o.title}</option>{/each}
      </select>
    {/if}
    <span class="grow"></span>
    {#if op}
      <button class="btn primary" disabled={busy} onclick={() => save(false)}>Save</button>
    {:else}
      <button class="btn" disabled={busy} onclick={() => save(false)}>Save draft</button>
      <button class="btn primary" disabled={busy} onclick={() => save(true)}>Post op</button>
    {/if}
  </div>
</Dialog>

<style>
  .planner {
    display: grid;
    grid-template-columns: 300px minmax(0, 1fr);
    gap: 18px;
  }
  .fields {
    display: grid;
    align-content: start;
    gap: 6px;
  }
  label {
    display: grid;
    gap: 3px;
    font-size: 0.72rem;
    color: var(--text-3);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-weight: 700;
  }
  label.check {
    display: flex;
    align-items: center;
    gap: 6px;
    text-transform: none;
    letter-spacing: 0;
    font-size: 0.85rem;
    color: var(--text-2);
    font-weight: 400;
  }
  .lbl {
    font-size: 0.72rem;
    color: var(--text-3);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-weight: 700;
  }
  input,
  select,
  textarea {
    padding: 5px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.85rem;
    text-transform: none;
    letter-spacing: 0;
    font-weight: 400;
    min-width: 0;
  }
  textarea {
    resize: vertical;
  }
  .two {
    display: grid;
    grid-template-columns: 1.5fr 1fr;
    gap: 8px;
  }
  .brought {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 10px;
    margin: 2px 0 4px;
    font-size: 0.78rem;
    color: var(--text-2);
  }
  .objs {
    display: grid;
    gap: 4px;
    margin-top: 6px;
    padding-top: 6px;
    border-top: 1px dashed var(--line);
  }
  .orow {
    display: grid;
    grid-template-columns: 18px minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px;
  }
  .orow .auto {
    grid-column: 2 / -1;
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  .orow .auto select {
    font-size: 0.75rem;
    padding: 2px 6px;
  }
  .orow .auto .num {
    width: 4.5em;
    padding: 2px 6px;
  }
  .orow .on {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-3);
    text-align: right;
  }
  .objs > .mini {
    justify-self: start;
  }
  label.held {
    display: flex;
    align-items: center;
    gap: 6px;
    text-transform: none;
    letter-spacing: 0;
    font-weight: 400;
    font-size: 0.78rem;
    color: var(--text-2);
  }
  .hint {
    color: var(--text-3);
    font-size: 0.75rem;
  }
  .kinds {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .kinds button {
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    color: var(--text-2);
    font-family: var(--mono);
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 2px 7px;
    cursor: pointer;
  }
  .kinds button.on {
    border-color: var(--accent);
    color: var(--accent);
  }
  .checks {
    display: grid;
    gap: 3px;
  }
  .slots {
    display: grid;
    align-content: start;
    gap: 8px;
  }
  .wing {
    display: grid;
    gap: 4px;
    padding: 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
  }
  .wrow {
    display: flex;
    gap: 6px;
    align-items: center;
  }
  .wrow .tag {
    width: 6ch;
    font-family: var(--mono);
  }
  .wrow .name {
    flex: 1;
  }
  /* role | ship request | how many | buttons; then the ship (or kind) on a line of its own */
  .srow {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 150px 52px auto;
    gap: 4px 6px;
    align-items: center;
    padding: 4px 0;
    border-top: 1px solid var(--line);
  }
  .srow .line {
    grid-column: 1 / 4;
  }
  .srow.crew {
    padding-left: 18px;
  }
  .count {
    width: 52px;
  }
  .kindpick {
    display: grid;
    grid-template-columns: 1fr 1fr 120px;
    gap: 4px;
  }
  .owners {
    grid-column: 1 / -1;
    color: var(--text-3);
    font-size: 0.74rem;
    margin-top: -2px;
  }
  .sbtn {
    display: flex;
    gap: 4px;
  }
  .mini {
    justify-self: start;
    border: 1px dashed var(--line-2);
    background: none;
    color: var(--text-2);
    border-radius: var(--radius-sm);
    padding: 2px 8px;
    font-size: 0.75rem;
    cursor: pointer;
    white-space: nowrap;
  }
  .x {
    border: 0;
    background: none;
    color: var(--text-3);
    font-size: 1.1rem;
    cursor: pointer;
    padding: 0 4px;
  }
  .row,
  .foot {
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .foot {
    margin-top: 14px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
  }
  .grow {
    flex: 1;
  }
  .error {
    color: var(--bad);
    font-size: 0.85rem;
  }
  @container page (max-width: 900px) {
    .planner {
      grid-template-columns: minmax(0, 1fr);
    }
    .srow {
      grid-template-columns: minmax(0, 1fr) 120px 52px auto;
    }
  }
</style>
