"""Which passages of a publication's block describe another publication.

A page of the wiki sets the reprints, excerpts, reviews, translations and
references of a publication below or behind it, under a small stock of labels.
A year, a volume or a person in such a passage is right and belongs to another
publication. Every reader that describes the publication itself therefore reads
own_text(), and the labels stand here once, each with the role it gives.
"""

import re
from typing import NamedTuple

# A label opens a line, bold or plain, behind list marks.
_LINE = r"^[ \t:*]*(?:''')?[ \t]*"
_LANGUAGE = r"[A-Z][a-z]+(?:-[A-Z][a-z]+)?"

# In the order in which they are tried at one place.
_CUES = (
    # "Subsequent editions/reprints:" (page 4486), "// 2nd edition. 168p. 1960"
    # (page 474)
    ("later-edition", rf"{_LINE}Subsequent editions(?:/reprints)?:|(?<=[.\]])\s*//\s"),
    # "Reprinted in:", "Reprint of the autobiography:" (page 3178), "This is a
    # reprint of:" (page 500)
    (
        "reprint",
        rf"{_LINE}(?:First )?Reprint(?:s|ed)?\b|\bThis is a reprint of\b",
    ),
    # "Excerpt:", "An excerpt: ..." within the line (page 4422), "Condensed
    # version:" (page 4161)
    (
        "excerpt",
        rf"{_LINE}(?:Some )?(?:Excerpts?|Condensed version)\b"
        r"|(?<=[.\]]) An excerpt\b(?=:| was printed)",
    ),
    # "Individual Essay:" (page 157)
    ("single-text", rf"{_LINE}Individual (?:Stor(?:y|ies)|Essays?|Poems?)\b"),
    # "Review of this volume:" (page 3009), "This is a review of" (page 3547)
    ("review", rf"{_LINE}(?:Illustrated )?Reviews?\b|\bThis is an? review of\b"),
    # "Translation:" (page 4411), but not the part of a volume that holds the
    # "Translations by Stefan Zweig" (page 6382)
    ("translation", rf"{_LINE}Translations?\b(?! by\b)"),
    # "English original:" (page 795), misspelt on page 6423
    ("original", rf"{_LINE}{_LANGUAGE} original\b[^\n:']{{0,30}}:"),
    # "See: [[...]]", "See also ... in ''Büchergilde Magazin''" (page 279)
    ("reference", rf"{_LINE}See(?: also)?\b(?=[:.'\s])|(?<=[.\]]) See(?: also)?\b"),
    # Newspaper ads (page 4990) and discussions (page 3782) of a stage play
    ("report", rf"{_LINE}(?:Newspaper ads?|Discussion)\b"),
)
_CUE_RE = re.compile(
    "|".join(f"(?P<{role.replace('-', '_')}>{cue})" for role, cue in _CUES),
    re.MULTILINE,
)
# A note on the work names editions of its own ("NB: … 1st edition. 248p.
# Paris", page 6369).
_NOTE_RE = re.compile(r"\bNB:[^\n]*")


# A reference and a remark on a reprint are asides: the publication's own statement
# goes on behind them ("See: [[...]]. Translated by ... 306/(3)p.", page 2877; "This
# is a reprint of the 1938 Viking Press edition. With a new foreword", page 912).
# Every other label opens a section, which runs to the next label.
_LINKED_REFERENCE_RE = re.compile(
    r"[ \t:*]*(?:''')?[ \t]*See(?: also)?[:.]?(?:''')?\s*\[\[[^\]\n]+\]{2,3}(?=\.)"
)
_SENTENCE_END_RE = re.compile(r"(?<=[^\W\d]{4})\.(?=\s|$)")


class Passage(NamedTuple):
    role: str
    start: int
    end: int


def _aside_end(text: str, cue: re.Match[str]) -> int:
    """Where a reference or a remark ends and the own statement goes on."""
    if linked := _LINKED_REFERENCE_RE.match(text, cue.start()):
        return linked.end()
    # "This is a reprint of:" quotes the whole citation behind its colon (page 500).
    if cue[0].startswith("This is") and text[cue.end() : cue.end() + 1] != ":":
        sentence = _SENTENCE_END_RE.search(text, cue.end())
        if sentence and "\n" not in text[cue.end() : sentence.end()]:
            return sentence.end()
    line_end = text.find("\n", cue.end())
    if line_end < 0:
        return len(text)
    # A label alone on its line names what the paragraph below it holds.
    if not text[cue.end() : line_end].strip(" \t:'"):
        paragraph_end = text.find("\n\n", line_end + 1)
        return paragraph_end if paragraph_end >= 0 else len(text)
    return line_end


def other_passages(text: str) -> list[Passage]:
    """The passages of a block about other publications, in source order.

    What opens the text is its own statement, whatever word it begins with.
    """
    passages: list[Passage] = []
    for cue in _CUE_RE.finditer(text):
        if not text[: cue.start()].strip(" \n\t:*'"):
            continue
        role = str(cue.lastgroup).replace("_", "-")
        if role == "reference" or cue[0].startswith("This is a reprint"):
            # A reference inside a section belongs to that section.
            if passages and passages[-1].end > cue.start():
                continue
            passages.append(Passage(role, cue.start(), _aside_end(text, cue)))
            continue
        if passages and passages[-1].end > cue.start():
            passages[-1] = passages[-1]._replace(end=cue.start())
        passages.append(Passage(role, cue.start(), len(text)))
    return passages


def own_text(text: str) -> str:
    """The text with every passage about another publication and every note on
    the work blanked, at its offsets."""
    spans = [(p.start, p.end) for p in other_passages(text)]
    spans += [note.span() for note in _NOTE_RE.finditer(text)]
    for start, end in spans:
        text = text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]
    return text
