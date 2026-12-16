// How a version is said (shared/starglance_shared/versions.py has the rules): a beta is
// "1.5.0b2" inside the app and the hub, and "1.5.0 beta 2" wherever a person reads it.

export function versionName(v: string): string {
  return v.replace(/^(\d+\.\d+\.\d+)b(\d+)$/, "$1 beta $2");
}

export function isBeta(v: string | null | undefined): boolean {
  return /^\d+\.\d+\.\d+b\d+$/.test(v ?? "");
}
