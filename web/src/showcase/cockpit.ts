import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import CockpitDemo from "./CockpitDemo.svelte";
import { beatCss } from "../lib/beat-css";

// The cockpit demo page (demo/cockpit.html): the real App on a recorded session.

beatCss();
export default mount(CockpitDemo, { target: document.getElementById("app")! });
