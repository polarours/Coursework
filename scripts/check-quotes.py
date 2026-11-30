#!/usr/bin/env python3
"""Verify that every quoted sentence in ch08 exists verbatim in the paper.

The PDF text is extracted with line breaks and hyphenation; both are normalised
before comparison, and curly quotes are folded to ASCII. A quote that fails here
is a transcription error in the book, not a problem with the paper.
"""
import re
import sys

PAPER = "/home/polarours/.hermes/cache/scratch/raft_plain.txt"
CHAPTER = "/home/polarours/Projects/Personal/Coursework/book/vol3/ch08-consensus.qmd"


def normalise(text):
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2014", "—").replace("\u2013", "–")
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
