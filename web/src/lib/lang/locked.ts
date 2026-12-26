// The strings only a language the project supplies may word (decision 345.1): the ones that
// ask for trust or say what a switch lets others do, marked `locked` in
// web/src/lang/notes.json. The build hands the page their keys (web/lang.ts); the notes
// themselves are for translators and aren't shipped.
declare const __LOCKED__: string[];

function fromBuild(): ReadonlySet<string> | null {
  try {
    return new Set(__LOCKED__);
  } catch {
    return null; // a page built without the list (the parts page)
  }
}

/** Their keys. Null where the build didn't say: such a page takes no language of a player's
 *  own at all, since it couldn't tell which strings to leave alone. */
export const LOCKED: ReadonlySet<string> | null = fromBuild();
