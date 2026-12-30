# Shared files (`.starglance`)

Players share a layout, a theme, or both as one file, and can back up everything they've made in one. A language of their own is a file of the same kind. This page is for people who write bots and tools that read those files, like a Discord bot that shows a preview when somebody posts one, and for people who make a language file by hand. The decisions behind the format are 304.1, 304.2, 304.4, and 345.1 in [SPEC.md](SPEC.md).

## What's in one

A `.starglance` file is one JSON object, compressed with gzip. A browser that can't compress writes the same JSON as plain text, and a language is always saved as plain text, so check for gzip's first two bytes (`1f 8b`).

| Field | What it is |
| --- | --- |
| `starglance` | `"layout"`, `"theme"`, `"language"`, or `"backup"`. A layout and a theme together are a `"layout"` with something in `themes`. |
| `format` | `1`. It goes up only when an older version couldn't make sense of the file at all. |
| `version` | The Starglance that made it, like `"1.7.0"`. |
| `by` | The name the player typed in *Made by*. Missing when they left it empty. |
| `layouts` | A list with the one layout, each with a `name`, the `screen` it's for (`desktop`, `ultrawide`, `tablet`, `tablet-upright`, `phone`, `phone-sideways`), and its `parts`. |
| `themes` | A list with the one theme, with a `name`. |
| `languages` | In a `"language"` file: a list with the one language. See [A language](#a-language). |
| `picture` | What it looks like: a JPEG as a `data:image/jpeg;base64,` address, 1200 pixels at most on its longest side, and 400,000 characters at most. |

Any of them can be missing, and there may be ones that aren't listed here. A file saved in a browser that can't make the picture (Safari) doesn't have one, and neither does a backup or a language.

**Never post anything from a backup.** It's everything one player made, and they probably didn't mean to share it.

## A language

A `"language"` file holds one language of a player's own: a whole translation, or only the few strings somebody wanted to say differently. Starglance saves it as plain text, indented, with one string on each line, so that it can be changed in any text editor. It reads one that's compressed too.

```json
{
  "starglance": "language",
  "format": 1,
  "version": "1.7.0",
  "by": "Rook",
  "languages": [
    {
      "name": "Nederlands",
      "for": "nl",
      "base": "en",
      "words": {
        "settings.title": "Instellingen",
        "topbar.marked.count": "{n, plural, one {# gemarkeerd} other {# gemarkeerd}}"
      }
    }
  ]
}
```

| Field | What it is |
| --- | --- |
| `name` | What the language is called in the list. Without one it goes by `for`, or by `base`. |
| `for` | The language it is, as a tag like `nl` or `pt-PT`. It can be missing. Plurals are counted as this language counts them, when the browser knows it. |
| `base` | The language Starglance comes in that it starts from: `en`, `de`, `fr`, `it`, `es`, `es-419`, `pt-BR`, `ja`, `ko`, `zh-Hans`, or `zh-Hant`. Every string the file doesn't have shows in this language, and numbers and dates are written its way. Anything else, or nothing, is `en`. |
| `words` | Keys with their strings. The keys are the ones in [`web/src/lang/en.json`](../web/src/lang/en.json). |

Who made it is the file's own `by`, as for a layout.

Starglance reads every string before it uses any, and leaves out the ones it can't use. The dialog that opens the file says how many, and names the first few. A string is left out when:

- **its key isn't one this version has.** Keys are never renamed, so a file made for an older version keeps working, and one made for a newer version loses only the new strings.
- **it isn't text, or it's longer than 4,000 characters.**
- **it isn't written the way the English one is.** A string is text with `{values}`, plurals (`{n, plural, one {# ship} other {# ships}}`), choices (`{kind, select, mine {…} other {…}}`), and `<tags>`. It may use only the values and tags the English string has, and it has to keep every tag. [docs/languages/README.md](languages/README.md) has the rules.
- **it has a character that can't be seen,** or one that turns the text's direction around.
- **only Starglance's own words may say it.** The strings that ask a player to trust something, or say what a switch lets other people do, are marked `locked` in [`web/src/lang/notes.json`](../web/src/lang/notes.json). No file changes those, and they stay in the `base` language.

A language's words can be 700,000 bytes at most, which is more than a whole translation needs. A file with more is refused. A PC keeps up to 8 of them.

The easiest way to make one is **Settings → Look → Language → Save the words as a file** in the app, which saves every string a file can change in the language you picked. Change the ones you want, delete the rest if you like, and open the file from the same place.

## Before you show anything

Anyone can edit a file, so treat what's in it like anything else a stranger sent you:

- **Stop at a size.** Starglance refuses a file over 2 MB, or one over 4 MB unpacked. Stop unpacking at the limit, because a tiny file can unpack to gigabytes.
- **Check that the picture is one.** Open it with an image library, check its size, and post a copy you saved again, not the bytes from the file.
- **The picture may not match the file.** Starglance never shows it. It draws its own from the settings, so what a player sees before they click **Add it** is always what they get. Your bot can't tell the difference, so call it a preview.
- **Names are text.** Cut them to a length, and don't let one mention people or carry markup.
- **A language's strings are text too,** thousands of them. Don't post them. If your bot says anything about a language file, say its `name`, `for`, and how many `words` it has.

## An example

This is Python with [Pillow](https://python-pillow.org). It gives back a title, who made it, and a picture that's safe to post, or `None` for a file it doesn't want.

```python
import base64, io, json, re, zlib
from PIL import Image

MAX_FILE, MAX_TEXT = 2_000_000, 4_000_000
JPEG = "data:image/jpeg;base64,"


def preview(data: bytes) -> dict | None:
    if len(data) > MAX_FILE:
        return None
    try:
        if data[:2] == b"\x1f\x8b":
            unpack = zlib.decompressobj(wbits=31)
            data = unpack.decompress(data, MAX_TEXT)
            if not unpack.eof:
                return None  # too big, or cut short
        doc = json.loads(data)
    except (zlib.error, ValueError, RecursionError):
        return None
    if not isinstance(doc, dict) or doc.get("starglance") not in ("layout", "theme"):
        return None  # a backup isn't for showing, and a language has no picture

    def name(key: str) -> str:
        first = next(iter(doc.get(key) if isinstance(doc.get(key), list) else []), None)
        return words(first.get("name")) if isinstance(first, dict) else ""

    return {
        "layout": name("layouts"),
        "theme": name("themes"),
        "by": words(doc.get("by")),
        "picture": picture(doc.get("picture")),
    }


def words(text: object) -> str:
    return re.sub(r"[^\w .,'()&-]", "", text)[:40].strip() if isinstance(text, str) else ""


def picture(url: object) -> bytes | None:
    if not isinstance(url, str) or not url.startswith(JPEG):
        return None
    try:
        image = Image.open(io.BytesIO(base64.b64decode(url[len(JPEG) :])), formats=["JPEG"])
        if max(image.size) > 2000:
            return None
        out = io.BytesIO()
        image.convert("RGB").save(out, "JPEG", quality=88)
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        return None
    return out.getvalue()
```

A Discord bot reads the attachment whose name ends in `.starglance`, calls `preview()` with its bytes, and posts the picture with the names under it. It needs the **Message Content** intent, since Discord leaves attachments out without it.
