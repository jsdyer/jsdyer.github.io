(() => {
  const el = key => document.getElementById('pc-' + key);
  const {rows, start, leaf} = JSON.parse(el('data').textContent);
  const params = new URLSearchParams(location.search);
  const card = el('card');
  let ctx = card.getContext('2d');
  let current = rows.find(r => r.id === params.get('fact')) || rows.find(r => r.id === start);
  const paper = '#fff7df', ink = '#173832';

  // Original travel illustrations in a 900 × 260 drawing area. Every mark
  // uses fixed geometry so the full-size print matches its scene thumbnail.
  function rect(fill,x,y,w,h) { ctx.fillStyle=fill; ctx.fillRect(x,y,w,h); }
  function path(fill,d) { ctx.fillStyle=fill; ctx.fill(new Path2D(d)); }
  function circle(fill,x,y,r) {
    ctx.fillStyle=fill; ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2); ctx.fill();
  }
  function sky(top,bottom) {
    const g=ctx.createLinearGradient(0,0,0,210);
    g.addColorStop(0,top); g.addColorStop(1,bottom); rect(g,0,0,900,260);
  }
  function fir(x,y,h,fill) {
    ctx.save(); ctx.translate(x,y); ctx.scale(h/100,h/100);
    path(fill,'M0 -100L10 -70H6L17 -50H10L22 -27H14L29 -5H3V0H-3V-5H-29L-14 -27H-22L-10 -50H-17L-6 -70H-10Z');
    ctx.restore();
  }
  function ripples(x,y,w,fill) {
    for(let i=0;i<23;i++) rect(fill,x+Math.sin(i*7)*w*.29,y+i*3.3,w*(.12+.15*Math.cos(i*2.3)),1.6);
  }
  function gulls(x,y,fill) {
    ctx.save();ctx.translate(x,y);
    for(const [a,b,s] of [[0,0,1],[44,-18,.72],[-37,14,.52]]) {
      ctx.save();ctx.translate(a,b);ctx.scale(s,s);
      path(fill,'M-19 -7Q-5 -7 0 0Q6 -8 19 -7Q5 -4 0 5Q-6 -4 -19 -7');
      ctx.restore();
    }
    ctx.restore();
  }
  function lake() {
    sky('#74c7ca','#ffe7a5'); circle('#fff9c6',545,92,58);
    path('#538f8c','M0 47Q115 28 276 113T592 124T900 79V200H0');
    path('#28686a','M0 105Q107 76 305 152T667 139T900 130V200H0');
    for(let i=0;i<155;i++) fir(i*6,181,14+10*Math.sin(i*3)+Math.abs(i-75)*.48,'#174b4e');
    rect('#288b90',0,181,900,80); rect('#7bc3af',0,181,900,4);
    ripples(527,185,235,'#f7db88');ripples(186,190,300,'#96d0b1');
    path('#113941','M0 170L136 209L246 231L302 260H0M900 194L838 213L735 245L686 260H900');
    for(const [x,y,h] of [[18,200,220],[62,209,166],[113,212,116],[149,221,77],[193,233,61],[811,237,78],[857,225,141],[899,212,177]]) fir(x,y,h,'#113941');
    path('#862e23','M362 207Q425 226 489 207L474 225H379Z');
    path('#ef6037','M365 210Q425 228 486 210L479 218H372Z');
    path('#183b40','M419 216L421 195L430 192L439 218Z');
    circle('#183b40',426,187,6);
    path('#efb447','M429 200L460 236L455 238L448 226L427 202Z');
    gulls(348,67,'#19494c');
  }
  function coast() {
    sky('#524475','#ffac73');circle('#ffdf99',576,154,69);
    path('#875372','M0 162L88 147L192 174L402 187L715 170L805 154L900 168V210H0');
    rect('#214769',0,189,900,71);
    ripples(556,192,240,'#ffb36c');ripples(740,198,300,'#6396ab');
    path('#fff6bd66','M241 69L900 119V36Z');
    path('#192f45','M0 145L102 166L226 160L337 194L355 213L449 237L470 260H0');
    path('#a85a50','M0 145L102 166L226 160L337 194L260 186L203 174L98 178Z');
    path('#fdf2cc','M210 90H247L265 176L194 168Z');
    path('#bca8b6','M210 90H222L218 171L194 168Z');
    path('#d94b34','M204 120L254 123L258 145L200 142Z');
    rect('#172b42',199,84,60,8);rect('#172b42',211,59,35,25);
    rect('#ffdc68',215,62,27,18);rect('#172b42',227,60,3,22);
    path('#b53335','M202 60L229 42L255 60Z');rect('#172b42',228,34,2,11);
    rect('#172b42',228,152,10,21);
    rect('#ffedbf',103,144,69,24);path('#c64138','M96 145L110 129H166L179 145Z');
    for(const x of [114,135,155]) rect('#192f45',x,150,6,9);
    gulls(397,113,'#22273e');
  }
  function prairie() {
    sky('#78bfd3','#ffdf98');circle('#fff6c5',565,111,53);
    path('#ffefd3','M-5 46Q51 27 90 49Q139 42 169 73H-5M367 88Q394 68 446 82L489 94H343');
    path('#7e985e','M0 174Q239 155 434 171T900 150V260H0');
    path('#ecc343','M0 195L900 172V260H0');
    path('#b87526','M0 218L369 191L0 234M129 260L415 190L264 260M530 187L890 260H745Z');
    path('#ffee97','M332 260L466 188L425 260M574 185L900 216V232Z');
    path('#993f27','M177 175V72L202 49H255L284 70V174Z');
    path('#d45e37','M177 175V72L202 49L228 72V175Z');
    path('#793527','M165 73L202 43L253 43L294 73H282L253 51H203L176 73Z');
    rect('#763d2d',193,135,21,40);rect('#f8d490',195,80,11,14);
    rect('#f7dfa6',241,95,31,14);rect('#95472e',251,100,11,4);
    rect('#f4d482',284,137,72,35);path('#4d5044','M279 138L292 121H341L361 138Z');
    for(const x of [302,327]) rect('#70472b',x,151,10,21);
    for(let i=0;i<6;i++) {
      const x=399+i*41,h=34-i*4;
      rect('#374841',x,173-h,2,h);rect('#374841',x-5,177-h,12,2);
    }
    gulls(705,110,'#344c48');
  }
  function north() {
    sky('#15224d','#645096');
    for(let i=1;i<160;i++) circle('#fffbe1',(i*197)%899,(i*i*43)%173,.5+i%4*.23);
    const g=ctx.createLinearGradient(0,0,0,157);
    g.addColorStop(0,'#54e3c900');g.addColorStop(.56,'#3bd7b28c');g.addColorStop(1,'#ceff85');
    path(g,'M-10 0H900V49Q654 188 469 71T184 94Q115 162 -10 138Z');
    path(g,'M-10 0H900V19Q742 156 512 51Q413 4 275 92T-10 86Z');
    path('#7499b9','M0 156L125 91L234 173L369 145L426 161L595 114L677 148L759 126L900 155V260H0');
    path('#ecf7fa','M74 119L125 91L167 123L126 109L112 121L112 109M533 132L595 114L629 128L594 124L579 131L581 123');
    path('#253b63','M0 158L208 188L483 176L698 167L900 135V260H0');
    path('#b7d6eb','M0 213Q324 168 573 199T900 181V260H0');
    path('#618ab5','M0 209Q106 217 235 228T564 260H0M900 184Q814 228 611 260H900');
    for(const [x,y,h] of [[11,228,164],[63,225,119],[102,224,167],[158,230,79],[202,229,63],[716,240,73],[765,224,121],[826,214,91],[880,217,142]]) fir(x,y,h,'#122c4b');
    rect('#543344',400,170,88,35);path('#e8eff7','M385 175L408 149H474L502 175Z');
    for(const x of [413,455]) rect('#ffbc59',x,181,13,13);
    path('#ffeab9','M413 205H426L382 241H350M455 205H468L448 241H416');
  }
  const scenes = {lake:['Still water',lake], coast:['Beacon',coast], prairie:['Harvest',prairie], north:['Aurora',north]};
  let scene = Object.hasOwn(scenes,params.get('scene')) ? params.get('scene') : 'lake';

  function stamp() {
    ctx.save();ctx.translate(841,55);ctx.rotate(.09);
    rect(paper,-34,-37,68,74);
    for(let x=-32;x<=32;x+=8) for(const y of [-37,37]) circle('#c8c5b6',x,y,1.8);
    rect('#b42f29',-27,-30,54,60);rect(paper,-25,-28,50,56);
    ctx.save();ctx.translate(-18,-23);ctx.scale(.037,.037);path('#be302b',leaf);ctx.restore();
    ctx.fillStyle=ink;ctx.font='bold 11px Arial';ctx.textAlign='center';ctx.fillText('CANADA',0,22);
    ctx.restore();
  }

  function wrap(text,width) {
    const lines=[];
    let line='';
    for(const word of text.trim().split(/\s+/u)) {
      if(ctx.measureText(line+' '+word).width>width && line) { lines.push(line);line=''; }
      // Preserve long unbroken names and signatures without clipping.
      for(const char of word) {
        if(ctx.measureText(line+char).width>width && line) {lines.push(line);line='';}
        line+=char;
      }
      line+=' ';
    }
    if(line.trim()) lines.push(line.trim());
    return lines;
  }
  function block(text,style,max,top,bottom,colour) {
    ctx.fillStyle=colour;
    for(let size=max;size>=10;size--) {
      ctx.font=style.replace('SIZE',size+'px');
      const lines=wrap(text,796);
      const leading=size*1.16;
      if(lines.length*leading>bottom-top) continue;
      const first=(top+bottom-(lines.length-1)*leading)/2+size*.31;
      lines.forEach((line,i)=>ctx.fillText(line.trim(),52,first+i*leading));
      return;
    }
    throw Error('Postcard text exceeds the print area');
  }

  function draw() {
    const note=el('note').value.trim();
    rect(paper,0,0,900,600);
    ctx.save();ctx.beginPath();ctx.rect(0,0,900,260);ctx.clip();scenes[scene][1]();stamp();ctx.restore();
    ctx.textAlign='left';
    block(current.topic.toLocaleUpperCase('en-CA')+'   /   COOLCODE.CA','bold SIZE Arial',17,276,305,'#396251');
    block(current.fact,'SIZE Georgia, serif',36,311,note?443:502,ink);
    if(note) block(note,'italic SIZE Georgia, serif',25,448,508,'#9b3a25');
    rect('#a9b39e',52,518,796,1);
    const proof='coolcode.ca'+current.permalink;
    block('Source · '+current.publisher,'SIZE Arial',17,527,554,ink);
    block(proof,'bold SIZE Arial',19,554,582,ink);
    prepareShare();
    card.setAttribute('aria-label',[scenes[scene][0]+' illustration',current.topic,current.fact,note,current.publisher,proof].filter(Boolean).join('. '));
  }

  function update() {
    el('copy').textContent=current.fact;
    el('edition').textContent=current.snapshot;
    el('proof').href=current.permalink;
    el('record').href=current.record;
    el('source').href=current.source;
    el('source').textContent=current.publisher;
    const url=new URL(location.pathname,location.origin);
    if(document.querySelector('meta[name=coolcode-postcard-previews]')) {
      url.pathname=url.pathname.replace(/(index\.html)?$/, '')+'share/'+current.id+'/'+scene+'/';
    } else url.search=new URLSearchParams({fact:current.id,scene});
    el('blank').href=url.href;
    el('manual').hidden=true;
    const text=encodeURIComponent(message());
    el('email').href='mailto:?subject='+encodeURIComponent(current.title)+'&body='+encodeURIComponent(message().replace(/\r?\n/g,'\r\n'));
    el('whatsapp').href='https://wa.me/?text='+text;
    el('facebook').href='https://www.facebook.com/sharer/sharer.php?u='+encodeURIComponent(url.href);
    // UTF-16 length safely overestimates Bluesky's 300 grapheme limit.
    // Keep a long discovery intact on the linked card rather than cutting it mid-sentence.
    const candidates=[current.fact,current.title].map(value=>value+'\n\n');
    const socialText=fits=>(candidates.find(fits) || '')+url.href;
    const post=socialText(prefix=>prefix.length+url.href.length<=300);
    el('bluesky').href='https://bsky.app/intent/compose?text='+encodeURIComponent(post);
    el('bluesky-preview').textContent=post;
    el('preview-link').href=url.href;
    // X counts the card URL as 23. Budget two for non-Latin characters
    // outside the basic single-weight range, including emoji.
    const tweet=socialText(prefix=>prefix.replace(/[^\u0000-\u10ff]/gu,'xx').length+23<=280);
    el('x').href='https://twitter.com/intent/tweet?text='+encodeURIComponent(tweet);
    el('status').textContent='';
    draw();
  }
  const topics=[...new Set(rows.map(r=>r.topic))].sort((a,b)=>a.localeCompare(b,'en-CA'));
  for(const topic of topics) el('topic').add(new Option(topic,topic));
  function choose(row) {
    current=row;
    el('topic').value=row.topic;
    el('fact').replaceChildren();
    for(const item of rows.filter(r=>r.topic===row.topic)) el('fact').add(new Option(item.title,item.id));
    el('fact').value=row.id;
    update();
  }
  el('topic').onchange=()=>choose(rows.find(r=>r.topic===el('topic').value));
  el('fact').onchange=()=>choose(rows.find(r=>r.id===el('fact').value));
  el('random').onclick=()=>{
    const offset=1+Math.floor(Math.random()*(rows.length-1));
    choose(rows[(rows.indexOf(current)+offset)%rows.length]);
  };
  for(const [id,[label,paint]] of Object.entries(scenes)) {
    const tile=document.createElement('label');
    const image=document.createElement('canvas');
    image.width=432;image.height=125;image.setAttribute('aria-hidden','true');
    ctx=image.getContext('2d');ctx.scale(.48,.48);paint();
    const radio=document.createElement('input');
    radio.type='radio';radio.name='scene';radio.value=id;radio.checked=id===scene;
    radio.onchange=()=>{scene=id;update();};
    tile.append(image,radio,label);el('scene').append(tile);
  }
  ctx=card.getContext('2d');ctx.scale(2,2);
  el('note').oninput=()=>{el('status').textContent='';draw();};
  el('save').onclick=()=>{
    const name=filename();
    card.toBlob(blob=>{
      if(!blob) {el('status').textContent='Could not make a PNG. Try printing instead.';return;}
      const url=URL.createObjectURL(blob);
      const a=document.createElement('a');a.href=url;a.download=name;a.click();
      setTimeout(()=>URL.revokeObjectURL(url),60000);
      el('status').textContent='Look for '+name+' in Downloads. You can drag it into Quick Share or attach it to a post.';
    },'image/png');
  };
  function message() { return current.fact+'\n\n'+el('blank').href; }
  const status=text=>{el('status').textContent=text;};
  async function copy(text) {
    el('manual').hidden=true;
    try {
      await navigator.clipboard.writeText(text);
      status('Copied. Paste it into your message or post.');
    } catch {
      const field=el('manual');
      field.value=text;field.hidden=false;field.focus();field.select();
      status('Copy the selected text, then paste it into your message.');
    }
  }
  el('link').onclick=()=>copy(el('blank').href);
  el('message').onclick=()=>copy(message());
  el('copy-bluesky').onclick=()=>copy(el('bluesky-preview').textContent);
  const png=()=>new Promise((resolve,reject)=>card.toBlob(blob=>blob?resolve(blob):reject(Error('PNG unavailable')),'image/png'));
  const filename=()=>'coolcode-'+current.id+'-'+scene+'.png';
  if(navigator.clipboard?.write && window.ClipboardItem && (ClipboardItem.supports?.('image/png') ?? true)) {
    el('image').hidden=false;
    el('image').onclick=async()=>{
      try {
        await navigator.clipboard.write([new ClipboardItem({'image/png':png()})]);
        status('Picture copied with any note. Paste it into your message or post.');
      } catch {status('Could not copy the picture. Save the PNG and attach it instead.');}
    };
  }
  // Encode before the click so native sharing runs during the user gesture.
  // Never replace a requested image with a text link. Some Windows targets
  // accept a share but drop the attachment, so keep the download visible.
  const button=el('share');
  let prepared=null, revision=0;
  function prepareShare() {
    if(!navigator.share || !navigator.canShare) return;
    const version=++revision, name=filename();
    prepared=null;
    button.disabled=true;
    card.toBlob(blob=>{
      if(version!==revision) return;
      try {
        if(!blob) throw Error('PNG unavailable');
        const file=new File([blob],name,{type:'image/png'});
        if(!navigator.canShare({files:[file]})) throw Error('File sharing unavailable');
        prepared=file;
        button.hidden=false;
        el('gmail-share').hidden=false;
        button.disabled=false;
      } catch {button.hidden=true;el('gmail-share').hidden=true;}
    },'image/png');
  }
  button.onclick=async()=>{
    if(!prepared) return;
    const version=revision, file=prepared;
    try {
      status('Choose an app to send '+file.name+'.');
      await navigator.share({files:[file]});
      if(version===revision) status('Check that your app received the picture. If it opened empty, save the PNG and attach the file.');
    } catch(error) {
      if(version===revision) status(error.name==='AbortError' ? 'Sharing closed. You can still save the PNG.' : 'Could not share the picture. Save the PNG and attach it in your app.');
    }
  };
  if(navigator.share) {
    const link=document.createElement('button');
    link.type='button';link.id='pc-share-link';link.textContent='Share link';
    el('link').before(link);
    link.onclick=async()=>{
      try {await navigator.share({title:current.title,text:current.fact,url:el('blank').href});}
      catch(error) {if(error.name!=='AbortError') status('Copy the card link and paste it into your app.');}
    };
  }
  choose(current);
  el('desk').hidden=false;
})();
