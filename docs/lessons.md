# Things we learned

[Open the notebook](https://coolcode.ca/lessons/) · [Subscribe by RSS](https://coolcode.ca/lessons/feed.xml)

Use this page to remember a decision the next person fixing a download, a counter or an interface could use. A useful entry has an incident, a reproducible comparison, a change or a limit, and one test worth repeating. A release announcement belongs in Site News. Raw observations stay with the tool that collected them.

## Add an entry or record a follow-up

1. Check the original source, test or archived record and look for an existing entry in [data/lessons.json](../data/lessons.json). If the same problem happens again, add the new evidence to the existing entry and keep the old date and result. For example, a future February result belongs with the November and December forecasts.
2. Use a permanent lowercase hyphenated ID for a new lesson. Each ID is both the URL fragment and RSS identifier. File order sets the order of the index and the first entry opens by default. The numbers are for browsing. Share the link containing the ID.
3. Copy a complete object. Choose a topic from [scripts/lessons.py](../scripts/lessons.py). The short label in `when` dates the evidence. Set `updated` to the day the lesson was published or substantively changed in YYYY-MM-DD format. The build computes the page date, feed order and counts.
4. Pair each of two or three figures with a short label. Explain the sample, dates and units. Distinguish tests from live measurements. Say when the reason is unknown or a repair still needs verification.
5. Link directly to the public evidence. Prefer permanent source links or saved examples. Keep correspondence, identifiers tied to people, unpublished logs, sensitive infrastructure details and credentials out. Search keywords are public too. Never link to an individual crawl experiment card.
6. Check the generated page with and without JavaScript. Verify phone widths, the toolbar, the filtered index, old links, each evidence destination and the RSS feed.

## Build and publish

From the hub checkout, use Python 3 and the standard library for the static build. With the browser test dependencies from the Pages workflow installed, run the browser suite too.

~~~sh
python3 -m unittest discover -s tests -p 'test_lessons.py'
python3 scripts/check_integration.py
python3 scripts/build.py
python3 scripts/check_integration.py --built
python3 tests/browser_smoke.py
~~~

The hub publishes the page, its feed, search entries, sitemap date and page registration together on the normal main branch Pages deployment. Verify the live page and the new fragment after it succeeds. Search and topic selection run in the browser. There is no background publisher or private log import.

## Checking the post office dates

[Read the lesson](https://coolcode.ca/lessons/#post-office-dates) · [Review the import rules](https://github.com/jsdyer/postmarkplaces/blob/main/scripts/import_archive.py) · [Compare the published totals](https://coolcode.ca/postmarkplaces/archive/data/manifest.json)

On January 1, 2027, we checked the December 18, 2026 Library and Archives Canada workbook for Post Offices and Postmasters (RG3-D-3). Its SHA-256 digest matches the input recorded in Postmark Places. The worksheet named **PO - Open-Close** contains 31,176 data rows. Each has its own row ID. The field **IdNumber** links rows to an office.

We used the same date rules as Postmark Places. Both dates must be readable within the reviewed 1750–2019 range. An empty field, a date with no year or an annotation cannot establish the order. Compare each pair at the precision shared by both fields. If the closing field contains only a year, an opening day in that same year cannot establish a reversal.

| Flagged rows per office | Distinct office IDs | Flagged rows |
| ---: | ---: | ---: |
| 1 | 58 | 58 |
| 2 | 2 | 4 |
| 3 | 0 | 0 |
| 4 | 3 | 12 |
| **Total** | **63** | **74** |

Of the 74 rows where the closing date precedes the opening date, 72 have day precision on both sides. Two have only a year for the closing date. A separate check that accepted any calendar year also picked up a closing year written as 0907. We excluded that value under the published date rules without guessing a replacement year.

The [Aylmer East example](https://coolcode.ca/postmarkplaces/archive/#mode=offices&office=20501) has five rows. Four have the closing date first. The pattern leaves an open question about whether each row describes a single period of operation. The public index marks the dates for review and excludes both endpoints from event counts. No dates were swapped and the source workbook stays private.

### Checking the dates against appointments

We compared the 72 pairs with exact days to the **PostMaster** worksheet. Within the same **IdNumber**, we looked for an **AppointmentDate** equal to the opening day and a **VacancyDate** equal to the closing day. Each flagged row counts once, even if several entries match. The two matches can come from different entries.

| Exact match at the same office | Original workbook | Public index |
| --- | ---: | ---: |
| Opening and closing | 16 | 16 |
| Opening only | 44 | 43 |
| Closing only | 5 | 5 |
| Neither | 7 | 8 |
| **Total** | **72** | **72** |

The workbook gives 60 opening matches and 21 closing matches. The [public index of 63 offices under review](https://coolcode.ca/postmarkplaces/archive/#mode=offices&category=flagged) shows 59 of those 60 opening matches and all 21 closing matches. One matching personnel entry has a vacancy date earlier than its appointment date. Postmark Places withholds both personnel dates, moving one pair from “Opening only” to “Neither” in this comparison.

For Aylmer East (office 20501), row 24632 lists a closing on July 26, 1966 and an opening on October 27, 1966. The first day matches a vacancy and the second matches the next appointment. Both dates match in three of the four flagged pairs for that office. These are comparisons within the same extract. A change of postmaster alone cannot establish that service stopped or explain how the two columns were paired.
