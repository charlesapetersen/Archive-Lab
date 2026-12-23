# Check which date belongs to Mercer’s enclosure

Unzip [Civil War Correspondence](civil-war-correspondence.zip?raw=true)
and open its **Archive** folder. William Newton Mercer’s letter and the copy
of his property return are filed together. Use three pages to establish what
each date describes and why the two documents belong together.

1. Open **000003 Mercer to Lincoln.pdf**, page 1. The date beneath the New York
   address is **March 20, 1864**. On page 4, read the first two lines. Mercer
   refers Lincoln to the return and says he annexes a true copy.
2. Open **000004 Mercer property return.pdf**, page 1. Look for **Copy** at
   the top. The line above the signature reads **New Orleans, Sept. 30, 1862**.
   That is the date written in the return.
3. In Reader, follow the pack’s **START HERE.md** to enable catalogue companions.
   The return’s **Enclosed with** field links it to the letter. The return
   carries **30 September 1862** as its document date and **20 March 1864**
   under **Sent with**. In the bundled Notes library, **Read the enclosure
   with its letter** links to the letter’s signed ending on page 6 and the
   return on page 1. Use the letter’s pages 1 and 4 when citing the covering
   date and the evidence that Mercer sent a copy.

## Check the searchable text

If you have Poppler installed, run these commands from the unzipped
**Civil War Correspondence** folder to read the searchable text on each dated page.

```sh
pdftotext -f 1 -l 1 'Archive/000003 Mercer to Lincoln.pdf' -
pdftotext -f 1 -l 1 'Archive/000004 Mercer property return.pdf' -
```

With Poppler 26.07.0, the first date line appears as `Kanch 20 14 1864` and
the second contains `dept. 36. 1862`. Both years survive, so a search for a
year can take you to the right page even when a search for the written month
and day fails. Read the date on the page image before putting it in a note
or citation. The pack’s **CREDITS.md** gives the original Library of Congress
references for both documents.
