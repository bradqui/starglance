import { mount } from "svelte";
import "../app.css";
import "../designs.css";
import "../settings.css";
import Showcase from "./Showcase.svelte";
import { beatCss } from "../lib/beat-css";
import { installHints } from "../lib/hints";
import { startLanguage } from "../lib/lang/lang.svelte";

beatCss();
installHints();
await startLanguage(); // `?lang=fr`, as the app's own page
export default mount(Showcase, { target: document.getElementById("app")! });
