<script setup lang="ts">
// The home page's picture: a short silent loop, served by this site. Clicking it plays the
// whole video from YouTube in a dialog. Nothing is asked of YouTube before that click, and
// its no-cookie player is the one that's used (site/privacy.md says both).
import { withBase } from "vitepress";
import { nextTick, onMounted, ref } from "vue";

const VIDEO = "U6o5cqf9r-0";
// 0:42 to 1:05 of that video, without its sound, fading from and to black:
// ffmpeg -ss 42 -t 23 -i <video> -an -vf "fps=30,scale=1280:-2,fade=t=in:st=0:d=0.7,fade=t=out:st=22.3:d=0.7"
const LOOP = "/hero/loop"; // .mp4, .webm for browsers without H.264, and .jpg, a still
// The players named in it are the people who make Starglance, and they're fine with it.

const open = ref(false);
const dialog = ref<HTMLDialogElement>();
const loop = ref<HTMLVideoElement>();
/** The still picture instead: for someone who asked their system for less motion, and where
 * the browser won't play it by itself (a phone saving its battery), as the loop starts black. */
const still = ref(false);
onMounted(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) still.value = true;
  else loop.value?.play().catch((e: DOMException) => (still.value = e.name === "NotAllowedError"));
});

async function play() {
  loop.value?.pause();
  open.value = true;
  await nextTick();
  dialog.value?.showModal();
}
/** Esc, the button, or a click beside the player: taking the player away is what stops it. */
function closed() {
  open.value = false;
  loop.value?.play().catch(() => {});
}
</script>

<template>
  <div class="hero-video">
    <button type="button" aria-label="Watch the Starglance video" @click="play">
      <img v-if="still" :src="withBase(`${LOOP}.jpg`)" alt="" />
      <video
        v-else
        ref="loop"
        autoplay
        muted
        loop
        playsinline
        preload="auto"
        aria-hidden="true"
        tabindex="-1"
      >
        <source :src="withBase(`${LOOP}.mp4`)" type="video/mp4" />
        <source :src="withBase(`${LOOP}.webm`)" type="video/webm" />
      </video>
      <span class="hero-play"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z" /></svg>Watch the video<small>1:22</small></span>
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
