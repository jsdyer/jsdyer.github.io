(() => {
  const root = document.getElementById('dd-lastinning');
  const $ = selector => root.querySelector(selector);
  const data = JSON.parse($('script[type="application/json"]').textContent);
  const picker=$('#li-game');
  const names={PHI:'Philadelphia',TOR:'Toronto',CHA:'Chicago',ATL:'Atlanta',MON:'Montréal',NYN:'New York',LAN:'Los Angeles'};
  let step;
  function draw(){
    const id=picker.value, home=id.slice(0,3), year=id.slice(3,7);
    const [away,a,h]=data[id], teams=[away,home], lines=[a,h];
    const end=a.length*2-Number(h.endsWith('x'));
    const total=[0,0];
    $('#li-away').textContent=away;$('#li-home').textContent=home;
    const columns=[...a].map((_,i)=>'<th scope="col">'+(i+1)+'</th>').join('');
    const rows=lines.map((line,t)=>{
      const cells=[...line].map((n,i)=>{
        const k=2*i+t+1;
        if(k<=step)total[t]+=Number(n);
        return '<td'+(k===step?' class="li-lit"':'')+'>'+(k<=step?n:step===end?'×':'·')+'</td>';
      });
      return '<tr><th scope="row">'+teams[t]+'</th>'+cells.join('')+'</tr>';
    });
    $('table').innerHTML='<thead><tr><th scope="col">Inn.</th>'+columns+'</tr></thead><tbody>'+rows.join('')+'</tbody>';
    $('#li-a').textContent=total[0];$('#li-h').textContent=total[1];
    const lead=total[0]===total[1]?'Tied':names[teams[+(total[1]>total[0])]]+(step===end?' wins':' leads');
    const now=step===end?'Final':(step%2?'Bottom':'Top')+' of '+(Math.floor(step/2)+1)+' · '+names[teams[step%2]]+' up';
    $('#li-status').textContent=now+'. '+lead+' '+Math.max(...total)+'–'+Math.min(...total)+'.';
    $('#li-next').disabled=step===end;$('#li-before').disabled=step===0;
    $('#li-link').href='https://coolcode.ca/ballparkdiary/#game='+id;
    $('#li-box').href='https://www.retrosheet.org/boxesetc/'+year+'/B'+id.slice(7)+home+year+'.htm';
  }
  $('#li-before').onclick=()=>{step--;draw();};
  $('#li-next').onclick=()=>{step++;draw();};
  picker.onchange=$('#li-reset').onclick=()=>{step=0;draw();};
  step=17;draw();
})();
