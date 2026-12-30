// Whose layout an opened member's dashboard is in (issue #436).
import { render } from "svelte/server";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { starter } from "../../lib/custom/starters";
import { layoutStore } from "../../lib/custom/store.svelte";
import { parseCardLook, parsePageLook } from "../../lib/look/card";
import { defaultPrefs, type Prefs } from "../../lib/prefs.svelte";
import { Trends } from "../../lib/trends.svelte";
import type { MemberSummary, Snapshot } from "../../lib/types";
import MemberView from "./MemberView.svelte";

// A layout somebody made isn't drawn before it's measured: which one it is will do.
vi.mock("../custom/LayoutView.svelte", () => ({ default: (r: { push(html: string): void }, { layout }: { layout: { id: string } }) => r.push(`layout ${layout.id.slice(2)}`) }));

const mine = { ...starter("flight", "desktop", { name: "Mine" }), id: "l-mine" };
const made = { ...starter("foot", "desktop", { name: "Made" }), id: "l-made" };
const snap = { type: "snapshot", v: 1, t: 1, status: null, ship: null, weapons: null, vitals: null, uec: null } as unknown as Snapshot;
const member = { id: "m-2", name: "Kestrel", presence: "live", shares: [] } as unknown as MemberSummary;

/** The dashboard as its first draw has it: `look` and `page` as the hub sent them. */
function view(look: unknown, page: unknown, more: Partial<Prefs> = {}) {
  layoutStore.fromAgent([mine]);
  const prefs: Prefs = { ...defaultPrefs(), layout: "custom", custom: "l-mine", theirView: true, ...more };
  const { body } = render(MemberView, { props: { member, snap, events: [], trends: new Trends(), prefs, now: 1, myShard: null, isMe: false, onClose: () => {}, theirs: parseCardLook(look), page: parsePageLook(page) } });
  return body;
}

/** Which layout it was drawn in. */
function drawnIn(body: string): string {
  const fixed = body.match(/dash-grid fixed (center|deck)/)?.[1];
  if (fixed) return fixed;
  if (body.includes("dash dash-grid")) return "grid";
  return body.match(/layout (made|mine)/)?.[1] ?? "none";
}

describe("an opened member's dashboard", () => {
  beforeAll(() => void vi.stubGlobal("location", { search: "" }));
  afterAll(() => vi.unstubAllGlobals());
  afterEach(() => layoutStore.fromAgent([]));
  const look = { at: 1, follow: false, theme: "DRAK", design: "holo", card: [], page: true };

  it("is in the ready-made layout they use, not in one of yours", () => {
    for (const layout of ["center", "grid", "deck"]) expect(drawnIn(view(look, { layout, custom: "auto", layouts: [] })), layout).toBe(layout);
  });
  it("is in the one they made", () => {
    expect(drawnIn(view(look, { layout: "custom", custom: "l-made", layouts: [made] }))).toBe("made");
    expect(drawnIn(view(look, { custom: "l-made", layouts: [made] })), "from an older hub").toBe("made");
  });
  it("is in the standard one, and says so, when none of theirs is for this kind of screen", () => {
    const body = view(look, { layout: "custom", custom: "l-made", layouts: [{ ...starter("foot", "phone", { name: "Made" }), id: "l-made" }] });
    expect(drawnIn(body)).toBe("center");
    expect(body).toContain("Standard layout");
  });
  it("never passes yours off as theirs", () => {
    // Shared, but which one isn't known: an older hub says nothing of a ready-made one, and
    // one they keep to themselves isn't sent.
    for (const page of [null, { custom: "auto", layouts: [] }, { layout: "custom", custom: "l-9", layouts: [] }, { layout: "sideways", layouts: [] }]) {
      const body = view({ ...look, page: false }, page);
      expect(drawnIn(body)).toBe("center");
      expect(body).toContain("Standard layout");
    }
    // Nothing shared, or a version that can't: yours, and it says so.
    const body = view(null, null);
    expect(drawnIn(body)).toBe("mine");
    expect(body).toContain("In your layout");
    expect(body).not.toContain("Theirs");
  });
  it("is in yours when you pick Mine, with nothing to explain", () => {
    const body = view(look, { layout: "grid", layouts: [] }, { theirView: false });
    expect(drawnIn(body)).toBe("mine");
    expect(body).not.toContain("inlayout");
  });
  it("doesn't say it isn't known before the hub has answered", () => {
    expect(view(look, null)).not.toContain("inlayout");
  });
});
