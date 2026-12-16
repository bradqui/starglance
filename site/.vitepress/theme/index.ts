import DefaultTheme from "vitepress/theme";
import type { Theme } from "vitepress";
import { h } from "vue";
import Clip from "./Clip.vue";
import Demo from "./Demo.vue";
import HeroVideo from "./HeroVideo.vue";
import "@fontsource/orbitron/latin-400.css";
import "./custom.css";

export default {
  extends: DefaultTheme,
  Layout: () => h(DefaultTheme.Layout, null, { "home-hero-image": () => h(HeroVideo) }),
  enhanceApp({ app }) {
    app.component("Clip", Clip);
    app.component("Demo", Demo);
  },
} satisfies Theme;
