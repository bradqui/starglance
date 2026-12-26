<script lang="ts">
  import { fade } from "../../lib/motion";
  import { onMount } from "svelte";
  import type { CrewRole } from "../../lib/actions/crew";
  import { sayOf, Told, type Said } from "../../lib/actions/said";
  import { t } from "../../lib/lang/lang.svelte";
  import type { CrewGrant, CrewState } from "../../lib/live.svelte";
  import T from "../T.svelte";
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
  let error = $state.raw<Said | null>(null);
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
    if (!r.ok) {
      if (data.error != null) throw new Error(data.error);
      const status = String(r.status);
      throw new Told(() => t("actions.error.refused", { status }));
    }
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
      error = sayOf(e);
    } finally {
      loading = false;
    }
  }

  onMount(async () => {
    try {
      fetched = (await call("/api/crew")) as CrewState;
    } catch (e) {
      error = sayOf(e);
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
      error = sayOf(e);
    } finally {
      busy = null;
    }
  }

  async function revokeAll(): Promise<void> {
    busy = "all";
    try {
      fetched = (await call("/api/crew/revoke", {})) as CrewState;
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = null;
    }
  }

  const OPTIONS = $derived([
    { id: "off", label: t("crew.role.off") },
    { id: "copilot", label: t("crew.role.copilot"), title: t("crew.does.copilot") },
    { id: "engineer", label: t("crew.role.engineer"), title: t("crew.does.engineer") },
    { id: "captain", label: t("crew.role.captain"), title: t("crew.does.captain") },
  ]);
  const GROUPS = ["aboard", "others"] as const;

  function hint(m: Candidate): string {
    const where = m.aboard
      ? m.seat
        ? t("crew.where.seat", { seat: m.seat })
        : t("crew.where.aboard")
      : m.presence === "live"
        ? t("crew.where.live")
        : m.presence === "idle"
          ? t("crew.where.idle")
          : t("crew.where.away");
    const g = grants.get(m.id);
    return g?.role === "custom" ? t("crew.where.custom", { where, n: g.actions.length }) : where;
  }

  function keydown(e: KeyboardEvent) {
    if (e.key === "Escape") onClose();
  }
</script>

<svelte:window onkeydown={keydown} />

<div class="sheet" transition:fade role="dialog" aria-modal="true" aria-label={t("crew.title")}>
  <div class="box set-page">
    <header>
      <h2 class="title">{t("crew.title")}</h2>
      <button type="button" class="set-btn primary" onclick={onClose}>{t("kit.done")}</button>
    </header>
    <p class="set-note">{t("crew.about")}</p>

    {#if fleets.length > 1}
      <div class="set-tabs" role="tablist" aria-label={t("crew.fleets")}>
        {#each fleets as f (f.hub)}
          <button role="tab" class:on={f.hub === fleet?.hub} aria-selected={f.hub === fleet?.hub} onclick={() => (hub = f.hub)}
            >{f.org ?? f.hub}</button
          >
        {/each}
      </div>
    {/if}

    {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}

    {#if !fleet}
      <p class="set-note">{t("crew.no_fleet", { settings: t("settings.title"), agent: t("settings.tab.agent") })}</p>
    {:else if !fleet.connected}
      <p class="set-note">{fleet.org == null ? t("crew.offline.unnamed") : t("crew.offline.named", { fleet: fleet.org })}</p>
    {:else if loading && !members.length}
      <p class="set-note">{t("crew.loading")}</p>
    {:else}
      {#each GROUPS as group (group)}
        {@const list = group === "aboard" ? aboard : others}
        {#if list.length}
          <Group title={t(`crew.group.${group}`)}>
            {#each list as m (m.id)}
              <Row label={m.name} hint={hint(m)} stack>
                <Seg
                  label={t("crew.role_for", { name: m.name })}
                  fill
                  disabled={busy === m.id}
                  value={(grants.get(m.id)?.role ?? "off") as string}
                  options={grants.get(m.id)?.role === "custom" ? [...OPTIONS, { id: "custom", label: t("crew.role.custom") }] : [...OPTIONS]}
                  onchange={(v) => v !== "custom" && setRole(m, v as CrewRole | "off")}
                />
              </Row>
            {/each}
          </Group>
        {/if}
      {:else}
        <p class="set-note">{t("crew.nobody")}</p>
      {/each}
    {/if}

    {#if anyGrant}
      <Group>
        <Row label={t("crew.revoke.all")} hint={t("crew.revoke.hint")}>
          <button type="button" class="set-btn danger" disabled={busy === "all"} onclick={revokeAll}>{t("crew.revoke.all")}</button>
        </Row>
      </Group>
    {/if}
    <p class="set-note"><T id="crew.roles" values={{ copilot: t("crew.role.copilot"), engineer: t("crew.role.engineer"), captain: t("crew.role.captain") }} /></p>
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
