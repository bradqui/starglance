// The big-screen and big-fleet check (spec decision 81): the fleet demo with 20 members, on
// screens the pages are not usually looked at on while they are being made. It fails on
// what went unseen for a release: cards that don't fit a screen they should fit (the page
// is zoomed on anything larger than 1080p), and a page that lays itself out far more than
// it should (cards that scroll, where the browser did everything twice on every pass).
//
//   npm run demo      build the demo pages first (public/demo/)
//   npm run screens   check them (CI runs both); SCREENS_SHOTS=<dir> also saves screenshots
//   LANG_TAG=de npm run screens   the same in a language (spec decision 343.1; scripts/fit.mjs),
//                     and then the desktops too: the cockpit in every layout, Settings and the
//                     fleet's views at the four window sizes every change is checked at, each
//                     beside the same page in English, failing on text that's cut off, out of
//                     its box or scrolling sideways in the language and not in English.
//                     LANG_TAG=en-XA is the made-up language (longer words, in brackets);
//                     SCREENS_ONLY=<name> checks only the desktop pages whose name starts with it;
//                     SCREENS_JOBS=<n> looks at that many desktop pages at a time (3; 1 for one after another)
//
// Costs are judged against the same page on the same machine, never against a number of
// milliseconds: a slow CI machine and a fast PC must agree.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { inLang, LANG, textFit, unfit, word } from "./fit.mjs";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PUBLIC = path.join(SITE, "public");
const PORT = Number(process.env.SCREENS_PORT ?? 4193);
const BASE = `http://127.0.0.1:${PORT}`;
const SHOTS = process.env.SCREENS_SHOTS ?? null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const CROWD = 20;
// fits: every card must be on the screen (20 fit all of these); else they flow and scroll.
const SIZES = [
  { name: "1920x1080", width: 1920, height: 1080, fits: true },
  { name: "2560x1440", width: 2560, height: 1440, fits: true },
  { name: "3840x2160", width: 3840, height: 2160, fits: true },
  { name: "1280x720", width: 1280, height: 720, fits: false },
];
/** Layout passes a second with 20 cards live: one a frame at most would be 60, and a pass
 * forced by a script (measuring something just after changing something) comes on top.
 * Every card working out again what fits, every 2 seconds, was 100 more. */
const MAX_PASSES = 90;
/** How much of the layout time may be a scrollbar's doing (see `cost`). */
const MAX_SCROLLBAR_SHARE = 0.6;

if (!fs.existsSync(path.join(PUBLIC, "demo", "index.html"))) {
  console.error("Build the demo first: npm run demo");
  process.exit(2);
}

// The demo's fleet, made 20 strong: its four pilots who stay in their ships, again under
// other names (each in a ship of their own, or they would count as one ship's crew).
const NAMES = ["Rey", "Finn", "Poe", "Jyn", "Cassian", "Riker", "Troi", "Mal", "Gamora", "Crusher", "LaForge", "Wash", "River", "Worf", "Hikaru", "Newt"];
function crowd(data, n) {
  const flying = data.members.filter((m) => m.snaps.length && m.rows[0].ship);
  const members = [...data.members];
  for (let k = 0; members.length < n; k++) {
    const base = flying[k % flying.length];
    const id = `${base.id}_${k}`;
    const own = (row) => (row.ship && row.ship.id ? { ...row, ship: { ...row.ship, id: `${row.ship.id}${k}` } } : row);
    members.push({ ...base, id, name: NAMES[k % NAMES.length], events: [], rows: base.rows.map((row, i) => (i === 0 ? { ...own(row), id, name: NAMES[k % NAMES.length] } : own(row))) });
  }
  return { ...data, members };
}
const fleetJson = JSON.stringify(crowd(JSON.parse(fs.readFileSync(path.join(PUBLIC, "demo", "demo-fleet.json"), "utf8")), CROWD));

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".woff2": "font/woff2", ".woff": "font/woff", ".jpg": "image/jpeg", ".png": "image/png" };
const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (p.endsWith("/")) p += "index.html";
  if (p === "/demo/demo-fleet.json") return void res.writeHead(200, { "Content-Type": "application/json" }).end(fleetJson);
  const file = path.join(PUBLIC, path.normalize(p));
  if (!file.startsWith(PUBLIC) || !fs.existsSync(file)) return void res.writeHead(404).end();
  res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] ?? "application/octet-stream" });
  fs.createReadStream(file).pipe(res);
});
await new Promise((resolve) => server.listen(PORT, "127.0.0.1", resolve));

// The fleet demo sits in a write-up: the board alone, filling the window as the hub's page does.
const WHOLE = "#demo > .frame { position: fixed !important; inset: 0 !important; height: auto !important; min-height: 0 !important; z-index: 1000; border-radius: 0 !important; }";
// Every scrolling box keeps its scrollbar's room: what the page costs with no scrollbar's doing.
const STEADY = "* { scrollbar-gutter: stable !important; }";

