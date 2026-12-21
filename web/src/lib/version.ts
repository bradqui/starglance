// How a version is said (shared/starglance_shared/versions.py has the rules): a beta is
// "1.5.0b2" inside the app and the hub, and "1.5.0 beta 2" wherever a person reads it.

export function versionName(v: string): string {
  return v.replace(/^(\d+\.\d+\.\d+)b(\d+)$/, "$1 beta $2");
}

export function isBeta(v: string | null | undefined): boolean {
  return /^\d+\.\d+\.\d+b\d+$/.test(v ?? "");
}

/** A release's tag, as shared/starglance_shared/versions.py's `release_tag` makes it:
 *  1.5.0 -> v1.5.0, 1.5.0b2 -> v1.5.0-beta.2. Null for a development build's version. */
export function releaseTag(v: string): string | null {
  const m = /^(\d+\.\d+\.\d+)(?:b(\d+))?$/.exec(v);
  return m ? `v${m[1]}${m[2] ? `-beta.${m[2]}` : ""}` : null;
}
