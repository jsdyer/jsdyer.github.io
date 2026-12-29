(() => {
  const root = document.getElementById('dd-instantfilm');
  const $ = selector => root.querySelector(selector);
  const films=[
    ['instax mini',46,62,'mini-12','https://www.instax.com/mini_12/en/spec/'],
    ['instax WIDE',99,62,'wide-300','https://www.fujifilm.com/ca/en/consumer/instax/cameras/wide300/film'],
    ['instax SQUARE',62,62,'sq-1','https://www.fujifilm.com/ca/en/consumer/instax/film'],
    ['Polaroid 600',77,79,'sun-660','https://support.polaroid.com/hc/en-us/articles/115012363647-What-are-Polaroid-photo-dimensions']
  ];
  const fields=[$('#if-a'),$('#if-b')],pos=$('#if-pos');
  let active=0;
  fields.forEach((el,i)=>{
    films.forEach(([name],j)=>el.add(new Option(name,j)));
    el.selectedIndex=i;el.onchange=()=>{active=i;draw();};
  });
  function draw(){
    const pair=fields.map(el=>films[el.selectedIndex]);
    const [name,w,h,,source]=pair[active], other=pair[1-active];
    const width=2.8*w,height=2.8*h, x=5+(450-width)*pos.value/100,y=(242-height)/2;
    for(const el of [$('#if-window'),$('#if-frame')]){
      for(const [attr,v] of Object.entries({x,y,width,height}))el.setAttribute(attr,v);
    }
    $('#if-toggle').textContent='Show '+(active?'A':'B');
    const pct=Math.round(100*(w*h/(other[1]*other[2])-1));
    const comparison=pct===0?'Same area.':Math.abs(pct)+'% '+(pct>0?'more':'less')+' area than '+(active?'A':'B')+'.';
    const fits=x<=99&&x+width>=359&&y<=49&&y+height>=185;
    $('#if-result').textContent=(active?'B':'A')+' · '+name+' · '+w+' × '+h+' mm. '+comparison+(fits?' Both fit!':'');
    $('#if-link').href='https://coolcode.ca/photolab/cameracabinet/#'+pair.map(f=>f[3]).join('/');
    $('#if-source').href=source;$('#if-source').textContent=name+' specifications';
  }
  $('#if-toggle').onclick=()=>{active=1-active;draw();};pos.oninput=draw;draw();
})();
