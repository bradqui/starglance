import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { defineConfig, type DefaultTheme, type HeadConfig } from "vitepress";

// The docs site, on GitHub Pages at https://www.starglance.app/ (pages.yml).
// The live demos are built separately (npm run demo) into public/demo/.
const repo = "https://github.com/bradqui/starglance";
const site = "https://www.starglance.app";
// The Starglance Discord: help and community (the app's is web/src/lib/help.ts).
const discord = "https://discord.gg/FYBs8hhnZG";
const description =
  "Starglance is a free, open-source cockpit dashboard for Star Citizen that runs on a second screen, tablet, or phone, with a live fleet page for your org.";
const image = `${site}/shots/cockpit-pilot.jpg`;

// Where search engines and AI tools find the site (docs/RELEASING.md, "Docs site"): each page's
// own title, description, and address, the sitemap, the app and the FAQ as structured data, and
// llms.txt, a plain map of the docs.

/** A page's address on the site: guide/cockpit.md is /guide/cockpit, index.md is /. */
function urlOf(relativePath: string): string {
  const path = relativePath.replace(/(^|\/)index\.md$/, "$1").replace(/\.md$/, "");
  return `${site}/${path}`;
}

/** Markdown to the plain text a structured-data answer holds. */
function plain(md: string): string {
  return md
    .replace(/^:::.*$/gm, "")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/^\s*[-*] /gm, "")
    .replace(/<[^>]+>/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** The FAQ's questions and answers, from its own page (each ## and what follows it). */
function faqEntries(): { q: string; a: string }[] {
  const md = readFileSync(new URL("../faq.md", import.meta.url), "utf-8");
  return md
    .split(/^## /m)
    .slice(1)
    .map((part) => {
      const [q, ...rest] = part.split("\n");
      return { q: plain(q), a: plain(rest.join("\n")) };
    })
    .filter((e) => e.q && e.a);
}

const homeData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": `${site}/#website`,
      url: `${site}/`,
      name: "Starglance",
      description,
      inLanguage: "en-US",
    },
    {
      "@type": "SoftwareApplication",
      name: "Starglance",
      url: `${site}/`,
      description,
      applicationCategory: "GameApplication",
      operatingSystem: "Windows",
      downloadUrl: `${repo}/releases/latest`,
      image,
      screenshot: [image, `${site}/shots/fleet-cards.jpg`],
      offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
      isAccessibleForFree: true,
      license: "https://opensource.org/licenses/MIT",
      sameAs: [repo, discord],
    },
  ],
};

const sidebar: DefaultTheme.SidebarItem[] = [
  {
    text: "Using Starglance",
    items: [
      { text: "Getting started", link: "/guide/getting-started" },
      { text: "The cockpit view", link: "/guide/cockpit" },
      { text: "Actions", link: "/guide/actions" },
      {
        text: "Tools",
        link: "/guide/tools/",
        collapsed: true,
        items: [
          { text: "Quarry", link: "/guide/tools/quarry" },
          { text: "Refinery", link: "/guide/tools/refinery" },
          { text: "Market", link: "/guide/tools/market" },
          { text: "Requisitions", link: "/guide/tools/requisitions" },
          { text: "Spacedock", link: "/guide/tools/spacedock" },
          { text: "Ledger", link: "/guide/tools/ledger" },
        ],
      },
      { text: "Customizing", link: "/guide/customize" },
      { text: "Your own layouts", link: "/guide/layouts" },
      { text: "Your own themes", link: "/guide/themes" },
      { text: "Sharing and backing up", link: "/guide/sharing" },
      { text: "Second screens, tablets, and phones", link: "/guide/other-devices" },
      { text: "Replaying recordings", link: "/guide/replay" },
      { text: "Reporting a problem", link: "/guide/problem-reports" },
      { text: "Updating and checking downloads", link: "/guide/updates" },
      { text: "Command line", link: "/guide/command-line" },
    ],
  },
  {
    text: "Fleets",
    items: [
      { text: "Joining a fleet", link: "/fleet/joining" },
      { text: "The fleet page", link: "/fleet/fleet-page" },
      { text: "Ops", link: "/fleet/ops" },
      { text: "FleetYards", link: "/fleet/fleetyards" },
    ],
  },
  {
    text: "Running a hub",
    items: [
      { text: "Setting up a hub", link: "/hub/running" },
      { text: "Hosted hubs", link: "/hub/hosting" },
      { text: "Admin", link: "/hub/admin" },
      { text: "Your own name service", link: "/hub/name-service" },
      { text: "Self-hosting", link: "/hub/self-hosting" },
    ],
  },
  {
    text: "About",
    items: [
      { text: "Know before you use it", link: "/know-before" },
      { text: "Security", link: "/security" },
      { text: "Privacy", link: "/privacy" },
      { text: "FAQ and troubleshooting", link: "/faq" },
      { text: "What changed on the site", link: "/changelog" },
    ],
  },
];

// Each page's title and description, kept for llms.txt as the pages are built.
const pages = new Map<string, { title: string; description: string }>();

