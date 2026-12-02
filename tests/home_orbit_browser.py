"""Check the positions actually drawn in the unlisted orbit clock's SVG."""
from math import atan2, dist, isclose, sqrt


def scrub(page, fraction):
    page.locator("#dd-clock").evaluate(
        """(slider, fraction) => {
            slider.value = fraction * slider.max;
            slider.dispatchEvent(new Event('input', {bubbles:true}));
        }""", fraction)


def figure(page, body):
    """Return the rendered marker and host in units of the track's semi-major axis."""
    return page.evaluate("""body => {
        const svg = document.querySelector('#dd-sky');
        const track = svg.querySelector('#dd-' + body + '-track');
        const marker = svg.querySelector('#dd-' + body + '-mark');
        const star = svg.querySelector(body === 'earth' ? '#dd-sun-focus' : '#dd-star-focus');
        const length = name => track[name].baseVal.value;
        const a = length('rx'), b = length('ry');
        const centre = new DOMPoint(length('cx'), length('cy')).matrixTransform(track.getScreenCTM());
        const origin = node => new DOMPoint().matrixTransform(node.getScreenCTM());
        const pixelsPerAxis = track.getBoundingClientRect().width / 2;
        const relative = (p, q) => [(p.x - q.x) / pixelsPerAxis, (q.y - p.y) / pixelsPerAxis];
        return {marker:relative(origin(marker), origin(star)),
                focus:relative(origin(star), centre),
                axes:[b / a, track.getBoundingClientRect().height / (2 * pixelsPerAxis)]};
    }""", body)


def check_home_orbit(browser, base):
    for width, motion in [(1440, "no-preference"), (320, "reduce")]:
        context = browser.new_context(viewport={"width": width, "height": 850}, reduced_motion=motion)
        try:
            page = context.new_page()
            page.goto(base + "/v2/orbit/")
            assert page.locator("#dd-sky").is_visible()
            planet = page.locator("#dd-planet")
            slider = page.locator("#dd-clock")
            assert page.get_by_role("button", name="Play orbit clock").is_visible()

            # These three adopted period records supply no measured eccentricity.
            for slug in ("kepler-1869-b", "trappist-1-e", "kepler-452-b"):
                planet.select_option(slug)
                assert "shown as a circle" in page.locator("#dd-orbit-model").inner_text()
                for fraction, point in [(0, (1, 0)), (.25, (0, 1)), (.5, (-1, 0)),
                                        (.75, (0, -1)), (1, (1, 0))]:
                    scrub(page, fraction)
                    shape = figure(page, "planet")
                    assert dist(shape["focus"], (0, 0)) < 1e-5, (slug, shape)
                    assert dist(shape["marker"], point) < 1e-5, (slug, fraction, shape)
                    assert all(isclose(ratio, 1, abs_tol=1e-5) for ratio in shape["axes"])

            # Quarter-period position for HD 181433 c (e=.2402) from Kepler's equation.
            planet.select_option("hd-181433-c")
            assert ".2402" in page.locator("#dd-orbit-model").inner_text()
            for fraction, point in [(0, (.7598, 0)), (.25, (-.471751293, .944341776)),
                                    (.5, (-1.2402, 0)), (1, (.7598, 0))]:
                scrub(page, fraction)
                shape = figure(page, "planet")
                assert dist(shape["focus"], (.2402, 0)) < 1e-5, shape
                assert dist(shape["marker"], point) < 1e-5, (fraction, shape)
                assert all(isclose(ratio, sqrt(1 - .2402 ** 2), abs_tol=1e-5)
                           for ratio in shape["axes"])
            assert page.locator("#dd-turns").inner_text() == "1"
            assert slider.get_attribute("aria-valuetext").replace(",", "") == "1018.5 Earth days"
            assert float(page.locator("#dd-earth-turns").inner_text()) == round(1018.5 / 365.25, 3)

            # Earth takes the same amount of simulated time as the selected planet.
            planet.select_option("kepler-1869-b")
            page.locator("#dd-orbit-span").select_option("earth")
            slider.press("End")
            assert page.locator("#dd-earth-turns").inner_text() == "1"
            assert float(page.locator("#dd-turns").inner_text()) == round(365.25 / 8.167360306, 3)
            earth = figure(page, "earth")
            assert dist(earth["focus"], (.0167, 0)) < 1e-5
            assert dist(earth["marker"], (.9833, 0)) < 1e-5
            assert page.get_by_role("button", name="Replay orbit clock").is_visible()
            slider.press("Home")
            assert page.locator("#dd-elapsed").inner_text() == "0"

            # Watch motion, measure the change in angle, then pause, resume and replay.
            page.locator("#dd-orbit-span").select_option("planet")
            page.clock.install()
            page.get_by_role("button", name="Play orbit clock").click()
            page.clock.run_for(400)
            x, y = figure(page, "planet")["marker"]
            angle = atan2(y, x)
            expected = .4 * 2 * 3.14159265 / (16 if motion == "reduce" else 8)
            assert expected * .75 < angle < expected * 1.3, (motion, angle)
            page.get_by_role("button", name="Pause orbit clock").click()
            frozen = figure(page, "planet")["marker"]
            page.clock.run_for(250)
            assert figure(page, "planet")["marker"] == frozen
            scrub(page, .99)
            page.get_by_role("button", name="Play orbit clock").click()
            page.clock.run_for(400)
            assert page.get_by_role("button", name="Replay orbit clock").is_visible()
            assert dist(figure(page, "planet")["marker"], (1, 0)) < 1e-5
            page.get_by_role("button", name="Replay orbit clock").click()
            page.clock.run_for(250)
            assert 0 < float(page.locator("#dd-elapsed").inner_text()) < 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        finally:
            context.close()
