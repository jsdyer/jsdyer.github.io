# Editing Site News and RSS

The [public, searchable news archive](https://coolcode.ca/news/) and its three latest homepage
headlines are built from two sources.

* Add product announcements to [data/preview-news.json](../data/preview-news.json).
  Give each release a short unique lowercase ID using letters, digits and hyphens,
  the actual publication timestamp with a UTC offset, a headline, a plain-text
  summary and a site path beginning with one slash. Use the public destination
  readers should open. Keep the ID and timestamp when correcting a typo. Two
  announcements can point to the same tool if each has its own ID.
* Use the optional `series` field to group a small set of related releases.
  The archive links the group to The Feed, which can filter by series and month.
  RSS adds a second category. Keep each item's link pointed at the working
  example. The group creates no extra posts. The December 18 series use the
  completion times of the individual Pages deployments in Halifax time.
* Continue publishing new guides in [the existing Field Notes feed](../field-notes/feed.xml).
  The next site build picks them up automatically with their original dates,
  links and identifiers. There is no extra scheduler or database.

The initial announcements use the timestamps of the catalogue changes
10ca520, 3df53ac, 42424e3, 22b770c and 09e6850. Regenerating the site preserves
those dates. Routine dataset checks never create announcements.

| Subscription | URL |
| --- | --- |
| Everything | <https://coolcode.ca/news/feed.xml> |
| Product announcements | <https://coolcode.ca/news/releases.xml> |
| Field Notes | <https://coolcode.ca/field-notes/feed.xml> |

Run `python3 -m unittest discover -s tests -p test_news_preview.py`, then
`python3 scripts/build.py` and `python3 -m http.server 8000 --directory dist`.
Open `/news/` locally. Check the latest dates, destinations and both generated
XML files under `dist/news/`. Subscription links use the live domain so a
reader can fetch them from another device.

Publish source changes through the regular catalogue Pages workflow. The archive is in the sitemap and site finder. Share /news/ and its feed addresses. The build also serves the feeds at the original subscription URLs. The original homepage at /v1/ also picks up the two most recent Field Notes automatically.
If the page moves, preserve both subscription URLs or redirect them to the
new feeds, and keep item identifiers stable.
