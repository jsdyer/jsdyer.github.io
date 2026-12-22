(() => {
  const get = id => document.getElementById('du-' + id);
  const file = get('file'), speed = get('speed'), time = get('time');
  const format = n => n.toLocaleString('en-CA');
  const duration = s => Math.floor(s/60) + 'm ' + String(s%60).padStart(2,'0') + 's';
  function show() {
    const kb = +file.value, bps = +speed.value, seconds = time.valueAsNumber * 60;
    const total = Math.ceil(kb * 8000 / bps);
    const ready = Math.min(kb, seconds * bps / 8000);
    const fraction = ready / kb;
    get('filename').textContent = ['PHOTO.JPG','DEMO.ZIP','ARCHIVE.ZIP'][file.selectedIndex];
    get('percent').textContent = Math.floor(fraction*100) + '%';
    get('fill').style.width = fraction*100 + '%';
    get('packet').setAttribute('transform','translate(' + (118 + fraction*200) + ' 0)');
    get('count').textContent = format(ready) + ' / ' + format(kb) + ' kB';
    get('clock').textContent = duration(Math.min(total,seconds));
    get('rate-label').textContent = bps/1000;
    get('mins').textContent = time.value + ' min';
    get('verdict').textContent = seconds === total ? 'Finished just as the phone rings.' :
      seconds < total ? duration(total-seconds) + ' still to go when the phone rings.' :
        'All done with ' + duration(seconds-total) + ' to spare.';
    get('total').textContent = 'The whole file takes ' + duration(total) + '.';
    get('math').textContent = format(kb) + ' kB × 8,000 bits per kB ÷ ' + format(bps) +
      ' bits per second = ' + format(total) + ' seconds' + (kb*8000%bps ? ' (rounded up).' : '.');
    get('link').hash = new URLSearchParams({kb,bps});
  }
  get('controls').hidden = false;
  get('controls').addEventListener('input',show);
  show();
})();
