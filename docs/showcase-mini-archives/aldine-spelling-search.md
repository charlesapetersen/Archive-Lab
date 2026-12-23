# Find a passage in the 1502 Aldine Dante

Dante enters the dark wood at the start of *Inferno*. Later in the canto,
Virgil tells him he must take another route. Use the [Dante in Aldine Italic
download](dante-in-aldine-italic.zip?raw=true) to find those passages using
both modern spelling and the spelling in the 1502 Venice edition.

1. Unzip the download and open the PDF in **Archive**. Try both searches
   in each row below and record the results.
2. Go to the indicated PDF page even if a search came up empty. The first
   two phrases are in the second and third verses on page 1. The third
   phrase is in the opening verse on page 4. Zoom in and compare the
   lettering with **Transcriptions/Page 01.txt** and **Page 04.txt**.
3. In a note, record the form you searched and the form you found. Cite
   *Inferno* by canto and verse as well as edition and PDF page so a
   reader can find the passage in either copy.

| Modern search | Search as transcribed | PDF page | Verse |
| --- | --- | ---: | --- |
| `selva oscura` | `selua oscura` | 1 | I.2 |
| `diritta via` | `diritta uia` | 1 | I.3 |
| `altro viaggio` | `altro uiaggio` | 4 | I.91 |

The type uses **u** where these modern spellings use **v**. It also uses
the long **ſ** in *selua oscura*. The bundled transcription types that
letter as **s**, so try the transcribed spelling even when the printed
letter looks different.

## Reproduce the exact search

Run these commands from the unzipped **Dante in Aldine Italic** folder
with Poppler installed. They search the text layer that came with the PDF.

```bash
pdf='Archive/Dante - Inferno in the 1502 Aldine Edition.pdf'
pdftotext -layout "$pdf" - |
  grep -nF -e 'selva oscura' -e 'diritta via' -e 'altro viaggio' -e 'ſelua oſcura'
pdftotext -layout "$pdf" - |
  grep -nF -e 'selua oscura' -e 'diritta uia' -e 'altro uiaggio'
```

With Poppler 26.07.0, the first search returned zero lines across five
pages. The second returned one line for each phrase. PDF viewers may
apply their own search rules. If a search fails, compare the scan with
the transcription before deciding that the passage is absent or that
the text layer misread it.

The download's **CREDITS.md** identifies the Biblioteca Nazionale
Centrale di Firenze copy and the Wikimedia Commons scans. PDF page 1
is leaf a2 recto (scan 13), and page 4 is leaf a3 verso (scan 16).
