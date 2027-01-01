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
