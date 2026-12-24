<script lang="ts">
  import { wingVar } from "../../lib/safe";
  import Ask from "../settings/Ask.svelte";
  import { api, copy } from "../../lib/api";
  import { appWindow } from "../../lib/appwin.svelte";
  import { auec } from "../../lib/format";
  import { lengthText, opTime, shipsFlown, shipsText } from "../../lib/ops";
  import type { Op, OpReport } from "../../lib/types";

  // The after-action report (spec decision 40): written when the op ended, from who was in
  // game during it (sampled every minute) and the event log. Kept until deleted. Copy it for
  // Discord, or download it. `onHub`: this is the hub's own page, so its address opens for
  // anyone in the fleet; in the app the address is this PC's, and no use to them (#310).
  let { op, report, canDelete = false, onHub = false }: { op: Op; report: OpReport; canDelete?: boolean; onHub?: boolean } = $props();

  const t = $derived(report.totals);
  const tiles = $derived([
    ...(t.objectives_of ? [{ n: `${t.objectives}/${t.objectives_of}`, label: "Objectives", tone: t.objectives === t.objectives_of ? "good" : "" }] : []),
    { n: t.flew, label: "Flew" },
    { n: t.contracts, label: "Contracts done" },
    { n: t.earned != null ? auec(t.earned) : "—", label: "aUEC earned" },
    { n: t.quantum, label: "Quantum trips" },
    { n: t.kills, label: "Kills", tone: t.kills ? "good" : "" },
    { n: t.lost, label: "Ships lost", tone: t.lost ? "bad" : "" },
  ]);
  const span = $derived(Math.max(1, report.ended_at - report.started_at));
  const clock = (ms: number) => new Date(ms).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  const KIND: Record<string, string> = { kill: "good", lost: "bad", downed: "bad", contract: "accent", quantum: "nav" };

  function text(): string {
    const lines = [
      `**${op.title}**: after-action report`,
      `${opTime(report.started_at)} to ${clock(report.ended_at)} (${lengthText(report.minutes)})${report.commander ? ` · Commander ${report.commander}` : ""}${report.deputy ? ` · Deputy ${report.deputy}` : ""}`,
      [
        t.objectives_of ? `${t.objectives}/${t.objectives_of} objectives` : null,
        `${t.flew} flew`,
        `${t.contracts} contracts`,
        t.earned != null ? `${auec(t.earned)} aUEC` : null,
        `${t.quantum} quantum trips`,
        `${t.kills} kills`,
        `${t.lost} ships lost`,
      ]
        .filter(Boolean)
        .join(" · "),
      ...(report.wings?.length ? [`Wings: ${report.wings.map((w) => `${w.name} (${w.flew} flew)`).join(", ")}`] : []),
      "",
      ...report.people
        .filter((p) => p.minutes || p.role === "Commander")
        .map(
          (p) =>
            `- **${p.name}**${p.role ? ` (${p.role})` : ""}${p.ships.length ? `, ${shipsText(p)}` : ""}, ${lengthText(p.minutes)}${p.kills ? `, ${p.kills} kills` : ""}${p.lost ? `, ${p.lost} lost` : ""}`,
        ),
    ];
    if (report.timeline.length) {
      lines.push("", ...report.timeline.slice(0, 15).map((e) => `${clock(e.t)} ${e.text}`));
    }
    if (onHub) lines.push("", `${location.origin}/#op=${op.id}`);
    return lines.join("\n");
  }
  let copied = $state(false);
  async function copyText() {
    copied = await copy(text());
    setTimeout(() => (copied = false), 1500);
  }
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text()], { type: "text/plain" }));
    a.download = `${op.title.replace(/[^\w -]+/g, "").trim() || "op"} report.txt`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  let error = $state("");
  async function remove() {
    try {
      await api("DELETE", `/api/ops/${op.id}/report`);
    } catch (e) {
      error = (e as Error).message;
    }
  }
</script>

