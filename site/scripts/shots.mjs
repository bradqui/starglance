// Screenshots and short clips for the docs, into site/public/shots/. The demo and clips
// groups are made fresh by the Pages workflow on every deploy (gitignored); the app group
// needs a running agent and hub, so it's made here when those screens change and its
// pictures (shots/app/) are committed.
//
//   npm run demo                 build the demo pages first (public/demo/)
//   npm run shots                demo + clips + app (everything)
//   npm run shots -- demo clips  just those groups
//
// Groups:
//   demo   the cockpit and fleet demos (recorded data, no servers)
//   clips  short looping videos (.webm) from the demos, with a poster (.jpg): the cockpit
//          and the fleet playing, and somebody switching designs, making a layout of their
//          own, and making a theme of their own
//   app    the real agent and hub on this PC, for what the demos can't show (Agent
//          settings, problem reports, the hub's admin, wings, Fleet settings, ops, the hangar): a test hub
//          with test sign-in and a stand-in FleetYards (made-up owners), a
//          fake game playing the bundled recordings, and an agent linked to it, all in a
//          temporary folder. The agent gets a fake StarCitizen folder and a made-up handle,
//          and its settings are shown with a generic install path, so nothing from this
//          PC's own game or name ends up in a picture. Takes about two minutes.
//   real   the tools, with real ships, prices, and game data (never run unless named), on
//          records the script makes itself from a made-up scene (real-scene.mjs), and a clip
//          of Spacedock: see realShots below.
//
// Needs Playwright's Chromium once: npx playwright install chromium
// With ffmpeg installed the clips come out about a fifth the size (see film).
// Look at every picture before committing it.

import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, request } from "playwright";
import { fill } from "./real-scene.mjs";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ROOT = path.resolve(SITE, "..");
const PUBLIC = path.join(SITE, "public");
const OUT = path.join(PUBLIC, "shots");
const PORT = 4190;
const BASE = `http://127.0.0.1:${PORT}`;
// "real" is never part of everything: it needs a PC with the game, and its two folders.
const groups = process.argv.slice(2).length ? process.argv.slice(2) : ["demo", "clips", "app"];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
/** SHOTS_ONLY=clip-your-theme,spacedock takes only what it names, of the groups asked for: a
 * clip by its name; of the demos `stills` (the pictures there always were, all of them),
 * `language`, and `share`; an app picture by its name (hub-join), and `looks`; and in the real
 * group a tool by its id, `phone`, `share`, and `clip`. */
const ONLY = process.env.SHOTS_ONLY?.split(",").map((s) => s.trim()).filter(Boolean) ?? [];
const wanted = (what) => !ONLY.length || ONLY.includes(what);

fs.mkdirSync(OUT, { recursive: true });

// -- a static server for public/, as on the docs site

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".woff2": "font/woff2", ".woff": "font/woff", ".jpg": "image/jpeg", ".png": "image/png" };
function serve() {
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    let p = decodeURIComponent(url.pathname);
    if (p.endsWith("/")) p += "index.html";
    const file = path.join(PUBLIC, path.normalize(p));
    if (!file.startsWith(PUBLIC) || !fs.existsSync(file)) {
      res.writeHead(404).end();
      return;
    }
    res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] ?? "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise((resolve) => server.listen(PORT, "127.0.0.1", () => resolve(server)));
}

// In the app pictures: the test hub's address reads as an example one, and the report
// shows a generic Windows version rather than this PC's.
async function tidy(page) {
  await page.evaluate(() => {
    const swap = (s) =>
      s
        .replaceAll("http://127.0.0.1:8190", "https://fleet.example.org")
        .replaceAll("127.0.0.1:8190", "fleet.example.org")
        .replace(/Windows-\d+-[\d.]+-SP\d/g, "Windows-11-10.0.26100-SP0");
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      const v = swap(n.nodeValue ?? "");
      if (v !== n.nodeValue) n.nodeValue = v;
    }
  });
}

async function shot(page, name, opts = {}) {
  // The app's pictures are committed, and one run takes them all: with SHOTS_ONLY, only the
  // ones it names (or whose set it names, `opts.of`) are written, so the rest stay as they are.
  if (name.startsWith("app/") && ONLY.length && !ONLY.includes(name.slice(4)) && !ONLY.includes(opts.of)) return;
  if (name.startsWith("app/")) await tidy(page);
  await shipsIn(page);
  const file = path.join(OUT, `${name}.jpg`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const target = !opts.el ? page : typeof opts.el === "string" ? page.locator(opts.el).first() : opts.el;
  await target.screenshot({ path: file, type: "jpeg", quality: 88, ...(opts.el ? {} : { fullPage: false }) });
  console.log(`  ${name}.jpg  ${Math.round(fs.statSync(file).size / 1024)} KB`);
}

// -- FleetYards' ships, in every picture and clip (decisions 53 and 505.1)

/** The yes to FleetYards (decision 394.1), as a page finds it when it starts: whoever takes
 * these pictures gives it, for every page of this browser, so no picture or clip shows the
 * ship we drew ourselves or the question. What else the browser keeps stays as it is. */
async function sayYes(ctx) {
  await ctx.addInitScript(() => {
    try {
      const kept = JSON.parse(localStorage.getItem("ft.prefs.v1") || "{}");
      if (kept.fleetyards === "on") return;
      localStorage.setItem("ft.prefs.v1", JSON.stringify({ ...kept, fleetyards: "on" }));
    } catch {
      // a page with no storage of its own (about:blank) has no ship either
    }
  });
  return ctx;
}

/** Waits while a ship in 3D is on its way on the page, so a picture never has half a ship or
 * none: its place is there and the drawing hasn't started (at most 8 s: some places never get
 * one), its loading line shows, or one of its files is still being fetched. A page with no
 * ship is through at once. */
async function shipsIn(page, most = 90_000) {
  const now = () =>
    page
      .evaluate(() => ({
        starting: [...document.querySelectorAll(".holo:not(.failed) .view")].some((el) => el.offsetParent && !el.classList.contains("hv")),
        loading: [...document.querySelectorAll(".hv-load")].some((el) => !el.hidden),
      }))
      .catch(() => ({ starting: false, loading: false }));
  const first = await now();
  if (!first.starting && !first.loading && fetching <= 0) return;
  const began = Date.now();
  for (let quiet = 0; quiet < 4 && Date.now() - began < most; ) {
    const s = await now();
    const busy = s.loading || fetching > 0 || (s.starting && Date.now() - began < 8000);
    quiet = busy ? 0 : quiet + 1;
    await sleep(250);
  }
  await sleep(600); // drawn, and settled
}

/** Counts what a browser of the app's pictures is still fetching from outside (FleetYards'
 * ships), as demoContext does for the demos' browsers, so a picture can wait for it. */
function counted(ctx) {
  const open = new Set();
  ctx.on("request", (r) => {
    if (!/^https?:\/\/(?!127\.0\.0\.1[:/])/.test(r.url())) return;
    open.add(r);
    fetching++;
  });
  const done = (r) => open.delete(r) && fetching--;
  ctx.on("requestfinished", done);
  ctx.on("requestfailed", done);
  return ctx;
}

// -- what the demos' pages ask of others

// A cockpit that shows a ship in 3D asks FleetYards for its list of ships, the ship, and each
// kind of gun on it: 13 requests and 17 MB for the demo's ship. Every picture is taken in a
// browser of its own, with nothing kept from the last, so the demos' browsers share what was
// fetched for the length of a run: each address is asked for once, and FleetYards hears from
// a run as it would from one visitor (it runs on donations; decisions 94 and 505.1).
const fetched = new Map();
let fetching = 0;
let outside = null;
async function demoContext(browser, opts) {
  const ctx = await sayYes(await browser.newContext(opts));
  await ctx.route(
    (url) => url.hostname !== "127.0.0.1",
    async (route) => {
      const req = route.request();
      if (req.method() !== "GET") return route.continue();
      fetching++;
      try {
        if (!fetched.has(req.url())) {
          outside ??= await request.newContext();
          fetched.set(
            req.url(),
            outside.fetch(req.url(), { headers: req.headers() }).then(async (r) => {
              const { "content-encoding": _, "content-length": __, ...headers } = r.headers(); // (the body comes unpacked)
              return { status: r.status(), headers, body: await r.body() };
            }),
          );
        }
        await route.fulfill(await fetched.get(req.url()));
      } catch {
        fetched.delete(req.url()); // not kept: the next page asks again
        await route.abort().catch(() => {});
      } finally {
        fetching--;
      }
    },
  );
  return ctx;
}

/** Waits until a ship in 3D is drawn: nothing still being fetched for it, and no loading line
 * under it, for a second. A page with no ship to draw is through in under two. */
async function drawn(page, most = 120_000) {
  const end = Date.now() + most;
  await sleep(700); // a load starts a moment after its page does
  for (let quiet = 0; quiet < 4; ) {
    if (Date.now() > end) return console.log("  (a ship was still loading after two minutes: the picture is taken as it is)");
    const loading = fetching > 0 || (await page.evaluate(() => [...document.querySelectorAll(".hv-load")].some((el) => !el.hidden)));
    quiet = loading ? 0 : quiet + 1;
    await sleep(250);
  }
}

async function ready(page) {
  await page.waitForSelector(".dash", { timeout: 20_000 });
  // (The yes to FleetYards is given before the page starts, sayYes: this is for a page that
  // asks all the same.)
  const ask = page.locator(".dash").getByRole("button", { name: "Show them" }).first();
  if (await ask.isVisible().catch(() => false)) await ask.click();
  await drawn(page);
  await sleep(1500); // fonts, gauges settling
}

// As in a live session (no replay bar), except where the replay bar is the subject.
const cockpit = (q) => `${BASE}/demo/cockpit.html?badge=0&live&${q}`;
const replay = (q) => `${BASE}/demo/cockpit.html?badge=0&${q}`;

// -- the demos

async function demoShots(browser) {
  console.log("demo");
  if (wanted("stills")) await demoStills(browser);
  if (wanted("language")) await languageShots(browser);
  if (wanted("share")) {
    const ctx = await demoContext(browser, { viewport: { width: 1600, height: 1000 }, acceptDownloads: true });
    try {
      const page = await ctx.newPage();
      await page.goto(cockpit("at=192&pause&customize=layout"));
      await ready(page);
      await shareShots(page, "");
    } finally {
      await ctx.close();
    }
  }
}

/** The cockpit in another language (decision 344.1): German picked in Settings → Look, where
 * the Language row says a machine translated it, then the cockpit by itself. */
async function languageShots(browser) {
  const ctx = await demoContext(browser, { viewport: { width: 1600, height: 1000 } });
  const page = await ctx.newPage();
  await page.goto(cockpit("at=192&customize"));
  await ready(page);
  const drawer = page.locator("aside.drawer");
  // The one pick list with every language in it, whatever its label is in the language on show.
  const pick = drawer.locator("select").filter({ has: page.locator('option[value="de"]') }).first();
  await pick.selectOption("de");
  await page.waitForFunction(() => document.documentElement.lang === "de", null, { timeout: 20_000 });
  await sleep(1500);
  await pick.scrollIntoViewIfNeeded(); // (the words over it changed their length)
  await sleep(10_000); // some history under Flight's gauges
  await shot(page, "cockpit-language");
  await ctx.close();
}

/** Sharing a layout as a file, and opening one (decisions 304.1 to 304.4), on a page with
 * Settings open on Layout: the dialog that saves the first of the ready-made layouts, with its
 * picture, then the same file opened, with what's in it and what its Actions buttons do. Each
 * picture is the dialog alone. `to`: where they go ("" for the demos; "tools/" where the agent
 * knows the game's own names for the buttons, which a demo has no game to ask for). */
async function shareShots(page, to) {
  const drawer = page.locator("aside.drawer");
  const more = drawer.locator('button[aria-haspopup="menu"]').first(); // ⋯ beside the first layout
  // Where nothing has been made yet (an agent that's new; the demos come with three), one is
  // made first, from the ready-made Flight, and Settings opened on Layout again.
  if (!(await more.isVisible().catch(() => false))) {
    const fresh = drawer.getByRole("button", { name: "New layout" });
    if (!(await fresh.isVisible().catch(() => false))) await drawer.getByRole("radio", { name: /^Custom/ }).click(); // it's under Custom
    await fresh.click();
    await page.getByRole("radio", { name: /^Flight/ }).first().click();
    await page.getByLabel("Name", { exact: true }).fill("Flight");
    await page.getByRole("button", { name: "Make it" }).click();
    await page.getByRole("button", { name: "Done", exact: true }).click(); // the editor's
    await sleep(800);
    await page.reload();
    await more.waitFor({ timeout: 20_000 });
    await sleep(2500);
  }
  await more.click();
  await page.getByRole("menuitem", { name: /^Share/ }).click();
  const share = page.getByRole("dialog").filter({ has: page.getByRole("button", { name: /^Save the file/ }) });
  await share.waitFor({ timeout: 15_000 });
  await share.locator("input").last().fill("Han"); // Made by
  await sleep(2500); // its picture
  await page.mouse.move(5, 5); // (no button lit by the pointer)
  // The demos' picture is this dialog, and the tools' the next one: it's the same in both here,
  // and only an agent with the game's files names a layout's buttons as the game does. So a demo
  // stops here, and saves no file (in the workflow's browser the file didn't always come).
  if (!to) {
    await shot(page, "share-layout", { el: share });
    await share.getByRole("button", { name: "Cancel" }).click();
    return;
  }
  const [file] = await Promise.all([page.waitForEvent("download", { timeout: 15_000 }), share.getByRole("button", { name: /^Save the file/ }).click()]);
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "starglance-share-"));
  try {
    const kept = path.join(folder, "Flight layout.starglance");
    await file.saveAs(kept);
    await sleep(800);
    const [chooser] = await Promise.all([page.waitForEvent("filechooser", { timeout: 15_000 }), drawer.getByRole("button", { name: /^Open a file/ }).click()]);
    await chooser.setFiles(kept);
    const open = page.getByRole("dialog").filter({ has: page.getByRole("button", { name: "Add it" }) });
    await open.waitFor({ timeout: 15_000 });
    await sleep(2500);
    await page.mouse.move(5, 5);
    await shot(page, `${to}share-open`, { el: open });
    await open.getByRole("button", { name: "Cancel" }).click();
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });
  }
}

