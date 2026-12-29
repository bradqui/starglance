import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import CockpitDemo from "./CockpitDemo.svelte";
import { beatCss } from "../lib/beat-css";
import { installHints } from "../lib/hints";
import { startLanguage } from "../lib/lang/lang.svelte";

// The cockpit demo page (demo/cockpit.html): the real App on a recorded session.

beatCss();
installHints();
await startLanguage(); // `?lang=fr`, as the app's own page
export default mount(CockpitDemo, { target: document.getElementById("app")! });
