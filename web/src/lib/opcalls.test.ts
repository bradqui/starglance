import { describe, expect, it } from "vitest";
import { opCalls } from "./opcalls";

describe("op calls through the PC (decision 84)", () => {
  it("names each action and carries the planner's whole op", async () => {
    const sent: Record<string, unknown>[] = [];
    const calls = opCalls(async (body) => (sent.push(body), { id: 7 }));
    const plan = { title: "Cargo night", kind: "cargo" };
    expect(await calls.plan(plan)).toEqual({ id: 7 });
    await calls.change(7, plan);
    await calls.act(7, "post");
    await calls.command(7, { commander: "m_1" });
    await calls.move(7, "m_2", null);
    await calls.remove(7);
    expect(sent).toEqual([
      { action: "plan", plan },
      { action: "change", op: 7, plan },
      { action: "post", op: 7 },
      { action: "command", op: 7, commander: "m_1" },
      { action: "move", op: 7, member: "m_2", slot: null },
      { action: "delete", op: 7 },
    ]);
  });
});
