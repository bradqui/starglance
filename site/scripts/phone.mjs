// The phone check (spec decision 67): the demos at phone sizes, failing on what a phone
// can't use: a page that scrolls sideways, anything off the screen, and anything you tap
// smaller than 44 px (counting the touch area a control reaches past its edges, and the
// label around a checkbox). Small text is reported, not failed.
//
//   npm run demo     build the demo pages first (public/demo/)
//   npm run phone    check them (CI runs both); PHONE_SHOTS=<dir> also saves screenshots,
//                    PHONE_TINY=1 lists the small text
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PUBLIC = path.join(SITE, "public");
const PORT = 4192;
const BASE = `http://127.0.0.1:${PORT}`;
const SHOTS = process.env.PHONE_SHOTS ?? null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const SIZES = {
  "390x844": { width: 390, height: 844 },
  "360x740": { width: 360, height: 740 },
  "844x390": { width: 844, height: 390 },
};

// What to load, and the part of the page that is the app (the fleet demo sits in a write-up).
const SURFACES = [
  { name: "cockpit", url: "/demo/cockpit.html?badge=0&live", wait: ".dash", root: "body" },
  { name: "cockpit-more", url: "/demo/cockpit.html?badge=0&live#more", wait: ".set-card", root: "body" },
  { name: "cockpit-settings", url: "/demo/cockpit.html?badge=0&live&customize=look", wait: ".drawer", root: ".drawer" },
  { name: "fleet", url: "/demo/", wait: "#demo > .frame .board", root: "#demo > .frame" },
  { name: "fleet-member", url: "/demo/#ace", wait: "#demo > .frame .board", root: "#demo > .frame" },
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
    if (!shown(el) || el.disabled) continue;
    const r = el.getBoundingClientRect();
    let w = r.width;
    let h = r.height;
    const a = getComputedStyle(el, "::after");
    if (a.content !== "none" && a.position === "absolute") {
      const px = (v) => (v.endsWith("px") ? parseFloat(v) : 0);
      w = Math.max(w, r.width - px(a.left) - px(a.right));
      h = Math.max(h, r.height - px(a.top) - px(a.bottom));
    }
    const lab = el.closest("label");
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
for (const [size, viewport] of Object.entries(SIZES)) {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  for (const s of SURFACES) {
    const page = await ctx.newPage();
    const name = `${s.name} ${size}`;
    try {
      await page.goto(BASE + s.url);
      await page.waitForSelector(s.wait, { timeout: 20_000 });
      await sleep(2500);
      const c = await page.evaluate(checks, s.root);
      if (SHOTS) {
        fs.mkdirSync(SHOTS, { recursive: true });
        await page.screenshot({ path: path.join(SHOTS, `${s.name}-${size}.png`) });
      }
      // (The fleet demo is a board inside a write-up: only its frame is checked.)
      const problems = [
        s.root !== "#demo > .frame" && !c.phone && "not in the phone layout",
        c.sideways && "the page scrolls sideways",
        ...c.off.map((o) => `off the screen: ${o}`),
        ...c.small.map((o) => `too small to tap: ${o}`),
      ].filter(Boolean);
      if (problems.length) {
        failed++;
        console.log(`✗ ${name}`);
        for (const p of [...new Set(problems)].slice(0, 25)) console.log(`    ${p}`);
      } else console.log(`✓ ${name}${c.tiny ? `  (${c.tiny} bits of text under 11px)` : ""}`);
      if (process.env.PHONE_TINY) for (const t of c.tinyList) console.log(`    small text: ${t}`);
    } catch (e) {
      failed++;
      console.log(`✗ ${name}: ${e.message.split("\n")[0]}`);
    }
    await page.close();
  }
  await ctx.close();
}
await browser.close();
server.close();
if (failed) {
  console.log(`\n${failed} failed. Phones need: no sideways scrolling, nothing off the screen, 44 px to tap (spec decision 67).`);
  process.exit(1);
}