async function demoStills(browser) {
  const ctx = await demoContext(browser, { viewport: { width: 1600, height: 1000 } });
  const page = await ctx.newPage();

  // Play a little first, so Trends and Activity have something in them.
  await page.goto(cockpit("at=192"));
  await ready(page);
  await sleep(12_000);
  await shot(page, "cockpit-pilot"); // still playing: a still is a still
  await shot(page, "cockpit-topbar", { el: "header.top" });

  await page.goto(cockpit("at=15&pause"));
  await ready(page);
  await shot(page, "cockpit-on-foot");

  await page.goto(cockpit("at=436&pause"));
  await ready(page);
  await shot(page, "header-warning", { el: "header.top" });

  await page.goto(cockpit("at=600&pause&customize"));
  await ready(page);
  await shot(page, "cockpit-customize");
  // Grid, with its Combat preset (Center stage is the default).
  await page.locator("aside.drawer").getByRole("tab", { name: "Layout" }).click();
  await page.locator("aside.drawer").getByRole("radio", { name: /^Grid/ }).click();
  await page.locator("aside.drawer").getByRole("button", { name: /^Combat/ }).first().click();
  await page.locator("aside.drawer button.done").click();
  // Play into the fight so Flight's history under the gauges has something in it.
  await page.goto(cockpit("at=588"));
  await ready(page);
  await sleep(12_000);
  await shot(page, "cockpit-combat");
  // The Context deck in the fight: it switches to Combat by itself.
  await page.goto(cockpit("at=588&layout=deck"));
  await ready(page);
  await sleep(12_000);
  await shot(page, "cockpit-deck");
  await page.goto(replay("at=600&pause"));
  await ready(page);
  await page.getByRole("button", { name: /Events/ }).first().click();
  await sleep(500);
  await shot(page, "replay-events");
  await ctx.close();

  // Designs, themes, light, a thin window: a fresh context each (preferences live in localStorage).
  for (const [name, q] of [
    ["design-holo", "theme=SL&design=holo"],
    ["design-glass", "theme=SL&design=glass"],
    ["design-instrument", "theme=SL&design=instrument"],
    ["design-bold", "theme=SL&design=bold"],
    ["theme-drake", "theme=DRAK"],
    ["theme-anvil", "theme=ANVL"],
    ["theme-aegis", "theme=AEGS"],
    ["theme-misc", "theme=MISC"],
    ["theme-light", "theme=ORIG&scheme=light"],
  ]) {
    const c = await demoContext(browser, { viewport: { width: 1280, height: 800 } });
    const p = await c.newPage();
    await p.goto(cockpit(`at=190&${q}`));
    await ready(p);
    await sleep(10_000); // some history under Flight's gauges
    await shot(p, name);
    await c.close();
  }
  {
    // As in the app's window, which never has the phone layout.
    const c = await demoContext(browser, { viewport: { width: 520, height: 1000 } });
    const p = await c.newPage();
    await p.goto(cockpit("at=300&pause&phone=0"));
    await ready(p);
    await shot(p, "cockpit-thin");
    await c.close();
  }

  // The fleet demo: the board inside the showcase page.
  const f = await demoContext(browser, { viewport: { width: 1600, height: 1000 } });
  const fp = await f.newPage();
  await fp.goto(`${BASE}/demo/`);
  await fp.waitForSelector("#demo > .frame .board, #demo > .frame main, #demo > .frame section", { timeout: 20_000 });
  await sleep(4000);
  await drawn(fp);
  await shot(fp, "fleet-cards", { el: "#demo > .frame" });
  await fp.locator("#demo > .frame").getByRole("tab", { name: /Overview/ }).click();
  await sleep(1500);
  await shot(fp, "fleet-overview", { el: "#demo > .frame" });
  const fp2 = await f.newPage(); // a fresh load: the hash picks the pilot on start
  await fp2.goto(`${BASE}/demo/#han`);
  await sleep(4000);
  await drawn(fp2);
  await shot(fp2, "fleet-member", { el: "#demo > .frame" });
  await f.close();

  const ph = await demoContext(browser, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true });
  const pp = await ph.newPage();
  await pp.goto(`${BASE}/demo/`);
  await sleep(4000);
  await drawn(pp);
  await shot(pp, "fleet-phone", { el: "#demo > .frame" });
  await ph.close();
}

// -- clips

/** Whether ffmpeg is here. The browser films at a set rate, about 1.7 Mbit a second whatever
 * is on the page; encoded a second time by what's in the picture, a clip of a page is about a
 * fifth the size and looks the same. Without ffmpeg a clip stays as it was filmed. */
const FFMPEG = spawnSync("ffmpeg", ["-version"]).status === 0;

/** Films what `run` does on a page that's already loaded, so a clip starts where its story
 * does and not at an empty page. `size`: the film's, where it's kept smaller than the page. */
