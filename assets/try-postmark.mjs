// Every date is a puzzle prompt drawn from an office's recorded name span.
const el = id => document.getElementById(id);
const {offices, deals} = JSON.parse(el('pm-data').textContent);
const trays = el('pm-trays');
const buttons = Array.from(trays.querySelectorAll('button'));
const format = new Intl.DateTimeFormat('en-CA', {month:'long', day:'numeric', year:'numeric', timeZone:'UTC'});
const day = iso => format.format(new Date(iso + 'T12:00:00Z'));
const labels = ['A','B'];
const half = Math.ceil(deals.length / 2);
let queue = deals.slice(0, half);
let pack = 0;
let step = 0;
let score = 0;
let correct = 1;
let closed = false;

function drawLetter(host, mark) {
  host.querySelector('.pm-place').textContent = mark.name;
  const time = host.querySelector('time');
  time.dateTime = mark.day;
  time.textContent = day(mark.day);
}

function draw(focus) {
  closed = false;
  const [ref, mate, decoy] = queue[step];
  el('pm-feedback').hidden = true;
  correct = !pack && step === 0 ? 1 : Math.floor(Math.random() * 2);
  el('pm-score').textContent = 'Pair ' + (step + 1) + ' of ' + queue.length;
  drawLetter(el('pm-reference'), ref);
  buttons.forEach((button, i) => {
    drawLetter(button, i === correct ? mate : decoy);
    button.removeAttribute('aria-disabled');
    button.removeAttribute('class');
    button.querySelector('.pm-choice').textContent = 'Choose ' + labels[i];
  });
  trays.hidden = false;
  if (focus) el('pm-title').focus();
}

function choose(i) {
  if (closed) return;
  closed = true;
  const [ref, mate, decoy] = queue[step];
  if (i === correct) score++;
  const last = step === queue.length - 1;
  buttons.forEach((button, j) => {
    button.setAttribute('aria-disabled','true');
    button.className = j === correct ? 'pm-match' : 'pm-other';
    button.querySelector('.pm-choice').textContent = j === correct ? '✓ Match' : 'Other office';
  });
  const office = offices[ref.office], other = offices[decoy.office];
  const headline = (i === correct ? 'You got it! ' : 'Look again. ') + labels[correct] + ' is the match.';
  el('pm-verdict').textContent = headline + (last ? ' You matched ' + score + ' of ' + queue.length + '.' : '');
  const rename = 'The office called ' + office.old + ' became ' + office.new + ' on ' + day(office.change) + '.';
  const reason = ref.name === mate.name ?
    ' Both marks fall ' + (ref.day < office.change ? 'before' : 'on or after') + ' that change.' : '';
  const opened = other.before ? 'before ' : 'on ';
  const note = ' Envelope ' + labels[1 - correct] + ' belongs to the office that opened as ' + other.old +
    ' ' + opened + day(other.start) + ' and became ' + other.new + ' on ' + day(other.change) + '.';
  el('pm-why').textContent = rename + reason + note;
  const date = [ref.day, mate.day, decoy.day].sort().at(-1);
  const history = new URLSearchParams({a:office.id, b:other.id, day:date});
  el('pm-proof').href = '/postmarkplaces/#names?' + history;
  el('pm-next').textContent = last ? 'Deal another bundle' : 'Next pair →';
  el('pm-feedback').hidden = false;
  el('pm-verdict').focus();
}

buttons.forEach((button, i) => button.addEventListener('click', () => choose(i)));
el('pm-next').addEventListener('click', () => {
  if (!closed) return;
  step++;
  if (step === queue.length) {
    pack++;
    queue = pack % 2 ? deals.slice(half) : deals.slice(0, half);
    for (let i = queue.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [queue[i], queue[j]] = [queue[j], queue[i]];
    }
    step = score = 0;
  }
  draw(true);
});
draw(false);
