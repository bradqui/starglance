// The ships you boarded under your own name (decisions 466.1 and 466.2): the question whether you
// own them, and the ones that were added without asking.

/** One model. */
export interface BoardedShip {
  /** Its record: what an answer names. */
  id: string;
  name: string;
  /** When you boarded it last, and where, if that's known. */
  t: number;
  place: string | null;
}
export interface BoardedState {
  /** To ask about, the last boarded first: none while you're seated in a ship. */
  asks: BoardedShip[];
  /** Added without asking, and not seen yet. */
  by_itself: BoardedShip[];
  /** The next ones are added without asking. */
  auto: boolean;
  /** Some wait for the game's files, which say what model each is. */
  unread: boolean;
}

/** Have the PC read them. What comes of it is in the state. */
export const readShips = () => void fetch("/api/shipfacts", { cache: "no-store" }).catch(() => {});
