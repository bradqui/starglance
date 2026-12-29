// The phone check (spec decision 67): the demos at phone sizes, failing on what a phone
// can't use: a page that scrolls sideways, anything off the screen, and anything you tap
// smaller than 44 px (counting the touch area a control reaches past its edges, and the
// label around a checkbox). Small text is reported, not failed. Tablets too (spec decision
// 85): the desktop layouts at a tablet's sizes, with a finger, 44 px to tap.
//
// Ops aren't in the demos (no hub behind them), so they're checked on a test hub: one with
// test sign-in in a temporary folder, an upcoming op with sign-ups and a live op with a
// ready check, seen by its commander, a member and an admin (the list, an op's page, the
// planner, the live op's Overview and Readiness), and the sheet that picks a place in Fleet.
// Needs uv, and builds web/dist if missing.
//
//   npm run demo     build the demo pages first (public/demo/)
//   npm run phone    check them (CI runs both); PHONE_SHOTS=<dir> also saves screenshots,
//                    PHONE_TINY=1 lists the small text, PHONE_OPS=0 skips the ops,
//                    PHONE_ONLY=<name> checks only the pages whose name starts with it (the
//                    ops' pages too: ops, op-member, live-commander…)
//                    and PHONE_SIZE=<390x844> only that size (PHONE_PORT=<n> lets several
//                    of those run side by side, with PHONE_HUB_PORT=<n> for the test hub).
//                    CI runs a leg for each size, all at once (spec decision 351.1), so a
//                    size added to SIZES goes in .github/workflows/pages.yml too
//   LANG_TAG=de npm run phone   the same in a language (spec decision 343.1; scripts/fit.mjs):
//                    every page is loaded in English beside it, and text that's cut off, out
//                    of its box or scrolling sideways there and not in English fails too.
//                    LANG_TAG=en-XA is the made-up language (longer words, in brackets).
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { inLang, LANG, textFit, unfit, word } from "./fit.mjs";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ROOT = path.resolve(SITE, "..");
const PUBLIC = path.join(SITE, "public");
const PORT = Number(process.env.PHONE_PORT ?? 4192);
const BASE = `http://127.0.0.1:${PORT}`;
const SHOTS = process.env.PHONE_SHOTS ?? null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const SIZES = {
  "390x844": { width: 390, height: 844 },
  "360x740": { width: 360, height: 740 },
  "844x390": { width: 844, height: 390 },
  "820x1180": { width: 820, height: 1180 },
  "1180x820": { width: 1180, height: 820 },
};
/** Tablets: the desktop layouts, not the phone's. */
const TABLETS = new Set(["820x1180", "1180x820"]);
// (A size that isn't one of these would check nothing and pass.)
if (process.env.PHONE_SIZE && !SIZES[process.env.PHONE_SIZE]) {
  console.error(`PHONE_SIZE=${process.env.PHONE_SIZE} isn't a size checked here: ${Object.keys(SIZES).join(", ")}`);
  process.exit(2);
}

// What a page does before it's judged takes `w`: the word for a key in the language that
// page is in (never the English written here, which only one of them would have).

// Your own layouts (spec decision 283.4): the list in Settings, a new one, and its editor with
// a gauge selected.
async function pickCustom(page, w) {
  await page.locator(".drawer").getByRole("radio", { name: w("layout.custom.name") }).click();
}
async function newLayout(page) {
  await page.evaluate(() => dispatchEvent(new CustomEvent("sg:layout", { detail: null })));
  await page.locator('[role="dialog"]').waitFor();
}
async function editPart(page, w) {
  await newLayout(page);
  await page.getByRole("button", { name: w("custom.new.make") }).click();
  await page.locator(".board .slot").and(page.getByLabel(w("reading.speed.name"))).first().click();
  // The pieces of its gauge, one of them open (spec decision 283.8).
  await page.locator(".inspector .head", { hasText: w("custom.gauge.piece.pointer") }).click();
}

