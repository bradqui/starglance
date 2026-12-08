// What a page asks of an op (spec decisions 36, 84): on the hub's page, the hub itself; in the
// app's fleet view, through this PC (`act`: POST /api/fleet/op), which asks the hub with the
// PC's key. Either way the hub checks the same rules for the same member.
import { api } from "./api";
import type { Op } from "./types";

export type OpAct = (body: Record<string, unknown>) => Promise<unknown>;

export interface OpCalls {
  /** A new op from the planner's whole body. */
  plan(body: Record<string, unknown>): Promise<Op>;
  /** The planner's whole body for an op that exists (live too, for its commander). */
  change(id: number, body: Record<string, unknown>): Promise<Op>;
  /** post, start, end, cancel (and go, regroup). */
  act(id: number, action: string): Promise<unknown>;
  remove(id: number): Promise<unknown>;
  /** Take command, hand it over, or name a deputy. */
  command(id: number, body: { commander?: string | null; deputy?: string | null }): Promise<unknown>;
  /** Move someone to a slot, or to the reserve (null). */
  move(id: number, member: string, slot: number | null): Promise<unknown>;
}

export function opCalls(act?: OpAct): OpCalls {
  if (act) {
    return {
      plan: (body) => act({ action: "plan", plan: body }) as Promise<Op>,
      change: (id, body) => act({ action: "change", op: id, plan: body }) as Promise<Op>,
      act: (id, action) => act({ action, op: id }),
      remove: (id) => act({ action: "delete", op: id }),
      command: (id, body) => act({ action: "command", op: id, ...body }),
      move: (id, member, slot) => act({ action: "move", op: id, member, slot }),
    };
  }
  return {
    plan: (body) => api<Op>("POST", "/api/ops", body),
    change: (id, body) => api<Op>("PUT", `/api/ops/${id}`, body),
    act: (id, action) => api("POST", `/api/ops/${id}/${action}`),
    remove: (id) => api("DELETE", `/api/ops/${id}`),
    command: (id, body) => api("PUT", `/api/ops/${id}/command`, body),
    move: (id, member, slot) => api("PUT", `/api/ops/${id}/signups/${member}`, { slot }),
  };
}
