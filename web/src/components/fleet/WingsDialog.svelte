<script lang="ts">
  import { webUrl, wingVar } from "../../lib/safe";
  import { untrack } from "svelte";
  import { api } from "../../lib/api";
  import { appWindow } from "../../lib/appwin.svelte";
  import { WING_COLOURS, type Account, type MemberSummary, type Wing, type WingColour } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Ask from "../settings/Ask.svelte";
  import Row from "../settings/Row.svelte";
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

  /** Where it went wrong, shown there: the wing's own buttons ("wing"), the form ("form"),
   * the asks to join ("asked"), or its members ("members"). */
  type Where = "wing" | "form" | "asked" | "members";
  let errors = $state<Partial<Record<Where, string>>>({});
  let busy = $state(false);
  async function run(where: Where, fn: () => Promise<unknown>) {
    errors = {};
    busy = true;
    try {
      await fn();
    } catch (e) {
      errors[where] = (e as Error).message;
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
      errors = {};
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
    await run("form", async () => {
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
    await run("form", async () => {
      await api("PATCH", `/api/wings/${w.id}`, body);
      editing = false;
    });
  }
  async function close(w: Wing) {
    const where = editing ? "form" : "wing";
    editing = false;
    await run(where, async () => {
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
  const put = (w: Wing, id: string, where: Where = "members") =>
    run(where, () => (act && id === me.id ? act("join", w.id) : api("PUT", `/api/wings/${w.id}/members/${id}`)));
  const drop = (w: Wing, id: string, where: Where = "members") =>
    run(where, () => (act && id === me.id ? act("leave", w.id) : api("DELETE", `/api/wings/${w.id}/members/${id}`)));
  async function add(w: Wing) {
    if (!adding) return;
    await put(w, adding);
    adding = "";
  }
  /** Asked before leaving, when it changes more than you being in it: a pick-up wing's last
   * one out closes it (the lead passes to whoever joined next); a standing wing's lead
   * leaves it without one. */
  function leaveAsk(w: Wing): string | null {
    if (w.kind === "pickup") return w.members.length === 1 ? `You're the last one in ${w.name}, so leaving closes it.` : null;
    return w.lead === me.id ? `You lead ${w.name}. Leave it without a lead?` : null;
  }
  async function leave(w: Wing) {
    await drop(w, me.id, "wing");
  }
  // In the Windows app, links open in your browser (where Discord is), not in the app.
  function voice(e: MouseEvent, url: string) {
    const app = appWindow.api?.open_external;
    if (!app) return;
    e.preventDefault();
    void app(url);
  }
  const flyWith = (w: Wing) => run("wing", () => (act ? act("fly", w.id) : api("PUT", "/api/me/wing", { wing: w.id })));

  const online = (id: string) => ["in game", "agent on"].includes(presence(id));
  function presence(id: string): string {
    const r = byId.get(id);
    if (!r) return "no PC linked";
    return r.presence === "offline" ? "offline" : r.presence === "idle" ? "agent on" : r.presence === "stale" ? "connection lost" : "in game";
  }
</script>

<Dialog title="Wings" wide {inline} {onClose}>
  <div class="wings">
    <nav aria-label="Wings">
      <h3 class="set-title">Standing</h3>
      <div class="picks">
        {#each standing as w (w.id)}
          {@render pick(w)}
        {:else}
          <p class="empty">None yet.{canStart ? "" : " Admins start them."}</p>
        {/each}
      </div>
      {#if canStart}
        <button class="set-btn new" class:on={selected === "new"} onclick={() => (selected = "new")}>+ New standing wing</button>
      {/if}
      <h3 class="set-title apart-h">Pick-up · tonight</h3>
      <div class="picks">
        {#each pickups as w (w.id)}
          {@render pick(w)}
        {:else}
          <p class="empty">None right now.</p>
        {/each}
      </div>
      {#if canStartPickup && !leadsPickup}
        <button class="set-btn new" class:on={selected === "pickup"} onclick={() => (selected = "pickup")}>+ Start a pick-up wing</button>
      {/if}
      {#if selfOnly && onHub}
        <p class="hubnote">
          You can start, change, and manage wings in your fleet's settings.
          <button class="link" onclick={onHub}>Open them</button>
        </p>
      {/if}
    </nav>

    <div class="detail set-page">
      {#if selected === "pickup"}
        <Group
          title="Start a pick-up wing"
          note="This is a wing for tonight. You lead it, and anyone in the fleet can join. It closes when everyone leaves or has been offline for 2 hours."
        >
          {@render fields(null)}
        </Group>
        {@render alert("form")}
        <div class="actions">
          <button class="set-btn primary" disabled={busy || !form.name.trim() || !form.tag.trim()} onclick={create}>Start and join</button>
        </div>
      {:else if selected === "new"}
        <Group title="New standing wing" note="This is a squadron that stays. Its members see each other first on the fleet page.">
          {@render fields(rows)}
        </Group>
        {@render alert("form")}
        <div class="actions">
          <button class="set-btn primary" disabled={busy || !form.name.trim() || !form.tag.trim()} onclick={create}>Start the wing</button>
        </div>
      {:else if wing}
        <div class="head">
          <div class="title">
            <WingTag {wing} title={false} />
            <b class="display">{wing.name}</b>
          </div>
          <span class="meta"
            >{wing.kind === "pickup" ? "Pick-up · tonight" : "Standing"} · lead {nameOf(wing.lead) ?? "none"}{wing.ops_30d
              ? ` · ${wing.ops_30d} op${wing.ops_30d === 1 ? "" : "s"} in 30 days`
              : ""}</span
          >
          {#if wing.description}<p class="desc">{wing.description}</p>{/if}
        </div>

        <Group>
          {#if inWing(wing)}
            <Row
              label="You're in this wing"
              hint={mineCount > 1
                ? wing.id === myWing
                  ? "The fleet page shows you in this one."
                  : "You're in more than one, so choose which one you fly with."
                : undefined}
            >
              {#if mineCount > 1 && wing.id !== myWing}
                <button class="set-btn primary" disabled={busy} onclick={() => flyWith(wing!)}>Fly with this wing</button>
              {/if}
              <Ask class="set-btn" label="Leave" question={leaveAsk(wing)} danger disabled={busy} onyes={() => leave(wing!)} />
              {#snippet more()}{@render alert("wing")}{/snippet}
            </Row>
          {:else if asked(wing)}
            <Row label="You asked to join" hint="Its lead decides who gets in.">
              <button class="set-btn" disabled={busy} onclick={() => drop(wing!, me.id, "wing")}>Take it back</button>
              {#snippet more()}{@render alert("wing")}{/snippet}
            </Row>
          {:else if managesMembers(wing) || wing.kind === "pickup"}
            <Row label="Not in this wing" hint={wing.kind === "pickup" ? "Anyone in the fleet can join." : "You can join right away."}>
              <button class="set-btn primary" disabled={busy} onclick={() => put(wing!, me.id, "wing")}>Join</button>
              {#snippet more()}{@render alert("wing")}{/snippet}
            </Row>
          {:else}
            <Row label="Not in this wing" hint="Its lead decides who gets in.">
              <button class="set-btn primary" disabled={busy} onclick={() => put(wing!, me.id, "wing")}>Ask to join</button>
              {#snippet more()}{@render alert("wing")}{/snippet}
            </Row>
          {/if}
          {#if webUrl(wing.voice)}
            <Row label="Voice channel">
              <a
                class="set-btn"
                href={webUrl(wing.voice)}
                target="_blank"
                rel="noopener noreferrer"
                onclick={(e) => voice(e, webUrl(wing!.voice)!)}>Open</a
              >
            </Row>
          {/if}
          {#if canEdit(wing) && !editing}
            <Row label="Change the wing" hint="Its name, tag, color, description, voice channel, and lead">
              <button class="set-btn" onclick={() => (editing = true)}>Change</button>
            </Row>
          {:else if canClose(wing) && !editing}
            <Row label="Close the wing" hint="Its members stay in the fleet.">
              <Ask class="set-btn danger" label="Close" question="Close {wing.name}? Its members stay in the fleet, but the wing is gone." yes="Close the wing" danger disabled={busy} onyes={() => close(wing!)} />
            </Row>
          {/if}
        </Group>

        {#if editing}
          <Group title="Change {wing.name}">
            {@render fields(canStart ? rows : wing.kind === "pickup" && wing.lead === me.id ? wing.members : null)}
          </Group>
          {@render alert("form")}
          <div class="actions">
            <button class="set-btn primary" disabled={busy} onclick={() => save(wing!)}>Save</button>
            <button class="set-btn" onclick={() => (editing = false)}>Cancel</button>
            {#if canClose(wing)}<Ask class="set-btn danger apart" label="Close the wing" question="Close {wing.name}? Its members stay in the fleet, but the wing is gone." danger disabled={busy} onyes={() => close(wing!)} />{/if}
          </div>
        {/if}

        {#if managesMembers(wing) && wing.asked.length}
          <Group title="Asked to join">
            {#each wing.asked as m (m.id)}
              <Row label={m.name}>
                {#snippet hint()}{@render seen(m.id)}{/snippet}
                <button class="set-btn primary" disabled={busy} onclick={() => put(wing!, m.id, "asked")}>Let in</button>
                <button class="set-btn" disabled={busy} onclick={() => drop(wing!, m.id, "asked")}>Decline</button>
              </Row>
            {/each}
            {#if errors.asked}<div class="set-row stack">{@render alert("asked")}</div>{/if}
          </Group>
        {/if}

        <Group title="Members · {wing.members.length}">
          {#each wing.members as m (m.id)}
            <Row label={m.name}>
              {#snippet hint()}{#if m.id === wing?.lead}<b class="lead">Lead</b>{" · "}{/if}{@render seen(m.id)}{/snippet}
              {#if managesMembers(wing) && m.id !== me.id}
                <button class="set-btn danger" disabled={busy} onclick={() => drop(wing!, m.id)}>Remove</button>
              {/if}
            </Row>
          {:else}
            <Row label="Nobody yet" />
          {/each}
          {#if managesMembers(wing) && addable.length}
            <Row label="Add someone">
              <select class="set-select" bind:value={adding} aria-label="Who to add">
                <option value="">Choose…</option>
                {#each addable as r (r.id)}<option value={r.id}>{r.name}</option>{/each}
              </select>
              <button class="set-btn" disabled={busy || !adding} onclick={() => add(wing!)}>Add</button>
            </Row>
          {/if}
          {#if errors.members}<div class="set-row stack">{@render alert("members")}</div>{/if}
        </Group>
      {:else}
        <p class="empty">{wings.length ? "Pick a wing." : canStart ? "No wings yet: start the first." : "No wings yet. Admins start them."}</p>
      {/if}
    </div>
  </div>
</Dialog>

<!-- What went wrong there, beside it. -->
{#snippet alert(where: Where)}
  {#if errors[where]}<p class="set-alert" role="alert">{errors[where]}</p>{/if}
{/snippet}

{#snippet seen(id: string)}
  <span class="seen"><span class="set-dot" class:ok={online(id)}></span>{presence(id)}</span>
{/snippet}

{#snippet pick(w: Wing)}
  <button class="pick" class:on={selected === w.id} onclick={() => (selected = w.id)}>
    <WingTag wing={w} title={false} />
    <b>{w.name}</b>
    {#if w.id === myWing}<small class="you">your wing</small>{/if}
    {#if managesMembers(w) && w.asked.length}<span class="count" title="Asked to join">{w.asked.length}</span>{/if}
    <span class="n">{w.members.length}</span>
  </button>
{/snippet}

<!-- The wing's own settings, as rows. leadFrom: who can be picked as lead; null: no lead row. -->
{#snippet fields(leadFrom: { id: string; name: string }[] | null)}
  <Row label="Name">
    <input class="set-input field" type="text" bind:value={form.name} maxlength="32" placeholder="Blackjack" aria-label="Name" />
  </Row>
  <Row label="Tag" hint="2 to 4 letters or digits">
    {#if form.tag}<WingTag wing={{ tag: form.tag, colour: form.colour, name: form.name }} />{/if}
    <input
      type="text"
      class="set-input tag"
      value={form.tag}
      oninput={(e) => (form.tag = e.currentTarget.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4))}
      placeholder="BLK"
      aria-label="Tag, 2 to 4 letters or digits"
    />
  </Row>
  <Row label="Color">
    <div class="colours" role="radiogroup" aria-label="Color">
      {#each WING_COLOURS as c (c)}
        <button
          class="swatch"
          class:on={form.colour === c}
          style:--w={wingVar(c)}
          role="radio"
          aria-checked={form.colour === c}
          aria-label={c}
          title={c[0].toUpperCase() + c.slice(1)}
          onclick={() => (form.colour = c)}
        ></button>
      {/each}
    </div>
  </Row>
  <Row label="About" hint="A line about the wing that shows under its name" stack>
    <input class="set-input" type="text" bind:value={form.description} maxlength="200" placeholder="Light fighters. Escort for cargo nights." aria-label="About" />
  </Row>
  <Row label="Voice channel" hint="A link to its channel, which people can open with a button" stack>
    <input class="set-input" type="text" bind:value={form.voice} placeholder="https://discord.com/channels/…" aria-label="Voice channel link" />
  </Row>
  {#if leadFrom}
    <Row label="Lead">
      <select class="set-select" bind:value={form.lead} aria-label="Lead">
        {#if leadFrom === rows}<option value="">Nobody</option>{/if}
        {#each [...leadFrom].sort((a, b) => a.name.localeCompare(b.name)) as r (r.id)}<option value={r.id}>{r.name}</option>{/each}
      </select>
    </Row>
  {/if}
{/snippet}

<style>
  /* The settings kit (settings.css, docs/THEMES.md): the list of wings beside the one
     you're looking at, which is groups of rows. */
  .wings {
    display: grid;
    grid-template-columns: 230px minmax(0, 1fr);
    gap: 20px;
    min-height: 360px;
  }
  nav {
    display: grid;
    align-content: start;
    gap: 8px;
  }
  .picks {
    display: grid;
    gap: 4px;
  }
  .pick {
    display: flex;
    align-items: center;
    gap: 7px;
    width: 100%;
    padding: 7px 9px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--panel);
    color: var(--text);
    font: inherit;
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
  @media (hover: hover) {
    .pick:hover {
      border-color: var(--line-2);
    }
  }
  .pick.on,
  .new.on {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 9%, var(--bg-2));
  }
  .pick:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .pick .n {
    font-family: var(--mono);
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .new {
    justify-self: start;
    border-style: dashed;
    color: var(--text-2);
  }
  .apart-h {
    margin-top: 10px;
  }
  .empty.empty {
    margin: 0 2px;
    font-size: 0.8rem;
    color: var(--text-3);
  }
  .hubnote.hubnote {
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
  .you {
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
  .head {
    display: grid;
    gap: 4px;
  }
  .title {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .title b {
    font-size: 1.15rem;
  }
  .meta {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .desc.desc {
    margin: 2px 0 0;
  }
  .seen {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .lead {
    color: var(--accent);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: -8px;
  }
  .actions > :global(.apart) {
    margin-left: auto;
  }
  .field {
    width: 220px;
  }
  .tag {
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
  .swatch:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  @container page (max-width: 760px) {
    .wings {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  @media (max-width: 560px) {
    .field {
      width: 150px;
    }
  }
</style>
