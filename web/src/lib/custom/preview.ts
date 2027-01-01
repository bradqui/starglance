// What an editor's preview is drawn with when the game isn't: a sample's readings, events
// and history (sample.ts).
import { Trends } from "../trends.svelte";
import { sample, sampleEvents, sampleTools, sampleTrends, type SampleId } from "./sample";

export function madeUp(which: SampleId, at: number) {
  const snap = sample(which, at);
  const trends = new Trends();
  trends.seed(sampleTrends(which, at));
  return { snap, ship: snap.ship, events: sampleEvents(at), trends, tools: sampleTools(at) };
}
