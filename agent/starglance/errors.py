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
- **What a tool says it did has codes too** (``did``): "Added Prospector." is the line a
  page always got, and beside the lines goes each one's sentences as a code and values
  (``lines_told``, ``said_told``, ``notes_told``: ``telling``). A line of several sentences
  is several, a space between them (``sentences``).
- **How a number is written is in its name.** An amount in SCU is a number whose name ends
  in ``scu`` (two places, ``scu``) or in ``1`` (one place, ``tenth``), aUEC a whole number
  whose name ends in ``auec`` (``auec``), reputation one whose name ends in ``rep``
  (``reputation``), and any other number is written as it is. Several names are a list
  (``Names``), which each language joins its own way.
- **One of the app's own names is never a value as words.** Where a sentence names one (a kind
  of goods, "Paints"), the value is its id (``{"kind": "paint"}``: ``Own``), which a page says
  in its own language, as it does where it lists them.

``tests/agent/test_error_codes.py`` reads the agent's source for every one of them and holds
``error_codes.json``, the whole list as ``{code: template}``, equal to it.
"""

from __future__ import annotations

from aiohttp import web
from starglance_shared.errors import CODE, Coded, Value, beside, carried, fields, listed, said

__all__ = [
    "CODE",
    "AnyOf",
    "Coded",
    "Did",
    "Invalid",
    "Names",
    "Notice",
    "Own",
    "Sentence",
    "Value",
    "answer",
    "auec",
    "back",
    "beside",
    "carried",
    "did",
    "failed",
    "fields",
    "listed",
    "plain",
    "recast",
    "refusal",
    "reputation",
    "said",
    "scu",
    "sentences",
    "telling",
    "tenth",
    "told",
    "wrong",
]


class Scu(float):
    """An amount in SCU as a value. Under 1 SCU the game counts in thousandths, so there it has
    up to three places and no zeros at its end (0.004, 0.5); from 1 SCU up it has two
    (decision 465.1). A page gets the number, to the same places, and writes it its language's
    way (``web/src/lib/scu.ts``). Its name in a sentence ends in ``scu``, which is how a page
    knows (``tests/agent/test_error_codes.py`` holds the two together)."""

    def __new__(cls, amount: float) -> Scu:
        amount = round(amount, 3) + 0.0
        return super().__new__(cls, amount if abs(amount) < 1 else round(amount, 2))

    def __format__(self, spec: str) -> str:
        return format(float(self), spec) if spec else str(self)

    def __str__(self) -> str:
        if abs(self) >= 1:
            return format(float(self), ".2f")
        return format(float(self), ".3f").rstrip("0").rstrip(".")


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


class Tenth(float):
    """A number the English has to one place (megabytes).
    Its name in a sentence ends in ``1``."""

    def __new__(cls, number: float) -> Tenth:
        return super().__new__(cls, round(number, 1))

    def __format__(self, spec: str) -> str:
        return format(float(self), spec or ".1f")

    def __str__(self) -> str:
        return format(float(self), ".1f")


def tenth(number: float) -> Tenth:
    return Tenth(number)


class Auec(int):
    """Money as a value: a whole number, which the English groups in thousands (12,500).
    Its name in a sentence ends in ``auec``."""

    def __format__(self, spec: str) -> str:
        return format(int(self), spec or ",")

    def __str__(self) -> str:
        return format(int(self), ",")


def auec(amount: float) -> Auec:
    return Auec(round(amount))


class Rep(int):
    """Reputation as a value: a whole number, which the English groups in thousands as the
    game does (12,500). Its name in a sentence ends in ``rep``."""

    def __format__(self, spec: str) -> str:
        return format(int(self), spec or ",")

    def __str__(self) -> str:
        return format(int(self), ",")


def reputation(amount: float) -> Rep:
    return Rep(round(amount))


class Own(dict):
    """One of the app's own names as a value in a sentence: what it is and its id
    (``{"kind": "paint"}``), since a page has that name in its own language and the English
    one is no use to it. In the English it's the label."""

    def __init__(self, what: str, id: str, label: str) -> None:
        super().__init__({what: id})
        self.label = label

    def __str__(self) -> str:
        return self.label

    def __format__(self, spec: str) -> str:
        return self.label


class Names(list):
    """Several names as one value: a page gets the list and joins it its language's way.
    The English is "Bag 1, Bag 2, and Bag 3" (``listed``, decision 476.1); ``joined`` is what
    goes between them where a sentence has always joined them another way (", " or " and "
    throughout)."""

    def __init__(self, names=(), *, joined: str | None = None) -> None:
        super().__init__(names)
        self.joined = joined

    def __format__(self, spec: str) -> str:
        names = [str(n) for n in self]
        if self.joined is not None or len(names) < 2:
            return (self.joined or "").join(names)
        return listed(names)


class AnyOf(dict):
    """The same for names any one of which it may be: ``{"any": [...]}`` to a page, and in
    the English "382 or 392", or "382, 392, or 402"."""

    def __init__(self, names) -> None:
        super().__init__(any=list(names))

    def __format__(self, spec: str) -> str:
        return listed(self["any"], "or")


class Did(str):
    """What was done, as a tool says it: the English line a page has always got, and with
    it (``told``) each of its sentences as a code and values, for a page in another
    language."""

    told: tuple[dict, ...]

    def __new__(cls, text: str, told: tuple[dict, ...] = ()) -> Did:
        line = super().__new__(cls, text)
        line.told = told
        return line


def did(template: str, code: str, /, **values: object) -> Did:
    """One sentence of what was done: the English (the template with its values filled in)
    and its code, a literal here every time, as an error's is. A value is a name as the
    player's records or the game have it (never translated), a number, several names, or one
    of the app's own names by its id (``Own``)."""
    part: dict = {"code": code}
    if values:
        part["values"] = values
    return Did(template.format(**values), (part,))


def sentences(*parts: str) -> Did:
    """Sentences that make one line, a space between them: a page says each and joins them
    the same way. All of them have their code or the line has none, and a page shows its
    English: never part of what was said."""
    told = [getattr(part, "told", ()) for part in parts]
    return Did(" ".join(parts), tuple(p for one in told for p in one) if all(told) else ())


def telling(name: str, lines: list) -> dict:
    """Lines as an answer carries them: the English under ``name``, as it always was, and
    under ``<name>_told`` each line's sentences as codes and values, in the same order. A
    line that came without (a tool of someone's own) has none there, and a page shows its
    English."""
    return {
        name: [str(line) for line in lines],
        f"{name}_told": [list(getattr(line, "told", ())) for line in lines],
    }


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
