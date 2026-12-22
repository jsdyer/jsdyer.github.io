(() => {
  const root = document.getElementById('dd-icebalance');
  const $ = selector => root.querySelector(selector);
  const data = JSON.parse($('script[type="application/json"]').textContent);
  const year=$('#ib-year'), names=['Peyto','Place'], sites=[data['57'],data['41']];
  const max=Math.max(...sites.flatMap(s=>Object.values(s).map(([n])=>Math.abs(n))));
  function draw(){
    const y=+year.value, values=sites.map(s=>s[y]?.[0]);
    $('#ib-date').textContent=y;
    $('#ib-back').disabled=y===+year.min;$('#ib-forward').disabled=y===+year.max;
    $('#ib-bars').innerHTML=values.map((n,i)=>{
      const text=n==null?'No annual value':(n>0?'+':'')+n.toFixed(3)+' m';
      const mark=n==null?'':'<div class="ib-track"><span class="'+(n<0?'ib-loss':'')+'" style="width:'+Math.abs(n)*50/max+'%"></span></div>';
      return '<section><strong>'+names[i]+' Glacier <span>'+text+'</span></strong>'+mark+'</section>';
    }).join('');
    const notes=sites.map(s=>s[y]?.[1]);
    $('#ib-note').textContent=notes.map((n,i)=>names[i]+': '+(n|| (values[i]==null?'No annual value.':'No additional note.'))).join(' ');
    const flag=notes.some(n=>n&&/preliminary|flag|estimat/i.test(n));
    const verdict=values.some(n=>n==null)?'A missing survey value is different from zero.':
      values.every(n=>n>0)?'Both gained mass.':values.every(n=>n<0)?'Both lost mass.':'The glaciers did not both gain or both lose mass.';
    $('#ib-answer').textContent=verdict+(flag?' See the survey notes for qualifications.':'');
    $('#ib-link').href='https://coolcode.ca/glacierledger/?site=57&compare=41&year='+y+'&edition=2026-02-10';
  }
  function go(y){year.value=y;draw();}
  $('#ib-forward').onclick=()=>go(+year.value+1);$('#ib-back').onclick=()=>go(+year.value-1);
  $('#ib-find').onclick=()=>go(Object.keys(sites[0]).reverse().find(y=>sites.every(s=>s[y]?.[0]>0)));
  $('#ib-missing').onclick=()=>go(2014);
  year.oninput=draw;draw();
})();
