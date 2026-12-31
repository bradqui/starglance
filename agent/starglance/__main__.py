"""Command line for the agent (the tray app comes later).

python -m starglance run     [--open] [--game-port 2943] [--ui-port 8740] [--no-uplink]
python -m starglance run     --replay [FILES...] [--speed 1] [--open] [--uplink]
python -m starglance link    <invite link>            # join a fleet (from an admin)
python -m starglance link    https://fleet.example     # link another PC to your account
python -m starglance open                              # open the fleet page, signed in
python -m starglance unlink
python -m starglance share   [--off vitals uec ...] [--on ...]
python -m starglance installs
python -m starglance status  [--channel LIVE]
python -m starglance on      [--channel LIVE]
python -m starglance off     [--channel LIVE]
python -m starglance protoset [--channel LIVE] [--out telemetry.protoset] [--force]
python -m starglance probe   [--channel LIVE]
"""

from __future__ import annotations

import argparse
import contextlib
import logging
import sys
from pathlib import Path

from starglance_shared import SHARE_CATEGORIES

from . import gamecfg, installs, paths, protoset, switch, winenv
from .installs import Install


def _pick(args) -> Install:
    extra = [Path(args.path)] if args.path else []
    found = installs.find_installs(extra)
    if args.path and found:
        installs.remember_root(Path(args.path))
    if args.channel:
        match = [i for i in found if i.channel == args.channel.upper()]
        if not match:
            sys.exit(
                f"No {args.channel.upper()} install found. Found: {_names(found) or 'none'}. "
                "Use --path to point at your StarCitizen folder."
            )
        return match[0]
    if len(found) == 1:
        return found[0]
    live = [i for i in found if i.channel == "LIVE"]
    if live:
        return live[0]
    sys.exit(f"Pick a channel with --channel. Found: {_names(found) or 'none'}.")


def _names(found: list[Install]) -> str:
    return ", ".join(f"{i.channel}" for i in found)


def _find(args) -> Install | None:
    """Like _pick, but None instead of exiting (e.g. replaying on a PC without the game)."""
    try:
        return _pick(args)
    except SystemExit:
        return None


def cmd_run(args) -> None:
    import asyncio
    import webbrowser

    def ready(server) -> None:
        if args.open:
            webbrowser.open(server.open_url())  # a one-time link: it connects the browser

    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(serve(args, on_ready=ready))


def cmd_app(args) -> None:
    from .app import run_app

    run_app(args)


def cmd_update(args) -> None:
    from .handover import update_command

    update_command(args.channel)


def cmd_uninstall(args) -> None:
    """Windows' Settings -> Apps -> Uninstall runs this (install.py)."""
    from . import localcall
    from .install import uninstall

    def running() -> bool:
        mode = localcall.ask(8740, "/api/mode")  # what anyone may ask: nothing of ours in it
        return bool(mode and mode.get("mode") == "local")

    result, shown = uninstall(running=running)
    print(result)  # English, like the rest of the command line
    if sys.platform == "win32" and getattr(sys, "frozen", False) and sys.stdout is None:
        import ctypes

        # Windows' Settings ran it: a box, in the player's language (decision 374.3).
        ctypes.windll.user32.MessageBoxW(None, shown, "Starglance", 0x40)


def _follow(pipeline, loop, install: Install, watch=None, still=lambda: True, again=None):
    """Game.log and the place names for ``install``: the log's lines into the pipeline, and
    every line past the game's watcher (``gamewatch.py``). ``still``: this install is the
    one being read; lines on their way when another took its place are dropped. ``again``:
    told when the game starts a new session (its language may be another now)."""
    from .gamelog import GameLogTail

    pipeline.attach_log()
    _load_place_names(pipeline, loop, install.path, still)

    def new_log() -> None:
        if watch is not None:
            watch.on_new_log()
        loop.call_soon_threadsafe(lambda: still() and pipeline.on_new_log())
        # The game was started again: its names are read again if its language, or the
        # player's language file, is another now (decision 376.1). Never on a timer.
        _load_place_names(pipeline, loop, install.path, still, changed=True)
        if again is not None:
            again()

    def line(text: str, quiet: bool) -> None:
        loop.call_soon_threadsafe(lambda: still() and pipeline.on_log(text, None, quiet))

    def notices():
        # (On the follower's own thread, before its first line: the first time after a game
        # update this opens the game's archive, which takes a few seconds.)
        from . import gamelang

        found = gamelang.load(install.path)
        loop.call_soon_threadsafe(lambda: still() and pipeline.set_notices(found))
        return found

    return GameLogTail(
        install.game_log, line, new_log, watch.on_line if watch is not None else None, notices
    )


