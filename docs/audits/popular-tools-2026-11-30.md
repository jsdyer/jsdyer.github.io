# Search discovery review for 32 popular CoolCode tools

November 30, 2026. The opens are the owner’s pageview counts used to order the review. All 32 public tool roots returned HTTP 200 with one title, description, H1 and self-referencing canonical. The fetched HTML had no indexing restriction. All 25 previously registered examples resolved to their exact canonical URLs. The 17 existing project sitemaps passed the sampled canonical checks after the audit learned to accept a project’s own homepage.

| Tool | Opens | Result discovery and action |
| --- | ---: | --- |
| Business Bench | 62 | Existing industry benchmark directory and registration-fee example. |
| Care Compass | 23 | Existing child-care records by jurisdiction and community. |
| Old News Oddities | 23 | Existing mystery-airship, perpetual-motion and sea-serpent examples. |
| Planet Papers | 19 | Existing planet measurement and literature profiles. |
| Canadian Grocery Price Comparison | 17 | Existing dated price history by product and province. |
| Domain Market Almanac | 17 | Existing reported domain sales histories by extension. |
| Harbour Now | 15 | The public collector health check reported a connected, fresh AIS feed. The search title describes the live Halifax and Vancouver map. |
| Canada Pulse | 14 | Added Canada’s latest saved daily Wikipedia ranking and December 6 and July 1 pageview comparisons. |
| IRCC Processing Time History | 12 | Existing permit and visa estimate histories and worked examples. |
| Tuition Trail | 11 | Existing tuition results by province and subject. |
| Feed Harbour | 10 | Existing Canadian independent-site directory. The reader also handles visitor-chosen feeds. |
| Camp Calendar | 8 | Existing Nova Scotia provincial park booking histories. |
| Halifax Next | 8 | Existing static ferry departure pages for Alderney, Halifax and Woodside. |
| Podcast Route | 8 | Descriptive podcast search title. Results come from a visitor’s live search and the listening queue is local. |
| Inspection Trail | 7 | Existing Toronto food inspection street guides. Reviewed the project sitemap’s inclusion of its own homepage. |
| Plane Here | 7 | Descriptive nearby-aircraft title. Positions depend on the viewing location and live observations. |
| Strange Skies Canada | 7 | Added dated CADORS counts and report IDs for Iqaluit, Vancouver laser interference and the combined unusual-observation label. |
| Canadian Internet Outage Check | 6 | Existing examples for five Canadian providers with dated observations. |
| Distro Pilot | 6 | Added two Linux server package and support comparisons from its verified capture. |
| Forgotten Places | 6 | Existing memorial and plaque directory and Halifax example. Reviewed the project sitemap’s inclusion of its own homepage. |
| Halifax Time Lens | 6 | Existing aerial comparisons and worked viewpoints. Linked the Narrows comparison from the new Halifax Field Note. |
| Lightkeeper | 6 | Existing Canadian light and signal profiles. |
| ATIP Metrics | 5 | Added annual IRCC, CBSA and RCMP request workloads, with separate Access to Information Act and Privacy Act tables. |
| ATIP Records Explorer | 5 | Existing institution publication histories. Linked the separate workload series from the federal access topic and Field Note. |
| Backbone Compare | 5 | Added dated TELUS–Bell and Eastlink–Bell Aliant comparisons using the same overlap calculation as the app. |
| Border Pulse | 5 | Existing border office profiles and Peace Bridge example. Reviewed the project sitemap’s inclusion of its own homepage. |
| Canada Post Shipping Calculator & Parcel Tracker | 5 | Existing tracking guide and descriptive title. Quotes depend on current parcel inputs and shipment details stay with the visitor. |
| Channel Queue | 5 | Descriptive YouTube playlist and timestamp-note title. Queue contents come from each visitor’s selections. |
| Collision Ledger | 5 | Existing provincial road casualty profiles. |
| Corporate Ghosts | 5 | Added a Nova Scotia housing co-operative directory and registered the provincial lookup’s canonical page. |
| Fire Footprints | 5 | Existing community wildfire history pages. |
| Headline Vault | 5 | Existing worked newspaper archive searches. |

## Publication

- Five project builds generate 18 canonical HTML URLs, including the five collection directories. The pages use the same archives and source editions as their explorers. The hub links the project sitemaps in its sitemap index.
- The hub pages sitemap includes both Corporate Ghosts pages and the new Field Note. That note compares the Halifax Explosion centenary’s Wikipedia pageviews with its preceding week and links to Nova Scotia Archives and Halifax Time Lens.
- The sitemap audit accepts a project’s own canonical homepage alongside its collection URLs. It still requires the collection directory and a result within a declared scope. The issue affected the audit of Border Pulse, Forgotten Places and Inspection Trail.

Audit the public roots with `python3 scripts/audit_search.py` and its repeatable `--tool` argument. The project result audit in `scripts/audit_links.py` checks the XML and samples live canonical pages across the declared scopes. Google Search Console tracks indexing and search traffic separately.
