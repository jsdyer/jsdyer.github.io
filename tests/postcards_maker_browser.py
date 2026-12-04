"""Check the unlisted illustrated card, its source trail and private note."""
import struct
from urllib.parse import urljoin


def check_fact_postcards(browser, base):
    page = browser.new_page(viewport=dict(width=320, height=780))
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url))
    try:
        page.add_init_script("""navigator.canShare=()=>!location.search.includes("scene=");
            navigator.share=async p=>{window.sent=p;document.body.dataset.shared="yes"};
            Object.defineProperty(navigator,'clipboard',{value:{
                writeText:async t=>{window.copied=t},
                write:async items=>{window.image=await items[0].getType('image/png');document.body.dataset.copied='yes'}
            }});""")
        page.goto(base + "/v2/fact-postcards/?mode=classic")
        assert "noindex" in page.get_attribute('meta[name=robots]', 'content')
        page.wait_for_selector('#pc-save')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        first = page.get_attribute('#pc-proof', 'href')
        page.click('#pc-random')
        assert page.get_attribute('#pc-proof', 'href') != first
        page.select_option('#pc-topic', label='Halifax lakes')
        page.select_option('#pc-fact', 'lakes-chocolate-august')
        page.check('#pc-scene input[value=north]')
        page.fill('#pc-note', 'Private souvenir')
        proof = page.get_attribute('#pc-proof', 'href')
        assert proof == '/facts/lakes/#lakes-chocolate-august'
        assert '/lakeprofiles/' in page.get_attribute('#pc-record', 'href')
        assert 'LakeWatchers' in page.get_attribute('#pc-source', 'href')
        label = page.get_attribute('#pc-card', 'aria-label')
        assert all(word in label for word in ['Private souvenir', 'Aurora', proof, '11.6'])
        with page.expect_download() as saved:
            page.click('#pc-save')
        data = saved.value.path().read_bytes()
        assert data.startswith(b'\x89PNG') and struct.unpack('>II', data[16:24]) == (1800, 1200)
        blank = urljoin(page.url, page.get_attribute('#pc-blank', 'href'))
        assert 'Private' not in blank and not any('Private' in url for url in requests)
        for channel in ("email", "whatsapp", "facebook", "bluesky", "x"):
            link = page.get_attribute("#pc-" + channel, "href")
            assert "lakes-chocolate-august" in link and "north" in link and "Private" not in link
        page.click("#pc-message")
        assert page.evaluate("copied.includes('11.6') && !copied.includes('Private')")
        page.click("#pc-share")
        page.wait_for_selector("body[data-shared]")
        assert page.evaluate("sent.files[0].size") > 1000
        assert page.evaluate("sent.files[0].type") == "image/png"
        if page.is_visible("#pc-image"):
            page.click("#pc-image")
            page.wait_for_selector("body[data-copied]")
            assert page.evaluate("image.size") > 1000
        page.goto(blank)
        page.click("#pc-share")
        assert page.evaluate("sent.url") == blank
        assert page.evaluate("sent.text.includes('11.6') && !sent.files")
        page.evaluate("() => {navigator.clipboard.writeText=async()=>{throw Error('denied')}}")
        page.click("#pc-link")
        assert page.input_value("#pc-manual") == blank
        assert page.get_attribute('#pc-proof', 'href') == proof
        assert page.is_checked('#pc-scene input[value=north]')
        assert page.input_value('#pc-note') == ''
        page.emulate_media(media='print')
        assert page.is_visible('#pc-card') and page.is_hidden('.pc-controls')
        assert not errors, errors
    finally:
        page.close()
