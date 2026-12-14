"""Verify the actual Rack Recipes download and browser import."""
from pathlib import Path
from tempfile import TemporaryDirectory


def check_rack_recipes(page, url):
    page.goto(url + "/rack-recipes/")
    page.locator("#bench").wait_for()
    assert page.locator("#services input").count() == 12
    page.locator("#navidrome").check()
    page.locator("#ntfy").check()
    assert "./media/music:/music:ro" in page.locator("#preview").text_content()
    assert 'command: ["serve"]' in page.locator("#preview").text_content()
    page.locator("#linkding").check()
    page.locator("#freshrss-port").fill("9090")
    assert page.locator("#download").is_disabled()
    assert page.locator("#share").is_hidden()
    assert "both use host port 9090" in page.locator("#config-error").inner_text()
    suggestion = page.locator("#linkding-port-help")
    assert "http://127.0.0.1:9091" in suggestion.inner_text()
    suggestion.locator("button").press("Enter")
    assert page.locator("#linkding-port").input_value() == "9091"
    assert page.locator("#download").is_enabled()
    suggestion.locator("button").click()
    assert page.locator("#download").is_disabled()
    suggestion.locator("button").click()
    page.locator("#freshrss-port").fill("8181")
    page.select_option("#freshrss-storage", "folder")
    page.select_option("#ram", "128")
    assert "127.0.0.1:8181" in page.locator("#startup").inner_text()
    with TemporaryDirectory() as temp:
        with page.expect_download() as pending:
            page.locator("#download").click()
        download = pending.value
        assert download.suggested_filename == "compose.yaml"
        path = Path(temp) / download.suggested_filename
        download.save_as(path)
        yaml = path.read_text()
        assert yaml == page.locator("#preview").text_content()
        assert '"127.0.0.1:8181:80"' in yaml
        assert "./data/freshrss/feeds:/var/www/FreshRSS/data" in yaml
        assert "bookmarks: {}" in yaml and "feeds: {}" not in yaml
        with page.expect_popup() as opened:
            page.locator("#share").click()
        shared = opened.value
        shared.get_by_text("Opened a shared plan.", exact=False).wait_for()
        assert shared.locator("#preview").text_content() == yaml
        shared.goto(url + "/rack-recipes/#plan=%7B%7D")
        shared.get_by_text("Could not open this shared plan.", exact=False).wait_for()
        assert shared.locator("#preview").text_content() == yaml
        shared.close()
        page.reload()
        page.locator("#recipe-file").set_input_files(path)
        page.get_by_text("Opened the saved Rack Recipes settings.").wait_for()
        assert page.locator("#preview").text_content() == yaml
        assert page.locator("#ram").input_value() == "128"
        assert page.locator("#freshrss-storage").input_value() == "folder"
        assert page.locator("#linkding").is_checked()
        assert page.locator("#linkding-port").input_value() == "9091"
        assert page.locator("#linkding-port-help").is_hidden()
        path.write_text(yaml + "\n# hand edit\n")
        page.locator("#recipe-file").set_input_files(path)
        page.get_by_text("This file differs", exact=False).wait_for()
        assert page.locator("#preview").text_content() == yaml
        path.write_text("services: {}")
        page.locator("#recipe-file").set_input_files(path)
        page.get_by_text("Choose a Compose file exported by Rack Recipes.").wait_for()
        assert page.locator("#preview").text_content() == yaml

    page.goto(url + "/rack-recipes/?setup=media")
    assert page.locator("#navidrome").is_checked() and page.locator("#audiobookshelf").is_checked()
    assert page.locator("#apps-memory").inner_text() == "896 MiB"
    assert page.locator(".memory-row").count() == 2
    page.select_option("#ram", "1")
    assert "896 MiB" in page.locator("#export-warning").inner_text()
    page.get_by_role("button", name="Monitoring", exact=True).click()
    assert page.locator("#example-note a").get_attribute("href") == "?setup=monitoring"
    assert page.locator("#ntfy").is_checked() and not page.locator("#navidrome").is_checked()
    page.select_option("#ram", "4")
    assert page.locator("#export-warning").is_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
