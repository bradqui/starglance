import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import Motion from "./Motion.svelte";
import Parts from "./Parts.svelte";
import { beatCss } from "../lib/beat-css";

// Every reading in every display (parts.html), for developing and checking them:
// `npm run parts`; and every motion (parts.html?motion): `npm run motion`. Neither is ever
// published (vite.parts.config.ts).
beatCss();
export default mount(new URLSearchParams(location.search).has("motion") ? Motion : Parts, { target: document.getElementById("app")! });
