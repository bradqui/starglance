// Stand-ins for the demo screenshots and clips, for a pull request's check build of the site
// when nothing that takes them changed (.github/workflows/pages.yml). The guide imports them
// from /shots/, and they only exist once `npm run shots -- demo clips` has run, which takes
// minutes and whose pictures a check throws away. Each missing one becomes a copy of a
// committed screenshot (or an empty clip), so the site still builds and every link is still
// checked. Never for a site that's published: that takes the real ones, fresh, every time.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PUBLIC = path.join(SITE, "public");
// Any real picture will do: the smallest of the committed app screenshots.
const APP = path.join(PUBLIC, "shots", "app");
const size = (n) => fs.statSync(path.join(APP, n)).size;
const smallest = fs.readdirSync(APP).filter((n) => n.endsWith(".jpg")).sort((a, b) => size(a) - size(b))[0];
const JPEG = fs.readFileSync(path.join(APP, smallest));

function* files(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name === "node_modules" || e.name === "public" || (e.name.startsWith(".") && e.name !== ".vitepress")) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) yield* files(p);
    else if (/\.(md|vue|mts|ts)$/.test(e.name)) yield p;
  }
}

const wanted = new Set();
for (const f of files(SITE)) {
  for (const m of fs.readFileSync(f, "utf8").matchAll(/\/shots\/[A-Za-z0-9._/-]+\.(jpg|png|webm)/g)) wanted.add(m[0]);
}
let made = 0;
for (const ref of wanted) {
  const to = path.join(PUBLIC, ...ref.split("/").filter(Boolean));
  if (!to.startsWith(path.join(PUBLIC, "shots") + path.sep) || fs.existsSync(to)) continue;
  fs.mkdirSync(path.dirname(to), { recursive: true });
  fs.writeFileSync(to, ref.endsWith(".webm") ? Buffer.alloc(0) : JPEG);
  made++;
}
console.log(`${made} stand-in${made === 1 ? "" : "s"} for the demo screenshots and clips (${wanted.size} referenced).`);
