# Keep a footnote with the passage it supports

Use the [Turner Frontier Footnotes download](turner-frontier-footnotes.zip?raw=true)
to practice checking what a footnote actually supports. The opening page
puts an essay heading, a quotation from the census and a publication
note on the same page.

1. Unzip the download and open the PDF in **Archive**. On page 1, find the
   superscript **1** beside the essay heading. Follow it to the note at
   the bottom of the page, then use the return link to check where it
   takes you. Record what the footnote says about the paper's presentation
   and publication. Record the census attribution from the opening
   paragraph separately.
2. On page 2, find the superscript **2** at the end of the Calhoun
   quotation. Follow it to the footnote and identify the work it cites.
   Record its volume and page alongside the page of Turner's essay where
   you found the quotation.
3. In **Frontier Notes.archivenotes**, open **Read the publication
   footnote**. Compare your findings with the two page sources in the
   note. For each source, record the printed page and footnote number.

| In Turner's 1920 edition | What the marker refers to | What to record |
| --- | --- | --- |
| Page 1, note 1 | The essay heading | The paper was presented on July 12, 1893, and first appeared in the proceedings of the State Historical Society of Wisconsin. Turner attributes the quotation to the census in the opening paragraph. |
| Page 2, note 2 | The Calhoun quotation | Turner cites *Abridgment of Debates of Congress*, volume V, page 706. Record Turner's page 2 as the place you read the quotation. |

## Try a plain-text export

With Poppler installed, run this from the unzipped **Turner Frontier
Footnotes** folder. It exports the first two pages from the supplied PDF's
text layer.

```bash
pdf='Archive/Turner - The Significance of the Frontier.pdf'
pdftotext -f 1 -l 2 "$pdf" -
```

Find both notes in the export and look for their markers in the essay.
With Poppler 26.07.0, the heading's printed **1** appears as `*` and the
Calhoun quotation's printed **2** appears as `?`. Both note numbers
are still present at the foot of their
pages. A search can find the citation to volume V, page 706, even though
the matching marker in the quotation is garbled. Check the printed page
before carrying the citation into your notes.

See **CREDITS.md** in the download for the edition, the Library of Congress
scan references and rights information.
