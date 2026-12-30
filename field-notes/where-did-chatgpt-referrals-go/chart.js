'use strict';
// Radar percentages are stored as percentages, not fractions.
const get = id => document.getElementById(id);
const median = values => {
  const sorted = [...values].sort((a,b) => a-b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid-1] + sorted[mid]) / 2;
};
const pct = v => v.toFixed(v >= 1 ? 2 : v < 0.01 ? 4 : 3) + '%';
const formatDate = new Intl.DateTimeFormat('en-CA',{month:'short',day:'numeric',timeZone:'UTC'});
function drawChart(data) {
  const [header, ...lines] = data.trim().split(/\r?\n/);
  const providers = header.split(',').slice(1);
  const rows = lines.map(line => line.split(','));
  if (providers.length !== 6 || rows.length !== 119 ||
      rows.some(row => row.length !== 7 || row.slice(1).some(v => !v || !Number.isFinite(+v)))) return;
  const labels = ['ChatGPT','Google','Bing','Claude','Gemini','Perplexity'];
  const ticks = [0,30,61,91,119];
  const provider = get('provider'), mode = get('mode'), plot = get('plot'), slider = get('date');
  labels.forEach((name,i) => provider.add(new Option(name+' · '+providers[i], String(i))));
  get('controls').hidden = get('graph').hidden = false;
  const left = 59, top = 22, bottom = 211, last = rows.length - 1;
  function render() {
    const i = provider.selectedIndex;
    const series = rows.map(r => Number(r[i+1]));
    const monthly = ticks.slice(0,-1).map((start,n) => median(series.slice(start,ticks[n+1])));
    document.querySelectorAll('.summary b').forEach((b,n) => { b.textContent = pct(monthly[n]); });
    const change = 100 * (monthly[2] / monthly[0] - 1);
    get('change').textContent = labels[i] + ' · September to November · median share ' +
      (change < 0 ? 'down ' : 'up ') + Math.abs(change).toFixed(1) + '%';
    const rolling = series.map((_,n) => median(series.slice(Math.max(0,n-6), n+1)));
    const values = mode.value === 'median' ? rolling : series;
    const width = Math.max(190, plot.clientWidth), right = width-10, cap = Math.min(100,Math.max(...values)*1.05);
    const x = n => left + (right-left)*n/last, y = v => bottom - (bottom-top)*v/cap;
    plot.replaceChildren();
    plot.setAttribute('viewBox', '0 0 '+width+' 245');
    plot.setAttribute('aria-label',get('change').textContent+' · '+mode.selectedOptions[0].text);
    function shape(tag, attributes, label) {
      const node = document.createElementNS('http://www.w3.org/2000/svg',tag);
      for (const [key,value] of Object.entries(attributes)) node.setAttribute(key,value);
      if (label) node.textContent = label;
      plot.append(node);
      return node;
    }
    for (let n=0; n<=4; n++) {
      const value = cap*n/4, height = y(value);
      shape('line',{x1:left,x2:right,y1:height,y2:height,stroke:'#466170'});
      shape('text',{x:left-7,y:height+4,'font-size':12,'text-anchor':'end',fill:'#c9e7f4'},
        (n ? value.toFixed(cap>=10 ? 1 : cap>=1 ? 2 : 3) : '0')+'%');
    }
    ['Sep','Oct','Nov','Dec'].forEach((month,n) => {
      shape('text',{x:x(ticks[n]),y:233,'font-size':13,fill:'#c9e7f4'},month);
    });
    shape('polyline',{points:values.map((v,n) => x(n)+','+y(v)).join(' '),
      fill:'none',stroke:'#9de0f1','stroke-linejoin':'round','stroke-width':2.5});
    const mark = shape('line',{y1:top,y2:bottom,stroke:'#ffd4a5','stroke-dasharray':'3 3'});
    const dot = shape('circle',{r:5,fill:'#ffd4a5',stroke:'#102f42','stroke-width':2});
    function read() {
      const n = +slider.value;
      mark.setAttribute('x1',x(n)); mark.setAttribute('x2',x(n));
      dot.setAttribute('cx',x(n)); dot.setAttribute('cy',y(values[n]));
      const label = formatDate.format(new Date(rows[n][0])) + ' · Daily ' + pct(series[n]) +
        ' · Median ' + pct(rolling[n]);
      slider.setAttribute('aria-valuetext', label);
      get('reading').textContent = label;
    }
    plot.onclick = e => {
      slider.value = String(Math.round(last*(e.clientX-plot.getBoundingClientRect().left-left)/(right-left)));
      read();
    };
    slider.oninput = read;
    read();
  }
  provider.onchange = mode.onchange = render;
  render();
  if (window.ResizeObserver) new ResizeObserver(render).observe(plot);
}
fetch('daily-shares.csv',{credentials:'omit',referrerPolicy:'no-referrer'})
  .then(r => r.ok ? r.text() : '').then(drawChart).catch(() => {
    // The article includes the monthly figures and CSV links without JavaScript.
    get('controls').hidden = get('graph').hidden = true;
  });
