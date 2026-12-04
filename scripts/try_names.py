"""A printable first-name portrait with a complete starter example before JavaScript."""
from html import escape as esc
import json
from urllib.parse import urlencode


def render(root):
    raw = (root / 'facts/experiences/names.json').read_text(encoding='utf-8')
    data = json.loads(raw)
    example = next(iter(data['examples'].values()))
    name, area, sex = (example[k] for k in ('label', 'area', 'sex'))
    sources = {s['id']: s for s in data['sources']}
    source = sources[area]
    key = area + '/' + sex
    start, end = data['coverage'][key]
    series = {r[0]: r[1] for r in example['series'][key] if type(r[1]) is int}
    count = max(series.values())
    peaks = [str(y) for y, n in series.items() if n == count]
    year = int(peaks[0])
    sex_label = 'Female' if sex == 'F' else 'Male'
    record = '/namewaves/?' + urlencode(dict(name=name, area=area, sex=sex))
    publisher = source.get('also', source['url']) if area == 'ontario' and sex == 'F' else source['url']
    pinned = f"https://github.com/jsdyer/namewaves/blob/{data['revision']}/{example['path']}"
    areas = ''.join(f'<option value="{esc(k)}"{" selected" if k == area else ""}>{esc(s["label"])}</option>'
                    for k, s in sources.items())
    examples = ''.join(f'<button type="button" data-nw-example="{esc(k)}">{esc(v["label"])} · '
                       f'{esc(sources[v["area"]]["label"])}</button>' for k, v in data['examples'].items())
    # The non-script example uses the same scale, gaps and highlighted peak as the slider.
    bars = ''.join(f'<i class="{"nw-selected" if y == year else "nw-gap" if y not in series else ""}" '
                   f'style="height:{100 * series.get(y, 0) / count:.4f}%"></i>' for y in range(start, end + 1))
    coverage = (f'{esc(name)} has a comparable count in {len(series)} of {end - start + 1} years. '
                f'The latest is {series[max(series)]:,} in {max(series)}.')
    if area == 'nova-scotia':
        coverage = 'Nova Scotia publishes the top 20 names each year for each sex. ' + coverage
    embedded = raw.replace("<", r"\u003c")
    return f"""
    <section id="nw" aria-labelledby="nw-heading">
      <h2 id="nw-heading">Make a name print</h2>
      <form id="nw-form" hidden>
        <label>First name<input id="nw-name" required maxlength="100" autocomplete="off" value="{esc(name)}"></label>
        <label>Place<select id="nw-area">{areas}</select></label>
        <label>Published series<select id="nw-sex"><option value="F">Female</option><option value="M" {'selected' if sex == 'M' else ''}>Male</option></select></label>
        <button class="nw-primary">Make my print</button>
      </form>
      <div id="nw-examples" hidden>Try one {examples}</div>
      <p id="nw-status" role="status"></p>
      <noscript><p>Here is a finished print. <a href="{esc(record)}">See its annual records in Name Waves</a>.</p></noscript>
      <div id="nw-result">
        <article id="nw-printout" aria-label="Name print">
          <div class="nw-top"><span>CoolCode.ca &nbsp; / &nbsp; Name Waves</span><span id="nw-period">{start}–{end}</span></div>
          <div class="nw-head">
            <div><p id="nw-place">{esc(source['label'])} · {sex_label} series</p><h3 id="nw-title">{esc(name)}</h3></div>
            <strong id="nw-stamp">{year}</strong>
          </div>
          <div id="nw-reading" aria-live="polite" aria-atomic="true">
            <p id="nw-number">{count:,} registrations in {year}</p>
            <p id="nw-comparison">This was a peak year.</p>
          </div>
          <p id="nw-coverage">{coverage}</p>
          <p class="nw-caption" id="nw-key">Bars show annual counts. The arrow marks your year. A blank year means the exact count is unavailable. It could be higher than zero.</p>
          <div id="nw-chart" aria-hidden="true">{bars}</div>
          <div class="nw-axis"><span id="nw-start">{start}</span><span>Annual count</span><span id="nw-end">{end}</span></div>
          <div class="nw-controls" hidden>
            <label for="nw-year">Move through the years</label>
            <input type="range" id="nw-year" step="1" aria-describedby="nw-coverage nw-key">
          </div>
          <div class="nw-controls" hidden>
            <button type="button" id="nw-prev">Previous count</button>
            <button type="button" id="nw-next">Next count</button>
            <button type="button" id="nw-peak">Jump to peak</button>
          </div>
          <p id="nw-summary">Highest published count · {count:,} in {', '.join(peaks)}</p>
          <p id="nw-credit">{esc(source['creator'])} · Name Waves checked {data['checked']}</p>
          <p id="nw-print-url">{esc('https://coolcode.ca' + record)}</p>
        </article>
        <div id="nw-actions" hidden><button type="button" id="nw-print" class="nw-primary">Print or save PDF</button>
          <button type="button" id="nw-share">Copy link to this year</button>
          <input id="nw-link" aria-label="Link to this year" readonly hidden>
          <span id="nw-message" role="status"></span></div>
        <div class="nw-notes">
          <h3>Where the counts come from</h3>
          <p id="nw-note">{esc(source['note'])}</p>
          <p>Each bar compares one year with this name’s highest published count in the selected series. Several years can tie for the highest count. Rank compares names within one year and series. The size of each year’s population can change.</p>
          <p class="nw-links"><a id="nw-record" href="{esc(record)}">Check the years in Name Waves</a>
          <a id="nw-national" hidden>Compare this name across Canada</a>
          <a id="nw-source" href="{esc(publisher)}">{esc(source['source'])}</a>
          <a id="nw-input" href="{esc(pinned)}">Saved input</a>
          <a id="nw-license" href="{esc(source['licenseUrl'])}">{esc(source['license'])}</a></p>
        </div>
      </div>
      <p class="nw-help">The four example names use a saved edition in every region. Other names load the latest available Name Waves files from CoolCode when you search. Use the spelling in the source, including accents where published. A shared link includes the name, place, series and year. <a href="/namewaves/">Find spellings in Name Waves</a>.</p>
      <script type="application/json" id="nw-data">{embedded}</script>
    </section>"""