async function film(page, name, run, size = page.viewportSize()) {
  const file = path.join(OUT, `${name}.webm`);
  const raw = path.join(os.tmpdir(), `sg-film-${process.pid}-${path.basename(name)}.webm`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  await page.screencast.start({ path: raw, size });
  try {
    await run();
  } finally {
    await page.screencast.stop();
  }
  const small =
    FFMPEG &&
    spawnSync("ffmpeg", ["-v", "error", "-y", "-i", raw, "-c:v", "libvpx-vp9", "-crf", "34", "-b:v", "0", "-row-mt", "1", "-an", file]).status === 0;
  if (!small) fs.copyFileSync(raw, file);
  fs.rmSync(raw, { force: true });
  console.log(`  ${name}.webm  ${Math.round(fs.statSync(file).size / 1024)} KB${small ? "" : " (as filmed: no ffmpeg to make it smaller)"}`);
}

/** A hand for a clip that shows somebody using the page: a pointer drawn on it (a recording
 * has none of its own), moved as a person moves a mouse, eased and in real time, because the
 * film runs while it moves. It goes by the clock and not by a count of steps: on a slow
 * machine (the workflow's draws everything in software) a step takes several times as long,
 * and a move of so many steps made a clip twice its length there. */
async function hand(page, x = 640, y = 650) {
  await page.evaluate(() => {
    const el = document.createElement("div");
    el.innerHTML =
      '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M5 3l14 8.5-6.2 1.3L16 20l-2.6 1.2-3.2-7.1L5 18z" fill="#fff" stroke="#000" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    el.style.cssText =
      "position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform:translate(-100px,-100px);filter:drop-shadow(0 1px 2px rgba(0,0,0,.6))";
    document.documentElement.append(el);
    addEventListener("pointermove", (e) => (el.style.transform = `translate(${e.clientX - 4}px,${e.clientY - 2}px)`), true);
  });
  let at = { x, y };
  await page.mouse.move(x, y);
  const to = async (nx, ny, ms = 650) => {
    const from = at;
    const began = Date.now();
    for (let t = 0; t < 1; ) {
      const now = Date.now();
      t = Math.min(1, (now - began) / ms);
      const e = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
      await page.mouse.move(from.x + (nx - from.x) * e, from.y + (ny - from.y) * e);
      const wait = now + 16 - Date.now();
      if (t < 1 && wait > 0) await sleep(wait);
    }
    at = { x: nx, y: ny };
  };
  const middle = async (target) => {
    const b = await target.boundingBox();
    if (!b) throw new Error("clip: something to point at isn't on the page");
    return [b.x + b.width / 2, b.y + b.height / 2];
  };
  const press = async () => {
    await page.mouse.down();
    await sleep(70);
    await page.mouse.up();
  };
  return {
    to,
    over: async (target, ms) => to(...(await middle(target)), ms),
    click: async (target, ms) => {
      await to(...(await middle(target)), ms);
      await press();
    },
    /** From `target`, held, to that point of the page. */
    drag: async (target, nx, ny, ms = 800) => {
      await to(...(await middle(target)));
      await page.mouse.down();
      await to(nx, ny, ms);
      await sleep(150);
      await page.mouse.up();
    },
  };
}

/** A clip's own browser, since what it changes is saved in the browser it's made in. */
async function staged(browser, size, run) {
  const ctx = await demoContext(browser, { viewport: size });
  try {
    await run(await ctx.newPage());
  } finally {
    await ctx.close();
  }
}

/** Colors from one to another the long way round the wheel, as somebody drags a color picker. */
function sweep(from, to, steps) {
  const hsl = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    const l = (max + min) / 2;
    const d = max - min;
    if (!d) return [0, 0, l];
    const h = max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [h * 60, d / (1 - Math.abs(2 * l - 1)), l];
  };
  const hex = (h, sat, l) => {
    const f = (n) => {
      const k = (n + h / 30) % 12;
      return Math.round(255 * (l - sat * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1))))
        .toString(16)
        .padStart(2, "0");
    };
    return `#${f(0)}${f(8)}${f(4)}`;
  };
  const [a, b] = [hsl(from), hsl(to)];
  const turn = b[0] > a[0] ? b[0] - a[0] : b[0] + 360 - a[0];
  return Array.from({ length: steps }, (_, i) => {
    const t = (i + 1) / steps;
    return i === steps - 1 ? to : hex((a[0] + turn * t) % 360, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t);
  });
}

/** A browser that draws 3D with this PC's graphics card, or null where there's none to use (a
 * workflow's machine) or that browser isn't installed. The pictures' own browser draws 3D in
 * software: a turning ship comes out at some 14 frames a second there, 60 here, and a page with
 * a ship on it answers a click late. It's asked what draws, since a browser told to use a card
 * that isn't there goes back to software without saying so. */
async function cardBrowser() {
  const own = await chromium
    .launch({ channel: "chromium", args: ["--enable-gpu", "--ignore-gpu-blocklist", ...(process.platform === "win32" ? ["--use-angle=d3d11"] : [])] })
    .catch(() => null);
  if (!own) return null;
  const draws = await (async () => {
    const page = await own.newPage();
    return page.evaluate(() => {
      const gl = document.createElement("canvas").getContext("webgl");
      const named = gl?.getExtension("WEBGL_debug_renderer_info");
      return gl && named ? String(gl.getParameter(named.UNMASKED_RENDERER_WEBGL)) : "";
    });
  })().catch(() => "");
  if (draws && !/swiftshader|llvmpipe|software/i.test(draws)) return own;
  await own.close();
  return null;
}

/** The two clips where a ship in 3D is drawn again and again while somebody uses the page
 * (every design, every theme, a theme being made). With FleetYards' real ship, drawn in
 * software, the page answers so late that they came out twice as long on the workflow's
 * machine (31 s and 27 s for 14 s and 12 s). So these two are committed, as the app's pictures
 * are, and filmed only where a graphics card draws: elsewhere the committed ones stay. */
const ON_A_CARD = ["clip-themes", "clip-your-theme"];

async function clips(browser) {
  console.log("clips");
  const card = await cardBrowser();
  try {
    await clipsIn(card ?? browser, !!card);
  } finally {
    await card?.close();
  }
}

async function clipsIn(browser, card) {
  const size = { width: 1280, height: 720 };
  const here = (name) => {
    if (!wanted(name)) return false;
    if (card || !ON_A_CARD.includes(name)) return true;
    console.log(`  ${name}: kept as it's committed (no graphics card draws here)`);
    return false;
  };
  if (wanted("clip-replay")) await staged(browser, size, async (page) => {
    await page.goto(cockpit("at=275"));
    await ready(page);
    await shot(page, "clip-replay");
    await film(page, "clip-replay", () => sleep(9000));
  });
  if (here("clip-themes")) await staged(browser, size, async (page) => {
    await page.goto(cockpit("at=300&pause&customize"));
    await ready(page);
    await shot(page, "clip-themes");
    const drawer = page.locator("aside.drawer");
    await drawer.getByText("Follow the ship").click(); // or the ship's maker wins
    await film(page, "clip-themes", async () => {
      await sleep(600);
      for (const d of ["Holo", "Glass", "Instrument", "Bold", "Precision"]) {
        await drawer.getByRole("radio", { name: d, exact: true }).click();
        await sleep(1400);
      }
      for (const t of ["Drake", "Anvil", "Origin"]) {
        await drawer.getByRole("radio", { name: new RegExp(t, "i") }).first().click();
        await sleep(1400);
      }
    });
  });
  if (wanted("clip-fleet")) await staged(browser, size, async (page) => {
    await page.goto(`${BASE}/demo/`);
    await page.locator("#demo > .frame").scrollIntoViewIfNeeded();
    await sleep(2500);
    await page.evaluate(() => document.querySelector("#demo > .frame")?.scrollIntoView({ block: "start" }));
    await sleep(500);
    await drawn(page);
    await shot(page, "clip-fleet");
    await film(page, "clip-fleet", () => sleep(8000));
  });

  // A layout of your own: a part from the list onto the screen, another way to draw it, a
  // corner pulled to make room, a second part beside it, and Done: the cockpit is that layout.
  // At this size a page is a tablet's, whose ready-made Flight layout has few and large parts.
  if (wanted("clip-your-layout")) await staged(browser, size, async (page) => {
    await page.goto(cockpit("at=192&customize=layout"));
    await ready(page);
    await page.locator("aside.drawer").getByRole("button", { name: "Edit" }).first().click();
    await page.waitForSelector(".board button.slot");
    await sleep(800);
    // Room for the story: the two dials in the middle go, before the film starts.
    for (const name of ["Altitude", "Heading"]) {
      await page.locator(`.board button.slot[aria-label^="${name},"]`).click();
      await page.keyboard.press("Delete");
      await sleep(300);
    }
    const gone = await page.locator(".board button.slot").evaluateAll((all) => all.map((el) => el.getAttribute("aria-label")));
    if (gone.some((label) => /^(Altitude|Heading),/.test(label))) throw new Error("clip-your-layout: the ready-made layout isn't as this clip expects");
    const [cols, rows] = [30, 19]; // a tablet's layout (web/src/lib/custom/model.ts, SCREENS)
    const board = await page.locator(".board").boundingBox();
    const cell = (x, y) => [board.x + (x / cols) * board.width, board.y + (y / rows) * board.height];
    const part = (name) => page.locator("button.item", { hasText: new RegExp(`^${name}`) }).first();
    const mouse = await hand(page);
    await film(page, "clip-your-layout", async () => {
      await sleep(400);
      await mouse.drag(part("G-force"), ...cell(13, 1));
      await sleep(600);
      await mouse.click(page.locator("aside.inspector button", { hasText: /Ring\s*$/ }).first(), 600);
      await sleep(800);
      await mouse.drag(page.locator(".board .corner").nth(3), ...cell(16, 9), 600); // the bottom right one
      await sleep(500);
      await mouse.drag(part("Altitude"), ...cell(20, 1));
      await Promise.all([sleep(900), shot(page, "clip-your-layout")]); // the still, within the pause
      await mouse.click(page.getByRole("button", { name: "Done", exact: true }), 600);
      await mouse.to(640, 690, 500);
      await sleep(2200);
    });
    const made = await page.locator("main").first().innerText();
    if (!/G-FORCE/i.test(made) || !/ALTITUDE/i.test(made)) throw new Error("clip-your-layout: the cockpit doesn't show the layout that was made");
  });

  // A theme of your own: from a ready-made start, one color picked and everything following,
  // another style of gauge, and Done: the cockpit wears it.
  if (here("clip-your-theme")) await staged(browser, size, async (page) => {
    await page.goto(cockpit("at=192&customize"));
    await ready(page);
    const drawer = page.locator("aside.drawer");
    await drawer.getByText("Follow the ship").click(); // or the ship's maker wins
    await drawer.getByRole("button", { name: "New theme" }).click();
    await page.getByRole("radio", { name: /^Nebula/ }).waitFor();
    await sleep(600);
    const mouse = await hand(page, 640, 690);
    await film(page, "clip-your-theme", async () => {
      await sleep(400);
      await mouse.click(page.getByRole("radio", { name: /^Nebula/ }), 550);
      await sleep(300);
      await mouse.click(page.getByRole("button", { name: "Make it" }), 450);
      await page.getByRole("button", { name: /^Accent/ }).waitFor();
      await sleep(600);
      await mouse.click(page.getByRole("button", { name: /^Accent/ }), 550);
      const pick = page.locator('aside.side input[type="color"]').first();
      await pick.waitFor();
      await sleep(350); // it folds open
      await mouse.over(pick, 350);
      // The browser's own color picker isn't part of the page, so no film shows it: the
      // field is handed the colors a drag through it gives, one after the other, as many of
      // them as the page keeps up with in a second. (It ends far from amber and red, which
      // are warnings' colors: the editor says so otherwise.)
      const colors = sweep(await pick.inputValue(), "#ff5fd2", 24);
      for (let began = Date.now(), last = -1, t = 0; t < 1; ) {
        t = Math.min(1, (Date.now() - began) / 900);
        const i = Math.round(t * (colors.length - 1));
        if (i !== last) {
          await pick.evaluate((el, v) => {
            el.value = v;
            el.dispatchEvent(new Event("input", { bubbles: true }));
          }, colors[(last = i)]);
        }
        await sleep(30);
      }
      await sleep(400);
      await mouse.click(page.getByRole("tab", { name: "Gauges" }), 550);
      await sleep(300);
      await mouse.click(page.locator("aside.side button", { hasText: /Instrument\s*$/ }).first(), 450);
      await Promise.all([sleep(1000), shot(page, "clip-your-theme")]); // the still, within the pause
      await mouse.click(page.getByRole("button", { name: "Done", exact: true }), 550);
      await mouse.to(640, 700, 500);
      await sleep(1800);
    });
    if (await page.locator(".note, [role=status]").filter({ hasText: /looks a lot like/ }).count()) throw new Error("clip-your-theme: the color picked is too like a warning's");
  });
}