def _starting_install(args) -> tuple[Install | None, bool]:
    """The install to read as the agent starts, and whether it then follows the game to
    another (decision 247.1): not when one was named (``--channel``, ``--game-port``).
    Unnamed, it is the one a game is being played from if the logs say so, else LIVE."""
    from .gamewatch import written_elsewhere

    install = _find(args)
    follows = not args.channel and not getattr(args, "game_port", None)
    if follows and install is not None:
        extra = [Path(args.path)] if args.path else []
        install = written_elsewhere(install, installs.find_installs(extra)) or install
    return install, follows


async def _watch_game(control) -> None:
    """Every 20 seconds, where the game is running. While its window is in front, its
    folder: one Starglance didn't know is remembered (issue #166), and the game is read
    from there. Otherwise the install whose Game.log is being written (decision 247.1)."""
    import asyncio

    from .keys import game_in_front

    while True:
        await asyncio.sleep(20)
        try:
            folder = game_in_front() if sys.platform == "win32" else None
            if folder is not None:
                control.game_seen(folder)
            else:
                control.game_written_elsewhere()
        except Exception:  # never the end of the agent
            logging.getLogger(__name__).debug("Watching for the game's folder", exc_info=True)


async def _watch_bindings(actions, pipeline) -> None:
    """Every 20 seconds, whether the game's list of actions is due to be read again: a game
    update writes its files for a long time, and Starglance may be running all along (issue
    #256). Pages that are open then ask for the new one."""
    import asyncio

    reads = actions.reads
    while True:
        await asyncio.sleep(20)
        try:
            now = await asyncio.to_thread(actions.check_again)
            if now != reads:
                reads = now
                pipeline._notify("actions", None)
        except Exception:  # never the end of the agent
            logging.getLogger(__name__).debug("Reading the actions again", exc_info=True)


