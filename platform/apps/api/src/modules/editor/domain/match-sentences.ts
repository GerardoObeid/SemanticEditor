// Pure sentence matching for an edited document. Old and new sentence lists are
// aligned by their text (longest common subsequence), so a sentence whose text did
// not change keeps its row id, and with it its graph. Only new or edited sentences
// come back as "new" and need a parse. Order of the new list is the document order.
export interface OldSentence {
  id: string;
  text: string;
}

export interface SentenceMatch {
  // For each new sentence (by new index): the id of the old row it keeps, or null if it is new.
  keptIds: Array<string | null>;
  // Old rows that no longer appear in the document.
  removedIds: string[];
}

export function matchSentences(oldSentences: OldSentence[], newTexts: string[]): SentenceMatch {
  const n = oldSentences.length;
  const m = newTexts.length;
  // lcs[i * (m + 1) + j] = LCS length of old[i..] and new[j..]
  const width = m + 1;
  const lcs = new Uint32Array((n + 1) * width);
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      lcs[i * width + j] =
        oldSentences[i]!.text === newTexts[j]
          ? lcs[(i + 1) * width + (j + 1)]! + 1
          : Math.max(lcs[(i + 1) * width + j]!, lcs[i * width + (j + 1)]!);
    }
  }

  const keptIds: Array<string | null> = new Array(m).fill(null);
  const removedIds: string[] = [];
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (
      oldSentences[i]!.text === newTexts[j] &&
      lcs[i * width + j] === lcs[(i + 1) * width + (j + 1)]! + 1
    ) {
      keptIds[j] = oldSentences[i]!.id;
      i++;
      j++;
    } else if (lcs[(i + 1) * width + j]! >= lcs[i * width + (j + 1)]!) {
      removedIds.push(oldSentences[i]!.id);
      i++;
    } else {
      j++;
    }
  }
  for (; i < n; i++) removedIds.push(oldSentences[i]!.id);
  return { keptIds, removedIds };
}