// -- a stand-in for FleetYards' public API (made-up owners; ship facts only)

const FY_MODELS = [
  ["aegs-gladius", "Gladius", "Aegis", "combat", "small", 0],
  ["anvl-hornet-f7c-mk-ii", "F7C Hornet Mk II", "Anvil", "combat", "small", 2],
  ["anvl-arrow", "Arrow", "Anvil", "combat", "small", 0],
  ["drak-cutlass-black", "Cutlass Black", "Drake", "multi", "medium", 46],
  ["drak-cutlass-red", "Cutlass Red", "Drake", "support", "medium", 12],
  ["crus-c2-hercules", "C2 Hercules", "Crusader", "transport", "large", 696],
  ["misc-freelancer-max", "Freelancer MAX", "MISC", "transport", "medium", 120],
  ["misc-prospector", "Prospector", "MISC", "industrial", "small", 32],
].map(([slug, name, maker, cls, size, cargo]) => ({
  slug, name, scIdentifier: slug.replaceAll("-", "_"), classification: cls, foci: [], crew: { value: 1 },
  manufacturer: { name: maker, shortName: maker, code: slug.slice(0, 4).toUpperCase() },
  metrics: { size, cargo },
}));
const FY_SHIPS = [
  ["Han", "aegs-gladius"], ["Han", "drak-cutlass-black"], ["Lando", "anvl-hornet-f7c-mk-ii"],
  ["Leeloo", "crus-c2-hercules"], ["Leeloo", "drak-cutlass-red"], ["Nyota", "anvl-arrow"],
  ["Picard", "misc-prospector"], ["Picard", "misc-freelancer-max"], ["Kaylee", "aegs-gladius"],
].map(([username, slug]) => ({ username, loaner: false, model: FY_MODELS.find((m) => m.slug === slug) }));
function fleetyards() {
  const page = (items) => ({ items, meta: { pagination: { totalPages: 1, currentPage: 1 } } });
  const server = http.createServer((req, res) => {
    const p = new URL(req.url, "http://x").pathname;
    const body =
      p === "/v1/models" ? page(FY_MODELS)
      : p === "/v1/public/fleets/demo-fleet" ? { name: "Demo Fleet", slug: "demo-fleet", publicFleet: true }
      : p === "/v1/public/fleets/demo-fleet/vehicles" ? page(FY_SHIPS)
      : null;
    res.writeHead(body ? 200 : 404, { "Content-Type": "application/json" }).end(JSON.stringify(body ?? {}));
  });
  return new Promise((resolve) => server.listen(4191, "127.0.0.1", () => resolve(server)));
}

// -- the real agent and hub

function start(name, cmd, args, env = {}) {
  // Elsewhere than Windows, a group of its own: `uv run` doesn't pass a stop on to its Python.
  const proc = spawn(cmd, args, { cwd: ROOT, env: { ...process.env, ...env }, shell: process.platform === "win32", detached: process.platform !== "win32" });
  const log = fs.createWriteStream(path.join(os.tmpdir(), `sg-shots-${name}.log`));
  proc.stdout.pipe(log);
  proc.stderr.pipe(log);
  return proc;
}
/** Python code for `-c`: Windows' shell (on there) needs it in quotes and takes them off;
 * elsewhere there's no shell, and quotes would make it one string that does nothing. */
const py = (code) => (process.platform === "win32" ? `"${code}"` : code);
function run(cmd, args, env = {}) {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, args, { cwd: ROOT, env: { ...process.env, ...env }, shell: process.platform === "win32", stdio: "inherit" });
    p.on("exit", (code) => (code === 0 ? resolve() : reject(new Error(`${cmd} ${args.join(" ")}: exit ${code}`))));
  });
}
async function until(url, ms = 60_000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {
      /* not up yet */
    }
    await sleep(500);
  }
  throw new Error(`${url} didn't come up`);
}
/** An agent answers only pages it connected (spec decision 101): ask it, with its own key
 * (from its STARGLANCE_HOME), for a one-time link, and open that. The browser context is
 * connected from then on. */
async function connect(page, base, home, target = "") {
  const key = fs.readFileSync(path.join(home, "local-secret"), "utf8").trim();
  const r = await fetch(`${base}/api/local/ticket`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Starglance-Secret": key },
    body: JSON.stringify({ target }),
  });
  await page.goto((await r.json()).url);
}
function kill(proc) {
  if (!proc || proc.exitCode !== null) return;
  if (process.platform === "win32") spawn("taskkill", ["/pid", String(proc.pid), "/T", "/F"]);
  else {
    try {
      process.kill(-proc.pid, "SIGTERM");
    } catch {
      proc.kill("SIGTERM");
    }
  }
}

