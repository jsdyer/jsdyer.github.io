// A short race in the same three uniform strips as the cross-section.
export function floatCourse(root) {
  const $=id=>root.querySelector('#'+id);
  const scrub=$('river-sec'), play=$('river-start');
  let timer,model;
  const fixed=value=>value.toLocaleString('en-CA',{maximumFractionDigits:2});
  const length=10;
  function stop(){
    clearInterval(timer);
    timer=null;
    play.textContent=+scrub.value>0&&+scrub.value<+scrub.max?'Resume':'Release floats';
  }
  function draw(){
    const elapsed=+scrub.value;
    $('river-clock').textContent=fixed(elapsed)+' s';
    const widths=[5,model.strips[1].w,5];
    $('river-tracks').style.gridTemplateRows=widths.map(w=>w+'fr').join(' ');
    model.strips.forEach(({v},i)=>{
      const pct=Math.min(100,elapsed*v/length*100);
      $('float-'+i).style.left=pct+'%';
    });
    const centre=model.strips[1];
    const a=length/model.strips[0].v;
    const b=centre.v?length/centre.v:Infinity;
    $('river-race').textContent=b===Infinity?'The centre is still. Only the banks finish.':
      a===b?'Three-way tie.':(a<b?'Banks':'Centre')+' first, by '+fixed(Math.abs(a-b))+' s.';
    $('river-banks').textContent=fixed(a)+' s';
    $('river-mid').textContent=b===Infinity?'No finish':fixed(b)+' s';
    $('river-passed').textContent=fixed(model.total*elapsed)+' m³ through the section · '+fixed(centre.q*elapsed)+' m³ in the middle.';
    scrub.setAttribute('aria-valuetext',fixed(elapsed)+' seconds');
  }
  function seek(t){scrub.value=t;stop();draw();}
  scrub.oninput=()=>seek(scrub.value);
  $('river-bank').onclick=()=>seek(length/model.strips[0].v);
  $('river-end').onclick=()=>seek(scrub.max);
  $('river-zero').onclick=()=>seek(0);
  play.onclick=()=>{
    if(timer){stop();return;}
    if(scrub.value===scrub.max)scrub.value=0;
    const from=+scrub.value, then=performance.now();
    play.textContent='Pause';
    timer=setInterval(()=>{
      scrub.value=from+(performance.now()-then)/9000*scrub.max;
      draw();
      if(scrub.value===scrub.max)stop();
    },80);
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
  window.addEventListener('pagehide',stop);
  return m=>{
    model=m;
    stop();
    scrub.max=Math.ceil(Math.max(...m.strips.filter(s=>s.v>0).map(s=>length/s.v)));
    root.hidden=false;
    draw();
  };
}