async def serve(args, *, stop=None, on_ready=None, say=print) -> None:
    """The agent: read the game (or a replay), serve the local view, send to the fleet when
    linked. Until ``stop`` (an asyncio.Event) is set, or forever. ``on_ready(server)`` once
    the local view is up. ``run`` and the Windows app (app.py) both use this."""
    import asyncio

    from .localserver import LocalServer, local_key
    from .runtime import GameReader, Pipeline, ReplaySource

    playhead = None
    if getattr(args, "replay", None) is not None:
        from .replay import FIXTURES_DIR, Playhead, Recording, default_fixtures

        files = [Path(f) for f in args.replay] or default_fixtures(FIXTURES_DIR)
        if not files:
            raise SystemExit("No recordings to replay.")
        say(f"Indexing {len(files)} recording(s)...")
        playhead = Playhead(Recording.load(files, _report_protoset(files)), speed=args.speed)

    tail = None
    watch = None
    install = None
    follows = False
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=args.ui_port, playhead=playhead)
    # This PC's key (spec decision 101): only this Windows account can read it, so its
    # pages, the app's second copy and the command line can prove they're the player's.
    server.secret = await asyncio.to_thread(local_key)
    await server.start()
    loop = asyncio.get_running_loop()

    def language_again() -> None:
        """The game started a new session, or another install was taken up: its language
        may be another now, so the actions' labels in it are looked at again (decision
        376.1; the names are by ``_follow``). On a thread of its own: it reads files."""
        import threading

        if server.actions is not None:
            work = server.actions.language_again
            threading.Thread(target=work, name="game-language", daemon=True).start()

    if playhead is not None:
        reader = ReplaySource(pipeline, loop, playhead, log_only=getattr(args, "log_only", False))
        rec = playhead.rec
        source = (
            f"Replaying {len(rec.chapters)} recording(s), {rec.duration / 60:.1f} min, "
            f"{len(rec.markers)} events. Use the timeline at the bottom of the page."
        )
    else:
        from .gamewatch import GameWatch

        install, follows = _starting_install(args)
        watch = GameWatch(install)
        reader = GameReader(pipeline, loop, install=install, port=args.game_port, watch=watch)
        if install is not None:
            tail = _follow(
                pipeline,
                loop,
                install,
                watch,
                lambda i=install: reader.install is i,
                language_again,
            )
        game = f"port {args.game_port}" if args.game_port else "port from Game.log"
        source = f"Game: {install.channel if install else 'no install found'}, {game}."
    reader.start()
    if tail is not None:
        tail.start()
    game_watch = None
    # Live: send to the fleet when linked. Replay: only when asked (it isn't real play).
    from .control import AgentControl

    control = AgentControl(
        pipeline,
        server,
        install=install,
        hub_override=args.hub,
        uplink_wanted=args.uplink if playhead is not None else not args.no_uplink,
        announce=say,
    )
    from .lanview import LanView
    from .selfupdate import Updater

    updater = control.updater = Updater(pipeline, announce=say)
    from .report import Reports

    reports = control.reports = Reports(
        pipeline,
        install=control.install,
        live=playhead is None,
        notify=lambda status: pipeline._notify("reports", status),
    )
    reports.loop = loop

    async def prune_recent() -> None:  # nothing older than 30 minutes, even when idle
        while True:
            await asyncio.sleep(60)
            reports.buffer.prune()

    pruning = loop.create_task(prune_recent())
    from .toolhost import ToolHost

    # Your tool records (decision 271.1): kept on this PC; a replay's only in memory. When
    # they can't be opened, the page says why and everything else runs as usual.
    tools = ToolHost(server, install.channel if install else None, in_memory=playhead is not None)
    await tools.open()

    async def tool_ticks() -> None:
        while True:
            await asyncio.sleep(30)
            try:
                await tools.tick()
            except Exception:  # never the end of the agent
                logging.getLogger(__name__).exception("Tool sessions")

    tool_ticking = loop.create_task(tool_ticks())

    # Public price lists (decisions 287.1 and 287.4): off until the player says yes, and
    # asked for only while a tool that needs them is open.
    from .publiclists import PublicLists

    lists = server.lists = PublicLists(lambda state: pipeline._notify("lists", state))
    lists.named = tools.name
    await lists.start()
    if playhead is None:  # from the game's own files (359.1, 360.1, 363.1 and 369.1)
        from .contracts import Contracts
        from .goods import Goods
        from .itemtext import Descriptions
        from .loot import Loot
        from .mounts import Mounts
        from .recipes import Recipes
        from .shipfacts import ShipReading

        def folder():
            return reader.install.path if reader.install else None

        def recipes_read(recipes: dict) -> None:
            lists.craft(recipes)
            tools.craft(recipes)

        server.recipes = Recipes(folder, recipes_read)
        server.recipes.recall()  # which blueprint a name in the game's log is
        server.contracts = Contracts(folder, tools.offer)
        server.contracts.recall()  # who a contract in the game's log is for

        def goods_read(read: dict) -> None:
            lists.trade(read["goods"])
            tools.sort(read["goods"])

        server.goods = Goods(folder, goods_read)
        server.goods.recall()  # what something bought is
        tools.read_goods = server.goods.touch
        server.loot = Loot(folder, lambda read: lists.loot(read["items"], read["sites"]))

        # Ships' mounts from FleetYards (decision 370.1): off until the player says yes too.
        lists.mounts = Mounts(lists.changed)
        await lists.mounts.start()

        def ships_read(read: dict) -> None:
            tools.know(read)
            lists.fit(tools.ships)

        server.ships = ShipReading(folder, ships_read)
        server.ships.recall()
        server.descriptions = Descriptions(folder, lambda: lists.catalog)

    async def log_only() -> None:
        """With no telemetry, show what Game.log alone gives while you're in the universe
        (decision 91). Once a second; the game's watcher says whether the game is running
        (its process handle: decision 92)."""
        from .runtime import now_ms

        while True:
            await asyncio.sleep(1)
            try:
                pipeline.log_tick(now_ms(), await asyncio.to_thread(watch.running))
            except Exception:  # never the end of the agent
                logging.getLogger(__name__).exception("Game.log-only mode")

    log_watch = loop.create_task(log_only()) if playhead is None else None
    auto_updates = asyncio.get_running_loop().create_task(updater.auto_loop())
    update_checks = asyncio.get_running_loop().create_task(updater.check_loop())
    from .actions import Actions

    found = control.install or _find(args)  # a replay still lists your real bindings
    from .gameapi import GameActions

    actions = server.actions = Actions(
        install_dir=found.path if found else None,
        record=pipeline.record,
        # The game's own action calls (5.0), over the reader's connection; not in a replay.
        game=GameActions(lambda: reader.session) if playhead is None else None,
    )
    bindings_watch = loop.create_task(_watch_bindings(actions, pipeline))
    if playhead is None:
        tools_moving: set[asyncio.Task] = set()

        def use_install(new: Install) -> None:
            """Another install, chosen or found while running (issue #166, decision 247.1):
            read the game, its Game.log, its place names and its bindings from there.
            What the log of the one before said (where you were, its session) is let go."""
            nonlocal tail
            reader.install = control.install = reports.install = new
            actions.install_dir = new.path
            language_again()  # (its place names, in its language too, are read by _follow)
            if tail is not None:
                tail.stop()
            watch.use(new)
            pipeline.on_new_log()
            # The records first: nothing its log says goes in the other game's.
            moving = loop.create_task(tools.follow(new.channel))
            tools_moving.add(moving)
            moving.add_done_callback(tools_moving.discard)
            tail = _follow(
                pipeline, loop, new, watch, lambda: reader.install is new, language_again
            )
            tail.start()
            for reading in (server.ships, server.recipes, server.contracts, server.goods):
                if reading is not None:
                    reading.recall()

        control.use_install = use_install
        control.follows = follows
        control.game_held = watch.held
        game_watch = loop.create_task(_watch_game(control))
    lan = control.lan = LanView(server, announce=say)
    if lan.settings.enabled:
        await lan.start()
    if control.uplink_wanted and not control.start_uplinks():
        say(
            "Fleet: not sending to any. Local view only. To join a fleet: Settings -> Agent "
            "in the cockpit view, or starglance link <invite link>."
        )
    say(
        f"Starglance agent: local view on 127.0.0.1:{server.port}. Open it with --open, or "
        "with: starglance cockpit"
    )
    say(source)
    if on_ready is not None:
        on_ready(server)
    try:
        await (stop or asyncio.Event()).wait()
    finally:
        actions.release_all()
        reader.stop()
        if tail is not None:
            tail.stop()
        auto_updates.cancel()
        update_checks.cancel()
        bindings_watch.cancel()
        pruning.cancel()
        tool_ticking.cancel()
        if lists.mounts is not None:
            await lists.mounts.stop()
        await lists.stop()
        await tools.close()
        if log_watch is not None:
            log_watch.cancel()
        if watch is not None:
            watch.close()
        if game_watch is not None:
            game_watch.cancel()
        reports.stop()
        await control.stop_uplinks()
        await lan.stop()
        await server.stop()


