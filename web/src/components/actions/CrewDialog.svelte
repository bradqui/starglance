<script lang="ts">
  import { fade } from "../../lib/motion";
  import { onMount } from "svelte";
  import { ROLE_NAMES, type CrewRole } from "../../lib/actions/crew";
  import type { CrewGrant, CrewState } from "../../lib/live.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";

  // Crew (spec decision 65): from the pilot seat, let fleet members use Actions on your ship,
  // each with a role. This PC keeps the grants and checks every action; they end when you
  // revoke them or close the game. Players aboard your ship come first.
  let { live, onClose }: { live: CrewState | null; onClose: () => void } = $props();

  interface Candidate {
    id: string;
    name: string;
    presence: string;
    aboard: boolean;
    seat: string | null;
  }

  let fetched = $state<CrewState | null>(null);
  let hub = $state<string | null>(null);
  let members = $state<Candidate[]>([]);
  let busy = $state<string | null>(null);
  let error = $state<string | null>(null);
  let loading = $state(false);

  const fleets = $derived((live ?? fetched)?.fleets ?? []);
  const fleet = $derived(fleets.find((f) => f.hub === hub) ?? fleets[0] ?? null);
  const grants = $derived(new Map<string, CrewGrant>((fleet?.grants ?? []).map((g) => [g.member, g])));
  const aboard = $derived(members.filter((m) => m.aboard));
  const others = $derived(members.filter((m) => !m.aboard));
  const anyGrant = $derived(fleets.some((f) => f.grants.length));

  async function call(path: string, body?: unknown): Promise<unknown> {
    const r = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = (await r.json().catch(() => ({}))) as { error?: string };
    if (!r.ok) throw new Error(data.error ?? `Refused (${r.status}).`);
    return data;
  }

  async function loadMembers(h: string): Promise<void> {
    loading = true;
    error = null;
    try {
      const got = (await call(`/api/crew/candidates?hub=${encodeURIComponent(h)}`)) as { members: Candidate[] };
      members = got.members;
    } catch (e) {
      members = [];
      error = (e as Error).message;
    } finally {
      loading = false;
    }
  }

  onMount(async () => {
    try {
      fetched = (await call("/api/crew")) as CrewState;
    } catch (e) {
      error = (e as Error).message;
    }
  });

  $effect(() => {
    const h = fleet?.hub;
    if (h && fleet?.connected) void loadMembers(h);
  });

  async function setRole(m: Candidate, role: CrewRole | "off"): Promise<void> {
    if (!fleet) return;
    busy = m.id;
    error = null;
    try {
      fetched =
        role === "off"
          ? ((await call("/api/crew/revoke", { hub: fleet.hub, member: m.id })) as CrewState)
          : ((await call("/api/crew/grant", { hub: fleet.hub, member: m.id, name: m.name, role })) as CrewState);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = null;
    }
  }

  async function revokeAll(): Promise<void> {
    busy = "all";
    try {
      fetched = (await call("/api/crew/revoke", {})) as CrewState;
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = null;
    }
  }

  const OPTIONS = [
    { id: "off", label: "Off" },
    { id: "copilot", label: "Co-pilot", title: "Flight systems like gear, quantum, docking, lights, doors, scanning, and decoys" },
    { id: "engineer", label: "Engineer", title: "Power, shields, and coolers" },
    { id: "captain", label: "Captain", title: "Every ship system" },
  ] as const;

  function hint(m: Candidate): string {
    const where = m.aboard ? (m.seat ? `Aboard, ${m.seat}` : "Aboard your ship") : m.presence === "live" ? "In game" : m.presence === "idle" ? "Starglance on, not in game" : "Not in game";
    const g = grants.get(m.id);
    return g?.role === "custom" ? `${where} · Custom: ${g.actions.length} actions` : where;
  }

  function keydown(e: KeyboardEvent) {
    if (e.key === "Escape") onClose();
  }
</script>

<svelte:window onkeydown={keydown} />

<div class="sheet" transition:fade role="dialog" aria-modal="true" aria-label="Crew">
  <div class="box set-page">
    <header>
      <h2 class="title">Crew</h2>
      <button type="button" class="set-btn primary" onclick={onClose}>Done</button>
    </header>
    <p class="set-note">
      Give fleet members a role, and they can use those Actions on your ship from their fleet page, even if they aren't in the
      game. It works as if you pressed the keys from your seat, so they only get ship systems and never eject, exit seat, or
      respawn. Grants end when you take them back or close the game.
    </p>

    {#if fleets.length > 1}
      <div class="set-tabs" role="tablist" aria-label="Fleets">
        {#each fleets as f (f.hub)}
          <button role="tab" class:on={f.hub === fleet?.hub} aria-selected={f.hub === fleet?.hub} onclick={() => (hub = f.hub)}
            >{f.org ?? f.hub}</button
          >
        {/each}
      </div>
    {/if}

    {#if error}<p class="set-alert" role="alert">{error}</p>{/if}

    {#if !fleet}
      <p class="set-note">Crew are members of your fleet, so join one first under Settings → Agent.</p>
    {:else if !fleet.connected}
      <p class="set-note">Not connected to {fleet.org ?? "that fleet"}'s hub right now.</p>
    {:else if loading && !members.length}
      <p class="set-note">Loading your fleet…</p>
    {:else}
      {#each [["On your ship", aboard], ["Everyone else in the fleet", others]] as [title, list] (title)}
        {#if (list as Candidate[]).length}
          <Group title={title as string}>
            {#each list as Candidate[] as m (m.id)}
              <Row label={m.name} hint={hint(m)} stack>
                <Seg
                  label="Role for {m.name}"
                  fill
                  disabled={busy === m.id}
                  value={(grants.get(m.id)?.role ?? "off") as string}
                  options={grants.get(m.id)?.role === "custom" ? [...OPTIONS, { id: "custom", label: "Custom" }] : [...OPTIONS]}
                  onchange={(v) => v !== "custom" && setRole(m, v as CrewRole | "off")}
                />
              </Row>
            {/each}
          </Group>
        {/if}
      {:else}
        <p class="set-note">Nobody else is in this fleet yet.</p>
      {/each}
    {/if}

    {#if anyGrant}
      <Group>
        <Row label="Revoke all" hint="Ends every crew grant in every fleet. You can also do this from the tray.">
          <button type="button" class="set-btn danger" disabled={busy === "all"} onclick={revokeAll}>Revoke all</button>
        </Row>
      </Group>
    {/if}
    <p class="set-note">Roles: <b>{ROLE_NAMES.copilot}</b> flight systems · <b>{ROLE_NAMES.engineer}</b> power, shields and coolers · <b>{ROLE_NAMES.captain}</b> every ship system.</p>
  </div>
</div>

<style>
  .sheet {
    position: fixed;
    inset: 0;
    z-index: 55;
    display: grid;
    place-items: start center;
    padding: 24px 12px;
    overflow: auto;
    background: color-mix(in srgb, var(--bg) 70%, transparent);
  }
  /* The phone layout (spec decision 67): the whole screen. */
  :global(html.phone) .sheet {
    padding: 0;
    place-items: stretch;
  }
  :global(html.phone) .box {
    width: 100%;
    min-height: 100%;
    border: 0;
    border-radius: 0;
    padding: calc(14px + var(--safe-top)) calc(14px + var(--safe-right)) calc(14px + var(--safe-bottom)) calc(14px + var(--safe-left));
  }
  .box {
    width: min(560px, 100%);
    padding: 16px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--bg);
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .title {
    margin: 0;
    font-size: 1.05rem;
    font-weight: 700;
  }
</style>
