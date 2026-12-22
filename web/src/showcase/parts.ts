import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import Parts from "./Parts.svelte";
import { beatCss } from "../lib/beat-css";

// Every reading in every display (parts.html), for developing and checking them:
// `npm run parts`. It is never published (vite.parts.config.ts).
beatCss();
export default mount(Parts, { target: document.getElementById("app")! });
