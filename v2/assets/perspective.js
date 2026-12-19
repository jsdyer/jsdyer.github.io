(() => {
  const panel = document.getElementById('dd-perspective');
  const get = id => panel.querySelector('#fp-' + id);
  const near = get('near'), far = get('far');
  function draw() {
    const cm = Number(near.value), m = Number(far.value);
    // At the default distance each reference length projects to 100 SVG units.
    const height = 7500 / m, width = 7500 / cm;
    get('lamp').setAttribute('transform', 'scale(' + height / 100 + ')');
    get('hand').setAttribute('transform', 'scale(' + width / 100 + ')');
    const x = -(height * .2 + 10), y = width * .31 + 6;
    get('height').setAttribute('d', 'M' + (x-5) + ' ' + -height + 'h10m-5 0V0m-5 0h10');
    get('width').setAttribute('d', 'M' + -width/2 + ' ' + (y-5) + 'v10m0-5h' + width + 'm0-5v10');
    get('guides').style.display = get('show').checked ? '' : 'none';
    for (const [input, value] of [[far, m + ' m'], [near, cm + ' cm']]) {
      get(input === far ? 'far-value' : 'near-value').value = value;
      input.setAttribute('aria-valuetext', value);
    }
    const ratio = Number((cm / m).toFixed(2)) + '×';
    get('ratio').textContent = ratio;
    const tip = cm === m ? 'A match. The tower looks as tall as the hand is long.' :
      'The tower looks ' + (cm < m ? 'too short' : 'too tall') + '. Move the hand ' +
      (cm < m ? 'farther away' : 'closer') + ' to ' + m + ' cm.';
    get('tip').textContent = tip;
    get('frame').setAttribute('aria-label', 'Projected tower height divided by hand length is ' + ratio + '. ' + tip);
    get('link').hash = 'scene=coast&far=' + m + '&near=' + cm / 100;
  }
  get('double').onclick = () => { far.value = 150; draw(); };
  get('match').onclick = () => { near.value = far.value; draw(); };
  get('reset').onclick = () => { far.value = near.value = 75; get('show').checked = true; draw(); };
  for (const control of panel.querySelectorAll('input,button')) control.disabled = false;
  panel.addEventListener('input', draw);
  draw();
})();
