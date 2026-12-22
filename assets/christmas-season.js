// One calendar for both homepages, every visual, the holiday workshop and the
// Christmas guide. Treat a local date as a calendar day, not a 24-hour interval.
(() => {
  const day = 86400000;
  const localDay = (d = new Date()) => Date.UTC(d.getFullYear(),d.getMonth(),d.getDate());
  const fixed = (month,date) => y => Date.UTC(y,month-1,date);
  const weekday = (month,start,dow) => y => {
    const base = Date.UTC(y,month-1,start);
    return base + ((dow-new Date(base).getUTCDay()+7)%7)*day;
  };
  // Gregorian Easter (Meeus/Jones/Butcher).
  function easter(y) {
    const div = Math.floor, a = y%19, b = div(y/100), c = y%100;
    const f = div((b+8)/25), g = div((b-f+1)/3);
    const h = (19*a+b-div(b/4)-g+15)%30;
    const l = (32+2*(b%4)+2*div(c/4)-h-(c%4))%7;
    const n = h+l-7*div((a+11*h+22*l)/451)+114;
    return Date.UTC(y,div(n/31)-1,n%31+1);
  }
  // Extra observances include a calendar reference. Keep the next main
  // occasion within reach when a shorter activity is being featured.
  const events = [
    ['new-year','New Year’s Day',fixed(1,1),'Watch midnight cross Canada','Ring in the new year in six cities, from St. John’s to Vancouver.','#162756'],
    ['braille','World Braille Day',fixed(1,4),'Write with six dots','Learn the dot patterns for the English alphabet, then try a letter from memory.','#284569','https://www.un.org/en/observances/world-braille-day'],
    ['logic','World Logic Day',fixed(1,14),'Light all nine windows','Each switch changes its own window and its neighbours. Can you light up the whole building?','#193657','https://www.unesco.org/en/days/world-logic'],
    ['literacy','Family Literacy Day',fixed(1,27),'Write a five-word adventure','Collect five words from your family, then read the surprise story aloud together.','#7c3444','https://abclifeliteracy.ca/programs/family-literacy-day/'],
    ['groundhog','Groundhog Day',fixed(2,2),'Catch a groundhog’s shadow','Move the sun above a snowy burrow. Can you stretch the shadow to reach the flag?','#614128','https://news.novascotia.ca/en/2026/01/27/all-eyes-shubenacadie-sam-annual-prediction'],
    ['valentine','Valentine’s Day',fixed(2,14),'Make a pocketful of valentines','Write a personal note and print a sheet of six little valentines.','#812946'],
    ['february','February long weekend',weekday(2,15,1),'Play family photo bingo','Find a tiny adventure in your neighbourhood. Can you fill a row?','#295075'],
    ['wildlife','World Wildlife Day',fixed(3,3),'Match Canadian wildlife','Find the six pairs of animals hiding in the forest. How few turns do you need?','#225041','https://www.un.org/en/observances/world-wildlife-day/background'],
    ['clover','St. Patrick’s Day',fixed(3,17),'Find the four-leaf clover','Look closely. One clover in the patch has an extra leaf.','#16583f'],
    ['easter','Easter Sunday',easter,'Build an Easter egg hunt','Turn rooms in your home into a trail of printable clues.','#68436e'],
    ['fools','April Fools’ Day',fixed(4,1),'Can you trust your eyes?','Make two orange discs look the same size, then take the surrounding circles away.','#54336a','https://guides.loc.gov/chronicling-america-april-fools'],
    ['earth','Earth Day',fixed(4,22),'Swap a short drive','See how many kilometres and litres a weekly walk or bike ride could save.','#205442'],
    ['mothers-day','Mother’s Day',weekday(5,8,0),'Grow a paper bouquet','Choose the flowers, add a dedication and save a card to give someone.','#80324b'],
    ['victoria','Victoria Day',weekday(5,18,1),'Compare the May sunshine','See how much daylight two Canadian places get on the May long weekend.','#2f515a'],
    ['oceans','World Oceans Day',fixed(6,8),'Sound the ocean floor','Send a pulse from a boat. Use the time it takes the echo to return to measure the water below.','#13465b','https://www.un.org/en/observances/world-oceans-day'],
    ['fathers-day','Father’s Day',weekday(6,15,0),'Make a word search for Dad','Hide favourite pastimes and family sayings in a printable puzzle.','#344361'],
    ['canada','Canada Day',fixed(7,1),'Paint fireworks over the harbour','Choose your colours and place each burst in the sky. Save the finished scene.','#832b38'],
    ['emoji','World Emoji Day',fixed(7,17),'Crack the picture clues','Two pictures, one answer. Can you read a whole collection of visual riddles?','#74385e','https://worldemojiday.com/faq'],
    ['august','August long weekend',weekday(8,1,1),'Pack a picnic','Count the buns, drinks and snacks, then see what comes home.','#70431d'],
    ['photo','World Photography Day',fixed(8,19),'Frame the lighthouse','Move a camera along the shore. Zoom to keep the lighthouse the same size and watch the mountains change.','#385044','https://www.worldphotographyday.com/about.html'],
    ['labour','Labour Day',weekday(9,1,1),'Where did the working year go?','Split a year into time on the job, time on the road and time away from work.','#32496b'],
    ['pirate','Talk Like a Pirate Day',fixed(9,19),'Follow the treasure map','Start at the ship. Follow the captain’s directions and dig for the hidden chest.','#624126','https://seahistory.org/sea-history-for-kids/avast-talk-like-a-pirate-day/'],
    ['reconciliation','National Day for Truth and Reconciliation',fixed(9,30),'Read and reflect on a Call to Action','Choose a reading from the Truth and Reconciliation Commission and make a private plan to follow up.','#653819'],
    ['thanksgiving','Thanksgiving',weekday(10,8,1),'Work backwards from dinner','Set a serving time and fit your dishes into a single oven.','#783d24'],
    ['halloween','Halloween',fixed(10,31),'Carve a jack-o’-lantern','Mix and match eyes, noses and grins, then print a carving pattern.','#49305b'],
    ['remembrance','Remembrance Day',fixed(11,11),'Remember someone by name','Find a service record, write a personal dedication and observe two minutes of silence.','#49393a'],
    ['television','World Television Day',fixed(11,21),'Tune an old colour TV','Line up three colour channels on a vintage test pattern to get a sharp picture.','#43345c','https://www.un.org/en/node/111044'],
    ['cookie','Cookie Day',fixed(12,4),'Fill the cookie tins','Plan a cookie swap. Mix different batches, fill equal gift tins and see how many cookies are left.','#713422','https://artsincubator.ca/special-days/cookie-day/'],
    ['christmas','Christmas',fixed(12,25),'Light up a Christmas village','Switch on the houses, choose the lights and save a snowy Canadian Christmas card.','#103f3b'],
    ['boxing-day','Boxing Day',fixed(12,26),'Which discount wins?','Compare two offers after coupons and delivery, including a discount on an already reduced price.','#174c5c']
  ].map(([id,name,date,title,intro,ink,observance])=>({id,name,date,title,intro,ink,observance}));
  function upcoming(today=localDay()) {
    const year = new Date(today).getUTCFullYear();
    return events.map(e => {
      const current = e.date(year);
      const at = current < today ? e.date(year+1) : current;
      return {...e, at, days:(at-today)/day};
    }).sort((a,b) => a.at-b.at);
  }
  const quiet = e => ['remembrance','reconciliation'].includes(e.id);
  function countdown(e) {
    if (quiet(e)) return e.name + ' · ' + (e.days === 0 ? 'Today' : e.days === 1 ? 'Tomorrow' : 'In '+e.days+' days');
    if (!e.days) return e.id === 'christmas' ? 'Merry Christmas!' : e.id === 'new-year' ? 'Happy New Year!' : e.name + ' is today';
    return e.days === 1 ? e.name + ' is tomorrow' : e.days + ' days until ' + e.name;
  }
  const calendar = {events,localDay,upcoming,countdown,quiet};
  if (typeof module !== 'undefined' && module.exports) module.exports = calendar;
  if (typeof document === 'undefined') return;
  window.CoolCodeHolidays = calendar;
  const path = '/topics/holiday-workshop/#';
  let last;
  function update() {
    const today = localDay();
    if (today === last) return;
    last = today;
    const list = upcoming(today), [event,next] = list;
    const christmas = list.find(e=>e.id==='christmas');
    for (const clock of document.querySelectorAll('[data-christmas-clock]')) clock.textContent = countdown(christmas);
    for (const dates of document.querySelectorAll('[data-mail-year]')) {
      dates.hidden = Number(dates.dataset.mailYear) !== new Date(christmas.at).getUTCFullYear();
    }
    const strip = document.querySelector('[data-holiday-strip]');
    if (strip) {
      const isXmas = event.id === 'christmas';
      const get = key => strip.querySelector('[data-h-'+key+']');
      strip.dataset.event = event.id;
      strip.style.setProperty('--holiday-ink', event.ink);
      get('clock').textContent = countdown(event);
      get('date').textContent = new Date(event.at).toLocaleDateString('en-CA',{month:'long',day:'numeric',timeZone:'UTC'});
      get('primary').href = get('art').href = path + event.id;
      get('primary').textContent = event.title;
      get('art').setAttribute('aria-label',event.title);
      get('image').hidden = !isXmas;
      get('stamp').toggleAttribute('hidden',isXmas);
      get('stamp').querySelector('use').setAttribute('href','/assets/holiday-stamps.svg#'+event.id);
      get('next').textContent = (next.days === 0 ? 'Also today' : 'Up next') + ' · ' + next.name + ' →';
      get('next').href = path + next.id;
      get('all').textContent = 'All ' + list.length + ' occasions';
      const ahead = list.find(e => !e.observance && e.id !== event.id);
      const plan = get('plan');
      if (plan) { // Older cached homepages have only the next occasion link.
        plan.hidden = !event.observance || ahead === next;
        plan.href = path + ahead.id;
        plan.textContent = ahead.name + ' · ' + new Date(ahead.at).toLocaleDateString('en-CA',{month:'short',day:'numeric',timeZone:'UTC'});
      }
      const giftSeason = isXmas || (event.observance && ahead.id === 'christmas');
      get('guide').hidden = !giftSeason;
      get('porter').hidden = !giftSeason || new Date(today).getUTCFullYear() !== 2026;
      strip.hidden = false;
    }
    window.dispatchEvent(new CustomEvent('coolcode:calendar-day'));
  }
  update();
  window.addEventListener('pageshow',update);
  document.addEventListener('visibilitychange',update);
  setInterval(update,30000);
})();