async function appShots(browser) {
  console.log("app (about two minutes)");
  if (!fs.existsSync(path.join(ROOT, "web", "dist", "index.html"))) await run("npm", ["run", "build", "--prefix", "web"]);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "sg-shots-"));
  const hubUrl = "http://127.0.0.1:8190";
  const agentUrl = "http://127.0.0.1:8760";
  /** A wait that only some pictures need: as long as it says when they're taken, short when
   * SHOTS_ONLY asks for others (the pictures after it aren't written then: shot). */
  const wait = (ms, ...needing) => sleep(!ONLY.length || needing.some((n) => ONLY.includes(n)) ? ms : 3000);
  // A made-up game folder: the agent finds it first, so it never reads this PC's own Game.log.
  const live = path.join(tmp, "sc", "StarCitizen", "LIVE");
  fs.mkdirSync(live, { recursive: true });
  fs.writeFileSync(path.join(live, "Data.p4k"), "");
  fs.writeFileSync(
    path.join(live, "Game.log"),
    "<2026-11-25T18:00:00.000Z> [Notice] <Legacy login response> [CIG-net] User Login Success - Handle[Han] - Time[1]\n",
  );
  const agentEnv = { STARGLANCE_HOME: path.join(tmp, "agent") };
  const procs = [];
  let fy = null;
  try {
    procs.push(
      start("hub", "uv", ["run", "python", "-m", "starglance_hub"], {
        HUB_DEV_LOGIN: "1",
        HUB_DATA_DIR: path.join(tmp, "hub"),
        HUB_PORT: "8190",
        HUB_URL: hubUrl,
        HUB_ORG_NAME: "Demo Fleet",
        HUB_WEB_DIR: path.join(ROOT, "web", "dist"),
        HUB_FLEETYARDS_API: "http://127.0.0.1:4191",
      }),
    );
    procs.push(start("game", "uv", ["run", "python", "tools/replay.py", "--port", "2953"]));
    fy = await fleetyards();
    await until(`${hubUrl}/api/health`);

    // The admin, and a few members (test sign-in by name).
    const admin = counted(await sayYes(await browser.newContext({ viewport: { width: 1400, height: 900 } })));
    const ap = await admin.newPage();
    await ap.goto(`${hubUrl}/auth/dev?name=Leia`);
    for (const name of ["Leeloo", "Nyota", "Lando"]) {
      const c = await browser.newContext();
      await (await c.newPage()).goto(`${hubUrl}/auth/dev?name=${name}`);
      await c.close();
    }
    const inv = await (await ap.request.post(`${hubUrl}/api/admin/invites`, { data: { uses: 5, days: 7 }, headers: { Origin: hubUrl } })).json();
    const invite = inv.url ?? inv.link ?? inv.invite;
    if (!invite) throw new Error(`No invite link in ${JSON.stringify(inv)}`);

    // Han links a PC called "Gaming PC" (not this PC's name) and starts the agent.
    // Every PC name the pictures show is "Gaming PC" (the link command and the Link this PC dialog).
    const link =
      "import sys, starglance.fleetlink as f, starglance.control as c; f.machine_name = c.machine_name = lambda: 'Gaming PC'; " +
      "from starglance.__main__ import main; main(sys.argv[1:])";
    await run("uv", ["run", "python", "-c", py(link), "link", invite, "--name", "Han", "--path", path.join(tmp, "sc", "StarCitizen")], agentEnv);
    procs.push(
      start("agent", "uv", ["run", "python", "-c", py(link), "run", "--path", path.join(tmp, "sc", "StarCitizen"),
        "--channel", "LIVE", "--game-port", "2953", "--ui-port", "8760"], agentEnv),
    );
    await until(`${agentUrl}/api/mode`);
    // Two more players with Starglance running (recordings), so the Command view has live
    // checks to show: Chani in a ship, Spock on foot.
    for (const [i, name, recording] of [[1, "Chani", "cruise-nav-scm"], [2, "Spock", "on-foot"]]) {
      const env = { STARGLANCE_HOME: path.join(tmp, `agent-${name}`) };
      await run("uv", ["run", "python", "-c", py(link), "link", invite, "--name", name, "--no-browser"], env);
      procs.push(
        start(`agent-${name}`, "uv", ["run", "python", "-c", py(link), "run", "--replay",
          path.join("fixtures", `${recording}.jsonl.gz`), "--uplink", "--ui-port", String(8770 + i)], env),
      );
    }

    // Wings: two standing wings (Han leads Blackjack), a pick-up wing for tonight, an officer,
    // and someone asking to join.
    const call = async (who, method, p, data) => {
      const r = await who.request.fetch(`${hubUrl}${p}`, { method, data, headers: { Origin: hubUrl } });
      if (!r.ok()) throw new Error(`${method} ${p}: ${r.status()} ${await r.text()}`);
      return r.json();
    };
    const as = async (name) => {
      const c = await browser.newContext();
      await (await c.newPage()).goto(`${hubUrl}/auth/dev?name=${name}`);
      return c;
    };
    const picard = await as("Picard");
    const ids = Object.fromEntries((await call(ap, "GET", "/api/admin/members")).map((m) => [m.name, m.id]));
    // The org's ranks (Leia the admin an admiral, Leeloo a lieutenant, so an officer), shown by
    // names everywhere. Everyone else keeps the member level.
    const ranks = await call(ap, "PUT", "/api/admin/ranks", { ranks: [
      { key: "a", name: "Admiral", short: "ADM", level: "admin" },
      { key: "c", name: "Captain", short: "CPT", level: "officer" },
      { key: "l", name: "Lieutenant", short: "LT", level: "officer" },
      { key: "p", name: "Pilot", short: "PLT", level: "member" },
      { key: "r", name: "Recruit", short: "RCT", level: "member", starting: true },
    ] });
    const rank = Object.fromEntries(ranks.map((r) => [r.name, r.id]));
    for (const [n, r] of [["Leia", "Admiral"], ["Leeloo", "Lieutenant"], ["Han", "Pilot"], ["Nyota", "Pilot"], ["Chani", "Pilot"],
      ["Lando", "Recruit"], ["Spock", "Recruit"], ["Picard", "Recruit"]]) {
      if (ids[n]) await call(ap, "PATCH", `/api/admin/members/${ids[n]}`, { rank: rank[r] });
    }
    const blk = await call(ap, "POST", "/api/wings", {
      name: "Blackjack", tag: "BLK", colour: "cyan", lead: ids.Han,
      description: "Light fighters. Escort for cargo nights.", voice: "https://discord.com/channels/1/2",
    });
    for (const n of ["Lando", "Leeloo"]) await call(ap, "PUT", `/api/wings/${blk.id}/members/${ids[n]}`);
    await call(ap, "POST", "/api/wings", { name: "Medevac", tag: "MED", colour: "pink", lead: ids.Nyota, description: "Medical runs and rescues." });
    await call(picard, "PUT", `/api/wings/${blk.id}/members/${ids.Picard}`);
    await call(picard, "POST", "/api/wings", { kind: "pickup", name: "Salvage crew", tag: "SLV", colour: "orange" });
    await picard.close();

    // FleetYards on, and an op: Han commands, Leeloo hauls, a fighter place is still open.
    await call(ap, "PUT", "/api/admin/settings", { fleetyards_fleet: "demo-fleet" });
    const starts = Math.ceil((Date.now() + 26 * 3600e3) / 1800e3) * 1800e3;
    const op = await call(ap, "POST", "/api/ops", {
      title: "Cargo night", kind: "cargo", starts_at: starts, length_min: 120, meeting: "Seraphim Station", region: "US",
      notes: "Hauling from Seraphim to Area18.\nEscorts stay within 5 km. Comms on #ops.", commander: ids.Han,
      wings: [
        { key: "c", name: "Cargo", tag: "CGO", colour: "green", lead: ids.Leeloo },
        { key: "e", name: "Escort", tag: "ESC", colour: "violet", lead: ids.Han, standing: blk.id },
        { key: "m", name: "Medical", tag: "MED", colour: "pink" },
      ],
      slots: [
        { key: "h", wing: "c", role: "Hauler pilot", ship_kind: "kind", ship: "transport//96", count: 1 },
        { key: "g", wing: "c", parent: "h", role: "Turret gunner", ship_kind: "crew", count: 2 },
        { key: "f", wing: "e", role: "Fighter pilot", ship_kind: "kind", ship: "combat/small/", count: 3 },
        { key: "md", wing: "m", role: "Medic", ship_kind: "model", ship: "Drake Cutlass Red", count: 1 },
      ],
      objectives: [
        { wing: "c", text: "Load 96 SCU at Seraphim" },
        { wing: "c", text: "Jump to Area18" },
        { wing: "c", text: "Unload at Riker Memorial" },
        { wing: "e", text: "Clear the route", auto: { kind: "kills", value: 2 } },
        { wing: "e", text: "Escort the hauler to Area18" },
      ],
      post: true,
    });
    const slotOf = (role) => op.slots.find((s) => s.role === role).id;
    for (const [name, body] of [
      ["Chani", { slot: slotOf("Hauler pilot"), answer: "going", ship: "Crusader C2 Hercules" }],
      ["Spock", { slot: slotOf("Turret gunner"), answer: "going" }],
      ["Han", { slot: slotOf("Fighter pilot"), answer: "going", ship: "Aegis Gladius" }],
      ["Lando", { slot: slotOf("Fighter pilot"), answer: "going", ship: "Anvil F7C Hornet Mk II" }],
      ["Nyota", { slot: slotOf("Turret gunner"), answer: "maybe", note: "might be late" }],
      ["Picard", { answer: "cant" }],
    ]) {
      const c = await as(name);
      await call(c, "PUT", `/api/ops/${op.id}/signup`, body);
      await c.close();
    }
    await call(ap, "POST", "/api/ops", {
      title: "Bunker sweep", kind: "combat", starts_at: starts + 3 * 86400e3, length_min: 180, meeting: "Everus Harbor",
      region: "EU", commander: ids.Han, wings: [], slots: [], post: true,
    });

    const agent = counted(await sayYes(await browser.newContext({ viewport: { width: 1400, height: 900 } })));
    // Show a generic install, whatever the agent found.
    await agent.route("**/api/agent/settings", async (route) => {
      const res = await route.fetch();
      const body = await res.json();
      body.installs = [{ channel: "LIVE", path: "C:\\Program Files\\Roberts Space Industries\\StarCitizen\\LIVE", telemetry: true, current: true }];
      body.suggested_name = "Han";
      await route.fulfill({ response: res, json: body });
    });
    const page = await agent.newPage();
    await connect(page, agentUrl, agentEnv.STARGLANCE_HOME);
    await ready(page);
    console.log("  waiting 70 s for a minute of play in the recent buffer");
    await wait(70_000, "report-pick", "report-preview");

    await page.goto(`${agentUrl}/?customize=agent`);
    await ready(page);
    await shot(page, "app/agent-settings", { el: "aside.drawer" });
    await page.locator("aside.drawer button.done").click();

    await page.request.post(`${agentUrl}/api/agent/report/mark`, { data: {}, headers: { Origin: agentUrl } });
    await sleep(1200);
    await shot(page, "app/topbar-marked", { el: "header.top" });
    await page.getByRole("button", { name: /marked/ }).first().click();
    await sleep(1500);
    await shot(page, "app/report-pick");
    await page.locator("textarea").first().fill("It showed two quantum jumps for one jump.");
    await page.getByRole("button", { name: /Preview|Next|Check/ }).last().click();
    await sleep(4000);
    await shot(page, "app/report-preview");
    await page.getByRole("button", { name: /^Send/ }).first().click();
    await sleep(2500);

    await page.goto(`${agentUrl}/#fleet`);
    await sleep(3500);
    await shot(page, "app/cockpit-fleet-view");

    // Your own wings, from the app: the Wings dialog (join, leave, fly with).
    await page.locator("header .me .hd-btn").click();
    await page.getByRole("menuitem", { name: "Wings" }).click();
    await sleep(1200);
    await shot(page, "app/cockpit-wings");
    await page.keyboard.press("Escape");

    // Signing up for an op from the app: your FleetYards ships, ticked when they fit.
    await page.getByRole("tab", { name: /Ops/ }).click();
    await sleep(800);
    await page.locator(".card", { hasText: "Cargo night" }).click();
    await sleep(800);
    await page.locator("tr.slot td:first-child", { hasText: "Fighter pilot" }).click();
    await sleep(500);
    await shot(page, "app/cockpit-op");
    await page.getByRole("tab", { name: /Cards/ }).click();

    // Fleet settings: what the app opens in its own window (the hub's /manage, signed in
    // with a one-time link), sized like that window.
    const opened = await (await page.request.post(`${agentUrl}/api/fleet/open`, { headers: { Origin: agentUrl } })).json();
    const settings = await browser.newContext({ viewport: { width: 1000, height: 740 } });
    const sp = await settings.newPage();
    await sp.goto(`${opened.url}?next=${encodeURIComponent("/manage#wings")}`);
    await sleep(2500);
    await shot(sp, "app/fleet-settings");
    await settings.close();

    // The hub, as the admin.
    await ap.goto(`${hubUrl}/?admin`);
    await sleep(2000);
    await shot(ap, "app/hub-admin-members");
    for (const [tab, name] of [["Ranks", "app/hub-admin-ranks"], ["Invites", "app/hub-admin-invites"], ["Reports", "app/hub-admin-reports"]]) {
      await ap.getByRole("tab", { name: new RegExp(`^${tab}`) }).first().click();
      await sleep(1200);
      if (tab === "Reports") {
        await ap.getByRole("button", { name: /^View/ }).first().click();
        await sleep(1200);
      }
      await shot(ap, name);
    }
    await ap.goto(`${hubUrl}/?account`);
    await sleep(2000);
    await shot(ap, "app/hub-account");

    // Officers and pick-up wings, under Admin -> Settings (on the Fleet settings page).
    await ap.goto(`${hubUrl}/manage#admin/settings`);
    await sleep(2000);
    await shot(ap, "app/hub-admin-settings");
    // Wings on the hub's page, as the admin (the request to join is waiting).
    await ap.goto(`${hubUrl}/?wings`);
    await sleep(2500);
    await ap.locator(".pick", { hasText: "Blackjack" }).click();
    await sleep(800);
    await shot(ap, "app/hub-wings");
    await ap.keyboard.press("Escape");

    // Ops on the hub's page: the list, an op, the planner; and the hangar from FleetYards.
    await ap.goto(`${hubUrl}/#op=${op.id}`);
    await sleep(2500);
    await shot(ap, "app/op-page");
    await ap.getByRole("button", { name: "‹ Ops" }).click();
    await sleep(800);
    await shot(ap, "app/ops-list");
    await ap.locator(".card", { hasText: "Cargo night" }).click();
    await sleep(800);
    await ap.getByRole("button", { name: "Change" }).click();
    await sleep(1000);
    await shot(ap, "app/op-planner");
    await ap.keyboard.press("Escape");
    await ap.getByRole("tab", { name: "Hangar" }).click();
    await sleep(1200);
    await shot(ap, "app/hangar");
    await ap.getByRole("radio", { name: "Owner" }).click();
    await sleep(600);
    await shot(ap, "app/hangar-owners");
    await ap.getByRole("radio", { name: "Type" }).click();

    // On the night: the op starts, the commander calls a ready check; the op's own tab
    // (Overview, then Readiness) on the hub's page, and in the commander's app.
    // Han commands it: once it's live, the admin (Leia) only watches (decision 42).
    const han = await as("Han");
    await call(han, "POST", `/api/ops/${op.id}/start`);
    await call(han, "POST", `/api/ops/${op.id}/ready-check`);
    // Cargo's first objective done, with a note (decision 45).
    const loaded = op.objectives.find((o) => o.text.startsWith("Load"));
    await call(han, "PUT", `/api/ops/${op.id}/objectives/${loaded.id}`, { done: true, note: "96 SCU aboard" });
    await han.close();
    for (const name of ["Lando", "Chani", "Han"]) {
      const c = await as(name);
      await call(c, "PUT", `/api/ops/${op.id}/ready`, { ready: true });
      await c.close();
    }
    await ap.goto(`${hubUrl}/?board`); // past the "set up Starglance" steps (no PC linked)
    await sleep(2500);
    await ap.getByRole("tab", { name: op.title }).click();
    await sleep(1200);
    await shot(ap, "app/op-overview");
    await ap.getByRole("tab", { name: "Readiness" }).click();
    await sleep(800);
    await shot(ap, "app/command");
    // The fleet while it runs: On ops in the top bar, the roster by op, wings and activity.
    await ap.getByRole("tab", { name: "Overview", exact: true }).first().click();
    await sleep(800);
    await shot(ap, "app/fleet-live");
    await page.goto(`${agentUrl}/#fleet`);
    await sleep(3500);
    await page.getByRole("tab", { name: op.title }).click();
    await sleep(1200);
    await shot(page, "app/cockpit-command");

    // The op runs a little over a minute (the hub notes who's flying each minute), then ends:
    // its after-action report.
    console.log("  waiting 70 s for the op to run");
    await wait(70_000, "op-report");
    const ender = await as("Han");
    await call(ender, "POST", `/api/ops/${op.id}/end`);
    await ender.close();
    await ap.goto(`${hubUrl}/#op=${op.id}`);
    await sleep(2500);
    await shot(ap, "app/op-report");
    await ap.getByRole("tab", { name: /Overview/ }).click();

    // The invite page, as a new member sees it.
    // As on Windows, whatever runs this: the setup steps are Windows' (SetupPC.svelte).
    const windowsUA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
    const guest = await browser.newContext({ viewport: { width: 1280, height: 800 }, userAgent: windowsUA });
    const gp = await guest.newPage();
    await gp.goto(invite);
    await sleep(2000);
    await shot(gp, "app/hub-join");

    // Joined: the setup steps, then Link this PC and the app's dialog (cancelled after).
    await gp.getByLabel(/Your name in the fleet/).fill("Murph");
    await gp.getByRole("button", { name: "Join" }).click();
    await gp.waitForURL(`${hubUrl}/`);
    await sleep(1500);
    await shot(gp, "app/hub-welcome");
    const made = gp.waitForResponse((r) => r.url().endsWith("/api/me/pc-link"));
    await gp.getByRole("button", { name: "Link this PC" }).click();
    const { url: pcLink } = await (await made).json();
    // A PC that's new to the fleet (its own agent, no game yet), as a new member's is.
    const freshUrl = "http://127.0.0.1:8761";
    procs.push(
      start("agent2", "uv", ["run", "python", "-c", py(link), "run", "--path", path.join(tmp, "sc", "StarCitizen"),
        "--channel", "LIVE", "--ui-port", "8761"], { STARGLANCE_HOME: path.join(tmp, "agent2") }),
    );
    await until(`${freshUrl}/api/mode`);
    const fresh = await agent.newPage();
    await connect(fresh, freshUrl, path.join(tmp, "agent2"));
    await sleep(1500);
    // As the app hands it over (it sends its run's secret; here, the page's own origin).
    await fresh.request.post(`${freshUrl}/api/app/link`, { data: { url: pcLink }, headers: { Origin: freshUrl } });
    // The agent checks the link with the hub first: wait for its question, not a set time.
    await fresh.getByRole("button", { name: "Cancel" }).waitFor({ timeout: 20_000 });
    await sleep(600);
    await shot(fresh, "app/link-this-pc");
    await fresh.getByRole("button", { name: "Cancel" }).click();

    // A member's own look on the fleet's views (decisions 307.1 to 307.3): Han makes a theme of
    // his own, is asked who in the fleet gets what he made, and the fleet's page then shows his
    // card and his dashboard the way he made them, to Leia. Last of all, since his cockpit wears
    // the theme from here on.
    if (wanted("looks")) {
      const of = { of: "looks" };
      await fresh.close();
      await page.bringToFront();
      await page.goto(`${agentUrl}/?customize`);
      await ready(page);
      const drawer = page.locator("aside.drawer");
      await drawer.getByText("Follow the ship").click(); // or the ship's maker wins
      await drawer.getByRole("button", { name: "New theme" }).click();
      await page.getByRole("radio", { name: /^Nebula/ }).click();
      await page.getByRole("button", { name: "Make it" }).click();
      await page.getByRole("tab", { name: "Gauges" }).click();
      await page.locator("aside.side button", { hasText: /Instrument\s*$/ }).first().click();
      await sleep(600);
      await page.getByRole("button", { name: "Done", exact: true }).click();
      // Asked once there's something of his own to show, and nothing else is open.
      const ask = page.getByRole("dialog").filter({ has: page.getByRole("radio", { name: "Can save" }) });
      await ask.waitFor({ timeout: 30_000 });
      await shipsIn(page);
      await sleep(1500);
      await shot(page, "app/looks-question", of);
      await ask.getByRole("radio", { name: "Can save" }).click(); // so the fleet's page has its Looks tab
      await ask.getByRole("button", { name: "Save", exact: true }).click();
      await ask.waitFor({ state: "hidden", timeout: 15_000 });
      await sleep(5000); // to the hub, and from it to its pages
      await ap.bringToFront();
      await ap.goto(`${hubUrl}/?board`); // past the "set up Starglance" steps (no PC linked)
      await sleep(2500);
      await ap.getByRole("tab", { name: "Cards", exact: true }).click();
      await sleep(5000);
      await shot(ap, "app/fleet-looks", of);
      await ap.goto(`${hubUrl}/?board#m=${ids.Han}`);
      await ap.reload();
      await sleep(6000);
      await shot(ap, "app/fleet-look-member", of);
    }
  } finally {
    procs.forEach(kill);
    fy?.close();
    await sleep(1500);
    fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 });
  }
}

