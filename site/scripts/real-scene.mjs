// The made-up scene behind `npm run shots -- real` (decision 505.1): what Han mined, refined,
// planned, and put away, entered through the tools' own routes, the ones their pages use, on
// every run. So the folder the pictures start from (SHOTS_HOME) needs no records of anybody's.
//
// What's named here is only what the guide and the tests name already: four ships and four
// ores. Everything else is picked from what the agent answers when it's run, by a rule and
// never by a name: a refinery is "the first by name in the system with the most of them", a
// part "the first other one that fits this mount and a shop sells". No price, shop, part, or
// place of UEX's, FleetYards', or the game's is written in this file.

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** The ships, by the names the game's files have them by (matched whatever the capitals). */
const MINER = "MISC Prospector";
const CARRIER = "Anvil Liberator";
const THIRD = "ARGO MOLE";
/** The fighter Spacedock's pictures and clip are of. */
const FIGHTER = "Origin M80";

/** Han's own rates, aUEC for an SCU of raw ore: made up, like every amount and quality here. */
const RATES = { Gold: 5800, Quartz: 1150, Bexalite: 6400, Titanium: 2300 };

const INERT = { what: "Inert material", kind: "inert" };
const ore = (what, quality, amount) => ({ what, quality, amount });
/** What the mining ship's panel showed, three times over: after the first two it was unloaded. */
const LOADS = [
  [ore("Gold", 640, 11.5), ore("Quartz", 512, 12.25), { ...INERT, amount: 3.4 }],
  [ore("Bexalite", 735, 7.75), ore("Titanium", 588, 9), ore("Gold", 640, 6.5), { ...INERT, amount: 2.9 }],
  [ore("Gold", 702, 5.4), ore("Bexalite", 915, 3.2), ore("Quartz", 466, 8.6), ore("Titanium", 815, 4.75), { ...INERT, amount: 4.3 }],
];
/** The refinery's jobs, each from the carrier once the load with its ore is aboard: one that's
 * collected, one that's ready, and one still running. `gives` is the share the terminal says
 * comes back, `minutes` its time (none: ready by the time the pictures are taken). */
const JOBS = [
  { after: 0, lines: [["Quartz", 512, 12.25]], gives: 0.46, cost: 2140, collected: true },
  { after: 1, lines: [["Bexalite", 735, 7.75]], gives: 0.52, cost: 3980 },
  { after: 1, lines: [["Titanium", 588, 9], ["Gold", 640, 6]], gives: 0.49, cost: 7350, minutes: 96, elsewhere: true },
];
/** The terminal's time for a job that's to be ready at once, in minutes. */
const SOON = 0.03;
/** The list's name, and the loadout's. */
const LIST = "Refit";
const LOADOUT = "Patrol";
/** How many of the fighter's mounts get another part. */
const SWAPS = 4;
const cents = (x) => Math.round(x * 100) / 100;

/**
 * Fills the tools of the agent at `base`, which answers this PC's key (`key`), and says what
 * the pictures are then taken of: the mining ship's name, the fighter's, where the fighter's
 * biggest guns are (the mount's path), the loadout's name, the refinery Han is at, and the
 * list's first part that a shop sells (the price lists' id for it, and their name for its kind).
 */
