<script setup lang="ts">
// The home page's picture: a short silent loop, served by this site. Clicking it plays the
// whole video from YouTube in a dialog. Nothing is asked of YouTube before that click, and
// its no-cookie player is the one that's used (site/privacy.md says both).
import { withBase } from "vitepress";
import { nextTick, onMounted, ref } from "vue";

const VIDEO = "U6o5cqf9r-0";
const LOOP = "/shots/clip-replay"; // .webm and its first frame, .jpg

const open = ref(false);
const dialog = ref<HTMLDialogElement>();
const loop = ref<HTMLVideoElement>();
/** Someone who asked their system for less motion gets the still picture. */
const still = ref(false);
onMounted(() => (still.value = matchMedia("(prefers-reduced-motion: reduce)").matches));

async function play() {
  loop.value?.pause();
  open.value = true;
  await nextTick();
  dialog.value?.showModal();
}
/** Esc, the button, or a click beside the player: taking the player away is what stops it. */
function closed() {
  open.value = false;
  if (!still.value) loop.value?.play().catch(() => {});
}
</script>

<template>
  <div class="hero-video">
    <button type="button" aria-label="Watch the Starglance video" @click="play">
      <video
        ref="loop"
        :key="String(still)"
        :src="withBase(`${LOOP}.webm`)"
        :poster="withBase(`${LOOP}.jpg`)"
        :autoplay="!still"
        muted
        loop
        playsinline
        preload="metadata"
        aria-hidden="true"
        tabindex="-1"
      ></video>
      <span class="hero-play"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z" /></svg>Watch the video</span>
    </button>
    <dialog v-if="open" ref="dialog" aria-label="The Starglance video" @close="closed" @click.self="dialog?.close()">
      <iframe
        :src="`https://www.youtube-nocookie.com/embed/${VIDEO}?autoplay=1&rel=0`"
        title="Starglance: Live Fleet Dashboard for Star Citizen"
        allow="autoplay; encrypted-media; fullscreen; picture-in-picture"
        referrerpolicy="strict-origin-when-cross-origin"
        allowfullscreen
      ></iframe>
      <p>
        <a :href="`https://www.youtube.com/watch?v=${VIDEO}`" target="_blank" rel="noopener noreferrer">Watch it on YouTube</a>
        <!-- Focus here, not in YouTube's frame, which would keep Esc to itself. -->
        <button type="button" autofocus @click="dialog?.close()">Close</button>
      </p>
    </dialog>
  </div>
</template>
