import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import Showcase from "./Showcase.svelte";
import { beatCss } from "../lib/beat-css";
import { installHints } from "../lib/hints";

beatCss();
installHints();
export default mount(Showcase, { target: document.getElementById("app")! });