async function renameLayout(page, w) {
  await newLayout(page);
  await page.getByRole("button", { name: w("custom.new.make") }).click();
  await page.getByRole("button", { name: w("kit.done", "whole") }).click();
  await page.evaluate(() => dispatchEvent(new CustomEvent("ft:settings", { detail: "layout" })));
  await page.getByRole("button", { name: w("custom.list.more") }).first().click();
  await page.getByRole("menuitem", { name: w("custom.list.rename") }).click();
}

// Your own themes (spec decision 302.3): a new one, each kind of control in its editor, and the
// list in Settings. (These wait for the top bar: the layouts before them leave one of their own on.)
async function newTheme(page) {
  await page.evaluate(() => dispatchEvent(new CustomEvent("sg:theme", { detail: null })));
  await page.locator('[role="dialog"]').waitFor();
}
// (`tab` is one of the editor's tabs by its id, `open` the key of a control's name. Nebula is a
// ready-made theme's name, the same in every language.)
const editTheme = (tab, open) => async (page, w) => {
  await newTheme(page);
  await page.getByRole("radio", { name: /^\[?Nebula/ }).click();
  await page.getByRole("button", { name: w("lookedit.new.make") }).click();
  await page.locator(".side").getByRole("tab", { name: w(`lookedit.tab.${tab}`) }).click();
  if (open) await page.locator(".controls button", { hasText: w(open) }).first().click();
};
async function themeList(page, w) {
  await editTheme("colors")(page, w);
  await page.getByRole("button", { name: w("kit.done", "whole") }).click();
  await page.evaluate(() => dispatchEvent(new CustomEvent("ft:settings", { detail: "look" })));
  await page.getByRole("button", { name: w("lookedit.list.more") }).first().click();
  await page.getByRole("menuitem", { name: w("lookedit.list.rename") }).click();
}

// Sharing and opening files (spec decision 304.1): the dialogs, with a layout that has buttons.
const SHARED = {
  starglance: "layout",
  format: 1,
  version: "1.7.0",
  by: "Leeloo",
  layouts: [
    {
      id: "l1",
      name: "Shared layout",
      screen: "desktop",
      cols: 48,
      rows: 25,
      parts: [
        { id: "p1", kind: "reading", reading: "speed", display: "dial", x: 0, y: 0, w: 12, h: 12 },
        { id: "p2", kind: "action", button: "button", action: "v_eject", title: "Lights", x: 12, y: 0, w: 6, h: 6 },
        { id: "p3", kind: "action", button: "button", action: "v_toggle_landing_system", x: 18, y: 0, w: 6, h: 6 },
      ],
    },
  ],
};
async function openFile(page, w) {
  await page.evaluate((f) => dispatchEvent(new CustomEvent("sg:open", { detail: new File([JSON.stringify(f)], "a.starglance") })), SHARED);
  await page.getByRole("button", { name: w("share.open.add") }).waitFor();
}
async function shareTheme(page, w) {
  await editTheme("colors")(page, w);
  await page.getByRole("button", { name: w("kit.done", "whole") }).click();
  await page.evaluate(() => dispatchEvent(new CustomEvent("ft:settings", { detail: "look" })));
  await page.getByRole("button", { name: w("lookedit.list.more") }).first().click();
  await page.getByRole("menuitem", { name: w("lookedit.list.share") }).click();
  await page.getByRole("button", { name: w("share.send.save") }).waitFor();
}

// What to load, and the part of the page that is the app (the fleet demo sits in a write-up).
const SURFACES = [
  { name: "cockpit", url: "/demo/cockpit.html?badge=0&live", wait: ".dash", root: "body" },
  { name: "cockpit-more", url: "/demo/cockpit.html?badge=0&live#more", wait: ".set-card", root: "body", phoneOnly: true },
  { name: "cockpit-settings", url: "/demo/cockpit.html?badge=0&live&customize=look", wait: ".drawer", root: ".drawer" },
  { name: "custom", url: "/demo/cockpit.html?badge=0&live&layout=custom", wait: ".quick", root: "body" },
  { name: "custom-settings", url: "/demo/cockpit.html?badge=0&live&layout=custom&customize=layout", wait: ".drawer", root: ".drawer", act: pickCustom },
  { name: "custom-new", url: "/demo/cockpit.html?badge=0&live&layout=custom", wait: ".quick", root: '[role="dialog"]', act: newLayout },
  { name: "custom-editor", url: "/demo/cockpit.html?badge=0&live&layout=custom", wait: ".quick", root: ".editor", act: editPart },
  { name: "custom-rename", url: "/demo/cockpit.html?badge=0&live&layout=custom", wait: ".quick", root: ".drawer", act: renameLayout },
  { name: "theme-new", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: '[role="dialog"]', act: newTheme },
  { name: "theme-colors", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".editor", act: editTheme("colors", "color.panel.name") },
  { name: "theme-page", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".editor", act: editTheme("page") },
  { name: "theme-panels", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".editor", act: editTheme("panels", "shadow.kind.raised") },
  { name: "theme-text", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".editor", act: editTheme("text") },
  { name: "theme-list", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".drawer", act: themeList },
  { name: "share-open", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".dialog", act: openFile },
  { name: "share-save", url: "/demo/cockpit.html?badge=0&live", wait: "main .topbar", root: ".dialog", act: shareTheme },
  { name: "fleet", url: "/demo/", wait: "#demo > .frame .board", root: "#demo > .frame" },
  { name: "fleet-member", url: "/demo/#han", wait: "#demo > .frame .board", root: "#demo > .frame" },
];

if (!fs.existsSync(path.join(PUBLIC, "demo", "cockpit.html"))) {
  console.error("Build the demo first: npm run demo");
  process.exit(2);
}

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".woff2": "font/woff2", ".woff": "font/woff", ".jpg": "image/jpeg", ".png": "image/png" };
const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (p.endsWith("/")) p += "index.html";
  const file = path.join(PUBLIC, path.normalize(p));
  if (!file.startsWith(PUBLIC) || !fs.existsSync(file)) return void res.writeHead(404).end();
  res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] ?? "application/octet-stream" });
  fs.createReadStream(file).pipe(res);
});
await new Promise((resolve) => server.listen(PORT, "127.0.0.1", resolve));

