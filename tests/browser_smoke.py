"""Exercise the built catalogue in Chromium; run after scripts/build.py."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import faulthandler
import json
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
from archive_shelf_browser import check_archive_shelf
from community_browser import check_community
from print_browser import check_print
from webring_browser import check_webring
from indie_browser import check_indie
from beacon_storage_browser import check_beacon_storage
from beacon_viewer_browser import check_beacon_viewer
from garden_browser import check_garden
from postcards_browser import check_postcards
from buttons_browser import check_buttons
from bank_comparison_browser import check_bank_comparison
from modes_browser import check_modes
from retro_browser import check_retro
from outage_browser import check_outage
from admin_vps_browser import check_vps
from catalogue_api_browser import check_catalogue_api
from facts_browser import check_facts
from curiosity_browser import check_curiosity
from exchanges_browser import check_exchanges
from shelves_browser import check_shelves
from site_feed_browser import check_feed
from factbar_browser import check_factbar
from discovery_browser import check_discovery
from community_directory_browser import check_community_directory
from personal_browser import check_personal
from detours_browser import check_detours
from postcards_maker_browser import check_fact_postcards
from result_picker_browser import check_picker
from featured_browser import check_featured
from gallery_browser import check_gallery
from how_canada_browser import check_lessons
from lessons_browser import check as check_project_notebook
from interactive_canada_browser import check_interactive_canada
from christmas_browser import check_christmas
from christmas_tags_browser import check_christmas_tags
from bill_votes_browser import check_bill_votes
from network_replies_browser import check_network_replies
from copies_browser import check_copies
from orion_browser import check_orion
from oil_browser import check_oil
from fresh_visuals_browser import check_fresh_visuals, check_new_explorers, check_all_visuals
from sampler_browser import check_sampler
from tail_browser import check_tail
from record_browser import check_records_in_motion
from downpour_browser import check_downpour
from home_preview_browser import check_home_preview
from home_search_browser import check_home_search
from v2_opening_browser import check_v2_opening
from v2_picks_browser import check_v2_picks
from home_exhibits_browser import check_new_home_exhibits
from holidays_browser import check_holidays
from snow_names_browser import check_snow_names
from wrecks_browser import check_wrecks
from windows_browser import check_windows
from sunset_browser import check_sunset
from disks_browser import check_disks
from home_selected_browser import check_selected_exhibits
from home_source_browser import check_home_sources
from quick_lookups_browser import check_quick_lookups
from report_browser import check_report
from records_browser import check_records
from owner_browser import check_owner_session
from drawer_browser import check_drawer
from search_console_browser import check_search_console
from tool_commitments_browser import check_tool_commitments, check_page_views, check_missing_pages
from packet_detour_starlink_browser import check_starlink
from protocol_captures_browser import check_protocols
from rack_recipes_browser import check_rack_recipes
from admin_edge_browser import check_edge
from search_crawl_browser import check_search_crawl
from admin_behaviour_browser import check_behaviour
from admin_patterns_browser import check_patterns
from admin_outcomes_browser import check_outcomes
from admin_verification_browser import check_verification, check_api_keys, check_inventory

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_CONNECT(self):
        # This loopback server never forwards traffic to the public internet.
        self.send_error(403)


def main():
    # Leave a useful stack in CI if a browser operation stops making progress.
    faulthandler.dump_traceback_later(300, repeat=True)
    tools = json.loads((ROOT / "data/tools.json").read_text())
    entries = len(tools) + sum("install_url" in tool for tool in tools)
    browser_count = sum(tool["access"] == "browser" for tool in tools)
    install_count = sum(tool["access"] == "install" or "install_url" in tool for tool in tools)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            # Local catalogue checks open many homepages. Their unmocked poll
            # reads would hit the live VPS and fall back to a rejected Worker
            # call per page. Keep all contexts local, including popup windows.
            # Playwright fixtures still intercept the specific API contracts.
            browser = p.chromium.launch(proxy={"server": url, "bypass": "127.0.0.1,localhost"})
            from finder_canada_browser import check as check_canadian_examples
            check_canadian_examples(browser, ROOT / "dist")
            check_project_notebook(browser, ROOT / "dist")
            plain = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 780})
            plain.goto(url + "/rackrecipes/")
            plain.wait_for_url(url + "/rack-recipes/")
            assert plain.locator('link[rel=canonical]').get_attribute("href") == "https://coolcode.ca/rack-recipes/"
            coast = "/topics/canadian-coasts-and-water/"
            plain.goto(url + coast)
            assert plain.locator('a[href="/lightkeeper/records/nl-353-d-91/"]').count() == 1
            assert plain.evaluate("document.documentElement.scrollWidth <= innerWidth")
            routes = (ROOT / "dist/sitemap-pages.xml").read_text()
            assert coast in routes and "/rack-recipes/" in routes and "/rackrecipes/" not in routes
            assert "/updates/" in routes
            plain.goto(url + "/updates/#atipdecisions")
            assert plain.locator("#dates section:not(#directory)").count() == len(tools)
            assert plain.locator('#dates #directory #doctorcompass a').get_attribute("href") == "/directory/doctorcompass/"
            assert "https://coolcode.ca/directory/doctorcompass/" in routes
            assert "Sources checked" in plain.locator("#atipdecisions").inner_text()
            assert plain.evaluate("document.documentElement.scrollWidth <= innerWidth")
            dates = browser.new_page(viewport={"width": 320, "height": 780})
            dates.goto(url + "/updates/")
            dates.fill("#find", "ATIP Decision Lens")
            assert dates.locator("#atipdecisions").is_visible()
            assert not dates.locator("#ix-ledger").is_visible()
            dates.fill("#find", "nonexistenttoolxyz")
            assert "No matches" in dates.locator("output").inner_text()
            dates.fill("#find", "")
            assert dates.locator("#ix-ledger").is_visible()
            assert dates.evaluate("document.documentElement.scrollWidth <= innerWidth")
            dates.context.close()
            plain.goto(url + "/about/#our-commitments")
            assert plain.locator("#our-commitments").is_visible()
            assert plain.locator('#games a[href="https://funapps.ca/"]').is_visible()
            assert plain.evaluate("document.documentElement.scrollWidth <= innerWidth")
            plain.context.close()
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            classic = url + "/v1/"
            assert page.goto(url + "/v1").status == 200
            assert page.url == classic
            assert page.get_by_role("link", name="Current homepage").get_attribute("href") == "/"
            assert page.locator("[data-tool]:visible").count() == entries
            assert page.locator('#tool-count').inner_text() == f'{len(tools)} tools available'
            assert page.locator('#browser-tools [data-access="install"]').count() == 0
            assert page.locator('#install [data-access="browser"]').count() == 0
            page.focus('#hero-search')
            assert page.locator('#hero-pages a[data-finder-kind=tool]').count() == 5
            page.press('#hero-search', 'ArrowDown')
            assert page.locator('#hero-pages a').first.evaluate("a => a.matches(':focus')")
            page.keyboard.press('Escape')
            assert page.locator('#hero-pages').is_hidden()
            for term, path in [
                ('vehicle fees', '/movebench/vehicle-fees.html'),
                ('Nunavut food prices', '/priceatlas/nunavut-food-price-survey/'),
                ('Kepler 1869b', '/planetpapers/records/planets/kepler-1869-b/'),
                ('wage support', '/programshelf/?goal=hire&help=wages'),
                ('DONKEY.BAS', '/lostcode/time-machine/dos/?q=donkey#files'),
                ('Atwater inspections', '/buildingreport/?city=montreal&q=Atwater#lookup'),
                ('IT-04', '/paygrid/it-04/'),
                ('Langley internet prices', '/telecompulse/?zoom=1#pricing-title'),
                ('Endeavour oxygen', '/oceanobservatory/?series=scalar_1217928&date=2026-05-01&at=2026-05-01T01%3A21%3A20.638Z#inspect'),
                ('Halifax traffic tickets', '/dispatchledger/?report=2026-H1&group=Traffic&unit=percent&measure=Tickets+issued#changes'),
                ('90 day rate forecast', '/scorecard/?view=90#results'),
                ('Copilot music', '/cloud-ledger/stories/copilot-music/'),
                ('95th percentile explained', '/ix-ledger/95th-percentile-billing/#twenty'),
                ('spam complaint reasons', '/abusepulse/#monthly'),
                ('Old Navy countdown', '/fineprintledger/cases/old-navy-gap/'),
                ('Langley auto repair shops', '/mainstreetcensus/?industry=8111&a=5915001&b=5915002#mix'),
                ('GDP revisions January', '/releasereceipt/?sector=goods&month=2026-01#estimate'),
                ('Iqaluit Toronto hosting', '/maplehosting/#left=iqaluit.ca&right=utoronto.ca'),
                ('frog habitat fines', '/enforcementledger/?edition=20261204T211314Z&q=western+chorus+frog#matches'),
                ('Fort Langley photo quiz', '/forgottenplaces/?card=fort-langley#postcards'),
                ('Canada Post hearings', '/committeereceipt/hearings/?q=Canada+Post'),
                ('Langley cell towers', '/spectrumatlas/?city=langley#compare'),
                ('Indonesia website blocking', '/blockedorgone/?case=archive-id&day=2025-05-26#day-story'),
                ('Halifax grass cutting', '/bidwindow/?ref=WS4737881591-Doc4800315803#matches'),
                ('Petrie Island water quality', '/beachsheet/results/compare-beaches/?region=ottawa&a=ottawa-petrie-east-bay&b=ottawa-petrie-river&year=2026&date=2026-08-11'),
                ('CANIX history', '/ix-ledger/?view=canix#canix'),
                ('CANIX Winnipeg', '/ix-ledger/?view=canix&exchange=5137#canix'),
                ('HFXIX merger', '/ix-ledger/?view=canix&exchange=906#canix'),
                ('AESO pool price', '/gridpulse/market-data/#daily-prices'),
                ('Australian health workforce', '/datadrawer/?card=australian-health-workforce'),
                ('Canadian author ISBN', '/bookgraveyard/google-books/'),
                ('DOCX MIME type', '/mimecabinet/docx-mime-type/'),
            ]:
                page.fill('#hero-search', term)
                assert page.locator('#hero-pages a').first.get_attribute('href').endswith(path)
                page.press('#hero-search', 'Enter')
                assert page.locator('#tool-pages a').first.get_attribute('href').endswith(path)
                assert page.locator('#hero-pages').is_hidden()
                page.click('#clear-tools')
                assert page.locator('#tool-pages a[data-finder-tool]').count() == 5
            storm = page.locator('[data-tool-id="stormtracks"]')
            summary = storm.locator("summary")
            assert storm.locator(".tool-source").is_visible()
            assert "storm tracks" in storm.locator(".tool-dates").inner_text()
            assert storm.locator(".tool-dates time").is_visible()
            assert not storm.locator("dl").is_visible()
            storm.screenshot(path=str(screenshots / "storm-tracks.png"))
            summary.focus()
            summary.press("Enter")
            assert storm.get_by_text("Seasons", exact=True).is_visible()
            assert storm.get_by_text("Scheduled checks", exact=True).is_visible()
            summary.press("Space")
            assert not storm.locator("dl").is_visible()
            assert not page.locator('[data-tool-id="datasetdiff"] .tool-dates').count()
            page.get_by_role('button', name='Install yourself', exact=True).click()
            assert page.locator('[data-tool]:visible').count() == install_count
            assert not page.locator('#browser-tools').is_visible()
            page.focus('#tool-search')
            assert page.locator('#tool-pages a[data-finder-kind=install]').count() == 5
            page.press('#tool-search','Escape')
            assert page.get_by_role('link', name='Offline Website Archiver', exact=True).is_visible()
            page.locator('#hero-search').fill('wordweave')
            page.locator('#hero-search').press('Enter')
            assert page.locator('#tool-search').input_value() == 'wordweave'
            assert page.locator('#tool-search').evaluate('(input) => input === document.activeElement')
            assert page.locator('[data-tool]:visible').count() == 1
            assert page.locator('[data-tool-id="wordweave"]').is_visible()
            assert page.url == classic
            page.locator('#clear-tools').click()
            assert page.locator('#hero-search').input_value() == ''
            page.get_by_role('button', name='Install yourself', exact=True).click()
            page.locator('#tool-search').fill('Waystation')
            assert page.locator('[data-tool]:visible').count() == 1
            page.locator('#clear-tools').click()
            page.get_by_role('button', name='Use in browser', exact=True).click()
            assert page.locator('[data-tool]:visible').count() == browser_count
            assert not page.locator('#install').is_visible()
            page.get_by_role('button', name='All tools', exact=True).click()
            for query, tool in [('restaurant counts', 'businessbench'), ('LL881', 'lightkeeper'),
                                ('Kepler 1869b', 'planetpapers'), ('Kepler-1869b', 'planetpapers')]:
                page.locator('#hero-search').fill(query)
                page.locator('#hero-search').press('Enter')
                assert page.locator(f'li[data-tool-id="{tool}"]').is_visible()
            for query in ('wordweave', 'Word Weave'):
                page.locator('#tool-search').fill(query)
                assert page.locator('[data-tool]:visible').count() == 1
                assert page.get_by_role('link', name='Word Finder, Text Statistics and Unicode Tools', exact=True).is_visible()
            page.locator('#clear-tools').click()
            # Search splits the hyphen. Archive Shelf has both browser and
            # install cards, while the Tucows archive matches Shareware Shelf.
            page.locator('#tool-search').fill('archive-shelf')
            visible_ids = page.locator('[data-tool]:visible').evaluate_all(
                '(cards) => cards.map(card => card.dataset.toolId)')
            assert visible_ids.count('archive-shelf') == 2
            assert visible_ids.count('sharewareshelf') == 1
            assert page.locator('#tool-count').inner_text() == f'{len(set(visible_ids))} tools found'
            page.locator('#clear-tools').click()
            page.locator("#tool-search").fill("DNS")
            assert page.get_by_role("link", name="DNS Records and Email Setup Checker", exact=True).is_visible()
            page.locator("#tool-search").fill("zzzz-no-such-tool")
            assert page.locator("#tool-empty").is_visible()
            assert page.locator("[data-tool]:visible").count() == 0
            page.locator("#clear-tools").click()
            assert page.locator("[data-tool]:visible").count() == entries
            page.locator("#theme").click()
            assert page.locator("html").get_attribute("data-theme") == "dark"
            page.locator("#theme").click()
            # The catalogue exceeds 65,000 pixels. Capture every row in order
            # without asking Chromium or image viewers to handle one huge bitmap.
            width, height = page.evaluate(
                "[document.documentElement.scrollWidth, document.documentElement.scrollHeight]"
            )
            tile_height = 6000
            for index, top in enumerate(range(0, height, tile_height), start=1):
                name = "desktop.png" if index == 1 else f"desktop-{index:03d}.png"
                page.screenshot(
                    path=str(screenshots / name), full_page=True,
                    clip={"x": 0, "y": top, "width": width, "height": min(tile_height, height - top)},
                )
            page.set_viewport_size({"width": 390, "height": 844})
            summary.click()
            assert storm.get_by_text("Seasons", exact=True).is_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            storm.screenshot(path=str(screenshots / "storm-tracks-mobile-details.png"))
            summary.click()
            page.locator("#workbench").scroll_into_view_if_needed()
            page.screenshot(path=str(screenshots / "mobile.png"))
            page.get_by_role('button', name='Install yourself', exact=True).click()
            assert page.locator('[data-tool]:visible').count() == install_count
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.locator('#install').scroll_into_view_if_needed()
            page.screenshot(path=str(screenshots / "mobile-install.png"))
            for tool in tools:
                if tool["hosting"] == "local":
                    assert page.goto(url + tool["url"]).status == 200
            # Search text must travel in the fragment, never in a request query.
            guide = browser.new_page(viewport={"width": 320, "height": 800})
            guide.route("**/langleychanges/**", lambda route: route.fulfill(content_type="text/html", body="Search"))
            for kind in ('find-permit', 'find-application'):
                guide.goto(url + '/field-notes/checking-langley-permits/')
                guide.select_option('#record-type', kind)
                guide.fill('#record-query', '204 ST & 80')
                guide.press('#record-query', 'Enter')
                guide.wait_for_url(url + '/langleychanges/#' + kind + '=204+ST+%26+80')
            guide.close()
            check_rack_recipes(page, url)
            assert page.goto(url + "/field-notes/").status == 200
            context = browser.new_context(java_script_enabled=False, reduced_motion="reduce")
            nojs = context.new_page()
            nojs.goto(classic)
            nojs.locator('.mast a[href="#install"]').click()
            assert nojs.url == classic + "#install"
            nojs.get_by_role("link", name="Current homepage").click()
            assert nojs.url == url + "/"
            nojs.goto(classic)
            assert nojs.locator("[data-tool]:visible").count() == entries
            assert nojs.locator('#browser-tools').is_visible()
            assert nojs.locator('#install').is_visible()
            nojs.locator('[data-tool-id="stormtracks"] summary').click()
            assert nojs.locator('[data-tool-id="stormtracks"] dl').is_visible()
            nojs.get_by_role("link", name="Explore visual data tools").click()
            # Wait for the entire static gallery before enumerating all links.
            nojs.wait_for_load_state("domcontentloaded")
            gallery = nojs.locator(".instruments a.instrument")
            registered = {tool["url"] + case["path"] for tool in tools for case in tool.get("use_cases", [])}
            registered.update(tool["url"] for tool in tools if tool["access"] == "browser")
            # A gallery card can lead to a directory feature with its own counter.
            for feature in json.loads((ROOT / "data/unlisted-tools.json").read_text()):
                if feature.get("parent") != "directory":
                    continue
                route = "/directory/" + feature["id"] + "/"
                assert (ROOT / "dist" / route.strip("/") / "index.html").is_file()
                assert "https://coolcode.ca" + route in routes
                registered.add(route)
            for lesson in (ROOT / "topics/how-canada-works").glob("*/index.html"):
                path = lesson.relative_to(ROOT)
                assert (ROOT / "dist" / path).is_file()
                registered.add("/" + path.parent.as_posix() + "/")
            for guide in (ROOT / "connections").glob("*/info.json"):
                assert (ROOT / "dist/connections" / guide.parent.name / "index.html").is_file()
                registered.add("/connections/" + guide.parent.name + "/")
            examples = json.loads((ROOT / "data/visual-gallery.json").read_text())["cards"]
            hrefs = gallery.evaluate_all("links => links.map(link => link.getAttribute('href'))")
            assert set(hrefs) == {r["href"] for r in examples}
            presets = {"/recallradar/?issuer=CFIA#charts", "/masspeaks/?view=psi",
                       "/gridpulse/?series=nt&source=supply&metric=0", "/paygrid/ranges/?date=2025-06-20&target=100000&q=customs#bands",
                       "/metermath/?city=halifax#across", "/trawldeck/?year=2023&taxon=2550#explore",
                       "/lostcode/time-machine/apollo/#compare",
                       "/backbonecompare/?a=5645&b=11260&show=exchanges&record=906#explore"}
            assert presets <= set(hrefs)
            jump_ids = [link.get_attribute("href")[1:] for link in nojs.locator(".gallery-jumps a").all()]
            section_ids = [section.get_attribute("aria-labelledby") for section in nojs.locator(".gallery-group").all()]
            assert len(set(section_ids)) == len(section_ids)
            assert jump_ids == section_ids
            for href in hrefs:
                assert href.split("#", 1)[0].split("?", 1)[0] in registered, href
            # With scripting disabled Chromium loads gallery images eagerly.
            # Decode every thumbnail without scrolling through hundreds of cards.
            print(f"Checking {len(hrefs)} gallery previews", flush=True)
            gallery.evaluate_all("""async links => {
                for (const link of links) {
                    const images = link.querySelectorAll('img');
                    if (images.length !== 1) throw Error(link.href);
                    const image = images[0];
                    let timer;
                    try {
                        await Promise.race([image.decode(), new Promise((_, reject) => {
                            timer = setTimeout(() => reject(Error(image.src)), 15000);
                        })]);
                    } finally {
                        clearTimeout(timer);
                    }
                    if (image.naturalWidth !== 720 || image.naturalHeight !== 450)
                        throw Error(image.src);
                }
            }""")
            nojs.set_viewport_size({"width": 360, "height": 780})
            assert nojs.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            nojs.goto(url + "/archive-shelf/")
            assert nojs.locator("#issues").is_visible()
            issues = nojs.locator(".issue-list li")
            assert issues.count() > 0
            assert all(issue.locator("a").count() == 2 for issue in issues.all())
            context.close()
            for check in (
                check_featured, check_gallery, check_lessons, check_interactive_canada,
                check_christmas, check_christmas_tags, check_bill_votes,
                check_network_replies, check_copies, check_orion, check_oil,
            ):
                print(f"Starting {check.__name__}", flush=True)
                check(browser, url)
            print("Starting check_home_preview", flush=True)
            check_home_preview(browser, url)
            check_home_search(browser)
            check_fresh_visuals(browser, url)
            check_new_explorers(browser, url)
            check_all_visuals(browser, url)
            check_sampler(browser, url)
            check_tail(browser, url)
            check_records_in_motion(browser, url)
            check_downpour(browser, url)
            check_v2_opening(browser, url)
            check_v2_picks(browser, url)
            check_personal(browser, url)
            check_discovery(browser, url)
            check_community_directory(browser, url)
            check_factbar(browser, url)
            check_shelves(browser, url)
            check_feed(browser, url)
            check_detours(browser, url)
            check_fact_postcards(browser, url)
            print("Starting check_community", flush=True)
            check_community(browser, url)
            if (ROOT / "dist/webring/index.html").exists():
                check_webring(browser, url)
            check_indie(browser, url)
            check_beacon_storage(browser, url)
            check_beacon_viewer(browser, url)
            check_garden(browser, url)
            check_postcards(browser, url)
            check_buttons(browser, url)
            check_bank_comparison(browser, url)
            check_modes(browser, url)
            check_retro(browser, url)
            check_outage(browser)
            check_vps(browser)
            check_catalogue_api(browser, url)
            check_print(browser, url)
            check_new_home_exhibits(browser, url)
            check_selected_exhibits(browser, url)
            check_holidays(browser, url)
            check_snow_names(browser, url)
            check_wrecks(browser, url)
            check_windows(browser, url)
            check_sunset(browser, url)
            check_disks(browser, url)
            check_home_sources(browser, url)
            check_quick_lookups(browser, url)
            print("Starting check_outcomes", flush=True)
            check_outcomes(browser, url, screenshots)
            check_verification(browser, url, screenshots)
            check_api_keys(browser, url)
            check_inventory(browser, url)
            check_edge(browser)
            check_search_crawl(browser)
            check_behaviour(browser)
            check_patterns(browser)
            check_records(browser, url)
            check_report(browser, url)
            check_owner_session(browser)
            check_drawer(browser)
            check_search_console(browser)
            check_picker(browser, url)
            check_tool_commitments(browser, ROOT / "dist")
            check_page_views(browser, ROOT / "dist")
            check_missing_pages(browser, ROOT / "dist")
            check_starlink(browser, url)
            check_protocols(browser,url)
            check_archive_shelf(browser,url,screenshots)
            print("Starting check_facts", flush=True)
            check_facts(browser, url)
            check_curiosity(browser, url)
            quiz = browser.new_page(viewport={"width":320,"height":800})
            quiz.goto(url + "/connections/company-costs/")
            assert quiz.locator("#cost-quiz article").count() == 38
            quiz.locator("#landing button").nth(1).click()
            assert "1 correct" in quiz.inner_text("#score")
            assert quiz.locator("#landing details").evaluate("el=>el.open")
            quiz.locator("#landing button").first.dispatch_event("click")
            assert "1 of 38" in quiz.inner_text("#score")
            assert quiz.evaluate("document.documentElement.scrollWidth<=innerWidth")
            quiz.select_option("#question-list","drone")
            assert quiz.url.endswith("#drone")
            quiz.locator("#drone .choices button").first.click()
            assert "1 correct out of 2" in quiz.inner_text("#drone [role=status]")
            quiz.locator("#drone button",has_text="Try another").click()
            assert quiz.url.split("#")[-1] not in ("drone","landing")
            quiz.fill("#question-search","Chebucto")
            assert quiz.locator("#cost-quiz article:visible").count()==1
            assert quiz.locator("#question-list option").count()==2
            quiz.locator("#cost-quiz").get_by_role("button",name="Surprise me").click()
            assert quiz.url.endswith("#dialup")
            quiz.fill("#question-search","nothing-matches-this")
            assert quiz.locator("#question-list").is_disabled()
            quiz.fill("#question-search","")
            assert "1 correct" in quiz.inner_text("#score")
            quiz.close()
            print("Starting check_exchanges", flush=True)
            check_exchanges(browser, url)
            assert not errors, errors
            browser.close()
        print("Browser checks passed: search, clear, theme, mobile, local pages and no-JS catalogue")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
