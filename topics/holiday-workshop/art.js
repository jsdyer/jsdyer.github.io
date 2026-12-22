// Draw at double resolution for a 6 × 4 inch print at 300 pixels per inch.
// Coordinates, controls and the exported image all use the same 900 × 600 scene.
(() => {
  const scenes = {
    christmas: {greeting:'Merry Christmas', options:[
      ['sky','Sky',['Northern lights','Blue hour','Midnight']],
      ['lights','Light strings',['Colourful','Warm white','Frost blue']],
      ['snow','Snowfall',74,0,200]
    ]},
    'mothers-day':{greeting:'Happy Mother’s Day',options:[
      ['tone','Flowers',['Wildflowers','Sunset','Lavender']],
      ['count','Stems',13,5,21],
      ['vase','Vase',['Cobalt','Terracotta','Pine green']]
    ]},
    canada:{greeting:'Happy Canada Day',options:[
      ['location','View',['Atlantic harbour','Mountain lake']],
      ['stars','Fireworks',['Maple red','Gold','Ocean blue','All colours']]
    ]},
    halloween:{greeting:'Happy Halloween',options:[
      ['eyes','Eyes',['Triangles','Wide awake','Sleepy']],
      ['nose','Nose',['Triangle','Diamond','Round']],
      ['mouth','Grin',['Two teeth','Zigzag','Surprised']],
      ['stencil','Picture',['Lantern at night','Black and white stencil']]
    ]}
  };
  const words = ['Cottage','Shop','House','Tree','Lighthouse'];
  function editor(panel,event) {
    const id=event.id, config=scenes[id];
    const christmas=id==='christmas', fireworks=id==='canada', pumpkin=id==='halloween';
    panel.innerHTML='<div class="studio"><div class="picture"><canvas width="1800" height="1200" role="img"></canvas><p class="hint"></p></div>'+
      '<div class="controls"><label>Greeting<input name="headline" maxlength="44"></label><label>From or a short note<input placeholder="Optional" name="note" maxlength="60"></label>'+
      config.options.map(([key,title,opts,min,max])=>Array.isArray(opts) ?
        '<label>'+title+'<select name="'+key+'">'+opts.map((v,i)=>'<option value="'+i+'">'+v+'</option>').join('')+'</select></label>' :
        '<label for="art-'+key+'">'+title+' <output for="art-'+key+'">'+opts+'</output><input id="art-'+key+'" name="'+key+'"  type="range" min="'+min+'" max="'+max+'" value="'+opts+'"></label>').join('')+
      (christmas ? '<fieldset><legend>Switch the lights</legend>'+words.map((v,i)=>'<button type="button" data-switch="'+i+'" aria-pressed="true">'+v+'</button>').join('')+'</fieldset>' : '')+
      '<div class="buttons edit">'+(fireworks?'<button type="button" data-add>Add burst</button><button type="button" data-undo>Undo</button>':'')+
      '<button type="button" data-mix>Surprise me</button><button type="button" data-reset>Reset</button></div>'+
      '<div class="buttons"><button type="button" class="primary" data-save>Save PNG ↓</button><button type="button" data-print>Print</button></div></div></div>'+
      '<p class="fine">The 1,800 × 1,200 picture fits a 6 × 4 inch print. Your words stay in this tab and the image you save.</p>';
    const $=s=>panel.querySelector(s), input=k=>$('[name="'+k+'"]'), value=k=>+input(k).value;
    const canvas=$('canvas'), c=canvas.getContext('2d');
    c.scale(2,2);
    const buttons=[...panel.querySelectorAll('[data-switch]')];
    let seed=53, state, lights, bursts;
    function random() { state=(state*16807)%2147483647;return state/2147483647; }
    const rect=(x,y,w,h,fill)=>{c.fillStyle=fill;c.fillRect(x,y,w,h);};
    function oval(x,y,a,b,fill,rot=0){
      c.beginPath();c.ellipse(x,y,a,b,rot,0,Math.PI*2);c.fillStyle=fill;c.fill();
    }
    function path(d,fill,stroke,width=1){
      const p=new Path2D(d);
      if(fill){c.fillStyle=fill;c.fill(p);}
      if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke(p);}
    }
    function gradient(y,h,items) {
      const g=c.createLinearGradient(0,y,0,h);
      items.forEach((col,i)=>g.addColorStop(i/(items.length-1),col));
      return g;
    }
    function glow(x,y,r,tint){
      const g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,tint);g.addColorStop(1,'transparent');
      rect(x-r,y-r,2*r,2*r,g);
    }
    function text(message,y,size,color,style='italic',font='Georgia,serif') {
      c.textAlign='center';c.fillStyle=color;
      do{c.font=style+' '+size+'px '+font;size--;}while(size>12&&c.measureText(message).width>816);
      c.fillText(message,450,y,816);
    }
    function pine(x,y,s,col,snow) {
      c.save();c.translate(x,y);c.scale(s,s);
      rect(-4,-13,8,14,'#452e35');
      for(let i=0;i<4;i++){
        const top=-70-i*22,w=45-i*7;
        path('M0 '+top+'l-'+w+' 56q'+w+' 12 '+w*2+' 0Z',col);
        if (snow) path('M0 '+top+'l-'+w+' 55q12 7 27 3L0 '+(top+29)+'l'+(w-6)+' 27 6-1Z','#daeafa');
      }
      c.restore();
    }
    function sky(s) {
      rect(0,0,900,600,gradient(0,364,[['#10244b','#175778','#81c1bc'],['#263672','#886996','#ffc395'],['#080f2a','#263666','#477491']][s]));
      if(s===0) {
        c.save();c.globalCompositeOperation='screen';
        for(let x=0;x<980;x+=2) {
          const h=155+36*Math.sin(x/85)+18*Math.cos(x/52);
          const g=gradient(h-125,h+50,['#32d8a400','#2febbb24','#73ffc34d','#53efa800']);
          path('M'+x+' '+(h+50)+'l-2 0 -90 -182h3Z',g);
        }
        c.restore();
      }
      for(let i=0;i<112;i++)oval(random()*900,random()*295,random()*1.6+.4,1.4,'#fffbe4cf');
    }
    function beacon(x,y,on) {
      c.save();c.translate(x,y);
      if(on)path('M0 -133L-340 -186 -340 -112Z',gradient(-180,-110,['#ffe79407','#fff8b63a','#ffe79408']));
      path('M-15 -119H15L27 0H-27Z','#fff0d6');path('M-19 -76H19L22-47H-22Z','#b4433b');
      rect(-23,-123,46,6,'#1a3037');rect(-14,-149,28,26,'#1b3037');rect(-10,-145,20,18,on?'#fff093':'#608096');
      path('M-22 -148L0 -165 22 -148Z','#b43a38');rect(-6,-24,12,24,'#203843');
      if(on)glow(0,-136,37,'#fff7a087');c.restore();
    }
    function winter(){
      const s=value('sky');sky(s);
      glow(760,111,83,'#fff4c33d');oval(760,111,37,37,'#ffedbd');
      path('M0 298Q140 188 308 306Q513 213 670 297Q800 235 900 260V420H0Z','#35577a');
      rect(0,303,900,240,gradient(303,493,['#5b93b2','#1e4362']));
      for(let i=0;i<70;i++)rect(random()*900,310+random()*110,15+random()*54,2,'#b2e6f184');
      path('M630 330Q760 265 900 297V357Q710 330 630 330','#233d55');
      path('M631 330Q761 264 900 297L900 310Q758 278 631 330','#c6e0f3');
      beacon(805,303,lights[4]);
      for(let i=0;i<16;i++)pine(2+i*41,356+random()*25,.53+random()*.65,'#123946',true);
      path('M0 404Q210 381 455 428T900 411V600H0Z','#ccdff1');
      const bulbs=[['#ff7263','#ffe47d','#4de7bf','#91b8ff'],['#ffe294','#fff3c4'],['#baf6ff','#8ed2ff','#ffffff']][value('lights')];
      function bulb(x,y,i){
        const color=bulbs[i%bulbs.length];
        glow(x,y,16,color+'96');oval(x,y,4.1,4.6,color);
      }
      function house(x,y,w,h,paint,on){
        c.save(); c.translate(x,y);
        const roof=h*.49;
        rect(w*.21,-h-roof*.92,w*.1,roof,'#8b5049');rect(w*.2,-h-roof*.92,w*.12,6,'#fcfcf0');
        path('M0 0V-'+h+'L'+w/2+' '+(-h-roof)+' '+w+' '+(-h)+'V0Z',paint);
        for(let j=-h+8;j<0;j+=8)rect(0,j,w,1,'#13293f30');
        const eaves='M-10 '+(-h+2)+'L'+w/2+' '+(-h-roof-6)+' '+(w+10)+' '+(-h+2);
        path(eaves,null,'#203342',20);path(eaves,null,'#edf4ff',11);
        function windowAt(a,b){
          if(on)glow(a,b,49,'#ffcf5180');
          rect(a-16,b-21,32,42,'#ffefd0');rect(a-13,b-18,26,36,on?'#ffcf65':'#193650');
          rect(a-1,b-19,2,37,'#98634f');rect(a-14,b-2,28,3,'#98634f');rect(a-20,b+19,40,5,'#fff');
        }
        windowAt(w*.5,-h+3);windowAt(w*.2,-38);windowAt(w*.8,-38);
        rect(w/2-17,-59,34,59,'#f5dfbd');rect(w/2-14,-56,28,56,'#143743');
        oval(w/2,-37,8,8,'#4b9769');oval(w/2+8,-20,2.8,2.8,'#ffb852');
        for(let i=0;i<15&&on;i++)bulb(i*w/14,-h+12-(roof+5)*(1-Math.abs(i-7)/7),i);
        c.restore();
      }
      house(33,457,170,122,'#a84139',lights[0]);
      house(219,437,174,137,'#2d7476',lights[1]);
      house(414,466,170,113,'#bb733b',lights[2]);
      path('M0 465Q175 434 414 469T900 439V600H0Z','#edf6fa');
      path('M260 600Q445 518 497 465Q450 511 36 600Z','#c3d9ef');
      pine(697,506,1.81,'#105246',true);
      if(lights[3]){
        for(let j=0;j<5;j++){
          const w=25+j*12, n=4+j*2;
          for(let i=0;i<n;i++)bulb(697-w+2*w*i/(n-1),311+j*37+13*Math.sin(i*Math.PI/(n-1)),i+j);
        }
        glow(697,258,51,'#ffe88890');
        path('M697 233L704 249 722 251 708 264 712 281 697 272 681 281 685 263 672 251 690 249Z','#ffe89a');
      }
      pine(884,507,1.2,'#14445a',true);pine(821,504,.82,'#133447',true);
      for(let i=0;i<value('snow');i++){
        const radius=1+random()*3.7;
        oval(random()*900,random()*535,radius,radius,'#ffffffbf');
      }
    }
    function bouquet(){
      rect(0,0,900,600,'#fff2d8');
      const colours=[['#cd4562','#dd9228','#815191','#ba3a35'],['#ee773f','#b02e3c','#eda921'],['#9367b7','#604486','#da92b8']][value('tone')];
      const count=value('count'), flowers=[];
      for(let i=0;i<count;i++){
        const t=i*2.4, r= Math.sqrt((i+.5)/count);
        const x=450+235*Math.cos(t)*r, y=253+108*Math.sin(t)*r;
        path('M450 476Q'+x+' 390 '+x+' '+y,null,'#3b7054',5);
        oval((x+450)/2,360+random()*36,45,11,'#498567',x<450?.5:-.5);
        flowers.push([x,y,29+random()*16]);
      }
      for(const [i,[x,y,r]] of flowers.entries()){
        const n=5+i%5;
        for(let k=0;k<n;k++){
          const t=k*Math.PI*2/n;
          oval(x+.58*r*Math.cos(t),y+.58*r*Math.sin(t),r*.62,r*.36,colours[i%colours.length],t);
        }
        oval(x,y,r*.34,r*.34,'#ffdc80');oval(x,y,r*.16,r*.16,'#693942');
      }
      const shade=['#275c8c','#a94633','#175c50'][value('vase')];
      oval(450,506,122,12,'#55382825');
      path('M383 376H517Q553 452 505 506H395Q347 448 383 376',shade);
      for(let i=0;i<8;i++)oval(387+i*18,420,5,14,'#fff2d8',.7);
      rect(375,370,150,10,shade);rect(375,388,150,5,'#ecb656');
    }
    function showFireworks(){
      sky(2);
      path('M0 370L140 299 220 329 387 267 447 317 565 289 697 349 832 275 900 311V440H0Z','#202d4b');
      rect(0,410,900,190,gradient(410,600,['#324d74','#091c37']));
      if(!value('location')) {
        for(let i=0;i<8;i++){
          const h=39+Math.floor(27*random());
          rect(i*85,411-h,82,h,['#905658','#345c6d','#b66f43'][i%3]);
          path('M'+i*85+' '+(411-h)+'l42 -36 40 36Z','#19213b');
          for(let j=0;j<3;j++)rect(i*85+13+22*j,423-h,11,16,'#ffdb84');
        }
        beacon(794,409,true);
      } else {
        for(let i=0;i<45;i++)pine(i*21,418,.25+random()*.6,'#101e30',false);
      }
      for (const [x,y,tone,r] of bursts){
        const col=['#ff7770','#fdd979','#76d8fc','#f896dc','#a5efc3'][tone];
        glow(x,y,r,col+'48');
        for(let i=0;i<42;i++){
          const angle=i*2*Math.PI/42,d=r*(.6+random()*.4);
          for(let j=1;j<=9;j++){
            const f=j/9, px=x+d*f*Math.cos(angle), py=y+d*f*Math.sin(angle)+f*f*18;
            oval(px,py,j*.32,j*.32,col);
          }
        }
        for(let i=0;i<13;i++)rect(x-20+random()*33,424+random()*80,5+random()*20,1.8,col+'aa');
      }
    }
    function lantern(){
      const stencil=value('stencil'), fill=stencil?'white':'#f79930',cut=stencil?'#111':'#ffef89';
      rect(0,0,900,600,stencil?'#fff':'#211635');
      if(!stencil){
        glow(450,324,406,'#fa884c77');
        path('M413 180L452 89 515 102 474 177Z','#5f8452');
        for(let i=-2;i<=2;i++)oval(450+i*69,311,129,188-8*Math.abs(i),i%2?'#dd661c':fill,i*.07);
      }
      for(const x of [346,554]){
        c.save();c.translate(x,258);
        if(!stencil)glow(0,0,105,'#ffda26aa');
        if(value('eyes')===1)oval(0,0,41,47,cut);
        else path(value('eyes')===0?'M-51 28L0-45 51 28Z':'M-51 9Q0-70 51 9Q0-21-51 9Z',cut);
        c.restore();
      }
      if(value('nose')===2) oval(450,318,21,21,cut);
      else path(value('nose')?'M450 284L482 314 450 345 418 314Z':'M450 292L477 337H423Z',cut);
      if(value('mouth')===2)oval(450,404,57,43,cut);
      else path(value('mouth')?'M276 351L341 390 375 363 408 395 450 365 495 395 526 367 562 389 624 354 570 439 531 415 500 452 452 418 402 451 371 417 340 439Z':'M276 344Q327 364 369 371V400H407V377H493V400H531V371Q573 364 624 344Q454 575 276 344Z',cut);
    }
    function draw(){
      state=seed;
      if(christmas)winter();
      else if(fireworks)showFireworks();
      else if(pumpkin)lantern();
      else bouquet();
      const plain=pumpkin&&value('stencil');
      if(!plain){
        text(input('headline').value,85,66,christmas||fireworks||pumpkin?'#fff6d4':'#89324d');
        text(input('note').value,565,34,christmas||id==='mothers-day'?'#163652':'#fff2cc','500','Georgia,serif');
      }
      input('note').disabled=input('headline').disabled=Boolean(plain);
      for(const r of panel.querySelectorAll('input[type=range]'))r.previousElementSibling.textContent=r.value;
      buttons.forEach((b,i)=>b.setAttribute('aria-pressed',String(lights[i])));
      if(fireworks)$('[data-undo]').disabled=!bursts.length;
      canvas.setAttribute('aria-label',plain?'Printable jack-o’-lantern stencil':event.title+' · '+input('headline').value+
        (christmas?' · Lights on in '+(words.filter((_,i)=>lights[i]).join(', ')||'none of the buildings') : fireworks?' · '+bursts.length+' bursts':''));
    }
    function reset() {
      seed=53; lights=[true,true,true,true,true];
      bursts=[[155,205,1,100],[430,191,0,122],[696,192,2,87]];
      input('headline').value=config.greeting;
      input('note').value='';
      for(const [key,,opts] of config.options)input(key).value=Array.isArray(opts)?0:opts;
      draw();
    }
    function add(x=120+Math.random()*660,y=125+Math.random()*170) {
      if(bursts.length>=30)bursts.shift();
      bursts.push([x,y,value('stars')===3?Math.floor(Math.random()*5):value('stars'),55+Math.random()*68]);
      draw();
    }
    $('.hint').textContent=christmas?'Tap a house, the tree or the lighthouse to switch its lights.':
      fireworks?'Tap the sky or use Add burst. Undo removes the last burst.':
      pumpkin?'Switch to the stencil to print just the shapes to cut out.':'Try another colour palette or shuffle the arrangement.';
    if(christmas||fireworks){
      canvas.className='interactive';
      canvas.onclick=e=>{
        const box=canvas.getBoundingClientRect(),x=(e.clientX-box.left)*900/box.width,y=(e.clientY-box.top)*600/box.height;
        if(fireworks){if(y<395)add(x,y);return;}
        if(y<120||y>528)return;
        const k=x<212?0:x<402?1:x<597?2:x<769?3:4;
        lights[k]=!lights[k];draw();
      };
    }
    if(fireworks){
      $('[data-add]').onclick=()=>add();
      $('[data-undo]').onclick=()=>{bursts.pop();draw();};
    }
    buttons.forEach((b,i)=>b.onclick=()=>{lights[i]=!lights[i];draw();});
    $('[data-reset]').onclick=reset;
    $('[data-mix]').onclick=()=>{
      seed=1+Math.floor(Math.random()*100000);
      for (const [key,,opts,min,max] of config.options) {
        if(key!=='stencil') input(key).value=Array.isArray(opts)?Math.floor(Math.random()*opts.length):min+Math.floor(Math.random()*(max-min+1));
      }
      if (christmas) lights=lights.map(()=>Math.random()>.16);
      if (fireworks) {
        bursts=[];
        for(let i=0;i<5;i++)add();
      }
      draw();
    };
    panel.addEventListener('input',draw);
    $('[data-save]').onclick=()=>canvas.toBlob(blob=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(blob);
      a.download='CoolCode-'+id+(pumpkin&&value('stencil')?'-stencil':'')+'.png';
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    },'image/png');
    reset();
  }
  window.HolidayActivities=Object.fromEntries(Object.keys(scenes).map(id=>[id,editor]));
})();
