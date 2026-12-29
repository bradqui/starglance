// Scan the PC's QR code from the pairing page itself (decision 227.1): an app on the Home
// Screen has no address bar and the camera app opens links in the browser, so without this
// the code has to be typed there. Built on its own as /pair-scan.js (web/pair-scan.ts),
// which the agent serves to devices not paired yet, and loaded only when someone taps Scan.
// The browser's own reader where there is one (Chrome on Android), else qr's (Safari,
// Firefox). Frames stay on the device, and a scanned address is never opened.
// It has no words of its own (decision 374.2): it's one file served before pairing, so it
// can't use t(), which brings the page's words and fetches a language from the page. The PC
// writes the pairing page in the language the browser asks for, and puts what this file
// says on the page's <video> as data- attributes (agent/starglance/lanview.py).
import { decodeQR } from "qr/decode.js";

interface Detector {
  detect(source: CanvasImageSource): Promise<{ rawValue: string }[]>;
}
interface DetectorClass {
  new (options: { formats: string[] }): Detector;
  getSupportedFormats(): Promise<string[]>;
}

/** The pairing code in a scanned text. `other`: a pairing code, but for another PC. */
export function codeFrom(text: string, here: string): { code: string } | { other: true } | null {
  let url: URL;
  try {
    url = new URL(text);
  } catch {
    return null;
  }
  const code = url.searchParams.get("code") ?? "";
  if (!/^https?:$/.test(url.protocol) || url.pathname !== "/pair" || !/^\d{6}$/.test(code)) return null;
  // Two secure names are two PCs. A plain http:// address can be this PC's too (its router
  // may not look the secure name up), so its code is tried here.
  if (url.protocol === "https:" && url.host !== new URL(here).host) return { other: true };
  return { code };
}

/** What this file can say: each is the attribute `data-<name>` on the page's <video>, where
 *  the PC wrote the words in the page's language (a test holds the page to this list). */
export const WORDS = ["denied", "none", "busy", "failed", "other", "unknown"] as const;
export type Word = (typeof WORDS)[number];

/** One of them, as the page has it. */
export const said = (video: HTMLVideoElement, word: Word): string => video.dataset[word] ?? "";

/** Why the camera didn't start. */
export function whyNot(name: string): Word {
  if (name === "NotAllowedError" || name === "SecurityError") return "denied";
  if (name === "NotFoundError" || name === "OverconstrainedError") return "none";
  if (name === "NotReadableError") return "busy";
  return "failed";
}

async function reader(): Promise<(frame: HTMLCanvasElement, ctx: CanvasRenderingContext2D) => Promise<string[]>> {
  const Native = (globalThis as { BarcodeDetector?: DetectorClass }).BarcodeDetector;
  try {
    if (Native && (await Native.getSupportedFormats()).includes("qr_code")) {
      const detector = new Native({ formats: ["qr_code"] });
      return async (frame) => (await detector.detect(frame)).map((found) => found.rawValue);
    }
  } catch {
    // There by name only (no Play services): read it here.
  }
  return async (frame, ctx) => {
    try {
      const { width, height } = frame;
      return [decodeQR({ width, height, data: ctx.getImageData(0, 0, width, height).data }, { timeLimit: 60 })];
    } catch {
      return []; // none in this frame
    }
  };
}

const EVERY_MS = 150;
const LONGEST = 720;

/** Show the camera in `video` and look for the PC's code until it's found or stopped.
 * Rejects with words for the page when the camera doesn't start. */
export async function scan(video: HTMLVideoElement, found: (code: string) => void, say: (text: string) => void): Promise<() => void> {
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
  } catch (e) {
    throw new Error(said(video, whyNot((e as DOMException)?.name ?? "")));
  }
  let timer = 0;
  let over = false;
  const stop = () => {
    over = true;
    clearTimeout(timer);
    for (const track of stream.getTracks()) track.stop();
    video.srcObject = null;
  };
  try {
    video.srcObject = stream;
    await video.play();
  } catch {
    stop();
    throw new Error(said(video, whyNot("")));
  }
  const read = await reader();
  const frame = document.createElement("canvas");
  const ctx = frame.getContext("2d", { willReadFrequently: true })!;
  const look = async () => {
    if (over) return;
    const scale = Math.min(1, LONGEST / Math.max(video.videoWidth, video.videoHeight, 1));
    const width = Math.round(video.videoWidth * scale);
    const height = Math.round(video.videoHeight * scale);
    if (width && height) {
      if (frame.width !== width || frame.height !== height) [frame.width, frame.height] = [width, height];
      ctx.drawImage(video, 0, 0, width, height);
      for (const text of await read(frame, ctx).catch(() => [])) {
        if (over) return;
        const got = codeFrom(text, location.href);
        if (got && "code" in got) {
          stop();
          found(got.code);
          return;
        }
        say(said(video, got ? "other" : "unknown"));
      }
    }
    if (!over) timer = window.setTimeout(look, EVERY_MS);
  };
  void look();
  return stop;
}