export async function fill(base, key, say = () => {}) {
  const call = async (method, path, body) => {
    const r = await fetch(base + path, {
      method,
      headers: { "Content-Type": "application/json", "X-Starglance-Secret": key },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await r.text();
    let answer = null;
    try {
      answer = JSON.parse(text);
    } catch {
      /* not JSON: said below */
    }
    if (!r.ok || answer === null) {
      throw new Error(`real: ${method} ${path.split("?")[0]} ${body?.action ?? ""}: ${r.status} ${answer?.error ?? text.slice(0, 200)}`);
    }
    return answer;
  };
  const get = (path) => call("GET", path);
  const tool = async (id, body) => (await call("POST", `/api/tools/${id}`, body)).result;
  const state = async (id) => (await get("/api/tools")).parts[id].state;

  // -- what the agent has to have read first: the game's ships and parts, and the price lists
  say("the game's files and the price lists");
  // (An agent that just started answers before its lists and its records are open.)
  for (let tries = 0; ; tries++) {
    const up = await Promise.all([get("/api/lists"), get("/api/tools")]).catch((e) => e);
    if (!(up instanceof Error) && up[1].kept) break;
    if (tries > 60) throw up instanceof Error ? up : new Error("real: the tools' records didn't open");
    await sleep(1000);
  }
  await get("/api/shipfacts");
  await get("/api/lists?for=finder"); // as the Market does when it's opened: asked once, here
  for (let tries = 0; ; tries++) {
    const lists = await get("/api/lists");
    if (!lists.uex?.on) throw new Error("real: the price lists are off in SHOTS_HOME (public-lists.json)");
    if (lists.ready && lists.ships && lists.refineries && !lists.uex.fetching) {
      // (Asked once the ships are read: until then the agent has no mounts to say yes about.)
      if (!lists.mounts?.on) throw new Error("real: FleetYards isn't said yes to in SHOTS_HOME (public-lists.json)");
      break;
    }
    if (lists.uex.error || lists.uex.refused) throw new Error("real: UEX's lists didn't come, and they're not asked for twice");
    if (tries > 600) throw new Error("real: the game's files or the price lists weren't read in ten minutes");
    await sleep(1000);
  }

  // -- two refineries to be at
  const works = (await get("/api/refineries")).refineries;
  const most = [...Map.groupBy(works, (w) => w.system).values()].sort((a, b) => b.length - a.length)[0].map((w) => w.name).sort();
  const here = most[0];
  // The closest other one, where UEX has the distances; else the next by name.
  const from = (await get(`/api/refineries?place=${encodeURIComponent(here)}`)).refineries;
  const near = from.filter((w) => !w.here && w.away !== null && most.includes(w.name)).sort((a, b) => a.away - b.away)[0];
  const there = near?.name ?? most[1];

  // -- the ships that are Han's
  say("ships");
  const known = (await tool("cargo", { action: "ships" })).ships;
  const cls = (name) => {
    const ship = known.find((s) => s.name.toLowerCase() === name.toLowerCase());
    if (!ship) throw new Error(`real: the game's files have no ${name}`);
    return ship.cls;
  };
  await tool("cargo", { action: "own", ships: [MINER, CARRIER, THIRD, FIGHTER].map(cls) });
  const owned = (await state("mining")).owned;
  const [miner, carrier, third, fighter] = [MINER, CARRIER, THIRD, FIGHTER].map((name) => owned.find((s) => s.type.toLowerCase() === name.toLowerCase()));
  for (const [ship, place] of [[miner, here], [carrier, here], [third, there], [fighter, here]]) {
    await tool("cargo", { action: "move", id: ship.id, place });
  }

  // -- Quarry: the mining ship with its pods on, the carrier with empty ones stowed; each load
  // is mined, then unloaded into the carrier, and the refinery's jobs take from there
  say("Quarry and Refinery");
  for (const [what, rate] of Object.entries(RATES)) await tool("mining", { action: "rate", what, rate });
  const rack = miner.room.slots;
  await tool("mining", { action: "ship_add", id: miner.id, name: miner.name, role: "mining", rack, bag_type: `game:${miner.room.bags[0]}`, with_bags: true });
  await tool("mining", { action: "ship_add", id: carrier.id, name: carrier.name, role: "carrier", rack: 0 });
  const type = (await state("mining")).bags[0].type;
  await tool("mining", { action: "bags_add", type, count: rack * (LOADS.length - 1), ship: carrier.id, how: "stowed" });
  await call("POST", "/api/tools/session", { action: "start", activity: "mining" });
  const processes = (await state("refinery")).processes;
  for (const [i, load] of LOADS.entries()) {
    await tool("mining", { action: "update", target: miner.id, lines: load });
    if (i === LOADS.length - 1) break; // the last is still on the rack
    const empty = (await state("mining")).bags.filter((b) => b.in === carrier.id && !b.fill).slice(0, rack);
    await tool("mining", { action: "unload", ship: miner.id, carrier: carrier.id, attach: empty.map((b) => b.id) });
    for (const [n, job] of JOBS.entries()) {
      if (job.after !== i) continue;
      const lines = job.lines.map(([what, quality, amount]) => ({ what, quality, amount, expected: cents(amount * job.gives) }));
      const place = job.elsewhere ? there : here;
      await tool("refinery", { action: "start", ship: carrier.id, place, process: processes[n % processes.length], lines, minutes: job.minutes ?? SOON, cost: job.cost });
      if (!job.collected) continue;
      await sleep(SOON * 60_000 + 500);
      const made = (await state("refinery")).jobs.find((j) => j.lines.some((l) => l.what === job.lines[0][0]));
      await tool("refinery", { action: "collect", id: made.id, got: Object.fromEntries(made.lines.map((l) => [l.id, l.expected])) });
    }
  }

  // -- Spacedock: a loadout for the fighter, with other parts on its first mounts
  say("Spacedock");
  const model = cls(FIGHTER);
  const whose = `cls=${model}&ship=${fighter.id}`;
  const dock = await get(`/api/spacedock/ship?${whose}`);
  const armed = (mount) => mount.kind === "WeaponGun" || (mount.on ?? []).some(armed);
  // The guns somebody can change, wherever they sit, the biggest first.
  const all = (mounts) => mounts.flatMap((m) => [...(m.kind === "WeaponGun" && !m.fixed ? [m] : []), ...all(m.on ?? [])]);
  const guns = all(dock.mounts).sort((a, b) => b.most - a.most)[0];
  if (!guns) throw new Error("real: the fighter has no gun to change");
  let loadout = null;
  let crafted = false;
  const parts = [];
  for (const mount of dock.mounts) {
    // (Its guns stay as they came: the clip is of other ones being put on.)
    if (mount.fixed || !mount.has || armed(mount) || parts.length >= SWAPS) continue;
    const fits = (await get(`/api/spacedock/fits?${whose}&at=${encodeURIComponent(mount.at)}${loadout ? `&loadout=${loadout}` : ""}`)).parts;
    const other = fits.filter((p) => !p.now && !p.stock && p.sold);
    // One part that's only crafted, the first time there is one; else the first a shop sells.
    const made = crafted ? null : other.find((p) => !p.sold.shops && p.sold.ways.includes("craft"));
    const part = made ?? other.find((p) => p.sold.shops > 0 && p.sold.ways.includes("buy"));
    if (!part) continue;
    const did = await tool("spacedock", { action: "fit", ...(loadout ? { id: loadout } : { cls: model, ship: fighter.id }), at: mount.spots, part: part.cls });
    loadout ??= did.loadout;
    crafted ||= !!made;
    parts.push({ cls: part.cls, n: mount.spots.length });
  }
  if (!loadout) throw new Error("real: nothing else fits the fighter");
  await tool("spacedock", { action: "rename", id: loadout, name: LOADOUT });

  // -- Requisitions: what the loadout takes, on a list, and the first two of them that a shop
  // sells bought for what the plan says: all but one of the first, brought back to where Han
  // is, and the second, left where it was bought
  say("Requisitions");
  const list = (await tool("shopping", { action: "add_parts", list: null, name: LIST, parts, for: { ship: fighter.id, cls: model } })).list;
  const plan = await tool("shopping", { action: "plan", list });
  const lines = (await state("shopping")).lists.find((l) => l.id === list).lines;
  const sold = lines.filter((l) => plan.offers[l.id]?.way === "buy").slice(0, 2);
  for (const [i, line] of sold.entries()) {
    const offer = plan.offers[line.id];
    const amount = i === 0 && line.left > 1 ? line.left - 1 : line.left;
    await tool("shopping", { action: "got", need: line.id, amount, place: i === 0 ? here : offer.place, price: Math.round(offer.price) });
  }
  if (!sold.length) throw new Error("real: no shop sells a part of the loadout");

  return { miner: miner.name, fighter: fighter.name, guns: guns.at, loadout: LOADOUT, here, part: { id: sold[0].ref, category: sold[0].category } };
}
