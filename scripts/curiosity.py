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


def cards(exclude=None):
    entries = []
    for key, item in EXHIBITS.items():
        if key == exclude:
            continue
        entries.append(f'''<a class="cab-card cab-{key}" href="{href(key)}">
          <img src="/assets/cab-{key}.svg" alt="" width="480" height="176">
          <span class="cab-copy"><small>{escape(item.action)}</small>
          <strong>{escape(item.title)}</strong><span>{escape(item.invitation)}</span></span></a>''')
    return '<div class="cab-grid">' + ''.join(entries) + '</div>'


def shelf():
    return f'''<section class="cab-shelf" aria-label="Interactive stories">
      <h2><a href="/facts/try/">The Curiosity Cabinet →</a></h2>{cards()}</section>'''


def related(topic):
    return ''.join(f'<a class="cab-related" href="{href(k)}">Try it · {escape(x.title)} →</a>'
                   for k, x in EXHIBITS.items() if x.topic == topic)


def publish(root, write, collections):
    intro = ("Trace Canadian internet networks, light up a bank of modems, listen to sunlight or explore a Halifax lake. "
             "Each experiment takes you back to the records behind it.")
    write("try", "The Curiosity Cabinet · Interactive Canadian stories · CoolCode", intro,
          f'''<div class="wrap cab-index"><p class="cab-kicker">CoolCode / Interactive stories</p>
          <h1>The Curiosity Cabinet</h1><p>Pick something to try. You can check every discovery against the original records.</p>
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
              <section class="cab-next"><h2>Try something else</h2>{cards(key)}</section></article>''',
              interactive=True, exhibit=key)
