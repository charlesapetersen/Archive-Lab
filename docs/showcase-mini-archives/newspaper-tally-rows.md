# Keep each vote total with its candidate

On September 1, 1926, Tucson's *El Fronterizo* reported Aurelia Moncada in the lead
for queen of the Fiestas Patrias. Three days later, Alicia Saracho led the published
tally. Use the [Fiestas Patrias in Tucson download](fiestas-patrias-in-tucson.zip?raw=true)
to see what happens when you copy the numbers into a spreadsheet.

1. Unzip the download. Open **Archive/1926-09-01 El Fronterizo.pdf** to page 1.
   Find the tally just to the right of the large portrait, beneath the article about
   the candidates for queen. Copy the four rows from the PDF into a plain-text editor.
2. Open **Archive/1926-09-04 El Fronterizo.pdf** to page 1. The second tally is
   below the two portraits on the right. Copy those four rows into a separate block.
   Check which names, totals and club labels stay together. Look for detached
   numbers or words drawn in from the neighbouring article.
3. Make a spreadsheet with columns for issue date, candidate, club, votes and source
   page. Follow the dotted line from each printed name to its total. The club is
   printed directly beneath that row. Compare the two tallies by candidate name
   because the order changes between issues.

## Check your rows

These are the totals printed on page 1 of each issue. The September 4 issue says the
final count is scheduled for September 7.

| Candidate | Club | September 1 votes | September 4 votes |
| --- | --- | ---: | ---: |
| Aurelia Moncada | La Moctezuma | 7,620 | 7,620 |
| Alicia Saracho | Alma Joven | 7,500 | 13,500 |
| Belia Madero | La Moctezuma | 4,000 | 8,000 |
| Catalina Villa | La Moctezuma | 2,000 | 3,000 |

When you cite a value, record *El Fronterizo* (Tucson), the issue date and page 1.
The bundle's **CREDITS.md** identifies Library of Congress scans 0013 and 0019 and
credits the contributing Arizona State Library, Archives and Public Records.

## Reproduce a detached total

Run both commands from the unzipped **Fiestas Patrias in Tucson** folder with Poppler
installed. The second command preserves the approximate horizontal placement of words
on the page.

```bash
pdftotext -f 1 -l 1 'Archive/1926-09-04 El Fronterizo.pdf' -
pdftotext -layout -f 1 -l 1 'Archive/1926-09-04 El Fronterizo.pdf' -
```

With Poppler 26.07.0, default extraction places the names Saracho and Madero on
successive lines, followed by their totals on separate lines. In the layout output,
Saracho and 13,500 share one line, and Madero and 8,000 share another. Parts of the
neighbouring article still appear to their left. Both commands use the searchable
text already in the PDF from Tesseract Spanish recognition. Copying in a PDF viewer
can produce different line breaks.