// Run in the page: do the cards fit, and is their scrolling area as it should be?
function cards() {
  const el = document.querySelector("#demo > .frame .cards");
  if (!el) return { missing: true };
  let sc = el.parentElement;
  while (sc && !["auto", "scroll"].includes(getComputedStyle(sc).overflowY)) sc = sc.parentElement;
  const slots = [...el.querySelectorAll(":scope > .slot")];
  const bottom = (sc ?? document.documentElement).getBoundingClientRect().bottom;
  return {
    count: slots.length,
    filled: el.classList.contains("filled"),
    zoom: document.documentElement.style.zoom || "1",
    below: slots.filter((s) => s.getBoundingClientRect().bottom > bottom + 1.5).length,
    scrolls: sc ? sc.scrollHeight > sc.clientHeight + 2 : false,
    gutter: sc ? getComputedStyle(sc).scrollbarGutter : "",
    card: slots[0] ? `${slots[0].offsetWidth}×${slots[0].offsetHeight}` : "",
  };
}

// With scrollbars as people have them (Playwright hides them by default, and with them what
// a scrollbar costs).
const browser = await chromium.launch({ ignoreDefaultArgs: ["--hide-scrollbars"] });
let failed = 0;
for (const size of SIZES) {
  const ctx = await browser.newContext({ viewport: { width: size.width, height: size.height }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const name = `fleet, ${CROWD} members, ${size.name}`;
  try {
    const open = async (to, tag) => {
      await to.goto(inLang(`${BASE}/demo/`, tag));
      await to.waitForSelector("#demo > .frame .board", { timeout: 20_000 });
      await to.addStyleTag({ content: WHOLE });
      await to.waitForSelector("#demo > .frame .cards .slot", { timeout: 20_000 });
      await sleep(3000);
    };
    // (In a language: the same cards in English beside them, for what doesn't fit there either.)
    const english = LANG ? ctx.newPage().then(async (e) => (await open(e, null), e)) : null;
    await open(page, LANG);
    const c = await page.evaluate(cards);
    const fit = english ? unfit(await page.evaluate(textFit, "#demo > .frame"), await (await english).evaluate(textFit, "#demo > .frame")) : [];
    await (await english)?.close();
    if (SHOTS) {
      fs.mkdirSync(SHOTS, { recursive: true });
      await page.screenshot({ path: path.join(SHOTS, `fleet-${size.name}.png`) });
    }
    // What laying out costs, over a few seconds of the fleet flying: as the page is, and
    // with every scrollbar's room kept.
    const cdp = await ctx.newCDPSession(page);
    await cdp.send("Performance.enable");
    const read = async () => Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map((m) => [m.name, m.value]));
    const cost = async (seconds) => {
      const a = await read();
      await sleep(seconds * 1000);
      const b = await read();
      return { passes: (b.LayoutCount - a.LayoutCount) / seconds, ms: ((b.LayoutDuration - a.LayoutDuration) / seconds) * 1000 };
    };
    const asIs = await cost(4);
    await page.addStyleTag({ content: STEADY });
    await sleep(1000);
    const steady = await cost(4);
    const share = asIs.ms > 0 ? Math.max(0, 1 - steady.ms / asIs.ms) : 0;

    const problems = [
      c.missing && "no cards on the page",
      !c.missing && c.count < CROWD && `only ${c.count} cards of ${CROWD}`,
      size.fits && !c.filled && `the cards should fit this screen, but they flow (card ${c.card}, page zoom ${c.zoom})`,
      size.fits && c.filled && (c.below || c.scrolls) && `${c.below || "some"} cards are off the bottom of the screen (card ${c.card}, page zoom ${c.zoom}): Cards must measure its room in the page's own pixels`,
      !size.fits && c.filled && "the cards were expected to flow at this size",
      !c.filled && c.scrolls && !/stable/.test(c.gutter) && "the cards scroll, and their area doesn't keep its scrollbar's room (scrollbar-gutter: stable)",
      asIs.passes > MAX_PASSES && `${Math.round(asIs.passes)} layout passes a second (at most ${MAX_PASSES}): something measures the page again and again`,
      share > MAX_SCROLLBAR_SHARE && asIs.ms > 5 && `${Math.round(share * 100)}% of the layout time is a scrollbar's doing (${asIs.ms.toFixed(0)} ms a second, ${steady.ms.toFixed(0)} with every scrollbar's room kept): a scrolling box whose content keeps changing needs scrollbar-gutter: stable`,
      ...fit,
    ].filter(Boolean);
    const facts = `card ${c.card}, zoom ${c.zoom}, ${Math.round(asIs.passes)} passes and ${asIs.ms.toFixed(0)} ms of layout a second`;
    if (problems.length) {
      failed++;
      console.log(`✗ ${name}  (${facts})`);
      for (const p of problems) console.log(`    ${p}`);
    } else console.log(`✓ ${name}  (${c.filled ? "every card fits" : "cards scroll"}; ${facts})`);
  } catch (e) {
    failed++;
    console.log(`✗ ${name}: ${e.message.split("\n")[0]}`);
  }
  await ctx.close();
}
if (LANG) await desktops();
await browser.close();
server.close();
if (failed) {
  console.log(`\n${failed} failed${LANG ? ` in ${LANG}` : ""}. A fleet of ${CROWD} must fit a big screen and cost no more to lay out than a small one (spec decision 81)${LANG ? ", and a language may not cut off text that English shows whole (decision 343.1)" : ""}.`);
  process.exit(1);
}

// -- In a language: the desktops (spec decision 343.1)

/** The cockpit's layouts, Settings, and the fleet's views at the window sizes a change is
 *  checked at, each at a paused moment of the recording, in the language and in English. */
async function desktops() {
  const DESKS = [
    { name: "1920x1080", width: 1920, height: 1080 },
    { name: "1440x900", width: 1440, height: 900 },
    { name: "1366x768", width: 1366, height: 768 },
    { name: "1280x720", width: 1280, height: 720 },
  ];
  const cockpit = (more) => `/demo/cockpit.html?badge=0&live&pause${more}`;
  const fleetView = (key) => async (page, tag) => {
    await page.addStyleTag({ content: WHOLE });
    await page.getByRole("tab", { name: word(key, { how: "start", tag }) }).first().click();
  };
  // (The roster is beside both of the fleet's views.)
  const PAGES = [
    { name: "center", url: cockpit("&layout=center"), wait: ".dash", root: "body" },
    { name: "center-combat", url: cockpit("&layout=center&at=combat"), wait: ".dash", root: "body" },
    { name: "grid", url: cockpit("&layout=grid"), wait: ".dash", root: "body" },
    { name: "grid-combat", url: cockpit("&layout=grid&at=combat"), wait: ".dash", root: "body" },
    { name: "deck", url: cockpit("&layout=deck"), wait: ".dash", root: "body" },
    { name: "deck-combat", url: cockpit("&layout=deck&deck=combat&at=combat"), wait: ".dash", root: "body" },
    { name: "deck-ops", url: cockpit("&layout=deck&deck=ops&at=quantum"), wait: ".dash", root: "body" },
    { name: "deck-foot", url: cockpit("&layout=deck&deck=foot&at=0"), wait: ".dash", root: "body" },
    ...["look", "layout", "display", "alerts"].map((tab) => ({ name: `settings-${tab}`, url: cockpit(`&customize=${tab}`), wait: ".drawer", root: ".drawer" })),
    { name: "fleet-cards", url: "/demo/", wait: "#demo > .frame .cards .slot", root: "#demo > .frame", act: fleetView("fleet.board.tab.cards") },
    { name: "fleet-overview", url: "/demo/", wait: "#demo > .frame .board", root: "#demo > .frame", act: fleetView("fleet.board.tab.overview") },
  ];
  // Each page at each size is looked at by itself, so a few are looked at at once
  // (`SCREENS_JOBS`, 3 unless said: one after another they took over 3 minutes, most of
  // them waiting for a page to settle). What each found is printed in the order above.
  const todo = [];
  for (const size of DESKS) for (const s of PAGES) if (!process.env.SCREENS_ONLY || s.name.startsWith(process.env.SCREENS_ONLY)) todo.push({ size, s });
  const look = async ({ size, s }) => {
    const name = `${s.name} ${size.name}`;
    const ctx = await browser.newContext({ viewport: { width: size.width, height: size.height }, deviceScaleFactor: 1 });
    const open = async (tag) => {
      const page = await ctx.newPage();
      await page.goto(BASE + inLang(s.url, tag));
      await page.waitForSelector(s.wait, { timeout: 20_000 });
      if (s.act) await s.act(page, tag);
      await sleep(2500);
      return page;
    };
    try {
      const [page, english] = await Promise.all([open(LANG), open(null)]);
      if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${s.name}-${size.name}.png`) });
      const problems = unfit(await page.evaluate(textFit, s.root), await english.evaluate(textFit, s.root));
      return problems.length ? [`✗ ${name}`, ...[...new Set(problems)].slice(0, 25).map((p) => `    ${p}`)] : [`✓ ${name}`];
    } catch (e) {
      return [`✗ ${name}: ${e.message.split("\n")[0]}`];
    } finally {
      await ctx.close();
    }
  };
  const jobs = Math.max(1, Number(process.env.SCREENS_JOBS ?? 3) || 1);
  const found = new Array(todo.length);
  let next = 0;
  let printed = 0;
  await Promise.all(
    Array.from({ length: Math.min(jobs, todo.length) }, async () => {
      while (next < todo.length) {
        const i = next++;
        found[i] = await look(todo[i]);
        // (In order: a page's lines wait for the ones before it.)
        for (; printed < todo.length && found[printed]; printed++) {
          if (found[printed][0].startsWith("✗")) failed++;
          for (const line of found[printed]) console.log(line);
        }
      }
    }),
  );
}
