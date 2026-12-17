"""Pakistani CRULP Urdu Phonetic keyboard mapping and on-screen layout."""

from __future__ import annotations

# Multi-character digraphs checked before single-character phonetic keys
_DIGRAPHS: tuple[tuple[str, str], ...] = (
    ("kh", "خ"),
    ("gh", "غ"),
    ("sh", "ش"),
    ("ch", "چ"),
    ("zh", "ژ"),
    ("th", "تھ"),
    ("ph", "پھ"),
    ("bh", "بھ"),
    ("dh", "دھ"),
    ("aa", "آ"),
    ("ee", "ی"),
    ("oo", "و"),
)

# Standard Pakistani Urdu Phonetic (CRULP) single-key mapping
_PHONETIC_SINGLE: dict[str, str] = {
    "a": "ا",
    "A": "آ",
    "b": "ب",
    "B": "ب",
    "c": "چ",
    "C": "ث",
    "d": "د",
    "D": "ڈ",
    "e": "ع",
    "E": "ع",
    "f": "ف",
    "F": "ف",
    "g": "گ",
    "G": "غ",
    "h": "ہ",
    "H": "ح",
    "i": "ی",
    "I": "ی",
    "j": "ج",
    "J": "ض",
    "k": "ک",
    "K": "خ",
    "l": "ل",
    "L": "ل",
    "m": "م",
    "M": "م",
    "n": "ن",
    "N": "ں",
    "o": "ہ",
    "O": "ۃ",
    "p": "پ",
    "P": "پ",
    "q": "ق",
    "Q": "ق",
    "r": "ر",
    "R": "ڑ",
    "s": "س",
    "S": "ص",
    "t": "ت",
    "T": "ٹ",
    "u": "ء",
    "U": "ئ",
    "v": "ط",
    "V": "ظ",
    "w": "و",
    "W": "و",
    "x": "ش",
    "X": "ژ",
    "y": "ے",
    "Y": "ے",
    "z": "ز",
    "Z": "ذ",
    "?": "؟",
    ",": "،",
    ".": "۔",
}

# On-screen Pakistani Phonetic Urdu keyboard rows (with key hints)
URDU_PHONETIC_ROWS: tuple[tuple[tuple[str, str], ...], ...] = (
    (
        ("ق", "q"), ("و", "w"), ("ع", "e"), ("ر", "r"), ("ت", "t"),
        ("ے", "y"), ("ء", "u"), ("ی", "i"), ("ہ", "o"), ("پ", "p"),
    ),
    (
        ("ا", "a"), ("س", "s"), ("د", "d"), ("ف", "f"), ("گ", "g"),
        ("ح", "H"), ("ج", "j"), ("ک", "k"), ("ل", "l"), ("آ", "A"),
    ),
    (
        ("ز", "z"), ("ش", "x"), ("چ", "c"), ("ط", "v"), ("ب", "b"),
        ("ن", "n"), ("م", "m"), ("ں", "N"), ("ٹ", "T"), ("ڈ", "D"),
    ),
    (
        ("ڑ", "R"), ("خ", "K"), ("غ", "G"), ("ص", "S"), ("ض", "J"),
        ("ذ", "Z"), ("ث", "C"), ("ھ", "h"), ("؟", "?"), ("،", ","),
    ),
)


def phonetic_to_urdu(text: str) -> str:
    """Convert Latin phonetic input into Urdu script while preserving existing Urdu/digits."""
    if not text:
        return ""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        pair = text[i : i + 2].lower()
        matched_digraph = None
        if i + 2 <= n and text[i].isascii() and text[i + 1].isascii():
            for dg, ur in _DIGRAPHS:
                if pair == dg:
                    matched_digraph = ur
                    break
        if matched_digraph is not None:
            out.append(matched_digraph)
            i += 2
            continue
        ch = text[i]
        out.append(_PHONETIC_SINGLE.get(ch, ch))
        i += 1
    return "".join(out)