// -- the tools, on real data (decision 505.1)

// A picture of the app on the website may show real ships, prices, and game data: FleetYards'
// 3D ships and pictures, UEX's price lists, and what the agent reads from the game's own files.
// None of that is in this repository as data, so the pictures are taken on a PC that has the
// game:
//
//   SHOTS_HOME=<folder> SHOTS_GAME=<...\StarCitizen\LIVE> npm run shots -- real
//
// SHOTS_GAME is the game's own folder, for its data file only (`starglance installs` lists
// them). The agent is given a made-up game folder with a link to that file and a Game.log of
// its own, so it reads the game's ships, parts, and recipes, and nothing of what this PC's
// player did: no handle, no purchases, no ships boarded. (The link needs Windows' Developer
// Mode, or a terminal run as administrator.)
//
// SHOTS_HOME holds only what came from outside, so nothing is asked for twice: the yes to UEX's
// price lists and to FleetYards (`public-lists.json`, as an agent writes it when both are
// switched on in the Market with this folder as its STARGLANCE_HOME, never the real one), and
// what the agent downloaded or read since (the folders in KEPT). It needs no records: of a
// SHOTS_HOME only those are copied, into a temporary folder, and the tools' records are made
// there on every run by real-scene.mjs, a made-up scene entered through the tools' own routes.
// So what the pictures show never depends on what somebody filled in by hand, and nothing that
// lets somebody in (a key, a fleet's link, a device) is ever in the copy. While they're taken:
//   - UEX is asked only as for any player: a list is downloaded again when UEX's own time for
//     it has passed, never twice in a run, and what was downloaded is put back in the folder,
//     so a second run the same day asks for nothing (UEX runs on donations);
//   - FleetYards is asked only for the ships and pictures the pages open, and a ship's mounts
//     are put back in the folder the same way;
//   - the game's data file is read as the agent reads it, and nothing of the game is changed:
//     the made-up folder has no settings of the game's, so there are none to touch;
//   - nothing is sent to a fleet, no action is used, and no screenshot of the game's is read.
// The pictures go to shots/tools/. Look at every one before committing it: no handle, PC
// name, or folder of this PC's, and no more of the game's own text than a line or two.
// The scene names four ships and four ores, the ones the guide and the tests name; every
// part, shop, and place is picked when it's run, from what the agent answers (real-scene.mjs).
// Here a page is opened by what the scene made, or by what's first on it.
//
// After the pictures, one clip (clip-spacedock.webm, and its still): the fighter turned a
// little, a gun picked on the ship itself, and two other guns put on. It's made in a browser
// of its own, so FleetYards is asked for that one ship once more, and what it changes is in
// the temporary folder only. Watch all of it before committing it, as every picture is looked
// at.
//
// SHOTS_ONLY=spacedock,clip takes only what it names (`phone`: the tools on a phone; `share`:
// sharing a layout and opening the file; the tools by their ids: mining, refinery,
// finder, shopping, spacedock, cargo; and `clip`), for working on one without asking for the
// rest again.
/** The yes to UEX's lists and to FleetYards, as the agent keeps it. */
const YES = "public-lists.json";
/** What the agent keeps of others' data and of the game's files: copied in, and put back
 * after a run. */
