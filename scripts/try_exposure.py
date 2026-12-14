"""A darkroom for Nightfinder's saved Langley ISS trajectory."""
from html import escape
import json
from pathlib import Path
from random import Random


def sky():
    """Decorative stars. The white trail is the only layer derived from orbit data."""
    rng = Random(903)
    stars = []
    for i in range(610):
        x, y = rng.randrange(900), rng.randrange(600)
        r = .4 + 1.65 * rng.random() ** 4
        stars.append(f'<circle cx="{x}" cy="{y}" r="{r:.1f}" opacity="{rng.uniform(.38,1):.2f}"/>')
    return f"""<defs>
      <linearGradient id="xp-night" x1=".1" y1="0" x2=".9" y2="1">
        <stop stop-color="#0a152f"/><stop offset=".5" stop-color="#18254b"/><stop offset="1" stop-color="#594477"/>
      </linearGradient>
      <radialGradient id="xp-mist"><stop stop-color="#42bfc4" stop-opacity=".55"/>
        <stop offset="1" stop-color="#42bfc4" stop-opacity="0"/></radialGradient>
      <filter id="xp-glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="7"/></filter>
      <path id="xp-star" d="M0-14 1.5-2 11 0 1.5 2 0 14-1.5 2-11 0-1.5-2Z"/>
      </defs>
      <rect width="900" height="600" fill="url(#xp-night)"/>
      <ellipse cx="365" cy="350" rx="840" ry="219" fill="url(#xp-mist)" transform="rotate(-30 365 350)"/>
      <g id="xp-stars" fill="#fff8e3">{''.join(stars)}
        <use href="#xp-star" x="210" y="166"/><use href="#xp-star" x="583" y="324"/>
        <use href="#xp-star" x="703" y="502"/><use href="#xp-star" x="393" y="433"/>
        <use href="#xp-star" x="362" y="228"/><use href="#xp-star" x="479" y="291"/>
        <use href="#xp-star" x="426" y="338"/>
      </g>"""


def render(root: Path):
    d = json.loads((root / "facts/experiences/exposure.json").read_text())
    source = f"https://github.com/jsdyer/nightfinder/blob/{d['revision']}/web/"
    centre = len(d["samples"]) // 2
    span = round(5 / d["step"])
    points = [(450 + 25 * 85 * x, 300 - 25 * 85 * y)
              for x, y in d["samples"][centre-span:centre+span+1]]
    trail = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    height = int((points[-1][1] - points[0][1]) * 10 / 6) / 10
    lenses = [50, 85, 135, 200, 300, 500]
    buttons = "".join(f'<button type="button" aria-pressed="{str(n == 85).lower()}" data-mm="{n}">{n}</button>' for n in lenses)
    encoded = json.dumps(d, separators=(",", ":")).replace("<", r"\u003c")
    return f'''<section class="xp" aria-labelledby="xp-heading">
    <script type="application/json" id="xp-orbit">{encoded}</script>
    <header><span>Langley, B.C. · 17 Dec 2026 · Simulation</span>
      <h2 id="xp-heading">A streak with room to spare</h2>
      <p>Make the trail cover at least <b>80% of the picture’s height</b> without touching an edge. Can you do it with all six lenses?</p></header>
    <div class="xp-camera" id="xp-camera">
      <div>
        <figure>
          <div class="xp-display"><span id="xp-mode">First frame</span><span id="xp-readout">85 mm · 10 s</span></div>
          <svg class="xp-sky" viewBox="0 0 900 600" aria-hidden="true">
            {sky()}
            <g id="xp-guide" stroke="#fff7d9" fill="none" stroke-width="2" opacity=".75" hidden>
              <path d="M28 76V28H76M824 28h48V76M28 524v48H76M824 572h48v-48M426 300h48M450 276v48"/>
            </g>
            <g stroke-linecap="round" fill="none">
              <polyline id="xp-aura" filter="url(#xp-glow)" points="{trail}" stroke="#ffdb81" stroke-width="10"/>
              <polyline id="xp-light" points="{trail}" stroke="#fff9dc" stroke-width="5"/>
            </g>
          </svg>
          <figcaption id="xp-info" role="status">Both ends in view · {height}% of the height</figcaption>
        </figure>
        <div id="xp-verdict" role="status" aria-atomic="true">
          <p>The first 10-second shot at 85 mm fills {height}% of the frame’s height. Keep the shutter open longer or zoom in.</p>
        </div>
      </div>
      <div class="xp-settings" id="xp-controls" hidden>
        <fieldset><legend>Lens <span>mm</span></legend><div id="xp-lenses">{buttons}</div></fieldset>
        <label for="xp-seconds">Shutter open for <output for="xp-seconds" id="xp-length">10 s</output></label>
        <input id="xp-seconds" type="range" min="1" max="60" step=".5" value="10">
        <label for="xp-offset">Timing <output for="xp-offset" id="xp-timing">Centred</output></label>
        <input id="xp-offset" type="range" min="-10" max="10" step=".5" value="0">
        <div class="xp-ends"><span>10 s early</span><span>10 s late</span></div>
        <p id="xp-window"></p>
        <button id="xp-snap" type="button">Open shutter</button>
        <div class="xp-bottom"><span id="xp-score">0 of 6 lenses</span><button id="xp-reset" type="button">Start over</button></div>
      </div>
    </div>
    <div class="xp-film" id="xp-film" hidden>
      <h3>Recent frames</h3><p>Pick a frame to restore its settings. Your shots stay here until you reset or leave.</p>
      <div id="xp-strip"></div>
    </div>
    <div class="xp-note">
      <p>At the centred setting the ISS crosses the middle of the photo halfway through your exposure. Shift the timing to move the trail up or down. A longer lens narrows the view.</p>
      <a href="/nightfinder/#satellite-camera">Plan a pass with your own camera in Nightfinder →</a>
    </div>
    <details id="xp-evidence"><summary>Check the orbit and the first frame</summary>
    <p>Nightfinder modelled the <strong>International Space Station</strong> (NORAD {d['norad']}) over Langley at {d['site'][0]}° N, {-d['site'][1]}° W, at sea level. The camera points {d['azimuth']}° clockwise from true north, {d['elevation']}° above level. Its sensor is 36 × 24 mm, rolled {d['roll']}° counterclockwise in the view.</p>
    <p>For the first frame the shutter opens at 14:13:00.531 UTC for 10 seconds. The station crosses the centre at 14:13:05.531 UTC. Its projected vertical position changes from {points[0][1]:.1f} to {points[-1][1]:.1f} on a 600-unit picture, or {height}% of the picture height. Displayed percentages round down to tenths. The challenge uses the unrounded fraction.</p>
    <p>The orbital model uses Satellite.js and a <a href="{escape(d['source'])}">CelesTrak visual satellite feed</a> saved on 13 December 2026. Nightfinder’s projection gives the horizontal and vertical displacements every quarter second. Multiply by lens length in millimetres for the position relative to the sensor centre. The replay interpolates between those points.</p>
    <p>This is a prediction from a fixed orbit. The stars, glow and sky are illustrations. Clouds, brightness, lens distortion and later orbital changes are outside the model.</p>
    <p><a href="{source}iss-replay.json">Saved ISS orbit</a> · <a href="{source}frame.mjs">Projection math</a> · <a href="https://github.com/jsdyer/jsdyer.github.io/blob/main/facts/experiences/exposure.json">Projected positions</a></p>
    </details></section>'''