<section class="aar panel-frame">
  <header>
    <span class="label panel-title">After-action report</span>
    <small>{opTime(report.started_at)} to {clock(report.ended_at)} · {lengthText(report.minutes)}{report.commander ? ` · Commander ${report.commander}` : ""}{report.deputy ? ` · Deputy ${report.deputy}` : ""}</small>
    <span class="grow"></span>
    <button class="set-btn" onclick={copyText}>{copied ? "Copied" : "Copy for Discord"}</button>
    {#if !appWindow.inApp}<button class="set-btn" onclick={download}>Download</button>{/if}
    {#if canDelete}<Ask class="set-btn danger" label="Delete" question="Delete this after-action report? The op stays, but you can't get the report back." danger onyes={remove} />{/if}
  </header>
  {#if report.wings?.length}
    <p class="brought">
      <span class="label">Wings</span>
      {#each report.wings as w (w.id)}<span class="wtag" style:--w={wingVar(w.colour)}>{w.tag}</span> {w.name} <small>{w.flew} flew</small>{" "}{/each}
    </p>
  {/if}
  <div class="tiles">
    {#each tiles as x (x.label)}
      <div class="tile stat {x.tone ?? ''}"><b class="num display">{x.n}</b><span class="label">{x.label}</span></div>
    {/each}
  </div>
  {#if report.timeline.length}
    <div class="track" aria-hidden="true">
      <i class="line"></i>
      {#each report.timeline as e, i (i)}
        <i class="dot {KIND[e.kind] ?? ''}" style:left="{((e.t - report.started_at) / span) * 100}%" title="{clock(e.t)} {e.text}"></i>
      {/each}
      <span class="end s">{clock(report.started_at)}</span>
      <span class="end e">{clock(report.ended_at)}</span>
    </div>
  {/if}
  <table>
    <thead><tr><th>Who</th><th>Slot</th><th title="Each ship, with how long they were in it or aboard it">Ship</th><th>Flew</th><th>Kills</th><th>Lost</th><th>aUEC</th></tr></thead>
    <tbody>
      {#each report.people as p (p.member)}
        <tr class:absent={!p.minutes}>
          <td>{#if p.wing}<span class="wtag" style:--w={wingVar(p.colour)}>{p.wing}</span>{/if}<b>{p.name}</b></td>
          <td>{p.role ?? "—"}</td>
          <td>
            {#each shipsFlown(p) as s, i (s.ship)}{#if i}<span class="sep"> · </span>{/if}<span class="ship"
                >{s.ship}{#if s.minutes}<small class="mins">&nbsp;{lengthText(s.minutes)}</small>{/if}</span
              >{:else}—{/each}
          </td>
          <td class="num" data-l="Flew">{p.minutes ? lengthText(p.minutes) : "didn't fly"}</td>
          <td class="num" data-l="Kills">{p.kills}</td>
          <td class="num" data-l="Lost" class:bad={p.lost > 0}>{p.lost}</td>
          <td class="num" data-l="aUEC">{p.earned != null ? auec(p.earned) : p.minutes ? "not shared" : "—"}</td>
        </tr>
      {/each}
    </tbody>
  </table>
  {#if report.timeline.length}
    <ol class="events">
      {#each report.timeline as e, i (i)}
        <li class={KIND[e.kind] ?? ""}><time>{clock(e.t)}</time> {e.text}</li>
      {/each}
    </ol>
  {/if}
  {#if error}<p class="error">{error}</p>{/if}
</section>

<style>
  .aar {
    container: aar / inline-size;
    display: grid;
    gap: 10px;
    padding: 12px 14px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    margin-bottom: var(--gap);
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px 12px;
    flex-wrap: wrap;
  }
  header small {
    color: var(--text-2);
    font-size: 0.82rem;
  }
  .grow {
    flex: 1;
  }
  .tiles {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
    gap: 4px;
  }
  .tile {
    display: grid;
    gap: 2px;
    padding: 8px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
  }
  .tile b {
    font-size: 1.35rem;
    line-height: 1;
  }
  .tile.good b {
    color: var(--good);
  }
  .tile.bad b {
    color: var(--bad);
  }
  .track {
    position: relative;
    height: 34px;
    margin: 0 30px;
  }
  .line {
    position: absolute;
    left: 0;
    right: 0;
    top: 10px;
    height: 2px;
    background: var(--line-2);
  }
  .dot {
    position: absolute;
    top: 5px;
    width: 12px;
    height: 12px;
    margin-left: -6px;
    border-radius: 50%;
    border: 2px solid var(--bg);
    background: var(--text-3);
  }
  .dot.good {
    background: var(--good);
  }
  .dot.bad {
    background: var(--bad);
  }
  .dot.accent {
    background: var(--accent);
  }
  .dot.nav {
    background: var(--nav);
  }
  .end {
    position: absolute;
    top: 18px;
    font-size: 0.7rem;
    color: var(--text-3);
    font-family: var(--mono);
  }
  .end.s {
    left: -24px;
  }
  .end.e {
    right: -24px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.85rem;
  }
  th {
    text-align: left;
    font-size: 0.64rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
    padding: 4px 6px;
    border-bottom: 1px solid var(--line);
  }
  td {
    padding: 5px 6px;
    border-bottom: 1px solid var(--line);
  }
  td.num {
    font-family: var(--mono);
    white-space: nowrap;
  }
  td.bad {
    color: var(--bad);
  }
  tr.absent td {
    color: var(--text-3);
  }
  /* A ship's minutes stay beside its name; ships wrap between each other. */
  .ship .mins {
    font-family: var(--mono);
    font-size: 0.85em;
    color: var(--text-3);
    white-space: nowrap;
  }
  .sep {
    color: var(--text-3);
  }
  .brought {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 6px;
    margin: 0;
    font-size: 0.85rem;
  }
  .brought small {
    color: var(--text-3);
    margin-right: 8px;
  }
  .wtag {
    display: inline-block;
    margin-right: 6px;
    padding: 0 4px;
    border-radius: var(--radius-chip);
    background: var(--w);
    color: var(--bg);
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 800;
    vertical-align: 1px;
  }
  .events {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 3px;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .events li {
    padding-left: 8px;
    border-left: 2px solid var(--line-2);
  }
  .events li.good {
    border-left-color: var(--good);
  }
  .events li.bad {
    border-left-color: var(--bad);
  }
  .events li.accent {
    border-left-color: var(--accent);
  }
  .events li.nav {
    border-left-color: var(--nav);
  }
  .events time {
    font-family: var(--mono);
    color: var(--text-3);
    margin-right: 6px;
  }
  .error {
    color: var(--bad);
    margin: 0;
  }
  @container page (max-width: 900px) {
    .tiles {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  /* Narrow (a phone): seven columns don't fit, so each person is a block of their own: who,
     slot and ships on a line, then the numbers, each with its name. */
  @container aar (max-width: 560px) {
    table,
    tbody,
    td {
      display: block;
    }
    thead {
      display: none;
    }
    tr {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 2px 10px;
      padding: 6px 0;
      border-bottom: 1px solid var(--line);
    }
    td {
      padding: 0;
      border: 0;
    }
    td:first-child {
      flex: 1 1 100%;
    }
    td.num[data-l]::before {
      content: attr(data-l) " ";
      font-family: var(--font);
      font-size: 0.7rem;
      color: var(--text-3);
    }
  }
</style>