// Run in the page.
function checks(rootSel) {
  // Safari on an iPhone or iPad replaces the min-height of a list and a date field it draws itself
  // with a small one of its own, whatever the page says (WebKit's `adjustMenuListButtonStyle`), and
  // gives a date field `content-box` sizes. Chromium doesn't, so it's done here before anything is
  // measured: one that's 44 px only by its min-height is too small here as well (decision 417.1).
  for (const el of document.querySelectorAll("select, input:is([type=date], [type=time], [type=datetime-local], [type=month], [type=week])")) {
    if (getComputedStyle(el).appearance === "none") continue;
    el.style.setProperty("min-height", "15px", "important");
    if (el.tagName === "INPUT") el.style.setProperty("box-sizing", "content-box", "important");
  }
  const root = document.querySelector(rootSel) ?? document.body;
  const W = document.documentElement.clientWidth;
  const sel = (el) => el.tagName.toLowerCase() + [...el.classList].filter((c) => !c.startsWith("svelte-")).slice(0, 3).map((c) => "." + c).join("");
  const where = (el) => {
    const p = [];
    for (let e = el; e && e !== document.body && p.length < 4; e = e.parentElement) p.unshift(sel(e));
    return p.join(" > ");
  };
  const label = (el) => (el.getAttribute("aria-label") || el.textContent || el.getAttribute("placeholder") || "").trim().replace(/\s+/g, " ").slice(0, 24);
  const shown = (el) => {
    if (!el.checkVisibility({ visibilityProperty: true, opacityProperty: true })) return false;
    const r = el.getBoundingClientRect();
    return r.width >= 2 && r.height >= 2;
  };
  const out = { phone: document.documentElement.classList.contains("phone"), sideways: document.documentElement.scrollWidth > W + 1, off: [], small: [], tiny: 0 };
  const offSet = new Set();
  for (const el of root.querySelectorAll("*")) {
    if (!shown(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.right <= W + 1 && r.left >= -1) continue;
    let clipped = false;
    for (let a = el.parentElement; a && a !== document.documentElement && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowX !== "visible" || s.contain.includes("paint")) {
        const ar = a.getBoundingClientRect();
        if (ar.right <= W + 1 && ar.left >= -1) {
          clipped = true;
          break;
        }
      }
    }
    if (!clipped) offSet.add(el);
  }
  for (const el of offSet) if (!offSet.has(el.parentElement)) out.off.push(where(el));
  const targets = 'button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=tab], [role=switch], [role=radio], summary';
  for (const el of root.querySelectorAll(targets)) {
    // (The layout editor's parts are drawn to scale: the buttons beside them do the same.)
    if (!shown(el) || el.disabled || el.closest(".editor .board, [inert]")) continue;
    const r = el.getBoundingClientRect();
    let w = r.width;
    let h = r.height;
    const a = getComputedStyle(el, "::after");
    if (a.content !== "none" && a.position === "absolute") {
      const px = (v) => (v.endsWith("px") ? parseFloat(v) : 0);
      w = Math.max(w, r.width - px(a.left) - px(a.right));
      h = Math.max(h, r.height - px(a.top) - px(a.bottom));
    }
    // (A list or a date field is as high as the fields beside it, whatever its label adds.)
    const lab = el.matches("select, input[type^=date]") ? null : el.closest("label");
    if (lab && lab !== el) {
      const lr = lab.getBoundingClientRect();
      w = Math.max(w, lr.width);
      h = Math.max(h, lr.height);
    }
    if (Math.min(w, h) < 43.5) out.small.push(`${Math.round(w)}×${Math.round(h)} ${where(el)} "${label(el)}"`);
  }
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const tiny = new Set();
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const p = n.parentElement;
    if (p && n.nodeValue.trim() && shown(p) && parseFloat(getComputedStyle(p).fontSize) < 11) tiny.add(p);
  }
  out.tiny = tiny.size;
  out.tinyList = [...tiny].map((p) => `${getComputedStyle(p).fontSize} ${where(p)} "${p.textContent.trim().slice(0, 16)}"`);
  return out;
}

