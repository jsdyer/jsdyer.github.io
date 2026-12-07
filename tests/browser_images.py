"""Shared image assertions for the Playwright catalogue checks."""


def check_image(image):
    # A lazy image outside Chromium's fetch window can leave decode() pending
    # forever. Bring the real card into view and bound the promise in the page.
    image.scroll_into_view_if_needed(timeout=15000)
    image.evaluate("""async img => {
        const src = img.currentSrc || img.src;
        let timer;
        try {
            await Promise.race([
                img.decode(),
                new Promise((_, reject) => {
                    timer = setTimeout(() => reject(Error('Timed out decoding ' + src)), 15000);
                })
            ]);
            if (!img.complete || !img.naturalWidth || !img.naturalHeight)
                throw Error('Empty image ' + src);
        } catch (error) {
            throw Error(location.pathname + ' image ' + src + ': ' + error.message);
        } finally {
            clearTimeout(timer);
        }
    }""")