def _report_protoset(files: list[Path]) -> Path:
    """The game's definitions from a problem report being replayed, else the fixtures'."""
    import tempfile

    from .capturefile import report_protoset
    from .replay import protoset_for

    for f in files:
        data = report_protoset(f)
        if data:
            out = Path(tempfile.gettempdir()) / f"starglance-replay-{f.stem}.protoset"
            out.write_bytes(data)
            return out
    return protoset_for(files)


def cmd_link(args) -> None:
    import asyncio

    from .fleetlink import LinkError, game_handle, join, link, parse_target, set_pc_name

    try:
        machine = set_pc_name(args.machine) if args.machine else None
        hub, invite = parse_target(args.target)
        if invite:
            install = _find(args)
            default = game_handle(install.game_log if install else None)
            name = args.name or _ask_name(default)
            print(f"Joining the fleet at {hub} as {name} ...")
            fleet = asyncio.run(join(hub, invite, name, machine=machine))
        else:
            print(f"Linking this PC to your account at {hub}.")
            print("A browser window opens: sign in if asked, check the code, and confirm.")
            fleet = asyncio.run(link(hub, machine=machine, open_browser=not args.no_browser))
    except LinkError as exc:
        sys.exit(str(exc))
    from .fleetlink import load_settings

    org = f" ({fleet.org})" if fleet.org else ""
    print(f"Done: this PC sends to {fleet.hub_url}{org} as {fleet.member_name or 'you'}.")
    others = [f.label for f in load_settings().fleets if f.hub_url != fleet.hub_url]
    if others:
        print(f"It still sends to your other fleets too: {', '.join(others)}.")
    print("Restart Starglance (or the agent) to start sending.")


