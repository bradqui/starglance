<script lang="ts">
  import { ease } from "../../lib/motion";
  import { chipOf } from "../../lib/mode";
  import { driveOfMember } from "../../lib/quantum";
  import ShipHolo from "../ShipHolo.svelte";
  import { canDraw, modelsChoice } from "../../lib/holo/support.svelte";
  // Everyone else in your fleet, one line each, for flying together: what they're in,
  // their mode, speed and altitude. Your wing first, then your server. Fed by the agent (the
  // hub's fleet stream, relayed); only connected while this panel is on screen.
  import type { PanelCtx } from "../../lib/context";
  import { altitude, roleName, speedIn } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import T from "../T.svelte";
  import type { MemberSummary } from "../../lib/types";
  import { footLine } from "../fleet/roster";
  import WingTag from "../fleet/WingTag.svelte";
  import { fleetPick } from "../../lib/fleetpick.svelte";
  import { asPC } from "../../lib/remote.svelte";

  let { ctx }: { ctx: PanelCtx } = $props();

  const wing = $derived(ctx.wing ?? null);
  const meId = $derived(wing?.me?.id ?? null);
  const myShard = $derived(meId ? (wing?.roster[meId]?.location?.shard ?? null) : null);
  const names = $derived(new Map(Object.values(wing?.roster ?? {}).map((m) => [m.id, m.name])));
  const nameOf = (id: string) => names.get(id);
  const myWing = $derived(meId ? (wing?.roster[meId]?.wing ?? null) : null);
  const wingById = $derived(new Map((wing?.wings ?? []).map((w) => [w.id, w])));

  const rows = $derived.by(() => {
    const all = Object.values(wing?.roster ?? {}).filter(
      (m) => m.id !== meId && (m.presence === "live" || m.presence === "stale"),
    );
    const same = (m: MemberSummary) => !!myShard && m.location?.shard === myShard;
    const mate = (m: MemberSummary) => myWing != null && m.wing === myWing;
    return all.sort(
      (a, b) =>
        Number(mate(b)) - Number(mate(a)) ||
        Number(same(b)) - Number(same(a)) ||
        Number(!!b.ship) - Number(!!a.ship) ||
        a.name.localeCompare(b.name),
    );
  });
  const idle = $derived(
    Object.values(wing?.roster ?? {}).filter((m) => m.id !== meId && m.presence === "idle").length,
  );

  function what(m: MemberSummary): string {
    if (m.ship) return `${m.ship.model}${m.role ? ` · ${roleName(m.role)}` : ""}`;
    return footLine(m, nameOf);
  }
  function mode(m: MemberSummary): { text: string; cls: string } | null {
    const s = m.ship;
    if (!s) return null;
    if (s.quantum) return { text: t("mode.qt"), cls: "qt" };
    if (s.powered === false) return { text: t("wingmates.mode.off"), cls: "off" };
    return chipOf(s);
  }
  const openFleet = () => (location.hash = "#fleet");
  const joinFleet = () => dispatchEvent(new CustomEvent("ft:settings", { detail: "agent" }));
  // Small holograms of their ships, unless the person chose the drawn outline (or this
  // browser can't draw them).
  const showHolo = $derived(modelsChoice(ctx.prefs) !== "outline" && canDraw());

  // Only the rows in view (and one more each way) get their ship: the list scrolls, and in
  // a fleet of 20 a ship for every row was 19 models made ready and kept, most of them for
  // rows nobody could see (2 GB while they loaded; spec decision 81).
  const inView = $state<Record<string, boolean>>({});
  const canWatch = typeof IntersectionObserver === "function";
  function row(node: HTMLElement, id: string) {
    if (!canWatch) return {};
    const io = new IntersectionObserver((es) => (inView[id] = es[es.length - 1].isIntersecting), { rootMargin: "44px 0px" });
    io.observe(node);
    return {
      destroy() {
        io.disconnect();
        delete inView[id];
      },
    };
  }
</script>