const KEPT = ["public-lists", "mounts", "ships", "recipes", "loot", "goods", "contracts", "names", "descriptions"];
/** The agent's port; SHOTS_PORT is for a PC where something else has it. */
const REAL_PORT = process.env.SHOTS_PORT ?? "8762";
const TOOLS = "section.tools";
const literal = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** A tool's page, in a browser this agent has connected. */
async function openTool(page, agentUrl, id) {
  await page.evaluate((tool) => localStorage.setItem("sg.tool", tool), id);
  await page.goto(`${agentUrl}/#tools`);
  await page.reload();
  await page.waitForSelector(TOOLS, { timeout: 20_000 });
}

/** The yes to FleetYards, where a page asks: whoever takes these pictures gives it. */
async function yes(page) {
  const ask = page.locator(TOOLS).getByRole("button", { name: "Yes, show them" }).first();
  if (await ask.isVisible().catch(() => false)) await ask.click();
}

/** How many lines of the game's own words about an opened item are in the picture, which is
 * what's on the screen: a picture may have a line or two of them (decision 505.1). */
async function prose(page) {
  const words = page.locator(`${TOOLS} section.text .words`).first();
  if (!(await words.count())) return 0;
  return words.evaluate((el) => {
    const all = document.createRange();
    all.selectNodeContents(el);
    const lines = new Set();
    for (const r of all.getClientRects()) {
      // (A line that's scrolled away has something else, or nothing, where it would be.)
      const there = document.elementFromPoint(r.left + Math.min(r.width / 2, 20), r.top + r.height / 2);
      if (there && el.contains(there)) lines.add(Math.round(r.top));
    }
    return lines.size;
  });
}
/** Opens these one after the other, five at most (each asks FleetYards for a picture), until
 * the game says no more than two lines about the one that's open; that one stays open.
 * `first`: one to try before them. */
async function openShort(page, items, first = null) {
  const tries = [...(first && (await first.count()) ? [first.first()] : []), ...Array.from({ length: Math.min(5, await items.count()) }, (_, i) => items.nth(i))];
  for (const item of tries.slice(0, 5)) {
    if (!(await item.click({ timeout: 5000 }).then(() => true, () => false))) break;
    await sleep(2500);
    await yes(page);
    await sleep(3500);
    if ((await prose(page)) <= 2) break;
  }
}
/** A picture of an opened item, and a word when it has more of the game's text than that. */
async function itemShot(page, name) {
  const lines = await prose(page);
  await shot(page, name);
  if (lines > 2) console.log(`  ^ ${lines} lines of the game's own text: a picture may have two (decision 505.1)`);
}

/** Each tool's pictures: its first page as the scene left it, then what that leads to. */
const TOOL_SHOTS = {
  // A session running: the mining ship with its pods on, the carrier with what was unloaded.
  mining: async (page) => {
    await shot(page, "tools/quarry");
  },
  // A job that's ready, one still running, and where the ore aboard would give the most, from
  // the refinery Han is at (the game isn't running to say so).
  refinery: async (page, scene) => {
    const best = page.locator(`${TOOLS} section.best`);
    await best.locator("input").first().fill(scene.here);
    await best.locator(".head").waitFor({ timeout: 15_000 });
    await page.locator(`${TOOLS} .label`).first().click(); // out of the field, and its list shut
    await sleep(800);
    await shot(page, "tools/refinery");
    await best.locator("summary").click();
    await sleep(800);
    await shot(page, "tools/refinery-compare");
  },
  // The sections; then what fits the fighter, of the kind the list's first part is; then
  // that part, opened: its picture, what it does, and its shops.
  finder: async (page, scene) => {
    await shot(page, "tools/market");
    await page.locator(`${TOOLS} select`).filter({ has: page.locator("option", { hasText: scene.fighter }) }).first().selectOption({ label: scene.fighter });
    await sleep(2500);
    await page.locator(`${TOOLS} button.set-btn.small`).filter({ hasText: new RegExp(`^${literal(scene.part.category)}`) }).first().click();
    await page.waitForSelector(`${TOOLS} button.item[data-id]`, { timeout: 15_000 });
    await sleep(1500);
    await shot(page, "tools/market-list");
    // The list's own part first, then the others from the top.
    await openShort(page, page.locator(`${TOOLS} button.item[data-id]`), page.locator(`${TOOLS} button.item[data-id="${scene.part.id}"]`));
    await itemShot(page, "tools/market-item");
    // Further down the same part: every shop that sells it.
    await page.locator(`${TOOLS} section.way`).first().evaluate((el) => el.scrollIntoView({ block: "start" }));
    await sleep(800);
    await shot(page, "tools/market-shops");
  },
  // The list: what's on it, where to go for the rest, and one of its parts opened.
  shopping: async (page) => {
    await shot(page, "tools/requisitions-list");
    await page.locator(TOOLS).getByRole("radio", { name: "How" }).click();
    await page.waitForSelector(`${TOOLS} section.step`, { timeout: 15_000 });
    await sleep(1200);
    await shot(page, "tools/requisitions");
    await openShort(page, page.locator(`${TOOLS} section.step .go`).filter({ has: page.getByRole("button", { name: "Mark obtained" }) }).locator("button.link"));
    await itemShot(page, "tools/requisitions-line");
  },
  // The fighter in 3D with the scene's loadout; its biggest guns' mount, with the guns that
  // fit it; and the first other one of those opened, held against the gun that's on. Where the
  // game says more than two lines about it, the page is scrolled past them, to the figures.
  spacedock: async (page, scene) => {
    await page.locator(`${TOOLS} button.ship`).filter({ hasText: scene.fighter }).first().click();
    await sleep(4000);
    await yes(page);
    await page.locator(TOOLS).getByRole("tab", { name: scene.loadout }).click({ timeout: 30_000 });
    await sleep(20_000); // the mounts, then the model
    await shot(page, "tools/spacedock-ship");
    await page.locator(`${TOOLS} button.row[data-at="${scene.guns}"]`).click();
    await page.waitForSelector(`${TOOLS} button.item`, { timeout: 15_000 });
    await sleep(3000);
    await shot(page, "tools/spacedock-mount");
    await page.locator(`${TOOLS} button.item`).filter({ hasNotText: /Craft|In this loadout/ }).filter({ visible: true }).first().click();
    await sleep(2500);
    await yes(page);
    await sleep(2500);
    if ((await prose(page)) > 2) {
      await page.locator(`${TOOLS} section.text`).first().evaluate((el) => el.nextElementSibling?.scrollIntoView({ block: "start" }));
      await sleep(800);
    }
    await itemShot(page, "tools/spacedock-part");
  },
  // Everything Han has, by where it is.
  cargo: async (page) => {
    await shot(page, "tools/ledger");
  },
};

/** The clip is filmed on a page with room for the ship between its mounts, and kept smaller. */
const CLIP_PAGE = { width: 1600, height: 900 };
const CLIP_SIZE = { width: 1280, height: 720 };

/** Where a mount's places are on the page, as the stage itself draws them: the dots its lines
 * to the ship end in, which follow the ship as it turns. */
async function placesOn(page, at) {
  return page.locator(`${TOOLS} .stage .sight > svg`).evaluate((svg, root) => {
    const box = svg.getBoundingClientRect();
    const dots = svg.querySelector(`g[data-at="${root}"] .dot`)?.getAttribute("d") ?? "";
    return [...dots.matchAll(/M(-?[\d.]+) (-?[\d.]+)/g)].map((m) => [box.x + Number(m[1]), box.y + Number(m[2])]);
  }, at.split(".")[0]);
}

/**
 * Spacedock in about twelve seconds: the fighter with the scene's loadout, turned a little and
 * back; one of its biggest guns picked on the ship itself, so the ship comes close with the
 * guns lit and the ones that fit are listed; and the first two other guns on that list put
 * on, one after the other, so the damage over the ship changes twice. The still beside it is
 * the moment before anything moves.
 *
 * Where the gun is on the page is asked of the page (placesOn), and that it can be picked
 * there too: the pointer is held over each of the guns' places before the film starts, and the
 * first the page names in its tip is the one that's clicked.
 *
 * In a browser that draws with this PC's graphics card (cardBrowser), so the ship turns
 * smoothly. Where there's none, it's the pictures' browser.
 */