const browser = await chromium.launch();
let failed = 0;

/** A page's words for keys, in the language it's in. */
const words = (tag) => (key, how = "part") => word(key, { how, tag });

/** The same page in English, for what doesn't fit there either (only in a language). */
async function inEnglish(open) {
  if (!LANG) return null;
  try {
    const { page, done } = await open(null);
    const fit = await page.evaluate(textFit, done.root);
    await done.close();
    return fit;
  } catch {
    return { cut: [], spill: [], scroll: [] }; // (the page in the language says what's wrong)
  }
}

/** Checks the page as it is now, and says what's wrong with it. `english` is what doesn't
 *  fit in the same page in English, when the page is in another language. */
async function judge(page, name, file, root, inFrame = false, tablet = false, english = null) {
  const c = await page.evaluate(checks, root);
  const fit = english ? unfit(await page.evaluate(textFit, root), english) : [];
  if (SHOTS) {
    fs.mkdirSync(SHOTS, { recursive: true });
    await page.screenshot({ path: path.join(SHOTS, `${file}.png`) });
  }
  // (The fleet demo is a board inside a write-up: only its frame is checked.)
  const problems = [
    !inFrame && !tablet && !c.phone && "not in the phone layout",
    c.sideways && "the page scrolls sideways",
    ...c.off.map((o) => `off the screen: ${o}`),
    ...c.small.map((o) => `too small to tap: ${o}`),
    ...fit,
  ].filter(Boolean);
  if (problems.length) {
    failed++;
    console.log(`✗ ${name}`);
    for (const p of [...new Set(problems)].slice(0, 25)) console.log(`    ${p}`);
  } else console.log(`✓ ${name}${c.tiny ? `  (${c.tiny} bits of text under 11px)` : ""}`);
  if (process.env.PHONE_TINY) for (const t of c.tinyList) console.log(`    small text: ${t}`);
}

