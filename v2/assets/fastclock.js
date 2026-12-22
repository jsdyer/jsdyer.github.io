(() => {
  const root = document.getElementById('dd-fastclock');
  const $ = selector => root.querySelector(selector);
  const rate=$('#fc-rate'),days=$('#fc-days');
  function draw(){
    const ppm=+rate.value,d=+days.value,offset=d*86400*ppm/1e6;
    const clock=new Date(43200000+Math.round(offset*1000)).toISOString().slice(11,23);
    $('#fc-ppm').textContent=(ppm>0?'+':'')+ppm.toFixed(1)+' ppm';
    $('#fc-elapsed').textContent=d+(d===1?' day':' days');
    $('#fc-read').textContent=clock;
    $('.fc-scale i').style.left=(50+ppm*2.5)+'%';
    $('#fc-second').disabled=!ppm;
    $('#fc-delta').textContent=ppm?Math.abs(offset).toFixed(3)+' s '+(ppm>0?'ahead':'behind')+
      ' · one second every '+(1e6/86400/Math.abs(ppm)).toFixed(2)+' days.':'In sync · no rate error.';
  }
  $('#fc-second').onclick=()=>{days.value=Math.ceil(1e6/86400/Math.abs(rate.value));draw();};
  $('#fc-year').onclick=()=>{days.value=365;draw();};
  $('#fc-sync').onclick=()=>{rate.value=0;draw();};
  rate.oninput=days.oninput=draw;draw();
})();