{#if !wing || wing.unlinked}
  <p class="muted">
    {#if !asPC()}
      {t("wingmates.unlinked.device", { settings: t("settings.title"), agent: t("settings.tab.agent") })}
    {:else}
      <T id="wingmates.unlinked.pc">{#snippet join(words: string)}<button class="join" onclick={joinFleet}>{words}</button>{/snippet}</T>
    {/if}
  </p>
{:else if wing.problem}
  <p class="muted">{wing.problem}</p>
{:else if !wing.me}
  <p class="muted">{t("wingmates.connecting")}</p>
{:else}
  {#if fleetPick.choices.length > 1}
    <select class="pick" value={fleetPick.hub} onchange={(e) => fleetPick.pick(e.currentTarget.value)} aria-label={t("wingmates.pick")}>
      {#each fleetPick.choices as f (f.hub)}<option value={f.hub}>{f.label}</option>{/each}
    </select>
  {/if}
  {#if !rows.length}
  <p class="muted">{t("wingmates.nobody", { idle })}</p>
{:else}
  <ul class="wing">
    {#each rows as m (m.id)}
      {@const md = mode(m)}
      {@const jump = m.ship?.quantum ? driveOfMember(m.ship) : null}
      {@const sp = speedIn(m.ship?.speed, ctx.prefs.speedUnit)}
      {@const alt = altitude(m.ship?.alt)}
      {@const w = m.wing != null ? wingById.get(m.wing) : undefined}
      <li use:row={m.id} in:ease>
        <button onclick={openFleet} title={t("wingmates.open")} class:holo={showHolo}>
          {#if showHolo}
            <span class="mini" aria-hidden="true">
              {#if m.ship && (!canWatch || inView[m.id])}<ShipHolo mini cls={m.ship.id} name={m.ship.model} prefs={ctx.prefs} landed={m.ship.landed === true} gear={m.ship.gear} />{/if}
            </span>
          {/if}
          <span class="who">
            <b class:same={!!myShard && m.location?.shard === myShard} class:stale={m.presence === "stale"} title={m.name}
              >{#if w}<WingTag wing={w} />{" "}{/if}{m.name}</b
            >
            <small>{what(m)}</small>
          </span>
          {#if m.ship}
            <span class="mode {md?.cls ?? 'none'}">{md?.text ?? ""}</span>
            <span class="num v"
              >{m.ship.quantum ? (jump?.eta ?? "—") : sp.value}<small>{jump?.eta ? t("quantum.dial.eta") : sp.unit}</small></span
            >
            <span class="num v">{alt.value}<small>{alt.unit}</small></span>
          {/if}
          {#if m.ship?.alarm}<span class="alarm {m.ship.alarm}" title={t("wingmates.alarm")}>!</span>{/if}
        </button>
      </li>
    {/each}
  </ul>
{/if}
{/if}

<style>
  .pick {
    margin: 0 0 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
    padding: 2px 6px;
  }
  .muted {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
  }
  .join {
    display: inline;
    width: auto;
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent);
    font-weight: 700;
    text-decoration: underline;
  }
  .wing {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 2px;
  }
  button {
    width: 100%;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto 4.5em 4.5em auto;
    align-items: center;
    gap: 8px;
    padding: 3px 6px;
    border: 1px solid transparent;
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--bg-2) 60%, transparent);
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  @media (hover: hover) {
    button:hover {
      border-color: var(--line-2);
    }
  }
  /* Each wingmate's ship as a small hologram (decision 53). */
  button.holo {
    grid-template-columns: 64px minmax(0, 1fr) auto 4.5em 4.5em auto;
  }
  .mini {
    position: relative;
    height: 38px;
    margin: -3px 0;
  }
  .who {
    display: grid;
    min-width: 0;
  }
  /* Up to two lines, long words broken, then "…": never over the mode chip beside it. */
  .who b {
    font-size: 0.86rem;
    line-height: 1.2;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
    overflow-wrap: anywhere;
  }
  .who b.same::after {
    content: "";
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-left: 6px;
    vertical-align: middle;
    border-radius: 50%;
    background: var(--good);
  }
  .who b.stale {
    color: var(--text-3);
  }
  .who small {
    color: var(--text-3);
    font-size: 0.72rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .v {
    text-align: right;
    font-size: 0.86rem;
    font-weight: 600;
  }
  .v small {
    margin-left: 2px;
    font-size: 0.65em;
    color: var(--text-3);
  }
  .mode {
    font-size: 0.66rem;
    font-weight: 800;
    padding: 1px 5px;
    border-radius: var(--radius-chip);
    border: 1px solid var(--line-2);
    color: var(--text-2);
  }
  .mode.none {
    border-color: transparent;
  }
  .mode.qt,
  .mode.nav {
    color: var(--nav);
    border-color: var(--nav);
  }
  .mode.scm {
    color: var(--accent);
    border-color: var(--accent);
  }
  .alarm {
    width: 16px;
    height: 16px;
    display: grid;
    place-items: center;
    border-radius: 50%;
    font-size: 0.7rem;
    font-weight: 800;
    color: var(--bg);
    background: var(--warn);
  }
  .alarm.major {
    background: var(--bad);
  }
  /* Columns this panel can't fit: the numbers go first. */
  /* A narrow panel (a phone): a smaller hologram, more room for the name. */
  @container panel (max-width: 440px) {
    button.holo {
      grid-template-columns: 40px minmax(0, 1fr) auto 4em 4em auto;
      gap: 6px;
    }
  }
  @container panel (max-width: 300px) {
    button {
      grid-template-columns: minmax(0, 1fr) auto auto;
    }
    button.holo {
      grid-template-columns: 40px minmax(0, 1fr) auto auto;
    }
    .v {
      display: none;
    }
  }
  /* Touch screens (spec decision 85): a finger's size. */
  @media (pointer: coarse) {
    button.holo {
      min-height: 44px;
    }
  }
</style>