for (const [size, viewport] of Object.entries(SIZES)) {
  if (process.env.PHONE_SIZE && size !== process.env.PHONE_SIZE) continue;
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  for (const s of SURFACES) {
    if (process.env.PHONE_ONLY && !s.name.startsWith(process.env.PHONE_ONLY)) continue;
    if (s.phoneOnly && TABLETS.has(size)) continue; // (a phone's section; a tablet has no More)
    const name = `${s.name} ${size}`;
    const open = async (tag) => {
      const page = await ctx.newPage();
      await page.goto(BASE + inLang(s.url, tag));
      await page.waitForSelector(s.wait, { timeout: 20_000 });
      await sleep(2500);
      if (s.act) await s.act(page, words(tag)).then(() => sleep(500));
      return { page, done: { root: s.root, close: () => page.close() } };
    };
    const english = inEnglish(open);
    let page = null;
    try {
      ({ page } = await open(LANG));
      await judge(page, name, `${s.name}-${size}`, s.root, s.root === "#demo > .frame", TABLETS.has(size), await english);
    } catch (e) {
      failed++;
      console.log(`✗ ${name}: ${e.message.split("\n")[0]}`);
    }
    await english;
    await page?.close();
  }
  await ctx.close();
}
server.close();

if (process.env.PHONE_OPS !== "0") await opsCheck();
await browser.close();
if (failed) {
  console.log(`\n${failed} failed${LANG ? ` in ${LANG}` : ""}. Phones and tablets need: no sideways scrolling, nothing off the screen, 44 px to tap (spec decisions 67, 85)${LANG ? ", and no text cut off that English shows whole (decision 343.1)" : ""}.`);
  process.exit(1);
}

// -- Ops, on a test hub

