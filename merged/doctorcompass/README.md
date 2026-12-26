# Doctor Compass

By Jeffrey Dyer · [Open Doctor Compass](https://coolcode.ca/directory/doctorcompass/)

Choose a province or territory to find the official route to primary care. Check a physician separately with the regulator that covers the practice.

<!-- coolcode:guide -->
Compare BC and Nova Scotia. Open the matching service for each, then switch to verification to find the physician register or licensing contact. Availability must be confirmed with the practice.
<!-- /coolcode:guide -->

## Coverage and privacy

Reviewed provincial and territorial links open official care services and professional registers. The page links to original publishers and explains the limitations beside the results. Data entered in the controls is handled in the browser. Only non-sensitive, shareable selections use URL fragments. Following an external link contacts its publisher. The standard CoolCode aggregate counter receives the tool ID.

## Expand or customize

Edit web/config.json to add or correct a jurisdiction. Use a unique code, a care route and a separate registration route. URLs omit the https prefix. Confirm the destination, eligibility wording and review date. No practitioner records, appointment availability or patient details are imported.

## Check and publish

Use Python 3.12 and Node 24. From `merged/doctorcompass`, run the following commands. The original [source revision](https://github.com/jsdyer/doctorcompass/tree/78117cd26feb9b21bd129e5831ddd627dc3250aa) remains available in the archive.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```

Preview at http://localhost:8000/. The build uses the checked-in edition offline. The main site builds this feature from these files and publishes it with the Community Directory. Test the main site before publishing. A failed check leaves the previous deployment available.

This is a reviewed reference edition. Update the sources and review dates in a commit when coverage changes. There is no scheduled scraper.
