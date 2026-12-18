"""Text cleaning for the expansion documents (dataset/data/v3/expansion), applied by split_new_docs.py
with --clean. Not used for v1/v2 (their sentences were made before and must not change).

Line level (before splitting into sentences), each fix counted:
  mojibake      UTF-8 read as cp1252 ("WeÃ¢â‚¬â„¢ll", "â€œ") is decoded back, then quotes/dashes are normalised
  markdown      **bold**, __bold__, `code`, [text](url) -> text, <url> removed, "**Step 4:**" prefixes
  latex accent  K\\'arm\\'an -> Kármán, G\\"{o}del -> Gödel (old arXiv abstracts)
  empty parens  "()", "( )", "(; )" left where Wikipedia removed native-script names
  bracket refs  numeric references "[1]", "[2, 5]", "[3-7]"
  double period "et al.." -> "et al."
  title line    a line "Title: ..." (Cosmopedia) is dropped
Sentence level (after splitting), a sentence is DROPPED if it still has a URL, LaTeX or markup
characters (\\ { } $ ^ _ | < > = #) or "*", or unbalanced brackets.
"""

import re
import unicodedata

QUOTES = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "\u00a0": " "}
ACCENT = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302", "~": "\u0303", "c": "\u0327", "v": "\u030c",
          "=": "\u0304", ".": "\u0307", "u": "\u0306", "H": "\u030b"}
LATEX_ACCENT = re.compile(r"""\\([`'"^~=.]|[cvuH](?=[{\s]))\s*\{?\s*\\?([A-Za-z])\}?""")
BAD = re.compile(r"https?://|www\.|[\\{}$^_|<>=#*]")


MOJIBAKE = [("â€œ", '"'), ("â€\x9d", '"'), ("â€™", "'"), ("â€˜", "'"), ("â€”", "-"), ("â€“", "-"),
            ("â€¦", "..."), ("â€", '"'), ("Â ", " ")]


def fix_mojibake(s, stats):
    if re.search(r"â€|Ã[\x80-\xbf]|Â", s):
        try:
            t = s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):  # a byte was lost: map the usual sequences
            t = s
            for a, b in MOJIBAKE:
                t = t.replace(a, b)
        stats["mojibake"] += 1
        return t
    return s


def _accent(m):
    base = m.group(2).replace("\\i", "i")
    return unicodedata.normalize("NFC", base + ACCENT.get(m.group(1), ""))


def clean_line(line, stats):
    """The cleaned line, or None to drop it."""
    s = fix_mojibake(line, stats)
    for a, b in QUOTES.items():
        s = s.replace(a, b)
    if re.match(r"^\s*Title\s*:", s):
        stats["title_line"] += 1
        return None
    t = LATEX_ACCENT.sub(_accent, s)
    if t != s:
        stats["latex_accent"] += 1
        s = t
    t = re.sub(r"\[([^\]]+)\]\((?:https?://|www\.)[^)]*\)", r"\1", s)  # [text](url)
    t = re.sub(r"<(?:https?://|www\.)[^>]*>", "", t)
    t = re.sub(r"^\s*\*\*\s*(?:step\s*\d+|tip|note|warning)\s*:?\s*\*\*\s*:?\s*", "", t, flags=re.I)
    t = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = t.replace("``", '"').replace("''", '"').replace("`", "'")  # LaTeX-style quotes of old abstracts
    if t != s:
        stats["markdown"] += 1
        s = t
    t = re.sub(r"\s*\(\s*[,;:]?\s*\)", "", s)
    if t != s:
        stats["empty_parens"] += 1
        s = t
    t = re.sub(r"\s*\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]", "", s)
    if t != s:
        stats["bracket_refs"] += 1
        s = t
    t = re.sub(r"(?<!\.)\.\.(?!\.)", ".", s)
    if t != s:
        stats["double_period"] += 1
        s = t
    return re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"[ \t]+", " ", s)).strip()


ENUM = re.compile(r"^\s*\((?:\d{1,2}|[ivx]{1,4}|[a-h])\)\s+")


def keep_sentence(s, stats):
    if BAD.search(s):
        stats["drop_url_markup_or_latex"] += 1
        return False
    if s.count("(") != s.count(")") or s.count("[") != s.count("]"):
        stats["drop_unbalanced_brackets"] += 1
        return False
    return True


# ---- rejoining sentences the splitter cut in two (nltk breaks after titles, "i.e." and between a
# quote and its speech tag). The rules, in order, for a piece and the next one of the same paragraph:
TITLE = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Prof|St|Mt|Sr|Jr|Gen|Col|Capt|Lt|Sgt|Cpl|Adm|Rev|Gov|Sen|Rep|Pres|"
                   r"No|Nos|Fig|Figs|Eq|Eqs|vs|Vol|pp|approx|ca|cf)\.$")
NEVER_END = re.compile(r"\b(?:i\.e|e\.g|viz)\.$", re.I)
INITIALS = re.compile(r"(?:^|\s)(?:[A-Z]\.){1,2}$")
SPEECH_END = re.compile(r"[?!,]['\"]$")


def join_reason(piece, nxt):
    """Why `piece` and `nxt` are one sentence, or None."""
    first = nxt.lstrip()[:1]
    if TITLE.search(piece):
        return "title"
    if NEVER_END.search(piece):
        return "i.e./e.g."
    if INITIALS.search(piece) and len(piece.split()) <= 6 and first.isupper():
        return "initials"
    if first.islower() and SPEECH_END.search(piece):
        return "quote + speech tag"
    if first.islower() and re.search(r"(?:\b[A-Za-z]{1,4}|\.[A-Za-z]{1,3})\.$", piece):
        return "abbreviation + lower case"  # "Malloy et al. provide", "approx. 5"
    return None


# a list letter ("B.") or two or more abbreviations ("Rev. Lett.", "Phys. Rev."); not "Yes." or "No."
ONLY_ABBR = re.compile(r"^(?:[A-Z]\.|(?:[A-Z][a-z]{0,4}\.\s+){1,}[A-Z][a-z]{0,4}\.)$")


def rejoin(pieces, stats):
    out = []
    for p in pieces:
        if ONLY_ABBR.match(p):  # a list letter or a journal abbreviation on its own: not a sentence
            stats["dropped: abbreviation-only piece"] += 1
            continue
        if out and p[:1].islower() and not join_reason(out[-1], p):
            # a real boundary followed by a lower-case start (a typo in the source): capitalise
            stats["capitalised sentence start"] += 1
            p = p[:1].upper() + p[1:]
        if out:
            why = join_reason(out[-1], p)
            if why:
                stats["rejoined: " + why] += 1
                out[-1] = out[-1] + " " + p
                continue
        out.append(p)
    return out
