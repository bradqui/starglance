import DefaultTheme from "vitepress/theme";
import type { Theme } from "vitepress";
import Clip from "./Clip.vue";
import Demo from "./Demo.vue";
import "@fontsource/orbitron/latin-400.css";
import "./custom.css";

export default {
  extends: DefaultTheme,
  enhanceApp({ app }) {
    app.component("Clip", Clip);
    app.component("Demo", Demo);
  },
} satisfies Theme;
