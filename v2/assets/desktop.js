(() => {
  const panel = document.getElementById('dd-desktop');
  if (!panel) return;
  const el = name => panel.querySelector('#pc-' + name);
  const data = JSON.parse(el('data').textContent);
  const buttons = [...panel.querySelectorAll('[data-pc-app]')];
  let activity = 'weather';
  function gridPath(value) {
    const filled = Math.round(value * 10);
    const whole = Math.floor(filled / 10), tenths = filled % 10;
    const rows = Math.floor(whole / 10), partial = whole % 10;
    const edge = partial * 10 + (tenths ? 1 + .8 * tenths : 0);
    return 'M0 0h100v'+rows*10+'H0z M0 '+rows*10+'h'+edge+'v10H0z';
  }
  function render() {
    const record = data[activity];
    let starred = false;
    const readings = [];
    for (const side of ['left','right']) {
      const region = el(side);
      const [share,flag] = record.values[region.value];
      starred ||= flag;
      el(side+'-mask').setAttribute('d',gridPath(share));
      el(side+'-value').textContent = share.toFixed(1)+'%'+(flag?'*':'');
      readings.push(region.selectedOptions[0].text+' '+share.toFixed(1)+'%'+(flag?'*':''));
    }
    el('caption').textContent = record.label;
    el('flag').hidden = !starred;
    el('reading').textContent = record.label + ' in a typical month among internet users aged 16–65. ' + readings.join(' · ') + '. Each square represents one percentage point.';
    const link = new URL('https://coolcode.ca/archive-shelf/records/internet-activities-2003/');
    link.search = new URLSearchParams({area:el('left').value,compare:el('right').value});
    link.hash = 'activity-'+activity;
    el('record').href = link.href;
    el('original').hash = record.sourceRow;
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.pcApp === activity));
  }
  for (const button of buttons) {
    button.disabled = false;
    button.addEventListener('click',() => {activity=button.dataset.pcApp; render();});
  }
  for (const key of ['left','right']) {
    el(key).disabled = false;
    el(key).addEventListener('change',render);
  }
  render();
})();