def _ask_name(default: str | None) -> str:
    prompt = (
        f"Display name in the fleet [{default}]: " if default else "Display name in the fleet: "
    )
    if not sys.stdin or not sys.stdin.isatty():
        if default:
            return default
        sys.exit("Pass a display name with --name.")
    while True:
        answer = input(prompt).strip() or (default or "")
        if answer:
            return answer[:32]


def _at_a_terminal(exc) -> str:
    """A fleet's error (a ``LinkError``) as the command line says it. The error's own
    sentence says only what's wrong, since a page in any language may show it by its code;
    what to type next is the command line's to add, so a terminal reads as it always did."""
    told = exc.said
    if told.get("code") == "fleetlink.no_fleet":
        return f"{told['error']} Join one with: starglance link <invite link>"
    if told.get("code") == "fleetlink.which_fleet":
        return f"You're in more than one fleet: say which with --hub. {told['values']['names']}"
    return str(exc)


def cmd_open(args) -> None:
    import asyncio
    import webbrowser

    from .fleetlink import LinkError, load_settings, load_token, login_link

    try:
        fleet = load_settings().pick(args.hub)
        token = load_token(fleet.hub_url)
        if not token:
            sys.exit(f"This PC's key for {fleet.label} is missing: link it again.")
        url = asyncio.run(login_link(fleet.hub_url, token))
    except LinkError as exc:
        sys.exit(_at_a_terminal(exc))
    webbrowser.open(url)
    print(f"Opened {fleet.label} ({fleet.hub_url}) in your browser.")


def cmd_cockpit(args) -> None:
    """The running agent's cockpit in your browser. The agent answers only pages it has
    connected and whoever holds this PC's key (spec decision 101), so this asks it, with
    the key, for a link that works once."""
    import webbrowser

    from . import localcall

    url = localcall.Running(args.ui_port).open_link(args.page or "")
    if not url:
        sys.exit(f"No Starglance answering on 127.0.0.1:{args.ui_port} for this Windows account.")
    if args.print:
        print(url)
        return
    webbrowser.open(url)
    print("Opened the cockpit in your browser.")


def cmd_unlink(args) -> None:
    from .fleetlink import LinkError, load_settings, unlink

    settings = load_settings()
    try:
        fleets = settings.fleets if args.all else [settings.pick(args.hub)]
    except LinkError as exc:
        sys.exit(_at_a_terminal(exc))
    for fleet in fleets:
        unlink(fleet.hub_url)
        print(f"Done: this PC no longer sends to {fleet.label} ({fleet.hub_url}).")
    if fleets:
        print("To remove it from a fleet's list too, unlink it on that hub's page (Your account).")
        print("(Leave the fleet in Settings -> Agent does both.)")


def cmd_share(args) -> None:
    from .control import SHARE_HELP
    from .fleetlink import LinkError, load_settings, save_settings

    settings = load_settings()
    changes = [(c, False) for c in args.off or []] + [(c, True) for c in args.on or []]
    for name, _ in changes:
        if name not in SHARE_CATEGORIES:
            sys.exit(f"Unknown category {name!r}. Categories: {', '.join(SHARE_CATEGORIES)}")
    try:
        fleets = [settings.pick(args.hub)] if (changes or args.hub) else settings.fleets
    except LinkError as exc:
        sys.exit(_at_a_terminal(exc))
    if changes:
        for name, value in changes:
            fleets[0].share[name] = value
        save_settings(settings)
        print("Saved. Restart Starglance (or the agent) for it to take effect.")
    if not fleets:
        print("Not in a fleet yet: nothing is shared.")
    for fleet in fleets:
        state = "" if fleet.enabled else "  (switched off: nothing sent)"
        print(f"Sharing with {fleet.label} ({fleet.hub_url}){state}:")
        for c in SHARE_CATEGORIES:
            print(f"  [{'on ' if fleet.share[c] else 'off'}] {c:<9} {SHARE_HELP[c]}")


