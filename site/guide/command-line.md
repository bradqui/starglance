---
description: "How to use Starglance from a terminal to switch on Star Citizen's telemetry, join a fleet, open the cockpit view in a browser, and check the game's telemetry settings."
---

# Command line

You can do most of what's in Settings from a terminal too. Open one in the folder with `starglance.exe`:

```
starglance on                 # switch the game's telemetry on (backs up user.cfg)
starglance link <invite>      # join a fleet with the invite link from your org's admin
                              # (--machine "Sim pit" sets what the hub calls this PC)
starglance run --open         # the cockpit view in your browser, and send to the fleet
```

Because `starglance.exe` is a windowed app, the prompt in PowerShell or cmd can come back before its output does. Use `start /wait starglance.exe installs` if you want it to wait.

| Command | What it does |
|---|---|
| `app` | Opens the Windows app with its window and tray icon, the same as double-clicking it |
| `run` | Runs Starglance without a window. It reads the game, serves the cockpit view, and sends to your fleets. Add `--open` to open the view in your browser |
| `link <invite>` | Joins a fleet with an invite link (`--name` sets your display name), or links another PC if you give it the hub's address |
| `open` | Opens your fleet's page in your browser, signed in |
| `cockpit` | Opens the running Starglance's cockpit in your browser. `--page "#fleet"` picks the page, and `--print` gives you the one-time link instead, for a script |
| `unlink` | Stops sending to a fleet and forgets its key |
| `share` | Shows or changes what you share, like `share --off vitals uec` or `share --on vitals` |
| `installs` | Lists your Star Citizen installs and whether telemetry is on for each |
| `status` | Shows the telemetry settings for one channel. On Star Citizen 5.0, it also shows whether telemetry is on in the game's Options, whether Starglance has the game's passphrase, and whether the last session sent any telemetry |
| `on` / `off` | Switches the game's telemetry on or off. `off` puts `user.cfg` back exactly how it was |
| `probe` | Checks whether the running game's telemetry server answers |
| `update` | Updates the Windows app. `--channel beta` or `--channel stable` switches channels first, and `--channel stable` also takes you [back from a beta](/guide/updates#back-to-stable) |
| `protoset` | Extracts the telemetry message definitions from `StarCitizen.exe` |

If you're in more than one fleet, `--hub <address>` tells `open`, `unlink`, and `share` which one you mean. `--channel PTU` (or EPTU, TECH-PREVIEW, or HOTFIX) picks a game channel and keeps Starglance on it, where it would otherwise follow the install the game is running from, and `--path` sets your StarCitizen folder if Starglance doesn't find it by itself.

`starglance <command> --help` lists every option.
