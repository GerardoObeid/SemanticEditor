"""An edit of a sentence as patches over its words, so several edits can be applied together.

A patch {span: [first, last], old, new} replaces the words `first..last` (1-based over text.split(), as
in the alignment) by `new`; an insertion has last = first - 1. `text_patches(old, new)` finds the patches
between two texts; `apply_text_patches` applies them from the end of the sentence backwards, so one patch
does not move another, and refuses a patch whose old words are not where it says.
"""

import difflib


def text_patches(old_text, new_text):
    before, after = old_text.split(), new_text.split()
    patches = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, before, after, autojunk=False
    ).get_opcodes():
        if tag != "equal":
            patches.append(
                {
                    "span": [i1 + 1, i2],
                    "old": " ".join(before[i1:i2]),
                    "new": " ".join(after[j1:j2]),
                }
            )
    return patches


def apply_text_patches(text, patches):
    """(new text, conflicts): `conflicts` lists the patches that were not applied and why."""
    words, conflicts, last_start = text.split(), [], len(words_of(text)) + 2
    for patch in sorted(patches, key=lambda p: (p["span"][0], p["span"][1]), reverse=True):
        first, last = patch["span"]
        if not 1 <= first <= len(words) + 1 or last > len(words) or last < first - 1:
            conflicts.append({"patch": patch, "why": "the span is outside the sentence"})
        elif " ".join(words[first - 1 : last]) != patch["old"]:
            conflicts.append(
                {"patch": patch, "why": "the words are not the ones the patch expected"}
            )
        elif last >= last_start:
            conflicts.append({"patch": patch, "why": "it overlaps another patch"})
        else:
            words[first - 1 : last] = patch["new"].split()
            last_start = first if last >= first else first
    return " ".join(words), conflicts


def words_of(text):
    return text.split()
