// How a player's own theme is told from a built-in one: its id.
const ID = /^t-[a-z0-9]{1,24}$/;
export const isThemeId = (v: unknown): v is string => typeof v === "string" && ID.test(v);