async function opsCheck() {
  const hubPort = Number(process.env.PHONE_HUB_PORT ?? 8196);
  const hub = `http://127.0.0.1:${hubPort}`;
  if (!fs.existsSync(path.join(ROOT, "web", "dist", "index.html"))) {
    const b = spawnSync("npm", ["run", "build", "--prefix", "web"], { cwd: ROOT, stdio: "inherit", shell: process.platform === "win32" });
    if (b.status !== 0) throw new Error("Couldn't build the page (web/dist).");
  }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "sg-phone-"));
  const proc = spawn("uv", ["run", "python", "-m", "starglance_hub"], {
    cwd: ROOT,
    shell: process.platform === "win32",
    stdio: "ignore",
    env: {
      ...process.env,
      HUB_DEV_LOGIN: "1",
      HUB_DATA_DIR: path.join(tmp, "hub"),
      HUB_PORT: String(hubPort),
      HUB_URL: hub,
      HUB_ORG_NAME: "Demo Fleet",
      HUB_WEB_DIR: path.join(ROOT, "web", "dist"),
    },
  });
  try {
    for (let end = Date.now() + 60_000; ; await sleep(500)) {
      if (await fetch(`${hub}/api/health`).then((r) => r.ok, () => false)) break;
      if (Date.now() > end) throw new Error("The test hub didn't start.");
    }
    const { up, live } = await seedOps(hub);

    // Who looks, and how they get there. On a phone, Ops is a section of its own; your
    // live op shows first, All ops beside it. On a tablet (the desktop layouts) the live op
    // has a tab of its own beside Ops.
    // (Convoy run is the op's own title, as its planner typed it: the same in every language.)
    const onPhone = async (page) => (await page.locator("nav.phone-nav").count()) > 0;
    const opsSection = async (page, w) => {
      if (await onPhone(page)) {
        const nav = page.locator("nav.phone-nav");
        await nav.getByRole("button", { name: w("fleet.board.section.ops") }).or(nav.getByRole("tab", { name: w("fleet.board.tab.ops") })).first().click();
      } else await page.getByRole("tab", { name: /Convoy run/ }).first().click();
      await sleep(800);
    };
    const allOps = async (page, w) => {
      if (await onPhone(page)) {
        await opsSection(page, w);
        const all = page.getByRole("tab", { name: w("fleet.board.tab.all_ops") });
        if (await all.count()) await all.click();
      } else await page.getByRole("tab", { name: w("fleet.board.tab.ops", "start") }).first().click();
      await sleep(800);
    };
    const visible = (page, name) => page.getByRole("button", { name }).filter({ visible: true }).first();
    const OPS = [
      { name: "ops", who: "Han", go: allOps },
      { name: "op-member", who: "Chani", hash: `#op=${up}` },
      { name: "op-planner", who: "Leia", hash: `#op=${up}` },
      { name: "op-change", who: "Leia", hash: `#op=${up}`, go: async (p, w) => (await visible(p, w("oppage.change", "start")).click(), await sleep(1000)) },
      { name: "op-new", who: "Leia", go: async (p, w) => (await allOps(p, w), await visible(p, w("ops.list.plan")).click(), await sleep(1000)) },
      { name: "live-commander", who: "Han", go: opsSection },
      { name: "live-readiness", who: "Han", go: async (p, w) => (await opsSection(p, w), await p.getByRole("tab", { name: w("command.tabs.readiness") }).click(), await sleep(800)) },
      { name: "live-member", who: "Chani", go: opsSection },
      { name: "live-planner", who: "Leia", hash: `#op=${live}` },
      // Fleet's places, picked from a sheet (decision 358.1); a tablet has tabs instead.
      { name: "fleet-places", who: "Han", go: async (p) => { if (await onPhone(p)) await p.locator("button.pick").click(); await sleep(800); } },
    ];
    for (const [size, viewport] of Object.entries(SIZES)) {
      if (process.env.PHONE_SIZE && size !== process.env.PHONE_SIZE) continue;
      for (const s of OPS) {
        if (process.env.PHONE_ONLY && !s.name.startsWith(process.env.PHONE_ONLY)) continue;
        const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
        const name = `${s.name} ${size}`;
        const open = async (tag) => {
          const page = await ctx.newPage();
          await page.goto(`${hub}/auth/dev?name=${s.who}`);
          await page.goto(hub + inLang(`/?board${s.hash ?? ""}`, tag)); // ?board: past the "set up this PC" steps
          await page.waitForSelector(".board", { timeout: 20_000 });
          await sleep(1500);
          if (s.go) await s.go(page, words(tag));
          return { page, done: { root: "body", close: () => page.close() } };
        };
        const english = inEnglish(open);
        try {
          const { page } = await open(LANG);
          await judge(page, name, `ops-${s.name}-${size}`, "body", false, TABLETS.has(size), await english);
        } catch (e) {
          failed++;
          console.log(`✗ ${name}: ${e.message.split("\n")[0]}`);
        }
        await english;
        await ctx.close();
      }
    }
  } finally {
    if (process.platform === "win32") spawnSync("taskkill", ["/pid", String(proc.pid), "/T", "/F"]);
    else proc.kill();
    fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 5 });
  }
}

/** The ops to look at: Cargo night, tomorrow, with sign-ups; Convoy run, live, forming, a
 *  ready check called, an objective done and prep answered (a can't to acknowledge). Made-up names; nobody has a PC linked, so
 *  the live op's Needs you has fixes to offer. */
