(() => {
  const root = document.getElementById('dd-chargecurve');
  const $ = selector => root.querySelector(selector);
  const resistor=$('#cv-r'),cap=$('#cv-c'),run=$('#cv-run');
  const tau=()=>resistor.value*cap.value/1000;
  const volts=t=>-5*Math.expm1(-t/tau());
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  let frame;
  function pin(t){
    $('#cv-dot').setAttribute('cx',32+80*t);
    $('#cv-dot').setAttribute('cy',162-30*volts(t));
    $('#cv-live').textContent=volts(t).toFixed(2)+' V';
  }
  function stop(){cancelAnimationFrame(frame);frame=null;run.textContent=motion.matches?'Show at 5 s':'Run trace';}
  function draw(){
    stop();
    const time=tau()*Math.log(10);
    $('#cv-ohms').textContent=resistor.value+' kΩ';
    $('#cv-curve').setAttribute('d',Array.from({length:301},(_,i)=>{
      const t=i/60;return (i?'L':'M')+(32+80*t)+' '+(162-30*volts(t));
    }).join(''));
    $('#cv-result').textContent=time.toFixed(3)+' s to 90% · '+(Math.abs(time-2)<=.1?'On target!':time>2?'Too slow.':'Too quick.');
    pin(Math.min(5,time));
  }
  run.onclick=()=>{
    if(frame){stop();return;}
    const start=performance.now();
    if(motion.matches){
      const end=run.textContent!=='Back to 0 s';
      pin(end?5:0);run.textContent=end?'Back to 0 s':'Show at 5 s';return;
    }
    run.textContent='Stop';
    function tick(now){
      const t=Math.max(0,Math.min(5,(now-start)/1000));pin(t);
      if(t===5||root.hidden||document.hidden)stop();else frame=requestAnimationFrame(tick);
    }
    frame=requestAnimationFrame(tick);
  };
  $('#cv-hint').onclick=()=>{$('#cv-result').textContent=+cap.value===22?'Try a larger capacitor. This one charges too quickly even at 30 kΩ.':'Try a resistance close to '+(2000/Math.log(10)/cap.value).toFixed(1)+' kΩ.';};
  $('#cv-reset').onclick=()=>{resistor.value=10;cap.value=100;draw();};
  motion.addEventListener('change',draw);
  resistor.oninput=cap.onchange=draw;draw();
})();
