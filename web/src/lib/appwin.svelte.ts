// The Windows app's window, when the page runs inside it (pywebview: window.pywebview.api,
// starglance/app.py's Api). In a browser none of this exists and `inApp` stays false.

export interface AppState {
  /** No Windows title bar: the page's top bar drags the window and has its own buttons. */
  frameless: boolean;
  on_top: boolean;
  maximized: boolean;
  /** Start with Windows; null when it isn't available (running from source). */
  autostart: boolean | null;
  /** Where the app shows (spec decision 96): the taskbar and the tray (closing hides to the
   * tray), the tray only (no taskbar button), or the taskbar only (closing quits). */
  show_in: ShowIn;
  /** Clicking or touching Starglance leaves the game in front (decision 364.1). An app from
   * before it has none. */
  keep_front?: boolean;
  /** Which window this page is in: the main one, or a view's own (decisions 364.2, 382.2). */
  pane?: "main" | OwnView;
}

/** The views that can have a window of their own, for a second monitor. */
export type OwnView = "fleet" | "tools";

export type ShowIn = "both" | "tray" | "taskbar";

interface AppApi {
  state(): Promise<AppState>;
  minimize(): Promise<void>;
  toggle_maximize(): Promise<AppState>;
  hide(): Promise<void>;
  set_on_top(on: boolean): Promise<AppState>;
  start_resize(edge: string): Promise<void>;
  set_frameless(on: boolean): Promise<AppState>;
  set_autostart(on: boolean): Promise<AppState>;
  set_show_in(where: ShowIn): Promise<AppState>;
  open_external(url: string): Promise<boolean>;
  /** Fleet settings: the hub's settings page in its own window (spec decision 35). */
  open_settings(url: string, title: string): Promise<boolean>;
  /** Actions in a small window of their own, on top of the game (spec decision 60). */
  open_actions(): Promise<boolean>;
  /** The fleet or Tools in a window of its own (decisions 364.2 and 382.2). */
  open_pane?(view: OwnView): Promise<boolean>;
  set_keep_front?(on: boolean): Promise<AppState>;
  /** A text box was tapped, or left, with the game kept in front. */
  typing?(on: boolean): Promise<void>;
  /** Windows' folder picker: the game's folder, when Starglance didn't find it (issue #166). */
  pick_folder(): Promise<string | null>;
  /** Windows' save dialog, for a layout, a theme or a backup (lib/share), as base64. No name:
   * they changed their mind. An app from before it has none. */
  save_file?(name: string, data: string): Promise<{ name?: string; error?: string; code?: string; values?: Record<string, string | number> }>;
}

declare global {
  interface Window {
    pywebview?: { api?: Partial<AppApi> };
  }
}

class AppWindow {
  inApp = $state(false);
  state = $state<AppState | null>(null);

  constructor() {
    if (typeof window === "undefined") return;
    // Dragging the frameless window: pywebview drags from anywhere in a drag region (the top
    // bars). Something you click there (a button, a link, a field, a tab, a pop-up) mustn't move the
    // window instead: stop its press before pywebview's listener on the body sees it.
    window.addEventListener(
      "mousedown",
      (e) => {
        const t = e.target as Element | null;
        if (
          t?.closest?.(".pywebview-drag-region") &&
          t.closest('button, a, input, select, textarea, label, summary, [role="button"], [role="tab"], [role="menuitem"], [contenteditable], [role="dialog"], [role="menu"], [role="listbox"]')
        )
          e.stopPropagation();
      },
      true,
    );
    const init = () => {
      void this.refresh();
      // Maximized by a double click, Win+Up or snapping: keep up (the resize edges hide).
      let pending = 0;
      window.addEventListener("resize", () => {
        clearTimeout(pending);
        pending = window.setTimeout(() => void this.refresh(), 250);
      });
    };
    if (window.pywebview?.api?.state) init();
    else window.addEventListener("pywebviewready", init, { once: true });
  }

  get api(): AppApi | null {
    const api = window.pywebview?.api;
    return api?.state ? (api as AppApi) : null;
  }

  async refresh(): Promise<void> {
    const api = this.api;
    if (!api) return;
    this.inApp = true;
    this.state = await api.state();
  }

  minimize = () => void this.api?.minimize();
  /** Frameless: an edge of the page was pressed; Windows resizes the window from it. */
  startResize = (edge: string) => void this.api?.start_resize?.(edge);
  hide = () => void this.api?.hide();
  async toggleMaximize(): Promise<void> {
    if (this.api) this.state = await this.api.toggle_maximize();
  }
  async setOnTop(on: boolean): Promise<void> {
    if (this.api) this.state = await this.api.set_on_top(on);
  }
  /** Opens a new window (Windows can't add or remove a title bar on an open one). */
  async setFrameless(on: boolean): Promise<void> {
    if (this.api) this.state = await this.api.set_frameless(on);
  }
  async setAutostart(on: boolean): Promise<void> {
    if (this.api) this.state = await this.api.set_autostart(on);
  }
  async setKeepFront(on: boolean): Promise<void> {
    if (this.api?.set_keep_front) this.state = await this.api.set_keep_front(on);
  }
  typing = (on: boolean) => void this.api?.typing?.(on);
  async setShowIn(where: ShowIn): Promise<void> {
    if (this.api?.set_show_in) this.state = await this.api.set_show_in(where);
  }
}

export const appWindow = new AppWindow();

/** Actions in their own window: the app's (on top, never taking the game's keyboard), or a
 * browser popup when the page isn't in the app. */
export async function popOutActions(): Promise<void> {
  const api = window.pywebview?.api;
  if (api?.open_actions && (await api.open_actions())) return;
  window.open(`${location.origin}/?popout#actions`, "starglance-actions", "popup,width=520,height=560");
}

/** The view this page is, when it's in a window of its own (decisions 364.2 and 382.2). */
export const ownWindow: OwnView | null = (() => {
  if (typeof location === "undefined") return null;
  const v = new URLSearchParams(location.search).get("window");
  return v === "fleet" || v === "tools" ? v : null;
})();

/** A view in a window of its own, for a second monitor: the app's, or a browser's. */
export async function popOutView(view: OwnView): Promise<void> {
  const api = window.pywebview?.api;
  if (api?.open_pane && (await api.open_pane(view))) return;
  window.open(`${location.origin}/?window=${view}#${view}`, `starglance-${view}`, "popup,width=1280,height=800");
}
