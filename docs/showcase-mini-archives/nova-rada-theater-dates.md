# Date a theater notice in Nova Rada

Download [Ukraine by Two Calendars](ukraine-by-two-calendars.zip?raw=true) and
unzip it into a local folder. Open **Archive/1918-03-03 Nova Rada.pdf** and
search for **Наталка Полтавка**. The searchable text gets you to the play title.
Read the dates on the scan before adding them to your notes.

1. Find **№ 25** and the date under the newspaper name. The issue date is
   February 18 in the Julian calendar (old style) and March 3, 1918, in the
   Gregorian calendar (new style). The catalogue uses March 3.
2. Below the masthead, find the theater notice at the upper left. Read the
   two short lines **to the left** of the play title. They announce the
   performance for Tuesday, March 5 (February 20 old style). The narrow line
   underneath begins **Каса** and gives box-office information.
3. In the bundled note **Which date belongs in the citation**, open the source
   block for issue 25, page 1. Use this citation in your notes.
   *Nova Rada*
   (Kyiv), no. 25, March 3, 1918 (February 18 old style), p. 1, theater notice.
   In a separate sentence, record that the notice advertised the performance
   for March 5 (February 20 old style). The notice records what was scheduled.

Run the commands below with Poppler installed from the unzipped
**Ukraine by Two Calendars** folder to see what copying the page text can miss.

```sh
pdftotext -f 1 -l 1 "Archive/1918-03-03 Nova Rada.pdf" -
pdftotext -f 1 -l 1 -layout "Archive/1918-03-03 Nova Rada.pdf" -
```

With Poppler 26.07.0, both commands recovered the play title and the masthead
date. Both missed the printed **20-го лютого** beside the title and returned
**13 лютого** in the box-office line, where the scan prints **18 лютого**.
Use the printed location and wording to decide what each date refers to.