def cmd_installs(args) -> None:
    found = installs.find_installs([Path(args.path)] if args.path else [])
    if not found:
        print("No Star Citizen installs found. Use --path to point at your StarCitizen folder.")
        return
    for inst in found:
        st = switch.status(inst)
        flag = "ON " if st.telemetry_enabled else "off"
        print(f"[{flag}] {inst.channel:<13} {inst.path}")


def cmd_status(args) -> None:
    inst = _pick(args)
    st = switch.status(inst)
    print(f"{inst.channel}: {inst.user_cfg}{'' if st.exists else '  (missing)'}")
    print(f"  telemetry: {'ON' if st.telemetry_enabled else 'off'}")
    print(f"  game actions: {'ON' if st.actions_enabled else 'off'}")
    for key, value in st.values.items():
        print(f"    {key} = {value if value is not None else '(not set)'}")
    from . import client, gamebuild, gamepass
    from .runtime import why_not

    port = client.port_from_log(inst.game_log)
    print(f"  port in last Game.log: {port or '(none: telemetry was off, or no game run yet)'}")
    from . import gamelang

    print(f"  game language: {gamelang.in_words(inst.path)}")
    build = gamebuild.build_of(inst.exe)
    if build.new_switch:  # Star Citizen 5.0 (spec decision 87)
        print("  this build has its own telemetry switch (Star Citizen 5.0):")
        on = "ON" if gamebuild.option_on(inst.path) else "off"
        print(f"    Game Telemetry in the game's Options: {on}")
        if gamebuild.external(inst.path, inst.user_cfg):
            print("    Local Services Access is EXTERNAL: other computers can reach the game")
        if build.passphrase:
            where = {"game": "found in the game's files", "pasted": "the one you pasted"}
            found = where.get(gamepass.source(inst) or "", "not found")
            print(f"    passphrase (asked of every app): {found}")
    facts = client.log_facts(inst.game_log)
    if facts.settings_read and not facts.served:
        message, reason = why_not(inst, facts)
        if reason == "off":
            message = message.replace(" is running ", " ran ")
        if reason:
            print(f"  last game session: {message}")
    backups = gamecfg.existing_backups(inst.user_cfg)
    if backups:
        print(f"  backup: {backups[0]}")


def cmd_on(args) -> None:
    inst = _pick(args)
    result = switch.switch_on(inst, actions=args.actions)
    if result.cfg.changed:
        print(f"Done: switched telemetry on in {inst.user_cfg}")
        if result.cfg.backup:
            print(f"      (your original was saved as {result.cfg.backup.name})")
    else:
        print(f"Already done: {inst.user_cfg} has telemetry on.")
    if result.env_changed:
        print(f"Done: removed the Windows variable {winenv.ENV_NAME} (the game doesn't need it).")
    if result.cfg.changed:
        print(f"\nOne thing left for you: {switch.RESTART_NOTE}")


def cmd_off(args) -> None:
    inst = _pick(args)
    result = switch.switch_off(inst)
    print(
        f"Done: switched telemetry off in {inst.user_cfg}."
        if result.cfg.changed
        else f"Nothing to do: {inst.user_cfg} had none of our settings."
    )
    if result.env_changed:
        print(f"Done: removed the Windows variable {winenv.ENV_NAME}.")


def cmd_protoset(args) -> None:
    inst = _pick(args)
    print(f"Reading {inst.exe} ...")
    file_set, cached = protoset.load_or_extract(
        inst.exe, paths.protoset_cache_dir(), force=args.force
    )
    print(f"Cached at {cached}")
    if args.out:
        protoset.write_protoset(file_set, Path(args.out))
        print(f"Wrote {args.out}")
        print(f"  grpcurl -plaintext -protoset {args.out} 127.0.0.1:50051 list")
    from .schema import TelemetrySchema

    schema = TelemetrySchema.from_file_set(file_set, "exe")
    print(f"{len(file_set.file)} file(s): " + ", ".join(f.name for f in file_set.file))
    print(schema.describe())


def cmd_probe(args) -> None:
    from . import client

    inst = _pick(args)
    port = args.port or client.discover_port(inst.game_log)
    channel = client.open_channel(port=port)
    print(f"Connecting to 127.0.0.1:{port} ...")
    if not client.wait_ready(channel, timeout=args.timeout):
        sys.exit(
            "Nothing is listening. Is the game running and loaded in, with telemetry "
            "switched on (python -m starglance status)?"
        )
    try:
        from .schema import TelemetrySchema

        schema = TelemetrySchema.from_reflection(channel)
        print("Server reflection: AVAILABLE")
    except Exception:  # noqa: BLE001 - any failure means "use the exe"
        print("Server reflection: not offered (using definitions from StarCitizen.exe)")
        schema = client.load_schema(channel, inst.exe, prefer_reflection=False)
    print(schema.describe())


