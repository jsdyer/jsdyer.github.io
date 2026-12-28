(() => {
  const root = document.getElementById('dd-starlines');
  const $ = selector => root.querySelector(selector);
  const data = JSON.parse($('script[type="application/json"]').textContent);
  const period=$('#sl-period'),line=$('#sl-line');
  function draw(){
    const days=+period.value,first=data[0], idx=+line.value;
    let total=0;
    $('#sl-marks').innerHTML=data.map(p=>{
      const phase=(first[3]+(p[2]-first[2])/days)%1;
      const diff=Math.abs(phase-p[3]);
      total+=Math.min(diff,1-diff);
      const mark=p[1]<'1923'?'<circle r="5.6" fill="#ffca74"/>':'<path d="M0-7L7 0 0 7-7 0Z" fill="#89effc"/>';
      return '<g transform="translate('+(57+373*phase)+' '+(110-p[idx]*.36)+')" stroke="#15152d"><title>Plate '+p[0]+' · '+p[idx]+' km/s</title>'+mark+'</g>';
    }).join('');
    $('#sl-days').textContent=days.toFixed(5)+' days';
    $('#sl-error').textContent='Average gap from published phases · '+(100*total/data.length).toFixed(2)+'% of a cycle.';
    $('#sl-link').href='https://coolcode.ca/sciencearcade/plaskettplates/?view=trial&plate=7282&line='+(idx===4?'he':'h')+'&period='+days.toFixed(5);
  }
  $('#sl-fit').onclick=()=>{period.value=14.39625;draw();};
  $('#sl-rough').onclick=()=>{period.value=14.4;draw();};
  $('#sl-reset').onclick=()=>{period.value=14.55;line.value=4;draw();};
  period.oninput=line.onchange=draw;draw();
})();