export default defineConfig({
  title: "Starglance",
  description,
  base: "/",
  lang: "en-US",
  cleanUrls: true,
  lastUpdated: true,
  sitemap: {
    hostname: `${site}/`,
    // The demos are plain pages next to the docs, so VitePress doesn't list them by itself.
    transformItems: (items) => [...items, { url: "demo/cockpit.html" }, { url: "demo/" }],
  },
  appearance: "dark",
  head: [
    ["link", { rel: "icon", type: "image/svg+xml", href: "/favicon.svg" }],
    ["meta", { property: "og:type", content: "website" }],
    ["meta", { property: "og:site_name", content: "Starglance" }],
    ["meta", { property: "og:image", content: image }],
    ["meta", { name: "twitter:card", content: "summary_large_image" }],
    ["meta", { name: "twitter:image", content: image }],
  ],
  transformPageData(pageData) {
    if (pageData.isNotFound) return;
    pages.set(pageData.relativePath, {
      title: pageData.title,
      description: pageData.frontmatter.description ?? pageData.description ?? description,
    });
  },
  transformHead({ pageData }) {
    if (pageData.isNotFound) return [];
    const url = urlOf(pageData.relativePath);
    const home = pageData.relativePath === "index.md";
    const title = home ? "Starglance: your Star Citizen ship and crew, at a glance" : `${pageData.title} | Starglance`;
    const text = pageData.frontmatter.description ?? description;
    const head: HeadConfig[] = [
      ["link", { rel: "canonical", href: url }],
      ["meta", { property: "og:url", content: url }],
      ["meta", { property: "og:title", content: title }],
      ["meta", { property: "og:description", content: text }],
      ["meta", { name: "twitter:title", content: title }],
      ["meta", { name: "twitter:description", content: text }],
    ];
    const data =
      home ? homeData
      : pageData.relativePath === "faq.md"
        ? {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            mainEntity: faqEntries().map((e) => ({
              "@type": "Question",
              name: e.q,
              acceptedAnswer: { "@type": "Answer", text: e.a },
            })),
          }
        : null;
    if (data) head.push(["script", { type: "application/ld+json" }, JSON.stringify(data)]);
    return head;
  },
  buildEnd({ outDir }) {
    // llms.txt (llmstxt.org): what Starglance is, and every page with its own description.
    const line = (item: DefaultTheme.SidebarItem) => {
      const file = `${item.link!.replace(/^\//, "").replace(/\/$/, "/index")}.md`; // (a folder's own page is its index)
      const page = pages.get(file);
      return `- [${item.text}](${urlOf(file)}): ${page?.description ?? ""}`;
    };
    const text = [
      "# Starglance",
      "",
      `> ${description}`,
      "",
      "Starglance is a fan-made Windows app for Star Citizen, free and MIT licensed. It reads the game's own local telemetry stream and its Game.log (never game memory) and shows your ship and character on a dashboard: on a second monitor, a tablet, or a phone. Orgs can run their own hub (one Docker container) for a live fleet page and ops. It is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games.",
      "",
      `Download: ${repo}/releases/latest`,
      `Source: ${repo}`,
      `Live demos: ${site}/demo/cockpit.html (cockpit view) and ${site}/demo/ (fleet page)`,
      `Help: ${discord}`,
      "",
      // (A page with pages under it, as Tools has, is followed by them.)
      ...sidebar.flatMap((group) => [`## ${group.text}`, "", ...(group.items ?? []).flatMap((item) => [item, ...(item.items ?? [])]).map(line), ""]),
    ].join("\n");
    writeFileSync(join(outDir, "llms.txt"), text, "utf-8");
  },
  // The demos are plain pages next to the docs, not VitePress pages.
  ignoreDeadLinks: [/^\/demo\//, /^\.\.?\/demo\//],
  themeConfig: {
    logo: { light: "/logo-light.svg", dark: "/logo.svg" },
    nav: [
      { text: "Guide", link: "/guide/getting-started", activeMatch: "/guide/" },
      { text: "Fleets", link: "/fleet/joining", activeMatch: "/fleet/" },
      { text: "Run a hub", link: "/hub/running", activeMatch: "/hub/" },
      {
        text: "Live demo",
        items: [
          { text: "Cockpit view", link: `${site}/demo/cockpit.html`, target: "_self" },
          { text: "Fleet page", link: `${site}/demo/`, target: "_self" },
        ],
      },
      { text: "Download", link: `${repo}/releases/latest` },
    ],
    sidebar,
    socialLinks: [
      { icon: "discord", link: discord, ariaLabel: "Starglance on Discord" },
      { icon: "github", link: repo, ariaLabel: "Starglance on GitHub" },
    ],
    search: { provider: "local" },
    editLink: { pattern: `${repo}/edit/main/site/:path`, text: "Suggest a change to this page" },
    footer: {
      message:
        `If you have a question or a problem, ask on the <a href="${discord}" target="_blank" rel="noopener noreferrer">Starglance Discord</a>.<br>` +
        '<img class="community-badge" src="/made-by-the-community.png" alt="Made by the Community" width="72" height="72"><br>' +
        "This is an unofficial Star Citizen fan site, not affiliated with the Cloud Imperium group of companies. All content on this site not authored by its host or users are property of their respective owners. Star Citizen is a trademark of Cloud Imperium Rights LLC. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games. Starglance is MIT licensed.",
    },
    outline: { level: [2, 3] },
  },
});