def _load_place_names(
    pipeline, loop, game_dir: Path, still=lambda: True, *, changed: bool = False
) -> None:
    """Place names from the game's own files, read in the background (a few seconds the
    first time after a patch, then from the cache), in English and, where the game isn't in
    plain English, in its language too (decision 376.1). ``changed``: only if the game's
    language or the player's language file is another than the names in use were read by.
    ``still``: this install is the one being read."""
    import threading

    from . import gamelang, places

    def work() -> None:
        try:
            have = pipeline.names
            if changed and have is not None and gamelang.mark(game_dir) == have.source:
                return
            names = places.load(game_dir)
            if names is not None and not loop.is_closed():
                loop.call_soon_threadsafe(lambda: still() and pipeline.set_names(names))
        except Exception:  # never the end of the thread without a word
            logging.getLogger(__name__).exception("Reading the game's names")

    threading.Thread(target=work, name="place-names", daemon=True).start()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="starglance", description="Starglance agent tools")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, func, help_text):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--channel", help="LIVE, PTU, EPTU, TECH-PREVIEW, or HOTFIX")
        p.add_argument("--path", help="Your StarCitizen folder, if it isn't found automatically")
        p.set_defaults(func=func)
        return p

    p = add("app", cmd_app, "The Windows app: tray icon and its own window (the default)")
    p.add_argument("--ui-port", type=int, default=8740, help="Local view port (default 8740)")
    p.add_argument("--hidden", action="store_true", help="Start in the tray, window closed")
    # A starglance:// link from a hub's page (Windows starts the app with it): ask, then link.
    p.add_argument("--open-link", metavar="URL", help=argparse.SUPPRESS)
    # Started by the previous version after updating: wait for it to quit, then delete it.
    p.add_argument("--updated", action="store_true", help=argparse.SUPPRESS)
    # Started by the version an update replaced, after the new one didn't start.
    p.add_argument("--update-failed", metavar="VERSION", help=argparse.SUPPRESS)
    p.add_argument(
        "--no-install",
        action="store_true",
        help="Run from where it is, without installing into your user's Programs folder",
    )
    # Started by a copy that just installed this one: offer to delete that copy.
    p.add_argument("--installed-from", metavar="PATH", help=argparse.SUPPRESS)
    p.set_defaults(game_port=None, hub=None, no_uplink=False, uplink=False, replay=None)

    p = sub.add_parser(
        "uninstall", help="Remove the Windows app from this PC (what Settings -> Apps runs)"
    )
    p.set_defaults(func=cmd_uninstall)

    p = sub.add_parser(
        "update", help="Update the Windows app, or go back from a beta with --channel stable"
    )
    p.add_argument(
        "--channel",
        choices=("stable", "beta"),
        help="Which releases to take from now on (default: the one it's on)",
    )
    p.set_defaults(func=cmd_update)

    p = add("run", cmd_run, "Run the agent: read the game, serve the local view")
    p.add_argument("--open", action="store_true", help="Open the local view in your browser")
    p.add_argument("--game-port", type=int, help="Default: from Game.log (replay: 2943)")
    p.add_argument("--ui-port", type=int, default=8740, help="Local view port (default 8740)")
    p.add_argument(
        "--replay",
        nargs="*",
        metavar="FILE",
        help="No game: replay recordings with a timeline in the page (default: all fixtures)",
    )
    p.add_argument(
        "--log-only",
        action="store_true",
        help="With --replay: play only the recording's Game.log lines, as when the game "
        "serves no telemetry",
    )
    p.add_argument("--speed", type=float, default=1.0, help="Replay speed (default 1)")
    p.add_argument("--hub", help="Send only to this fleet (default: every fleet that's on)")
    p.add_argument("--no-uplink", action="store_true", help="Don't send to the fleet hub")
    p.add_argument(
        "--uplink", action="store_true", help="With --replay: send the replay to the hub too"
    )
    p = add("link", cmd_link, "Join a fleet with an invite link, or link another PC")
    p.add_argument("target", help="The invite link from your admin, or the hub's address")
    p.add_argument("--name", help="Display name when joining (default: your in-game handle)")
    p.add_argument("--no-browser", action="store_true", help="Just print the address")
    p.add_argument(
        "--machine",
        help="What this PC is called on the hub (default: its Windows computer name)",
    )
    which = "Which fleet (hub address or org name), when you're in more than one"
    p = add("open", cmd_open, "Open a fleet's page in your browser, signed in")
    p.add_argument("--hub", help=which)
    p = add("cockpit", cmd_cockpit, "Open the running agent's cockpit in your browser")
    p.add_argument("--ui-port", type=int, default=8740, help="Local view port (default 8740)")
    p.add_argument("--page", help='What to open, e.g. "?customize" or "#fleet"')
    p.add_argument(
        "--print", action="store_true", help="Print the one-time link instead of opening it"
    )
    p = add("unlink", cmd_unlink, "Stop sending to a fleet and forget its key")
    p.add_argument("--hub", help=which)
    p.add_argument("--all", action="store_true", help="Every fleet")
    p = add("share", cmd_share, "Show or change what you share with each fleet")
    p.add_argument("--hub", help=which)
    p.add_argument("--off", nargs="+", metavar="CATEGORY", help="Stop sharing these")
    p.add_argument("--on", nargs="+", metavar="CATEGORY", help="Share these again")
    add("installs", cmd_installs, "List Star Citizen installs and whether telemetry is on")
    add("status", cmd_status, "Show telemetry settings for a channel")
    add("on", cmd_on, "Switch telemetry on (edits user.cfg)").add_argument(
        "--actions", action="store_true", help="Also allow game actions (later phase)"
    )
    add("off", cmd_off, "Switch telemetry off (reverts our settings)")
    p = add("protoset", cmd_protoset, "Extract the telemetry definitions from StarCitizen.exe")
    p.add_argument("--out", help="Also write a .protoset file here")
    p.add_argument("--force", action="store_true", help="Ignore the cache")
    p = add("probe", cmd_probe, "Check the running game's telemetry server")
    p.add_argument("--port", type=int, help="Default: read from Game.log, else 2942")
    p.add_argument("--timeout", type=float, default=3.0)
    return parser


