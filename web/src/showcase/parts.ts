import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import Motion from "./Motion.svelte";
import Parts from "./Parts.svelte";
import Suggest from "./Suggest.svelte";
import { beatCss } from "../lib/beat-css";

// Every reading in every display (parts.html), for developing and checking them:
// `npm run parts`; every motion (parts.html?motion): `npm run motion`; and the field that offers
// matches (parts.html?suggest): `npm run suggest`. None is ever published (vite.parts.config.ts).
beatCss();
const q = new URLSearchParams(location.search);
export default mount(q.has("motion") ? Motion : q.has("suggest") ? Suggest : Parts, { target: document.getElementById("app")! });
