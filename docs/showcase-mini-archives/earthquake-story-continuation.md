# Follow a newspaper story across a page break

Use the [Reporting the 1906 Earthquake download](reporting-the-1906-earthquake.zip?raw=true).
Unzip it and open **1906-04-19 Call-Chronicle-Examiner.pdf** in **Archive**. The joint
edition gives two stories the same destination on its front page. Can you find where
each resumes, and which story reports the transfer of hospital patients?

1. At the bottom left of page 1, find **No hope left for safety of any buildings**.
   Read to the continuation notice. The sentence breaks off after **to drive**.
2. Page 2 has two notices pointing back to page 1. Match the repeated headline in the
   far-left column and resume at **the fire away**. The other notice, at the far
   right, belongs to **Mayor confers with military**, which started at the far right
   of page 1.
3. Stay in the far-left column on page 2 and find the paragraph about patients being
   moved from Mechanics’ Pavilion to hospitals in outlying districts. Open **Where
   people went for shelter** in the bundled Notes library. Its second source points
   to this page. When citing the transfer, record the article title and page 2.

## Check the copied text

If you have Poppler installed, run these commands from the unzipped archive’s
**Archive** folder. They produce plain text from the PDF’s existing searchable layer.

```sh
pdf="1906-04-19 Call-Chronicle-Examiner.pdf"
pdftotext -f 2 -l 2 "$pdf" page-2.txt
pdftotext -layout -f 2 -l 2 "$pdf" page-2-layout.txt
```

With Poppler 26.07.0, the default output puts **the streets, looking for missing**
right after the repeated left-hand headline. On the scan, those words are at the top
of the next column. They pick up from **through** at the bottom of the far-left
column. The layout output helps locate the columns, but a single output line can
still include both the Pavilion passage and unrelated text from the right.
Use the scan to join the sentence at each break and to check the passage before quoting.

See **CREDITS.md** in the download for the Library of Congress issue and scan references.
