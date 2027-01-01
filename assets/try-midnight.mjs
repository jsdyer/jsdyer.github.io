// Only the well-formed local digits enter calendar arithmetic. Never parse the bad UTC date.
const board = document.querySelector('#coast-clock')
const get = name => board.querySelector('#cc-' + name)
const cases = JSON.parse(board.dataset.records)
for (const year of [2027, 2028]) cases.push({name:'February practice', local:year+'02282000', offset:-4})
const switches = [...board.querySelectorAll('[data-case]')]
const dial = get('dial')
const date = new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'})
const time = d => d.toISOString().slice(11,16)
const plus = n => '+' + n + (n === 1 ? ' hour' : ' hours')
let current, local

function turn() {
  const hours = dial.valueAsNumber
  const delta = -cases[current].offset - hours
  const instant = new Date(local.getTime() + hours * 3600000)
  const stamp = date.format(instant)
  const clock = time(instant)
  const solution = stamp + ' at ' + clock + ' UTC'
  get('delta').textContent = plus(hours)
  get('date').textContent = stamp
  get('time').textContent = clock
  dial.setAttribute('aria-valuetext',plus(hours) + ', ' + solution)
  get('back').disabled = hours === 0
  get('forward').disabled = hours === 8
  board.classList.toggle('cc-solved', !delta)
  if (delta) {
    get('result').textContent = delta < 0 ? 'Too far. Turn back toward the printed offset.' :
      hours ? 'Keep going. The local clock is still behind UTC.' : 'Move the slider or tap + to match the offset.'
  } else {
    get('result').textContent = 'Correct! ' + solution + '. ' + [
      'Four hours take you into a new year.',
      'That’s 4½ hours after the Halifax forecast.',
      '2027 has 28 days in February.',
      '2028 is a leap year. February gets another day.'
    ][current]
  }
  get('next').hidden = !!delta
}

function select(i) {
  current = i
  const {local:s, offset, name, stamp, link} = cases[i]
  const pieces = s.match(/^(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)$/).slice(1).map(Number)
  const [year,month,day,hour,minute] = pieces
  // Use UTC operations to keep the wall clock independent of the reader's time zone.
  local = new Date(Date.UTC(year,month-1,day,hour,minute))
  for (const b of switches) b.setAttribute('aria-pressed',String(Number(b.dataset.case) === i))
  get('local').textContent = name + ' · ' + date.format(local) + ' · ' + time(local) + ' local (UTC−' + (-offset) + ')'
  get('caption').textContent = stamp ? 'UTC in the original file' : 'Simulated local time'
  get('raw').textContent = stamp || s
  get('hint').textContent = stamp ?
    'Read the first eight digits as year, month and day. December 32? Try rebuilding the timestamp from local time.' :
    'Start on February 28. Does midnight take you into March? This practice example uses a fixed four-hour offset.'
  get('xml').hidden = !link
  if (link) get('xml').href = link
  get('next').textContent = ['Try the Pacific coast →','Try February 28 →','Try a leap year →','Back to Halifax →'][i]
  dial.value = '0'
  turn()
}
switches.forEach(b => b.addEventListener('click', () => select(Number(b.dataset.case))))
get('next').addEventListener('click', () => { select((current + 1) % cases.length); dial.focus() })
dial.addEventListener('input', turn)
for (const [id,step] of [['back',-1],['forward',1]]) {
  get(id).addEventListener('click', () => { dial.valueAsNumber += step; turn() })
}
select(0)
board.hidden = false
