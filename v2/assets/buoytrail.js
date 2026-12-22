(() => {
  const root = document.getElementById('dd-buoytrail');
  const $ = selector => root.querySelector(selector);
  const data = JSON.parse($('script[type="application/json"]').textContent);
  const picker=$('#bt-track'), step=$('#bt-step'), play=$('#bt-play');
  const rad=Math.PI/180000;
  let points, route, timer, turn;
  function km(a,b){
    const h=Math.sin((a[1]-b[1])*rad/2)**2 + Math.cos(a[1]*rad)*Math.cos(b[1]*rad)*Math.sin((a[2]-b[2])*rad/2)**2;
    return 12742.0176*Math.asin(Math.sqrt(Math.min(1,h)));
  }
  const stamp=p=>new Date(Date.UTC(1990,0,1,p[0])).toISOString().slice(0,13);
  function render(){
    const i=+step.value,p=points[i],at=stamp(p);
    $('#bt-float').setAttribute('transform','translate('+route[i]+')');
    $('#bt-wake').setAttribute('points',route.slice(0,i+1).join(' '));
    $('#bt-line').setAttribute('d','M'+route[0]+' L'+route[i]);
    $('#bt-path').textContent=p.along.toFixed(1)+' km';
    $('#bt-away').textContent=p.away.toFixed(1)+' km';
    $('#bt-time').textContent=at.slice(5).replace('T',' · ')+':00';
    step.setAttribute('aria-valuetext',at.replace('T',' ')+':00 UTC');
    $('#bt-link').href='https://coolcode.ca/drifttracks/?buoy='+picker.value+'&at='+at;
    const last=points[Math.max(i-8,0)], delta=p.away-last.away;
    const change=Math.abs(delta)<.05?'about the same distance from':
      Math.abs(delta).toFixed(1)+' km '+(delta<0?'closer to':'farther from');
    $('#bt-caption').textContent=i<8?'Use the slider to follow the first day.':
      'Last 24 h · '+(p.along-last.along).toFixed(1)+' km travelled, now '+change+' the start.';
  }
  function stop(){
    clearInterval(timer);timer=null;
    play.textContent=+step.value>0&&+step.value<points.length-1?'Resume':'Replay';
    $('#bt-caption').setAttribute('aria-live','polite');
  }
  function init(){
    points=data[picker.value];
    const xs=points.map(p=>p[2]),ys=points.map(p=>p[1]);
    const mid=a=>(Math.min(...a)+Math.max(...a))/2, dx=Math.cos(mid(ys)*rad);
    const scale=Math.min(407/((Math.max(...xs)-Math.min(...xs))*dx),166/(Math.max(...ys)-Math.min(...ys)));
    const cx=mid(xs),cy=mid(ys);
    turn=8;
    route=points.map((p,i)=>{
      p.along=i?points[i-1].along+km(p,points[i-1]):0;
      p.away=km(points[0],p);
      if(i>8&&p.away-points[i-8].away<points[turn].away-points[turn-8].away)turn=i;
      return (240+(p[2]-cx)*scale*dx).toFixed(1)+','+(119-(p[1]-cy)*scale).toFixed(1);
    });
    $('#bt-label').textContent=picker.value;
    $('#bt-whole').setAttribute('points',route.join(' '));
    $('#bt-start').setAttribute('cx',route[0].split(',')[0]);
    $('#bt-start').setAttribute('cy',route[0].split(',')[1]);
    step.max=points.length-1;step.value=step.max;stop();render();
  }
  play.onclick=()=>{
    if(timer){stop();return;}
    if(step.value===step.max)step.value=0;
    play.textContent='Pause';$('#bt-caption').setAttribute('aria-live','off');render();
    timer=setInterval(()=>{
      if(root.hidden||document.hidden){stop();return;}
      step.value=+step.value+5;render();if(step.value===step.max)stop();
    },95);
  };
  $('#bt-turn').onclick=()=>{step.value=turn;stop();render();};
  step.oninput=()=>{stop();render();};picker.onchange=init;init();
})();
