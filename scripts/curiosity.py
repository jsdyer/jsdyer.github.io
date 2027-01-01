"""Small, source-linked experiences in the facts library."""
from dataclasses import dataclass
from html import escape
from importlib import import_module


@dataclass(frozen=True)
class Exhibit:
    topic: str
    tool: str
    action: str
    title: str
    intro: str
    invitation: str


EXHIBITS = {
    "midnight": Exhibit("marine-midnight", "buoybench", "Fix the clock", "The night December had 32 days",
        "Two marine forecasts reached midnight with a date that doesn’t exist. Can you recover the real issue times from the local clocks?",
        "Turn two coastal clocks to UTC and catch a calendar slip."),
    "eclipse": Exhibit("eclipse-hour", "datadrawer", "Find the shadow", "Five Mondays, one eclipse",
        "Each curve follows Ontario’s grid-connected solar plants for ten hours. Pick the Monday when the Moon crossed the Sun.",
        "Can you find the eclipse with all five dates hidden?"),
    "exposure": Exhibit("science-arcade", "nightfinder", "Trip the shutter", "Frame the space station",
        "Try a simulated long exposure over Langley, B.C. Pick a lens and time your shot to catch a streak of light with both ends in the frame.",
        "Can you catch an entire ISS trail in one shot?"),
    "postmark": Exhibit("postmarks", "postmarkplaces", "Match the mail", "The postmark that moved overnight",
        "On May 16, 1911, a new post office in Langley, B.C., took over an old name. Can you pair the envelopes from the same office?",
        "Two different postmarks. Could they belong to the same office?"),
    "confluence": Exhibit("salmon", "watershedjourney", "Trace the rivers", "Will these two streams meet?",
        "Choose a pair of waterways in British Columbia, Nova Scotia or New Brunswick. Guess whether their mapped paths join, then watch the channels light up downstream.",
        "Can you spot a confluence before the map lights up?"),
    "spring": Exhibit("weather", "springclock", "Arrange four notes", "Play spring by ear",
        "Put four signs of spring in order, then hear how the dates volunteers recorded change the tune. Try another year or province and listen for the difference.",
        "Would you hear a frog before you saw a flower?"),
    "drill": Exhibit("quakes", "welllayers", "Collect samples", "Two wells, one drill",
        "Lower two drill bits together in Langley, B.C., and Nova Scotia. Can you find the depth where both wells match the materials on your sample card?",
        "Find out what’s under your feet on opposite coasts."),
    "camping": Exhibit("parks", "campcalendar", "Pick a park", "Who booked further ahead?",
        "Two Nova Scotia parks, one long weekend. Guess which park’s campers made their reservations further in advance. See how many you get right in five rounds.",
        "Did campers plan their long weekend in April or August?"),
    "exchanges": Exhibit("exchanges", "ix-ledger", "Trace a network", "The Canadian internet exchange patch panel",
        "Pick two Canadian internet exchanges and see which networks appear at both. Select a cable to find the other exchanges that list that network.",
        "Which networks appear at both VANIX and CANIX Halifax?"),
    "broadband": Exhibit("broadband", "archive-shelf", "Light the modems", "How quickly did Canadians switch to broadband?",
        "Picture 100 Canadians who used the internet at home. How many had high-speed access in 2005, 2007 or 2009? Light up the modem panel and check your guess against Statistics Canada.",
        "Guess how quickly home users moved to high-speed internet."),
    "sunlight": Exhibit("sunlight", "sunledger", "Listen", "Hear a year of sunlight",
        "Play two Canadian cities side by side. Each month becomes a pair of notes. More sunlight means a higher pitch.",
        "Can you hear winter arriving on opposite coasts?"),
    "names": Exhibit("names", "namewaves", "Make a keepsake", "Your name through time",
        "Look up your first name in Canadian name records. Pick a year, see when the name peaked and print a keepsake.",
        "Was your name ahead of its time?"),
    "votes": Exhibit("elections", "ballothistory", "Change the outcome", "How few votes could flip a riding?",
        "Move votes from first place to second in any riding from Canada’s 2025 federal election. The official result stays alongside your experiment.",
        "Try reversing a four-vote finish."),
    "lake": Exhibit("lakes", "lakeprofiles", "Make a prediction", "Two summers under Chocolate Lake",
        "Two August visits to this Halifax lake felt almost identical at the surface. Would you have noticed a difference ten metres down?",
        "Guess what changed beneath the surface."),
}


