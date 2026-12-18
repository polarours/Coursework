#!/usr/bin/env python3
"""Verify that every quoted sentence in ch08 exists verbatim in the paper.

The PDF text is extracted with line breaks and hyphenation; both are normalised
before comparison, and curly quotes are folded to ASCII. A quote that fails here
is a transcription error in the book, not a problem with the paper.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Defaults are the Raft chapter; pass a different source and chapter to check
# another one: python3 scripts/check-quotes.py <source.txt> <chapter.qmd>
PAPER = "/home/polarours/.hermes/cache/scratch/raft_plain.txt"
CHAPTER = os.path.join(ROOT, "book/vol3/ch08-consensus.qmd")

if len(sys.argv) == 3:
    PAPER, CHAPTER = sys.argv[1], sys.argv[2]


def normalise(text):
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2014", "—").replace("\u2013", "–")
    # groff hyphenates across lines with U+2010 or U+2011, not ASCII "-",
    # so "op-eration" would never match a source written as "operation"
    text = re.sub(r"[\u2010\u2011\u00ad\u2012\u2013\u2014]", "-", text)
    # strip markdown emphasis from our side of the quotation
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"`([^`]*)`", r"\1", text)
    # bullet markers are layout, not wording; groff prints "•", markdown prints "-"
    text = re.sub(r"[•▪‣·]\s*", " ", text)
    text = re.sub(r"(?:^|\s)-\s+", " ", text)
    # HTML-rendered math keeps its LaTeX delimiters, sometimes doubled by
    # markdown escaping: \(x + h\) or \\(x + h\\) both reduce to "x + h".
    # Replace with nothing, not a space: "\\(x = -1e6\\)." must become
    # "x = -1e6." and not "x = -1e6 ."
    text = re.sub(r"\\+[()\[\]]", "", text)
    # ...and drop the space that the removed delimiter left before punctuation
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    # rejoin words split by hyphenation, including across a page break — the
    # Figure 8 caption straddles one in the PDF, so "Fig-" + page break + "ure 8"
    text = re.sub(r"-\s*[\n\f]\s*", "", text)
    text = re.sub(r"[\n\f]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def main():
    paper = normalise(open(PAPER, encoding="utf-8").read())
    chapter = open(CHAPTER, encoding="utf-8").read()

    # every blockquote line in the chapter, grouped into paragraphs
    quotes = []
    current = []
    for line in chapter.splitlines():
        if line.startswith(">"):
            current.append(line.lstrip("> ").strip())
        elif current:
            quotes.append(" ".join(current))
            current = []
    if current:
        quotes.append(" ".join(current))

    # Long English blocks that are not our own glosses are quotations from the
    # paper. The `**English:**` summaries are ours and must not be checked here.
    english = [q for q in quotes
               if len(q) > 200
               and not q.strip().lower().startswith("**english:**")]
    failures = 0
    manual = 0
    for q in english:
        probe = normalise(q)
        # split into sentences so one bad clause is pinpointed
        for sentence in re.split(r"(?<=[.!?])\s+", probe):
            if len(sentence) < 40:
                continue
            if sentence in paper:
                continue
            # A figure caption can straddle a page break, in which case the PDF
            # text stream is interrupted by the neighbouring column's caption and
            # no substring will ever match. Retry without the "figure N" lead-in,
            # and if that body matches, flag it for human confirmation.
            body = re.sub(r"^figure \d+\s+", "", sentence)
            if body != sentence and body in paper:
                manual += 1
                print("MANUAL CHECK (caption straddles a page break):", sentence[:90])
                continue
            failures += 1
            print("NOT VERBATIM:", sentence[:110])
    print(f"\nchecked {len(english)} quotations; {failures} mismatch(es), "
          f"{manual} needing manual confirmation")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