def _console_for_commands() -> None:
    """starglance.exe is a windowed app (no console window). Run with a command from a
    terminal, it writes to that terminal."""
    if sys.stdout is not None or sys.platform != "win32":
        return
    import ctypes

    if ctypes.windll.kernel32.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
        sys.stdout = open("CONOUT$", "w", buffering=1, encoding="utf-8")  # noqa: SIM115
        sys.stderr = sys.stdout


def _windows_certificates() -> None:
    """HTTPS checked by Windows itself (truststore), as a browser would: Python alone only
    trusts the roots already in the Windows store, and Windows adds roots when first
    needed, so some of GitHub's servers (and some hubs' certificates) fail without it."""
    if sys.platform != "win32":
        return
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:  # noqa: BLE001 (not installed, or too old a Windows: Python's own)
        logging.getLogger(__name__).debug("truststore unavailable", exc_info=True)


def _below_normal_priority() -> None:
    """The game first: when the CPU is busy, Windows runs Star Citizen before the agent
    (which needs a fraction of a percent of one core)."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    # With the types said: untyped, the process's handle is cut to 32 bits on its way in
    # and Windows refuses the call (it did, without a word, until 1.4.1).
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.SetPriorityClass.restype = wintypes.BOOL
    if not kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x4000):  # BELOW_NORMAL
        logging.getLogger(__name__).debug("priority not lowered: error %s", ctypes.get_last_error())


def main(argv: list[str] | None = None) -> None:
    if argv is None and getattr(sys, "frozen", False):
        if len(sys.argv) == 1:
            argv = ["app"]  # starglance.exe double-clicked: the tray icon and its window
        else:
            _console_for_commands()
    args = build_parser().parse_args(argv)
    _windows_certificates()
    if args.command in ("app", "run"):
        _below_normal_priority()
    if args.command != "app":  # the app logs to a file
        logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING)
    try:
        args.func(args)
    except (gamecfg.CfgWriteError, protoset.ExtractionError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