async function seedOps(hub) {
  const as = async (name) => {
    const c = await browser.newContext();
    await (await c.newPage()).goto(`${hub}/auth/dev?name=${name}`);
    return c;
  };
  const call = async (who, method, p, data) => {
    const r = await who.request.fetch(`${hub}${p}`, { method, data, headers: { Origin: hub } });
    if (!r.ok()) throw new Error(`${method} ${p}: ${r.status()} ${await r.text()}`);
    return r.json();
  };
  const admin = await as("Leia"); // the first to sign in is the admin
  for (const n of ["Han", "Leeloo", "Chani", "Spock", "Lando", "Nyota"]) await (await as(n)).close();
  const ids = Object.fromEntries((await call(admin, "GET", "/api/admin/members")).map((m) => [m.name, m.id]));
  const plan = (title, starts_at) => ({
    title, kind: "cargo", starts_at, length_min: 120, meeting: "Seraphim Station", region: "US",
    notes: "Hauling from Seraphim to Area18.\nEscorts stay within 5 km.", commander: ids.Han,
    wings: [
      { key: "c", name: "Cargo", tag: "CGO", colour: "green", lead: ids.Leeloo },
      { key: "e", name: "Escort", tag: "ESC", colour: "violet", lead: ids.Han },
    ],
    slots: [
      { key: "h", wing: "c", role: "Hauler pilot", ship_kind: "model", ship: "Crusader C2 Hercules", count: 1 },
      { key: "g", wing: "c", parent: "h", role: "Turret gunner", ship_kind: "crew", count: 2 },
      { key: "f", wing: "e", role: "Fighter pilot", ship_kind: "model", ship: "Aegis Gladius", count: 3 },
    ],
    objectives: [
      { wing: "c", text: "Load 96 SCU at Seraphim" },
      { wing: "c", text: "Unload at Riker Memorial" },
      { wing: "e", text: "Clear the route", auto: { kind: "kills", value: 2 } },
    ],
    prep: [
      { text: "Armor on, helmet sealed" },
      { text: "4 medpens and a MedGun" },
      { wing: "e", slot: "f", text: "Military-grade quantum drive" },
      { wing: "e", slot: "f", text: "Countermeasures full", auto: { kind: "decoys", value: 40 } },
    ],
    post: true,
  });
  const signUp = async (op, list) => {
    for (const [name, role, answer] of list) {
      const c = await as(name);
      await call(c, "PUT", `/api/ops/${op.id}/signup`, { slot: op.slots.find((s) => s.role === role).id, answer });
      await c.close();
    }
  };
  const soon = Math.ceil((Date.now() + 26 * 3600e3) / 1800e3) * 1800e3;
  const up = await call(admin, "POST", "/api/ops", plan("Cargo night", soon));
  await signUp(up, [["Chani", "Hauler pilot", "going"], ["Spock", "Turret gunner", "going"], ["Nyota", "Turret gunner", "maybe"], ["Lando", "Fighter pilot", "going"]]);
  const live = await call(admin, "POST", "/api/ops", plan("Convoy run", Math.ceil(Date.now() / 1800e3) * 1800e3));
  await signUp(live, [["Chani", "Hauler pilot", "going"], ["Spock", "Turret gunner", "going"], ["Han", "Fighter pilot", "going"], ["Lando", "Fighter pilot", "going"]]);
  const han = await as("Han");
  await call(han, "POST", `/api/ops/${live.id}/start`);
  await call(han, "POST", `/api/ops/${live.id}/ready-check`);
  await call(han, "PUT", `/api/ops/${live.id}/objectives/${live.objectives[0].id}`, { done: true });
  await han.close();
  const chani = await as("Chani");
  await call(chani, "PUT", `/api/ops/${live.id}/ready`, { ready: true });
  // Prep (decision 104): one done, one she can't (with why); Lando can't either, so the
  // commander has one to acknowledge.
  await call(chani, "PUT", `/api/ops/${live.id}/prep/${live.prep[0].id}`, { state: "done" });
  await call(chani, "PUT", `/api/ops/${live.id}/prep/${live.prep[1].id}`, { state: "cant", reason: "out of medpens" });
  await chani.close();
  const lando = await as("Lando");
  await call(lando, "PUT", `/api/ops/${live.id}/prep/${live.prep[2].id}`, { state: "cant", reason: "none in stock at Area18" });
  await lando.close();
  await admin.close();
  return { up: up.id, live: live.id };
}
