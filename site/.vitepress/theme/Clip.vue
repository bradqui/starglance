<script setup lang="ts">
// A short silent clip from public/shots/ (npm run shots records them), looping like a GIF.
// It plays only while it's on the screen, so a page with several doesn't run them all at once,
// and it's fetched only then: until it plays, its still picture shows. For someone who asked
// their system for less motion it never starts by itself: they get the still, with the
// browser's own controls to play it.
import { withBase } from "vitepress";
import { onBeforeUnmount, onMounted, ref } from "vue";

const props = defineProps<{ name: string; caption?: string }>();
const video = ref<HTMLVideoElement>();
const calm = ref(false);
let seen: IntersectionObserver | undefined;

onMounted(() => {
  const el = video.value;
  if (!el) return;
  calm.value = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (calm.value) return;
  seen = new IntersectionObserver(
    ([entry]) => {
      // A browser that won't play it by itself (a phone saving its battery) leaves the still.
      if (entry.isIntersecting) el.play().catch(() => {});
      else el.pause();
    },
    { threshold: 0.25 },
  );
  seen.observe(el);
});
onBeforeUnmount(() => seen?.disconnect());
</script>

<template>
  <figure class="clip">
    <video
      ref="video"
      :src="withBase(`/shots/${props.name}.webm`)"
      :poster="withBase(`/shots/${props.name}.jpg`)"
      :controls="calm"
      muted
      loop
      playsinline
      preload="none"
    ></video>
    <figcaption v-if="caption">{{ caption }}</figcaption>
  </figure>
</template>
