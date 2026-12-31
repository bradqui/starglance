"""What the hub says went wrong, with a code beside it (spec decision 331.1).

Every error the hub answers with is an English sentence, which bots, logs and older pages
read as it is. A page in another language can't translate a sentence, so each goes out with
a code that names it and, where something was filled in, the values on their own::

    {"error": "This invite has expired or was already used.", "code": "invite.used"}
    {"error": "this key lacks the 'invites' scope", "code": "key.scope",
     "values": {"scope": "invites"}}

- The English is written once, where the error is made, as a template whose fields are
  named: ``"Up to {most} slots."`` with ``most=60``. Filling it in gives the sentence, so
  the two can't drift apart, and another language puts the values in its own order.
- A code is lowercase words joined by dots, ``area.what``: what went wrong, not where. The
  same sentence has the same code wherever it's raised, no code is the start of another,
  and a code is never renamed once a release has had it: pages and bots go by it.
- There is one way to make one: ``said``, which ``_json_error`` in app.py and every
  exception that is a ``Coded`` (``OpError``, ``FleetYardsError`` and so on) go through.
  An exception keeps what it said, so the code reaches the answer with the sentence. The
  code is a literal wherever an error is made.
- What comes from elsewhere (a library's own text, a status FleetYards answered) is a
  value in the hub's sentence, never a sentence of its own.

``tests/hub/test_error_codes.py`` reads the hub's source for every one of them and holds
``error_codes.json``, the whole list as ``{code: template}``, equal to it.

The mechanism itself is in the shared package, ``starglance_shared.errors``, since the
agent's errors are made the same way (decision 336.1): the hub's code takes it from here,
as it always did.
"""

from __future__ import annotations

from starglance_shared.errors import CODE, Coded, beside, carried, fields, listed, said

__all__ = ["CODE", "Coded", "beside", "carried", "fields", "listed", "said"]
