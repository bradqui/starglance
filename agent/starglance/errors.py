"""What the agent says went wrong, with a code beside it (spec decision 336.1).

The agent's own servers (the cockpit's on 127.0.0.1, and Show on other devices) answer a
page's mistakes and their own troubles with an English sentence, as the hub does, and a page
in another language can't translate a sentence. So each goes out the hub's way (decision
331.1), by the mechanism both share (``starglance_shared.errors``)::

    {"error": "Choose a folder.", "code": "game.no_folder"}
    {"error": "At most 40 pages.", "code": "actions.too_many_pages", "values": {"most": 40}}

- The English and the status of every answer are what they always were: older pages, the
  command line, logs and tests read them.
- One way to make one: ``said`` (a server's ``refusal``), and every exception that carries a
  sentence to an answer is a ``Coded`` (``Invalid`` here, ``LinkError``, ``UpdateError``,
  ``KeptError`` and so on), so the code arrives with the sentence. The code is a literal
  wherever an error is made.
- The agent's codes and the hub's are one list to a page: the same code means the same
  sentence on both, and where the agent says what the hub says in the same words it uses
  the hub's code.
- **A hub's error passed on keeps the hub's code and values** (``carried``, then
  ``LinkError.of``): the agent adds nothing and renames nothing. An older hub gives only
  its sentence, and then that's all there is.
- What comes from elsewhere (Windows' reason, a library's text, GitHub's status) is a value
  in the agent's sentence. Where the agent has always answered with just that, the template
  is only the value (``{detail}``), under a code that says what couldn't be done.
- A status that has its own stable word stays as it is (an action's ``status``, the game's
  ``reason``, an uplink's ``state``, ``no_session``). Where such a status also has a
  sentence a page shows, the code goes beside it: ``error_code`` and ``error_values``, or
  ``message_code`` and ``message_values`` where the sentence is in ``message``
  (``beside``).

``tests/agent/test_error_codes.py`` reads the agent's source for every one of them and holds
``error_codes.json``, the whole list as ``{code: template}``, equal to it.
"""

from __future__ import annotations

from aiohttp import web
from starglance_shared.errors import CODE, Coded, Value, beside, carried, fields, said

__all__ = [
    "CODE",
    "Coded",
    "Invalid",
    "Notice",
    "Sentence",
    "Value",
    "answer",
    "back",
    "beside",
    "carried",
    "failed",
    "fields",
    "plain",
    "recast",
    "refusal",
    "said",
    "scu",
    "told",
    "wrong",
]


class Scu(float):
    """An amount in SCU as a value. The English has it to two places, as the game's panels
    do; a page gets the number, to the same two places, and writes it its language's way.
    Its name in a sentence ends in ``scu``, which is how a page knows
    (``tests/agent/test_error_codes.py`` holds the two together)."""

    def __new__(cls, amount: float) -> Scu:
        return super().__new__(cls, round(amount, 2))

    def __format__(self, spec: str) -> str:
        return format(float(self), spec or ".2f")

    def __str__(self) -> str:
        return format(float(self), ".2f")


def scu(amount: float) -> Scu:
    return Scu(amount)


class Plain(float):
    """A number as short as it is (2.5, never 2.50): what a list wants of something, which
    can be a count or SCU."""

    def __format__(self, spec: str) -> str:
        return format(float(self), spec or "g")

    def __str__(self) -> str:
        return format(float(self), "g")


def plain(number: float) -> int | Plain:
    """A whole number is one for a page too, so its language can make a plural of it."""
    return int(number) if float(number).is_integer() else Plain(number)


class Sentence(Coded):
    """A ``Coded`` that can still be made with a sentence alone, as ``LinkError`` and
    ``UpdateError`` always could: by a test's stand-in, or a tool of someone's own. That
    one has no code, as an older hub's error has none. Everything in the agent gives one
    (``tests/agent/test_error_codes.py`` reads the source for it)."""

    def __init__(self, template: str, code: str | None = None, /, **values: Value) -> None:
        if code is None:
            Exception.__init__(self, template)
            self.said = {"error": template}
        else:
            super().__init__(template, code, **values)


class Notice(dict):
    """A message for the live feed as it always was, with the codes for its words kept
    apart (``more``). The socket sends both (``localserver._Client.push``); the message
    itself, to whatever else hears of it, is the one it was."""

    def __init__(self, message: dict, more: dict) -> None:
        super().__init__(message)
        self.more = more


class Invalid(Coded, ValueError):
    """What was asked for can't be done as it was asked: the plain ``ValueError`` the
    agent's code has always raised for that, with its code."""


def refusal(status: int, template: str, code: str, /, **values: Value) -> web.Response:
    """An answer that refuses: the English as it always was (the template with its values
    filled in), and beside it the code and the values a page says it by in the reader's
    language. The code is a literal here, every time."""
    return answer(status, said(template, code, **values))


def answer(status: int, told: dict) -> web.Response:
    """The same for an error made elsewhere, which kept what it said (``Coded.said``,
    ``wrong``, ``failed``)."""
    return web.json_response(told, status=status)


def told(exc: BaseException) -> dict | None:
    """What an exception said, when it's one that knows (``Coded``)."""
    found = getattr(exc, "said", None) if isinstance(exc, Coded) else None
    return found if isinstance(found, dict) else None


def wrong(exc: BaseException) -> dict:
    """What an answer says for something asked the wrong way (a 400): what the exception
    said, with its code. One that has no code is a library's (JSON that can't be read, a
    number that isn't one), whose words the agent has always answered with as they are."""
    return told(exc) or said("{detail}", "request.invalid", detail=str(exc))


def failed(exc: BaseException, *, named: bool = True) -> dict:
    """The same for something that went wrong on the way (a 502: a hub that doesn't answer,
    a file Windows won't give): Windows' or a library's words, or the exception's name
    where it has none (``named``)."""
    detail = str(exc) or (exc.__class__.__name__ if named else "")
    return told(exc) or said("{detail}", "request.failed", detail=detail)


def back(status: dict, name: str = "error") -> dict | None:
    """``beside`` the other way: a status's sentence under ``name``, with the code and
    values kept beside it, as an answer carries an error. None when it has no sentence."""
    sentence = status.get(name)
    if not isinstance(sentence, str) or not sentence:
        return None
    out: dict = {"error": sentence}
    if status.get(f"{name}_code"):
        out["code"] = status[f"{name}_code"]
        if status.get(f"{name}_values"):
            out["values"] = status[f"{name}_values"]
    return out


def recast(kind: type[Coded], exc: BaseException) -> Coded:
    """The same error as another kind of exception (a ``LinkError`` for what the updater or
    the device list raised), saying what it said, with its code."""
    return kind.of(wrong(exc))