def href(key):
    return f"/facts/try/{key}/"


SHELF_SIZE = 6
COLLECTIONS = {
    "Take a guess": ("eclipse", "confluence", "camping", "lake", "broadband"),
    "Make something": ("exposure", "spring", "sunlight", "names"),
    "Investigate": ("midnight", "postmark", "drill", "exchanges", "votes"),
}


def featured():
    return list(EXHIBITS.items())[:SHELF_SIZE]


def cards(exclude=None, limit=None):
    # Suggest a mix from both shelves without repeating the entire catalogue.
    keys = list(EXHIBITS)
    if exclude:
        start = keys.index(exclude)
        keys = [keys[(start + n) % len(keys)] for n in (1, 4, 7)]
    if limit:
        keys = keys[:limit]
    entries = []
    for key in keys:
        item = EXHIBITS[key]
        entries.append(f'''<a class="cab-card cab-{key}" href="{href(key)}">
          <img src="/assets/cab-{key}.svg" alt="" width="480" height="176">
          <span class="cab-copy"><small>{escape(item.action)}</small>
          <strong>{escape(item.title)}</strong><span>{escape(item.invitation)}</span></span></a>''')
    return '<div class="cab-grid">' + ''.join(entries) + '</div>'


def shelf():
    return f'''<section class="cab-shelf" aria-label="Interactive stories">
      <h2><a href="/facts/try/">The Curiosity Cabinet · All {len(EXHIBITS)} →</a></h2>{cards(limit=SHELF_SIZE)}</section>'''


def related(topic):
    return ''.join(f'<a class="cab-related" href="{href(k)}">Try it · {escape(x.title)} →</a>'
                   for k, x in EXHIBITS.items() if x.topic == topic)


def publish(root, write, collections):
    intro = ("Fix a marine forecast clock, find an eclipse in five charts, photograph a space station pass or sort historic mail. "
             "Each experiment takes you back to the records behind it.")
    filters = ''.join(f'<button type="button" data-picks="{" ".join(keys)}" aria-pressed="false">{label}</button>'
                      for label, keys in COLLECTIONS.items())
    write("try", "The Curiosity Cabinet · Interactive Canadian stories · CoolCode", intro,
          f'''<div class="wrap cab-index"><p class="cab-kicker">{len(EXHIBITS)} interactive stories</p>
          <h1>The Curiosity Cabinet</h1><p>Pick a puzzle, make something or follow a hunch. Each story takes you back to the records behind it.</p>
          <div class="cab-picks" hidden>
            <div role="group" aria-label="Choose an activity"><button type="button" data-picks="" aria-pressed="true">All {len(EXHIBITS)}</button>{filters}</div>
            <button type="button" id="cab-shuffle">Surprise me →</button>
          </div>
          <script type="module" src="/assets/curiosity.mjs"></script>
          {cards()}</div>''', interactive=True)
    for key, item in EXHIBITS.items():
        topic = escape(collections[item.topic][0]["topic"])
        content = import_module("try_" + key).render(root)
        write("try/" + key, item.title + " · CoolCode", item.intro,
              f'''<article class="wrap cab-story"><header class="cab-intro">
              <a href="/facts/try/">← The Curiosity Cabinet</a>
              <h1>{escape(item.title)}</h1><p>{escape(item.intro)}</p></header>
              {content}
              <nav class="cab-after" aria-label="Keep exploring">
              <a href="/facts/{item.topic}/">{topic} facts</a>
              <a href="/facts/quiz/?topic={item.topic}">Try the five-question quiz</a></nav>
              <section class="cab-next"><h2>Try something else</h2>{cards(key)}<a class="cab-all" href="/facts/try/">See all {len(EXHIBITS)} stories →</a></section></article>''',
              interactive=True, exhibit=key)
