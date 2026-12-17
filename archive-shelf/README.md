# Archive Shelf

Search 295 physical pages from 28 issues of Statistics Canada’s *The Daily*, published from July 2001 to September 2013. Topics include internet access, population, housing, migration, employment, prices and travel. Each PDF preserves the complete publication, including unrelated releases from the same day.

<!-- coolcode:guide -->
Browse originals by publication year and choose Read pages to search within one issue. Open the reading room to compare how many young adults lived with their parents in 2006 and 2011. Choose any two public pages, read the original reports side by side and share the pair. Filter whole issues by topic or select a date in the matching-page chart. Search “dial-up” to compare page 2 of the July 26, 2001 issue with page 5 of the September 23, 2003 issue. Open either original PDF by page. In the 2003 activity table, compare weather searches in the Northwest Territories with Canada or choose any two areas. Asterisks identify estimates Statistics Canada flagged for their smaller samples.
<!-- /coolcode:guide -->

[Open Archive Shelf](https://coolcode.ca/archive-shelf/) · [Read the field note](https://coolcode.ca/field-notes/finding-the-dial-up-page/)

Search a word or consecutive words across the collection, or narrow the search to a single issue. A public search keeps the phrase and issue in the URL so another reader can repeat it. Each result includes the passage, the page text, and a link to the physical PDF page. Download results as JSON for the entire matching set. The complete issues and links to the government originals remain available with JavaScript disabled.

Choose **Your files** to search UTF-8 plain text and Markdown in your browser. Form-feed characters mark page breaks. Files, search phrases and excerpts from this collection stay in memory in the tab until you remove the files or reload. The export is a download to your device. For a persistent PDF and text collection, use the [Linux edition](../tools/archive-shelf/README.md).

## Reading room and coverage

The [reading room](records/reading-room/) links eight pairs of findings to physical PDF pages and the adjustable reader. Choose either page from a search result, change issues independently or share a pair with its link. Search terms highlight passages in the reader. The page-count chart groups results by issue date and lets readers narrow a search. It describes this editorial selection only. Each issue can cover several subjects. Topic filters use the manifest’s subjects array and include the whole issue. When an issue or topic search has no matches, a wider search shows the number of matching pages across all issues. It keeps the phrase and catalogue-label preference. Private files are always searched separately.

To add a public issue, download the complete English Daily PDF from Statistics Canada or the government publications archive. Save it as issues/the-daily-YYYY-MM-DD.pdf and add its date, topic, subjects, file, original and sha256 to issues.json. Keep the issue list chronological. Run the commands below, check extracted text against the PDF, and update the displayed coverage and version parameters in index.html. New subject labels appear automatically. Edit records/reading-room/index.html for new paired examples and verify each page number, reference period and denominator. A pair link uses ?pair=YYYY-MM-DD.2,YYYY-MM-DD.5#reader with actual issue dates. Run the archive browser checks and normal site tests, then publish through the hub’s main branch. No new feed, credential or scheduled task is required.

## Internet use by region in 2003

[Compare 13 internet activities](records/internet-activities-2003/) across Canada, its ten provinces and three territories. The complete table in the HTML is transcribed from [Table 5 of Statistics Canada’s Adult Literacy and Life Skills Survey analysis](https://www150.statcan.gc.ca/n1/pub/56f0004m/2005012/tbl/tbl5-eng.htm). Preserve the cell-level reliability footnotes when editing the table. The browser reads the figures from that same table to calculate percentage-point differences. The complete table is available with JavaScript turned off. The 2003 survey covers internet users aged 16 to 65, a different population from the later internet use surveys in The Daily.

## Sources and reproduction

Adapted from Statistics Canada, *The Daily*, catalogue 11-001, selected issues dated 2001-07-26 through 2013-09-11. This does not constitute an endorsement by Statistics Canada of this product.

Source: Statistics Canada, *The Daily*, publication dates listed in the issue manifest. Reproduced and distributed on an “as is” basis with the permission of Statistics Canada. The issue directory includes the Government of Canada PDF for each item. The [manifest](issues.json) records its date, topic, original URL, local filename and SHA-256 digest. The files in [issues](issues/) contain the original PDF bytes. Search normalizes whitespace in the extracted page text. Tables and multicolumn material should be checked against the printed layout. [Government catalogue](https://publications.gc.ca/site/eng/9.827951/publication.html) · [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

From the repository root, rebuild the searchable index and the HTML issue directory with Python 3 and Poppler. The script verifies each PDF against the manifest.

```sh
python3 tools/archive-shelf/build_public_index.py
python3 tools/archive-shelf/build_public_index.py --check
```

Search reports the number of pages examined. A search for **cat** matches the **Cat. no.** printed in Statistics Canada’s recurring catalogue label. Select **Exclude printed catalogue labels** to search the remaining text. The original PDF and full page transcript always preserve the printed label. This option carries through to public search links and JSON exports.
