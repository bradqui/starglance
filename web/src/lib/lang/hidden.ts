// What never belongs in a string of a language file, the project's or a player's own
// (decisions 326.4 and 345.1): control characters, the ones that turn the text's direction
// around, and the ones that can't be seen. A sentence can be made to read as another with
// them, and nobody looking at the file would see how. (A no-break space is fine: French
// needs it. So are a tab and a line break.)
const HIDDEN =
  /[\u0000-\u0008\u000B-\u001F\u007F-\u009F\u061C\u115F\u1160\u180E\u200B-\u200F\u2028-\u202E\u2060-\u206F\u3164\uFEFF\uFFA0\uFFF9-\uFFFB\u{E0000}-\u{E007F}]/u;

/** Has it a character that can't be seen, or one that turns the text around? */
export const hidden = (text: string): boolean => HIDDEN.test(text);
