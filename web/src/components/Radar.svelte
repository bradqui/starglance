<script lang="ts">
  // Looking for the game. The arm goes around, and the dot is what it finds: brightest as
  // the arm's edge reaches it, then fading to nothing before the arm comes by again.
</script>

<div class="radar" aria-hidden="true"><span></span><i></i></div>

<style>
  .radar {
    --turn: 2.4s;
    /* The dot's bearing, in degrees from the top. The arm starts at the top. */
    --at: 47;
    width: 110px;
    height: 110px;
    border-radius: 50%;
    border: 1px solid var(--line-2);
    background:
      radial-gradient(circle, transparent 54%, var(--line) 55%, transparent 56%),
      radial-gradient(circle, transparent 26%, var(--line) 27%, transparent 28%),
      linear-gradient(90deg, transparent 49.5%, var(--line) 50%, transparent 50.5%),
      linear-gradient(0deg, transparent 49.5%, var(--line) 50%, transparent 50.5%);
    position: relative;
    overflow: hidden;
  }
  span {
    position: absolute;
    inset: 0;
    background: conic-gradient(from 0deg, transparent 75%, var(--accent-dim));
    animation: sweep var(--turn) linear infinite;
  }
  i {
    position: absolute;
    left: calc(50% - 3px);
    top: calc(50% - 3px);
    width: 6px;
    height: 6px;
    border-radius: 50%;
    transform: rotate(calc(var(--at) * 1deg)) translateY(-27.5px);
    background: var(--accent);
    box-shadow: 0 0 10px var(--accent);
    /* (As if it had been going since the turn before, so the first pass finds it too.) */
    animation: blip var(--turn) calc(var(--turn) * (var(--at) / 360 - 1)) infinite;
  }
  @keyframes sweep {
    to {
      transform: rotate(360deg);
    }
  }
  @keyframes blip {
    from {
      opacity: 1;
      animation-timing-function: ease-out;
    }
    75%,
    to {
      opacity: 0;
    }
  }
</style>
