// What each reading tells you, in a sentence, for the library of a layout's editor: a name
// like "Landed or flying" or "G-safe" doesn't say it by itself. The displays say how it
// looks; this says what it is.
import { t } from "../lang/lang.svelte";
import { keyOf, type ReadingId } from "./readings";

/** What a reading is, in the language on show. */
export const aboutReading = (id: ReadingId): string => t(`about.${keyOf(id)}`);