async function spacedockClip(browser, agentUrl, home, scene) {
  const own = await cardBrowser();
  if (!own) console.log("  (no browser that uses the graphics card: the ship will turn in steps)");
  const ctx = await (own ?? browser).newContext({ viewport: CLIP_PAGE });
  try {
    const page = await ctx.newPage();
    await connect(page, agentUrl, home, "#tools");
    await openTool(page, agentUrl, "spacedock");
    await sleep(2500);
    await page.locator(`${TOOLS} button.ship`).filter({ hasText: scene.fighter }).first().click();
    await sleep(4000);
    await yes(page);
    await page.locator(TOOLS).getByRole("tab", { name: scene.loadout }).click({ timeout: 30_000 });
    // The ship is drawn, and its mounts' boxes are where they stay, once their lines are.
    await page.waitForFunction(
      (stage) => {
        const el = document.querySelector(stage);
        return !!el && !el.classList.contains("shy") && [...el.querySelectorAll("svg g path")].some((p) => (p.getAttribute("d") ?? "").length > 3);
      },
      `${TOOLS} .stage`,
      { timeout: 120_000 },
    );
    await sleep(2500); // faded in
    await shot(page, "tools/clip-spacedock");

    // Which of the guns' places takes a click: the first the page names when it's pointed at.
    const tip = page.locator(`${TOOLS} .stage .tip`);
    let which = -1;
    for (const [i, [gx, gy]] of (await placesOn(page, scene.guns)).entries()) {
      await page.mouse.move(gx - 40, gy - 40);
      await page.mouse.move(gx, gy, { steps: 4 });
      if (await tip.waitFor({ timeout: 1500 }).then(() => true, () => false)) {
        which = i;
        break;
      }
    }
    if (which < 0) throw new Error("real: the page names no gun where it draws the fighter's guns, so the clip can't pick one on the ship");

    // Under the ship, where there's nothing to point at.
    const sight = await page.locator(`${TOOLS} .stage canvas`).boundingBox();
    const [x, y] = [sight.x + sight.width / 2 - 40, sight.y + sight.height * 0.86];
    const h = await hand(page, x, y);
    await sleep(600);
    // A gun's row on the list, and the button beside it that puts it on.
    const rows = `${TOOLS} .withadd:has(button.set-btn:enabled) > button.item`;
    const equip = (part) => page.locator(`${TOOLS} .withadd:has(> button.item[data-part="${part}"]) button.set-btn`).first();
    await film(page, "tools/clip-spacedock", async () => {
      await sleep(800);
      // Out and back in one hold: let go where it was, the boxes stay where they are.
      await page.mouse.down();
      await h.to(x + 110, y - 12, 1200);
      await sleep(200);
      await h.to(x, y, 1000);
      await page.mouse.up();
      await sleep(400);
      // The gun, where it is now: it lights up and is named, then it's clicked.
      await h.to(...(await placesOn(page, scene.guns))[which], 800);
      await sleep(600);
      await page.mouse.down();
      await sleep(70);
      await page.mouse.up();
      await page.waitForSelector(rows, { timeout: 15_000 });
      // The first two on the list that aren't on (what's on is the gun it came with).
      const others = await page.locator(rows).evaluateAll((all) => all.filter((el) => el.offsetParent).slice(0, 2).map((el) => el.dataset.part));
      await sleep(1500); // the ship comes close
      await h.click(equip(others[0]), 700);
      await sleep(1500);
      if (others[1]) await h.click(equip(others[1]), 600);
      await sleep(2200);
    }, CLIP_SIZE);
  } finally {
    await ctx.close();
    await own?.close();
  }
}

/** The tools on a phone (decisions 67 and 349.1): the PC's own page at a phone's size, upright,
 * with the same scene. Quarry as it opens, the sheet that picks a tool, the Market,
 * Requisitions, and Spacedock with the fighter picked. A phone's page scrolls, and each picture
 * is its top: the credit to UEX is at its end. */
async function phoneShots(browser, agentUrl, home, scene) {
  const ctx = counted(await sayYes(await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true })));
  try {
    const page = await ctx.newPage();
    await connect(page, agentUrl, home, "#tools");
    const open = async (id) => {
      await openTool(page, agentUrl, id);
      await sleep(3500); // lists and pictures
    };
    await open("mining");
    await shot(page, "tools/phone-quarry");
    // The button that says which tool is up opens the sheet of them all.
    await page.locator('button.pick[aria-haspopup="dialog"]').first().click();
    await page.getByRole("dialog").first().waitFor({ timeout: 10_000 });
    await sleep(900);
    await shot(page, "tools/phone-pick");
    await page.keyboard.press("Escape");
    await open("finder");
    await shot(page, "tools/phone-market");
    await open("shopping");
    await shot(page, "tools/phone-requisitions");
    await open("spacedock");
    await page.locator(`${TOOLS} button.ship`).filter({ hasText: scene.fighter }).first().click();
    await sleep(4000);
    await yes(page);
    const loadout = page.locator(TOOLS).getByRole("tab", { name: scene.loadout });
    if (await loadout.isVisible().catch(() => false)) await loadout.click();
    await sleep(15_000); // the mounts, then the model
    // Down the page a little: the ship in 3D, with its mounts under it.
    // (Its top just under the bar that stays at the top of a phone's page.)
    await page.locator(`${TOOLS} canvas`).first().evaluate((el) => {
      el.scrollIntoView({ block: "start" });
      scrollBy(0, -(document.querySelector("header.top")?.getBoundingClientRect().height ?? 48) - 12);
    });
    await sleep(1500);
    await shot(page, "tools/phone-spacedock-ship");
  } finally {
    await ctx.close();
  }
}

async function realShots(browser) {
  const from = process.env.SHOTS_HOME;
  if (!from || !fs.existsSync(path.join(from, YES))) {
    throw new Error(`real: set SHOTS_HOME to a folder with the yes to UEX's lists and to FleetYards in it, ${YES} (see realShots)`);
  }
  const game = process.env.SHOTS_GAME;
  if (!game || !fs.existsSync(path.join(game, "Data.p4k"))) {
    throw new Error("real: set SHOTS_GAME to the game's folder, the one with Data.p4k in it (starglance installs lists them)");
  }
  console.log("real (the tools, with what's kept in " + from + ")");
  if (!fs.existsSync(path.join(ROOT, "web", "dist", "index.html"))) await run("npm", ["run", "build", "--prefix", "web"]);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "sg-shots-real-"));
  const home = path.join(tmp, "home");
  fs.mkdirSync(home);
  for (const name of [YES, ...KEPT]) {
    if (fs.existsSync(path.join(from, name))) fs.cpSync(path.join(from, name), path.join(home, name), { recursive: true, preserveTimestamps: true });
  }
  // The game's data, and a log that says only that Han signed in.
  const sc = path.join(tmp, "sc", "StarCitizen");
  fs.mkdirSync(path.join(sc, "LIVE"), { recursive: true });
  try {
    fs.symlinkSync(path.join(game, "Data.p4k"), path.join(sc, "LIVE", "Data.p4k"), "file");
  } catch (e) {
    throw new Error(`real: can't link the game's data file (${e.code}): switch on Windows' Developer Mode, or run this as administrator`);
  }
  fs.writeFileSync(
    path.join(sc, "LIVE", "Game.log"),
    "<2026-11-25T18:00:00.000Z> [Notice] <Legacy login response> [CIG-net] User Login Success - Handle[Han] - Time[1]\n",
  );
  const agentUrl = `http://127.0.0.1:${REAL_PORT}`;
  let agent = null;
  try {
    agent = start("real-agent", "uv", ["run", "python", "-m", "starglance", "run", "--path", sc, "--ui-port", REAL_PORT, "--no-uplink"], {
      STARGLANCE_HOME: home,
    });
    await until(`${agentUrl}/api/mode`);
    // This agent's own key, made when it started: used here and never shown.
    const key = fs.readFileSync(path.join(home, "local-secret"), "utf8").trim();
    const scene = await fill(agentUrl, key, (what) => console.log(`  filling in: ${what}`));
    const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } });
    const page = await ctx.newPage();
    await connect(page, agentUrl, home, "#tools");
    for (const [id, pictures] of Object.entries(TOOL_SHOTS)) {
      if (!wanted(id)) continue;
      await openTool(page, agentUrl, id);
      await sleep(3500); // lists and pictures
      await pictures(page, scene);
    }
    await ctx.close();
    if (wanted("phone")) await phoneShots(browser, agentUrl, home, scene);
    // Sharing a layout and opening the file, here where the agent has the game's files and so
    // the game's own names for what a layout's Actions buttons do.
    if (wanted("share")) {
      const own = counted(await sayYes(await browser.newContext({ viewport: { width: 1600, height: 1000 }, acceptDownloads: true })));
      try {
        const p = await own.newPage();
        await connect(p, agentUrl, home);
        await p.goto(`${agentUrl}/?customize=layout`);
        await p.waitForSelector("aside.drawer", { timeout: 20_000 });
        await sleep(2500);
        await shareShots(p, "tools/");
      } finally {
        await own.close();
      }
    }
    // Last, because it changes the loadout the pictures are of.
    if (wanted("clip")) await spacedockClip(browser, agentUrl, home, scene);
  } finally {
    kill(agent);
    await sleep(1500);
    for (const dir of KEPT) {
      if (fs.existsSync(path.join(home, dir))) fs.cpSync(path.join(home, dir), path.join(from, dir), { recursive: true, preserveTimestamps: true });
    }
    fs.rmSync(path.join(sc, "LIVE", "Data.p4k"), { force: true }); // the link itself, first and by name
    fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 });
  }
}

// --

// The demos' pages are served only to the groups that open them, so the others can run beside.
const demos = groups.includes("demo") || groups.includes("clips");
if (demos && !fs.existsSync(path.join(PUBLIC, "demo", "cockpit.html"))) throw new Error("Build the demo first: npm run demo");
const server = demos ? await serve() : null;
const browser = await chromium.launch();
try {
  if (groups.includes("demo")) await demoShots(browser);
  if (groups.includes("clips")) await clips(browser);
  if (groups.includes("app")) await appShots(browser);
  if (groups.includes("real")) await realShots(browser);
} finally {
  await outside?.dispose();
  await browser.close();
  server?.close();
}
