<script lang="ts">
  // A round tank: it fills from the bottom, with its reading in the middle (issue 249).
  import { useGauges } from "../../lib/designs";
  import { t } from "../../lib/lang/lang.svelte";
  let { value, text, color, label }: { value: number | null; text: string; color: string; label: string } = $props();
  const design = useGauges();
  const d = $derived(design());
  const level = $derived(Math.max(0, Math.min(1, value ?? 0)));
</script>

<div class="orb round-face {d}" style:--c={color} style:--lvl={level} role="img" aria-label={t("part.aria.plain", { label, text })}>
  <div class="in">{#if value != null}<div class="liquid"><i></i></div>{/if}</div>
  <span class="v num display">{text}</span>
</div>

<style>
  .orb {
    position: relative;
    display: grid;
    place-items: center;
    width: min(100cqw, 100cqh);
    aspect-ratio: 1;
    margin: auto;
    container-type: size;
  }
  .in {
    position: absolute;
    inset: 2%;
    border-radius: 50%;
    overflow: hidden;
    background: var(--bg-2);
    border: 2px solid var(--line-2);
    transform: translateZ(0);
  }
  .liquid {
    position: absolute;
    inset: 0;
    background: linear-gradient(to top, color-mix(in srgb, var(--c) 45%, transparent), color-mix(in srgb, var(--c) 80%, transparent));
    transform: translateY(calc((1 - var(--lvl)) * 100%));
    transition: transform 0.4s ease;
  }
  /* The surface, seen a little from above. */
  .liquid i {
    position: absolute;
    left: -4%;
    right: -4%;
    top: -5cqh;
    height: 10cqh;
    border-radius: 50%;
    background: color-mix(in srgb, var(--c) 70%, var(--text));
    opacity: calc(min(1, var(--lvl) * 20) * 0.85);
  }
  .in::after {
    content: "";
    position: absolute;
    inset: 6% 18% 58%;
    border-radius: 50%;
    background: linear-gradient(rgb(255 255 255 / 0.16), transparent);
  }
  .v {
    position: relative;
    font-size: 27cqmin;
    font-weight: var(--display-weight, 600);
    text-shadow: 0 0 6px var(--bg), 0 1px 3px var(--bg);
  }
  .holo .in {
    background: color-mix(in srgb, var(--c) 7%, transparent);
    border: 1px solid color-mix(in srgb, var(--c) 60%, transparent);
  }
  .holo .liquid {
    background: repeating-linear-gradient(to top, color-mix(in srgb, var(--c) 60%, transparent) 0 4px, color-mix(in srgb, var(--c) 30%, transparent) 4px 7px);
  }
  .holo .in::after,
  .bold .in::after {
    display: none;
  }
  .glass .in {
    border-color: var(--glass-hi);
    box-shadow: inset 0 0 18px var(--glass-shadow);
  }
  .instrument .in {
    background: var(--face);
    border: 4px solid var(--face-rim);
  }
  .bold .in {
    border: none;
    background: var(--line);
  }
  .bold .liquid {
    background: var(--c);
  }
  .bold .liquid i {
    display: none;
  }
</style>
