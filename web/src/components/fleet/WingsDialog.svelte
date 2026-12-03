<script lang="ts">
  import { webUrl } from "../../lib/safe";
  import { untrack } from "svelte";
  import { api } from "../../lib/api";
  import { appWindow } from "../../lib/appwin.svelte";
  import { WING_COLOURS, type Account, type MemberSummary, type Wing, type WingColour } from "../../lib/types";
  import Dialog from "./Dialog.svelte";
  import WingTag from "./WingTag.svelte";

  // Wings (spec decisions 32, 33): everyone sees them, asks to join and picks which of theirs
  // they fly with; a wing's lead runs it; admins, and officers if allowed, start and close
  // standing wings. Pick-up wings are for one night: anyone joins, whoever the admins allow
  // starts one, and it closes when everyone leaves or has been offline 2 hours.
  let {
    me,
    officerCan = [],
    pickupStarters = "members",
    wings,
    rows,
    myWing,
    open = null,
    act,
    onHub,
    inline = false,
    onClose,
  }: {
    me: Account;
    /** What officers may do here (/api/mode). */
    officerCan?: string[];
    /** Who may start pick-up wings: admins, officers (and admins) or members (anyone). */
    pickupStarters?: string;
    wings: Wing[];
    /** The roster: who's online, and who can be added. */
    rows: MemberSummary[];
    myWing: number | null;
    /** Open on this wing. */
    open?: number | null;
    /** The cockpit page: your own wings only (join, leave, fly with), through this PC's key;
     * starting and managing wings stays on the hub's page. */
    act?: (action: "join" | "leave" | "fly", wing: number) => Promise<unknown>;
    /** Open the hub's page (to manage wings). */
    onHub?: () => void;
    /** On the Fleet settings page: a section, not a pop-up. */
    inline?: boolean;
    onClose: () => void;
  } = $props();

  const selfOnly = untrack(() => !!act);
  const can = (what: string) =>
    !selfOnly && (me.role === "admin" || (me.role === "officer" && officerCan.includes(what)));
  const canStart = $derived(can("wings"));
  const managesMembers = (w: Wing) => !selfOnly && (w.lead === me.id || can("wing_members"));
  const canEdit = (w: Wing) => !selfOnly && (w.lead === me.id || canStart);
  const canClose = (w: Wing) => !selfOnly && (canStart || (w.kind === "pickup" && w.lead === me.id));
  const inWing = (w: Wing, id = me.id) => w.members.some((m) => m.id === id);
  const asked = (w: Wing, id = me.id) => w.asked.some((m) => m.id === id);
  const canStartPickup = $derived(
    !selfOnly &&
      (pickupStarters === "members" || me.role === "admin" || (pickupStarters === "officers" && me.role === "officer")),
  );
  const standing = $derived(wings.filter((w) => w.kind !== "pickup"));
  const pickups = $derived(wings.filter((w) => w.kind === "pickup"));
  const leadsPickup = $derived(pickups.some((w) => w.lead === me.id));

  let selected = $state<number | "new" | "pickup" | null>(untrack(() => open ?? myWing ?? wings[0]?.id ?? null));
  // Opened before the wings arrived (a link with ?wings): your wing, once they're here.
  $effect(() => {
    if (selected === null && wings.length) selected = untrack(() => myWing ?? wings[0].id);
  });
  const wing = $derived(typeof selected === "number" ? wings.find((w) => w.id === selected) : undefined);
  const mineCount = $derived(wings.filter((w) => inWing(w)).length);
  const byId = $derived(new Map(rows.map((r) => [r.id, r])));
  const nameOf = (id: string | null) => (id ? (byId.get(id)?.name ?? wings.flatMap((w) => w.members).find((m) => m.id === id)?.name) : null);

  let error = $state("");
  let busy = $state(false);
  async function run(fn: () => Promise<unknown>) {
    error = "";
    busy = true;
    try {
      await fn();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }

  // -- the form: a new wing, or changing one
  interface Form {
    name: string;
    tag: string;
    colour: WingColour;
    description: string;
    voice: string;
    lead: string;
  }
  const blank = (): Form => ({
    name: "",
    tag: "",
    colour: WING_COLOURS[wings.length % WING_COLOURS.length],
    description: "",
    voice: "",
    lead: me.id,
  });
  let form = $state<Form>(untrack(blank));
  let editing = $state(false);
  $effect(() => {
    selected; // a different wing: start from what it has
    untrack(() => {
      editing = false;
      error = "";
      form = wing
        ? {
            name: wing.name,
            tag: wing.tag,
            colour: wing.colour,
            description: wing.description ?? "",
            voice: wing.voice ?? "",
            lead: wing.lead ?? "",
          }
        : blank();
    });
  });

  async function create() {
    const body =
      selected === "pickup"
        ? { kind: "pickup", name: form.name, tag: form.tag, colour: form.colour, description: form.description, voice: form.voice }
        : { ...form, kind: "standing", lead: form.lead || null };
    await run(async () => {
      const made = await api<Wing>("POST", "/api/wings", body);
      selected = made.id;
    });
  }
  async function save(w: Wing) {
    const body: Record<string, unknown> = {
      name: form.name,
      tag: form.tag,
      colour: form.colour,
      description: form.description,
      voice: form.voice,
    };
    // Managers pick any lead; a pick-up wing's lead can hand it to someone in it.
    if (canStart || (w.kind === "pickup" && w.lead === me.id)) body.lead = form.lead || null;
    await run(async () => {
      await api("PATCH", `/api/wings/${w.id}`, body);
      editing = false;
    });
  }
  async function close(w: Wing) {
    if (!confirm(`Close ${w.name}? Its members stay in the fleet; the wing is gone.`)) return;
    editing = false;
    await run(async () => {
      await api("DELETE", `/api/wings/${w.id}`);
      selected = wings.find((x) => x.id !== w.id)?.id ?? null;
    });
  }

  // -- people
  let adding = $state("");
  const addable = $derived(
    wing ? rows.filter((r) => !inWing(wing, r.id)).sort((a, b) => a.name.localeCompare(b.name)) : [],
  );
  // Yourself, from the cockpit page: through the PC (act); everything else on the hub's page.
  const put = (w: Wing, id: string) =>
    run(() => (act && id === me.id ? act("join", w.id) : api("PUT", `/api/wings/${w.id}/members/${id}`)));
  const drop = (w: Wing, id: string) =>
    run(() => (act && id === me.id ? act("leave", w.id) : api("DELETE", `/api/wings/${w.id}/members/${id}`)));
  async function add(w: Wing) {
    if (!adding) return;
    await put(w, adding);
    adding = "";
  }
  async function leave(w: Wing) {
    if (w.kind === "pickup") {
      // The lead passes to whoever joined next; the last one out closes it.
      if (w.members.length === 1 && !confirm(`You're the last in ${w.name}: leaving closes it.`)) return;
    } else if (w.lead === me.id && !confirm(`You lead ${w.name}. Leave it without a lead?`)) return;
    await drop(w, me.id);
  }
  // In the Windows app, links open in your browser (where Discord is), not in the app.
  function voice(e: MouseEvent, url: string) {
    const app = appWindow.api?.open_external;
    if (!app) return;
    e.preventDefault();
    void app(url);
  }
  const flyWith = (w: Wing) => run(() => (act ? act("fly", w.id) : api("PUT", "/api/me/wing", { wing: w.id })));

  function presence(id: string): string {
    const r = byId.get(id);
    if (!r) return "no PC linked";
    return r.presence === "offline" ? "offline" : r.presence === "idle" ? "agent on" : r.presence === "stale" ? "connection lost" : "in game";
  }
</script>

<Dialog title="Wings" wide {inline} {onClose}>
  <div class="wings">
    <nav aria-label="Wings">
      <h3>Standing</h3>
      <div class="list">
        {#each standing as w (w.id)}
          {@render pick(w)}
        {:else}
          <p>None yet.{canStart ? "" : " Admins start them."}</p>
        {/each}
      </div>
      {#if canStart}
        <button class="btn new" class:on={selected === "new"} onclick={() => (selected = "new")}>+ New standing wing</button>
      {/if}
      <h3 class="apart-h">Pick-up · tonight</h3>
      <div class="list">
        {#each pickups as w (w.id)}
          {@render pick(w)}
        {:else}
          <p>None right now.</p>
        {/each}
      </div>
      {#if canStartPickup && !leadsPickup}
        <button class="btn new" class:on={selected === "pickup"} onclick={() => (selected = "pickup")}>+ Start a pick-up wing</button>
      {/if}
      {#if selfOnly && onHub}
        <p class="hubnote">
          Starting, changing and managing wings is in your fleet's settings.
          <button class="link" onclick={onHub}>Open them</button>
        </p>
      {/if}
    </nav>

    <div class="detail">
      {#if selected === "pickup"}
        <section>
          <h3>Start a pick-up wing</h3>
          <p>
            For tonight: you lead it and anyone in the fleet can join. It closes when everyone leaves, or after 2 hours with
            everyone offline.
          </p>
          {@render fields(null)}
          <div class="row actions">
            <button class="btn primary" disabled={busy || !form.name.trim() || !form.tag.trim()} onclick={create}>Start and join</button>
          </div>
        </section>
      {:else if selected === "new"}
        <section>
          <h3>New standing wing</h3>
          <p>A squadron that stays: its members fly together and see each other first on the fleet page.</p>
          {@render fields(rows)}
          <div class="row actions">
            <button class="btn primary" disabled={busy || !form.name.trim() || !form.tag.trim()} onclick={create}>Start the wing</button>
          </div>
        </section>
      {:else if wing}
        <section>
          <div class="title">
            <WingTag {wing} title={false} />
            <b class="display">{wing.name}</b>
            <small
              >{wing.kind === "pickup" ? "pick-up · tonight" : "standing"} · lead {nameOf(wing.lead) ?? "none"}{wing.ops_30d
                ? ` · ${wing.ops_30d} op${wing.ops_30d === 1 ? "" : "s"} in 30 days`
                : ""}</small
            >
          </div>
          {#if wing.description}<p class="desc">{wing.description}</p>{/if}
          <div class="row">
            {#if webUrl(wing.voice)}
              <a class="btn" href={webUrl(wing.voice)} target="_blank" rel="noopener noreferrer" onclick={(e) => voice(e, webUrl(wing!.voice)!)}
                >Voice channel</a
              >
            {/if}
            {#if inWing(wing)}
              {#if mineCount > 1 && wing.id !== myWing}
                <button class="btn primary" disabled={busy} onclick={() => flyWith(wing!)}>Fly with this wing</button>
              {:else if mineCount > 1}
                <span class="ok">You fly with this wing</span>
              {/if}
              <button class="btn" disabled={busy} onclick={() => leave(wing!)}>Leave</button>
            {:else if asked(wing)}
              <span class="ok">You asked to join</span>
              <button class="btn" disabled={busy} onclick={() => drop(wing!, me.id)}>Take it back</button>
            {:else if managesMembers(wing) || wing.kind === "pickup"}
              <button class="btn primary" disabled={busy} onclick={() => put(wing!, me.id)}>Join</button>
            {:else}
              <button class="btn primary" disabled={busy} onclick={() => put(wing!, me.id)}>Ask to join</button>
            {/if}
            {#if canEdit(wing) && !editing}
              <button class="btn" onclick={() => (editing = true)}>Change</button>
            {:else if canClose(wing) && !editing}
              <button class="btn danger" disabled={busy} onclick={() => close(wing!)}>Close</button>
            {/if}
          </div>
        </section>

        {#if editing}
          <section>
            <h3>Change {wing.name}</h3>
            {@render fields(canStart ? rows : wing.kind === "pickup" && wing.lead === me.id ? wing.members : null)}
            <div class="row actions">
              <button class="btn primary" disabled={busy} onclick={() => save(wing!)}>Save</button>
              <button class="btn" onclick={() => (editing = false)}>Cancel</button>
              {#if canClose(wing)}<button class="btn danger apart" disabled={busy} onclick={() => close(wing!)}>Close the wing</button>{/if}
            </div>
          </section>
        {/if}

        {#if managesMembers(wing) && wing.asked.length}
          <section>
            <h3>Asked to join</h3>
            <div class="list">
              {#each wing.asked as m (m.id)}
                <div class="item">
                  <span class="grow"><b>{m.name}</b> <small>· {presence(m.id)}</small></span>
                  <button class="btn primary" disabled={busy} onclick={() => put(wing!, m.id)}>Let in</button>
                  <button class="btn" disabled={busy} onclick={() => drop(wing!, m.id)}>Decline</button>
                </div>
              {/each}
            </div>
          </section>
        {/if}

        <section>
          <h3>Members · {wing.members.length}</h3>
          <div class="list">
            {#each wing.members as m (m.id)}
              <div class="item" class:off={presence(m.id) !== "in game" && presence(m.id) !== "agent on"}>
                <span class="grow"
                  ><b>{m.name}</b>{#if m.id === wing.lead}<span class="lead">LEAD</span>{/if}
                  <small>· {presence(m.id)}</small></span
                >
                {#if managesMembers(wing) && m.id !== me.id}
                  <button class="btn danger" disabled={busy} onclick={() => drop(wing!, m.id)}>Remove</button>
                {/if}
              </div>
            {:else}
              <p>Nobody yet.</p>
            {/each}
          </div>
          {#if managesMembers(wing) && addable.length}
            <div class="row add">
              <select bind:value={adding} aria-label="Who to add">
                <option value="">Add someone…</option>
                {#each addable as r (r.id)}<option value={r.id}>{r.name}</option>{/each}
              </select>
              <button class="btn" disabled={busy || !adding} onclick={() => add(wing!)}>Add</button>
            </div>
          {/if}
        </section>
      {:else}
        <p>{wings.length ? "Pick a wing." : canStart ? "No wings yet: start the first." : "No wings yet. Admins start them."}</p>
      {/if}
      {#if error}<p class="error">{error}</p>{/if}
    </div>
  </div>
</Dialog>

{#snippet pick(w: Wing)}
  <button class="pick" class:on={selected === w.id} onclick={() => (selected = w.id)}>
    <WingTag wing={w} title={false} />
    <b>{w.name}</b>
    {#if w.id === myWing}<small class="you">your wing</small>{/if}
    {#if managesMembers(w) && w.asked.length}<span class="count" title="Asked to join">{w.asked.length}</span>{/if}
    <span class="n">{w.members.length}</span>
  </button>
{/snippet}

<!-- leadFrom: who can be picked as lead; null: no lead field -->
{#snippet fields(leadFrom: { id: string; name: string }[] | null)}
  <div class="fields">
    <span>Name</span>
    <input type="text" bind:value={form.name} maxlength="32" placeholder="Blackjack" />
    <span>Tag</span>
    <input
      type="text"
      class="tag"
      value={form.tag}
      oninput={(e) => (form.tag = e.currentTarget.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4))}
      placeholder="BLK"
      aria-label="Tag, 2 to 4 letters or digits"
    />
    <span>Colour</span>
    <div class="colours" role="radiogroup" aria-label="Colour">
      {#each WING_COLOURS as c (c)}
        <button
          class="swatch"
          class:on={form.colour === c}
          style:--w="var(--wing-{c})"
          role="radio"
          aria-checked={form.colour === c}
          aria-label={c}
          onclick={() => (form.colour = c)}
        ></button>
      {/each}
      {#if form.tag}<WingTag wing={{ tag: form.tag, colour: form.colour, name: form.name }} />{/if}
    </div>
    <span>About</span>
    <input type="text" bind:value={form.description} maxlength="200" placeholder="Light fighters. Escort for cargo nights." />
    <span>Voice</span>
    <input type="text" bind:value={form.voice} placeholder="https://discord.com/channels/…" aria-label="Voice channel link" />
    {#if leadFrom}
      <span>Lead</span>
      <select bind:value={form.lead}>
        {#if leadFrom === rows}<option value="">Nobody</option>{/if}
        {#each [...leadFrom].sort((a, b) => a.name.localeCompare(b.name)) as r (r.id)}<option value={r.id}>{r.name}</option>{/each}
      </select>
    {/if}
  </div>
{/snippet}

<style>
  .wings {
    display: grid;
    grid-template-columns: 230px minmax(0, 1fr);
    gap: 16px;
    min-height: 360px;
  }
  nav {
    display: grid;
    align-content: start;
    gap: 8px;
  }
  .pick {
    display: flex;
    align-items: center;
    gap: 7px;
    width: 100%;
    padding: 7px 9px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    font-size: 0.86rem;
    text-align: left;
    cursor: pointer;
  }
  .pick b {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pick.on,
  .new.on {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 9%, var(--bg-2));
  }
  .pick .n {
    font-family: var(--mono);
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .new {
    justify-self: start;
  }
  /* (doubled: wins over the dialog's own margin for headings) */
  .apart-h.apart-h {
    margin-top: 14px;
  }
  .hubnote {
    margin-top: 10px;
    font-size: 0.78rem;
  }
  .link {
    border: 0;
    background: none;
    padding: 0;
    color: var(--accent);
    font: inherit;
    cursor: pointer;
    text-decoration: underline;
  }
  .you,
  .ok {
    color: var(--accent);
    font-size: 0.76rem;
  }
  .count {
    padding: 0 5px;
    border-radius: var(--radius-chip);
    background: var(--accent);
    color: var(--bg);
    font-size: 0.68rem;
    font-weight: 800;
  }
  .title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }
  .title b {
    font-size: 1.15rem;
  }
  .title small {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .desc {
    margin-bottom: 8px;
  }
  a.btn {
    color: inherit;
    text-decoration: none;
  }
  .lead {
    margin-left: 6px;
    padding: 0 3px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-chip);
    color: var(--accent);
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    vertical-align: 1px;
  }
  .item.off b {
    color: var(--text-3);
  }
  .add {
    margin-top: 6px;
  }
  .actions {
    margin-top: 10px;
  }
  .apart {
    margin-left: auto;
  }
  .fields {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: 6px 10px;
    align-items: center;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .fields .tag {
    width: 7ch;
    font-family: var(--mono);
    text-transform: uppercase;
  }
  .colours {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .swatch {
    width: 22px;
    height: 22px;
    border: 2px solid transparent;
    border-radius: var(--radius-sm);
    background: var(--w);
    cursor: pointer;
  }
  .swatch.on {
    border-color: var(--text);
    box-shadow: 0 0 0 2px var(--bg);
  }
  @container page (max-width: 760px) {
    .wings {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
