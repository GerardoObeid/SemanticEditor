// Pure sentence splitting: the only text knowledge in the platform for now.
// Paragraph breaks and sentence-final punctuation; abbreviations like "Dr."
// are protected. This is deliberately simple: the real pipeline replaces it.
const ABBREVIATIONS = /(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e)\.$/;

export function splitSentences(text: string): string[] {
  const paragraphs = text
    .split(/\n{2,}|\r\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);
  const sentences: string[] = [];
  for (const paragraph of paragraphs) {
    for (const line of paragraph
      .split(/\n/)
      .map((l) => l.trim())
      .filter(Boolean)) {
      for (const raw of line.split(/(?<=[.!?])\s+(?=[A-Z0-9"'(])/)) {
        const sentence = raw.trim();
        if (!sentence) continue;
        if (sentences.length > 0 && ABBREVIATIONS.test(sentences[sentences.length - 1] ?? "")) {
          sentences[sentences.length - 1] = `${sentences[sentences.length - 1]} ${sentence}`;
        } else {
          sentences.push(sentence);
        }
      }
    }
  }
  return sentences;
}

export function wordCount(text: string): number {
  return text.split(/\s+/).filter(Boolean).length;
}
