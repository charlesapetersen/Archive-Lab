# Check the reading order of vertical print

A search can find a verse even when copying the surrounding passage puts the verses out
of order. Use the [Thousand Character Classic download](the-thousand-character-classic.zip?raw=true)
to check both the characters and their sequence before quoting a passage.

1. Unzip the download. Open **Archive/Thousand Character Classic - Hengqingtang 1910.pdf**
   beside **Transcriptions/Page 01.txt**. On PDF page 1 the main text is on the left leaf.
   Find the first full column next to the title. Read its upper verse, then its lower
   verse across the horizontal rule. Only then move one column left. The title and the
   two verses in that first column are the first three lines of the transcription.
2. Compare what your PDF viewer copies with the transcription. If the copied passage
   jumps left to another upper verse before reading the lower verse in the same column,
   the reading order has changed. Check the full passage even if search finds every verse.
3. Repeat on PDF page 2. Read the right leaf before the left leaf. The lower verse in
   the last column of the right leaf should be followed by the upper verse in the first
   column of the left leaf. They are lines 12 and 13 of **Transcriptions/Page 02.txt**.
   Pages 3–5 use the same arrangement. When citing a passage, record the source scan
   number from **CREDITS.md** and the leaf and column you checked.

The five PDF pages correspond to National Library of China scans 3–7 of the 1910
Hengqingtang edition. The archive's **CREDITS.md** identifies the source and records
the transcription scope and file checksums. The transcription covers the main printed
text. Leave out seals, gutter marks and the faint reverse impression on the opening scan.

## Reproduce the extraction difference

Run this from the unzipped **The Thousand Character Classic** folder with Python 3 and
Poppler's `pdftotext` installed. It compares each page against its corresponding
transcription. The comparison ignores whitespace and preserves printed character forms,
punctuation, and the number of times each character appears.

```bash
python3 - <<'PY'
from collections import Counter
from pathlib import Path
from subprocess import check_output

pdf = Path("Archive/Thousand Character Classic - Hengqingtang 1910.pdf")

for page in range(1, 6):
    reference = Path(f"Transcriptions/Page {page:02}.txt").read_text(encoding="utf-8")
    expected = "".join(reference.split())
    for mode, flags in [("default", []), ("raw", ["-raw"])]:
        extracted = check_output(
            ["pdftotext", *flags, "-f", str(page), "-l", str(page), str(pdf), "-"],
            encoding="utf-8",
        )
        actual = "".join(extracted.split())
        if actual == expected:
            result = "sequence matches"
        elif Counter(actual) == Counter(expected):
            result = "same characters, different order"
        else:
            result = "character inventory differs"
        print(f"Page {page} | {mode:7} | {result}")
PY
```

With Poppler 26.07.0, default extraction returned the same characters in a different
order on pages 1 and 2 and matched the sequence on pages 3–5. Raw extraction
matched the sequence on all five. The PDF
already contains a searchable text layer, so this exercise tests how that text is
extracted. To test optical character recognition separately, give the tool only rendered
page images and compare its output with the same page transcriptions.
