"""Render the exchange patch panel from the reviewed PeeringDB edition."""
from collections import Counter
from datetime import date
from html import escape
import json


def render(root):
    sites = json.loads((root / "facts/experiences/exchanges.json").read_text())
    source = json.loads((root / "facts/data/exchanges.json").read_text())[0]
    day = date.fromisoformat(source["input"].split("/")[-1].removesuffix(".json"))
    label = day.strftime("%B ") + str(day.day) + day.strftime(", %Y")
    counts = Counter(asn for x in sites for asn, *_ in x["members"])
    by_id = {x["id"]: x for x in sites}
    names = {asn: name for x in sites for asn, name, *_ in x["members"]}
    initial = (863, 906)
    left, right = [set(m[0] for m in by_id[k]["members"]) for k in initial]
    leads = "".join(f'<li>AS{n} · {escape(names[n])}</li>' for n in sorted(left & right))
    entries = []
    options = []
    for site in sorted(sites, key=lambda x: (x["city"], x["name"])):
        key = int(site["id"])
        name, city = escape(site["name"]), escape(site["city"])
        members = [[int(asn), title] for asn, title, *_ in site["members"]]
        packed = escape(json.dumps(members, ensure_ascii=False, separators=(",", ":")))
        link = f'/ix-ledger/?exchange={key}&amp;from={day}&amp;to={day}'
        entries.append(f'<tr data-id="{key}" data-members="{packed}"><th scope="row"><a href="{link}">{name}</a></th>'
                       f'<td>{city}</td><td>{len(members)}</td></tr>')
        options.append((key, f'{city} · {name} ({len(members)})'))

    def choices(chosen):
        return "".join(f'<option value="{k}"{" selected" if chosen == k else ""}>{s}</option>' for k, s in options)

    return f'''<section class="ix" aria-labelledby="ix-heading">
      <div class="ix-rack" data-day="{day}">
        <div class="ix-plate"><h2 id="ix-heading">Compare two exchanges</h2><span>PeeringDB · {label}</span></div>
        <p>Each cable joins two listings for the same network number. The cables illustrate directory matches. They do not show physical links or traffic routes.</p>
        <div class="ix-console"><div>
        <div id="ix-controls" hidden>
          <div class="ix-choices">
            <label>Exchange A<select id="ix-left">{choices(initial[0])}</select></label>
            <label>Exchange B<select id="ix-right">{choices(initial[1])}</select></label>
          </div>
          <details id="ix-presets"><summary>Try a pair</summary><div class="ix-presets">
            <button data-pair="863,906">Coast to coast</button>
            <button data-pair="24,4059">Two in Toronto</button>
            <button data-pair="2070,906">Moncton and Halifax</button>
            <button data-pair="863,24">Vancouver and Toronto</button>
          </div></details>
        </div>
        <div id="ix-static">
          <h3>VANIX and CANIX Halifax</h3>
          <p>Vancouver’s VANIX listed {len(left)} network numbers and CANIX Halifax listed {len(right)}. These {len(left & right)} appeared at both.</p>
          <ul>{leads}</ul>
          <p>Enable JavaScript to compare other pairs or open any exchange record below.</p>
        </div>
        <div id="ix-live" hidden>
          <div class="ix-split" role="status">
            <a id="ix-a"></a><strong id="ix-both"></strong><a id="ix-b"></a>
          </div>
          <div class="ix-meter" aria-hidden="true"><i></i><i></i><i></i></div>
          <p id="ix-union"></p>
          <a id="ix-share">Link to this comparison</a>
        </div></div>
        <div id="ix-board" hidden>
          <div id="ix-tools">
            <label>Find a shared network<input id="ix-search" type="search" placeholder="Name or number, e.g. AS6939" autocomplete="off"></label>
            <span id="ix-count" role="status"></span>
          </div>
          <div id="ix-cables"></div>
          <button id="ix-more" hidden>Show more cables</button>
        </div></div>
      </div>
      <div class="ix-notes">
        <h2>What do two lists have in common?</h2>
        <p>An internet exchange is a place where networks can exchange traffic. Each network in this directory has an autonomous system number (ASN). One organization can have several numbers. A route server can have its own number too.</p>
        <p>Across {len(sites)} Canadian exchanges, the lists add up to {sum(counts.values())} entries. Match the same number across lists and only {len(counts)} distinct ASNs remain. A number that appears at only one of your two choices can still appear elsewhere.</p>
        <p>IX Ledger groups interfaces at each exchange by ASN and excludes deleted records and interfaces marked nonoperational. Listings are self-reported. A zero means no qualifying listings in this snapshot. A shared number alone cannot establish a direct connection or a peering agreement.</p>
        <details><summary>All {len(sites)} Canadian exchange records on {label}</summary>
          <table><caption>Open a name to inspect its full list in IX Ledger.</caption>
          <thead><tr><th>Exchange</th><th>City</th><th>ASNs</th></tr></thead>
          <tbody id="ix-data">{"".join(entries)}</tbody></table>
        </details>
        <p>Source · The CAIDA UCSD PeeringDB Dataset, {label}.
        <a href="{escape(source['source'])}">Original archive file</a> ·
        <a href="https://www.caida.org/catalog/datasets/peeringdb/">Dataset documentation</a> ·
        <a href="{escape(source['input'])}">Saved Canadian extract</a> ·
        <a href="/ix-ledger/">Compare other dates in IX Ledger</a> ·
        <a href="/ix-ledger/?network=Akamai&amp;to={day}#network">Map a company and explore public port fees</a></p>
      </div>
    </section>'''
