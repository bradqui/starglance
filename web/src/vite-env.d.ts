/// <reference types="svelte" />
/// <reference types="vite/client" />

declare module "virtual:release-notes" {
  const notes: import("./lib/whatsnew").ReleaseNotes;
  export default notes;
}
