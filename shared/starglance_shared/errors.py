"""What went wrong, with a code beside it (spec decisions 331.1 and 336.1).

Every error the hub or the agent answers with is an English sentence, which bots, logs,
the command line and older pages read as it is. A page in another language can't translate
a sentence, so each goes out with a code that names it and, where something was filled in,
the values on their own::

    {"error": "This invite has expired or was already used.", "code": "invite.used"}
    {"error": "this key lacks the 'invites' scope", "code": "key.scope",
     "values": {"scope": "invites"}}

- The English is written once, where the error is made, as a template whose fields are
  named: ``"Up to {most} slots."`` with ``most=60``. Filling it in gives the sentence, so
  the two can't drift apart, and another language puts the values in its own order.
- A code is lowercase words joined by dots, ``area.what``: what went wrong, not where. The
  same sentence has the same code wherever it's raised, no code is the start of another,
  and a code is never renamed once a release has had it: pages and bots go by it. The
  hub's codes and the agent's are one list to a page, so neither gives a code the other
  has for another sentence.
- There is one way to make one: ``said``, which every answer and every exception that is a
  ``Coded`` go through. An exception keeps what it said, so the code reaches the answer
  with the sentence. The code is a literal wherever an error is made.
- What comes from elsewhere (a library's own text, Windows' reason, a status FleetYards
  answered) is a value in our sentence, never a sentence of its own.
- An error somebody else made and we pass on (a hub's, through the agent) keeps the code
  and values it came with: ``carried``.

This is the part the hub and the agent share (Python 3.11-safe, like the rest of this
package). Each has its own list, ``error_codes.json``, held equal to its source by a test:
``tests/hub/test_error_codes.py`` and ``tests/agent/test_error_codes.py``.
"""

from __future__ import annotations

import re
from string import Formatter

CODE = re.compile(r"^[a-z][a-z0-9]*(\.[a-z0-9_]+)+$")
"""A code's shape: ``invite.used``, ``op.not_found``."""

Value = str | int | float
"""What a value is: a string or a number."""


def fields(template: str) -> list[str]:
    """The names a template takes values for, in its order."""
    return [name for _, name, _, _ in Formatter().parse(template) if name is not None]


def listed(names: list, word: str = "and") -> str:
    """Names as English joins them, for a sentence's own text: "Rook and Ace", "Rook, Ace, and
    Kestrel", "382, 392, or 402" (decision 476.1: the serial comma in every list of three or
    more, as a page's own English has it)."""
    names = [str(n) for n in names]
    if len(names) < 3:
        return f" {word} ".join(names)
    return ", ".join(names[:-1]) + f", {word} " + names[-1]


def said(template: str, code: str, /, **values: Value) -> dict:
    """An error as an answer carries it: the English (the template with its values filled
    in), the code, and the values when there are any."""
    out: dict = {"error": template.format(**values), "code": code}
    if values:
        out["values"] = values
    return out


def beside(told: dict, name: str = "error") -> dict:
    """The code and values of an error (``said``) for where it isn't the whole answer and
    ``code`` means something else already: a message on the agents' socket, where ``code``
    tells the agent what to do, and the status of FleetYards' data. ``name`` is the field
    the sentence is in there, when it isn't ``error`` (a status's ``message`` has
    ``message_code`` and ``message_values``). Nothing for a sentence that came without a
    code (an older hub's, passed on)."""
    if not told.get("code"):
        return {}
    out = {f"{name}_code": told["code"]}
    if told.get("values"):
        out[f"{name}_values"] = told["values"]
    return out


def carried(answer: object) -> dict | None:
    """An error somebody else answered with, to pass on as it came: its sentence, and its
    code and values when it gave them (an older hub gives the sentence alone). Only what a
    code and values can be is taken, since whoever answered isn't us. None when the answer
    names no error."""
    if not isinstance(answer, dict):
        return None
    error = answer.get("error")
    if not isinstance(error, str) or not error:
        return None
    out: dict = {"error": error}
    code = answer.get("code")
    if isinstance(code, str) and len(code) <= 80 and CODE.fullmatch(code):
        out["code"] = code
        values = answer.get("values")
        if isinstance(values, dict) and all(
            isinstance(k, str) and isinstance(v, str | int | float) and not isinstance(v, bool)
            for k, v in values.items()
        ):
            out["values"] = dict(values)
    return out


class Coded(Exception):
    """An error that knows its code: ``str()`` is the English as before, ``said`` what an
    answer carries."""

    def __init__(self, template: str, code: str, /, **values: Value) -> None:
        self.said = said(template, code, **values)
        super().__init__(self.said["error"])

    @classmethod
    def of(cls, told: dict):
        """The same error again, as this kind: what was said already (another ``Coded``'s
        ``said``, or what a hub answered: ``carried``) with its code and values as they
        were. Nothing of ``__init__`` runs, so a kind that takes more than a sentence
        (a status) sets that itself."""
        exc = cls.__new__(cls)
        Exception.__init__(exc, told["error"])
        exc.said = dict(told)
        return exc
