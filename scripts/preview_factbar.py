"""Use the original homepage's reviewed short facts and their publisher links."""
from html import escape
import json

from fact_pages import discovery_feed, read_collections


def build(root, save_versioned):
    settings = json.loads((root / "data/tool-layout.json").read_text(encoding="utf-8"))
    if not settings["showFacts"]:
        return ""
    bank = [row for rows in read_collections(root).values() for row in rows]
    by_link = {row["permalink"]: row for row in bank}
    cards = discovery_feed(root, bank)
    for card in cards:
        record = by_link[card["href"]]
        card.update(id=record["id"], source=record["source"], publisher=record["publisher"])
    data = json.dumps(cards, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    filename = save_versioned("factbar.json", data)
    first = cards[0]
    header = settings["header"]
    return f'''<aside class="factbar" aria-label="CoolCode facts" data-no-print data-nosnippet data-cards="{filename}">
      <a class="factbar-home" href="{escape(header['href'])}"><span aria-hidden="true">✦</span> {escape(header['label'])}</a>
      <div class="factbar-story" aria-live="polite" aria-atomic="true">
        <a class="factbar-proof" href="{escape(first['href'])}"><strong>{escape(first['topic'])}</strong> · <span>{escape(first['fact'])}</span> <u>{escape(settings['evidenceLabel'])} →</u></a>
        <a class="factbar-source" referrerpolicy="no-referrer" href="{escape(first['source'])}" aria-label="Original source, {escape(first['publisher'])}">Source ↗</a>
        <a class="factbar-card" href="/v2/fact-postcards/?fact={escape(first['id'])}">Send as a postcard</a>
      </div>
      <button type="button" class="factbar-next" aria-label="{escape(settings['shuffleLabel'])} fact" hidden>↻ {escape(settings['shuffleLabel'])}</button>
      <button type="button" class="factbar-hide" aria-label="Hide this fact" title="Hide this fact" hidden>×</button>
    </aside>'''
