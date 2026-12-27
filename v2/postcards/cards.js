// Keep the two original scans in sync with Ephemera Atlas Stereo Desk.
// Check left-eye crop bounds and the LOC item record when replacing a scan.
// Toronto links and plate credits come from the map comparison manifest.
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const canvas = $('picture'), ctx = canvas.getContext('2d');
  const ink = '#183f40', red = '#ae3827', paper = '#fff5dd';
  const maps = '../assets/map-plates/';
  const places = {
    toronto:['front-street-rail-yards','Front Street rail yards'],
    yards:['front-street-rail-yards','Front Street rail yards'],
    island:['toronto-island','Toronto Island'],
    king:['king-and-church','King and Church']
  };
  let current, image, generation = 0, custom, atlas;

  function niagara(bridge) {
    const id = bridge ? '2017659422' : '2017659417';
    const file = bridge ? '1s08061' : '1s08056';
    const record = 'www.loc.gov/pictures/item/' + id + '/';
    return {
      file:file + '.jpg', place:'Niagara Falls', mark:'NIAGARA',
      crop:bridge ? [126,49,388,409] : [101,64,408,407],
      title:bridge ? 'New suspension bridge. Niagara Falls' : 'Niagara Falls',
      alt:bridge ? 'A pedestrian on the suspension bridge, with its cables leading to a distant tower.' :
        'White water rolls towards the camera below a tree-lined bank.',
      detail:'This is a crop of the left photograph on a stereograph. The Library of Congress dates the card between 1860 and 1930 and reports no known restrictions on publication.',
      credit:'Library of Congress  ·  LC-DIG-stereo-' + file + '  ·  detail',
      reference:record,
      links:[['Compare both views in Ephemera Atlas','/ephemeraatlas/stereo-desk/#' + (bridge ? 'bridge' : 'rapids')],
        ['Library record and rights','https://' + record],['Full stereograph',file + '.jpg']]
    };
  }

  async function scene(key) {
    if (key === 'own') return {
      file:custom, place:'My corner of the world', mark:'LOCAL', title:'Your own photograph',
      alt:'A crop of your selected photograph.', detail:'Use a picture you have permission to share. The decorative stamp is part of the design. If you mail a print, add real postage.',
      credit:'', reference:'', links:[]
    };
    if (key === 'niagara' || key === 'rapids') return niagara(key === 'niagara');
    if (!atlas) {
      const response = await fetch(maps + 'sources.json');
      if (!response.ok) throw Error('Map catalogue unavailable');
      atlas = await response.json();
    }
    const [area, year = '1884'] = key.split('-');
    const [slug, name] = places[area], edition = atlas.editions[year];
    const source = atlas.places.find(p => p.slug === slug).sources[year];
    const route = '/mapeditions/torontofireplates/results/' + slug + '/';
    return {
      file:maps + slug + '-' + year + '.webp', place:'Toronto, ' + year, mark:'TORONTO',
      title:name + ' · ' + year, alt:'A detail of the fire insurance map of ' + name + '.',
      detail:'Plate ' + source.printedPlate + ' of ' + edition.title + '. The card shows part of an aligned scan. ' + edition.rights,
      credit:atlas.creator + '  ·  ' + year + ', plate ' + source.printedPlate + '  ·  ' + atlas.institution + '  ·  detail',
      reference:'coolcode.ca' + route, links:[['Compare editions in Toronto Fire Plates',route],
        ['Original plate (PDF)',edition.pdf + '#page=' + source.pdfPage],
        ['Archive catalogue',edition.catalogue],['Rights record',edition.rightsRecord]]
    };
  }

  function evidence() {
    const title = document.createElement('h2'), detail = document.createElement('p');
    title.textContent = current.title;
    detail.textContent = current.detail;
    const links = document.createElement('div');
    for (const [label, href] of current.links) {
      const link = document.createElement('a');
      link.textContent = label;
      link.href = href;
      links.append(link);
    }
    $('source').replaceChildren(title, detail, links);
  }

  function text(value,x,y,font,colour=ink,width=820) {
    ctx.fillStyle = colour;
    ctx.font = font;
    ctx.fillText(value,x,y,width);
  }

  function picture(x,y,w,h) {
    const [left,top,sw,sh] = current.crop || [0,0,image.width,image.height];
    const scale = Math.max(w/sw,h/sh), cw = w/scale, ch = h/scale;
    const position = Number($('position').value)/100;
    ctx.drawImage(image,left+(sw-cw)*position,top+(sh-ch)*position,cw,ch,x,y,w,h);
  }

  function stamp() {
    // A decorative souvenir stamp and cancellation, with no postal value.
    ctx.fillStyle = red;
    ctx.fillRect(1500,66,218,255);
    ctx.fillStyle = paper;
    for (let x=1500;x<=1720;x+=18) for (const y of [66,321]) {
      ctx.beginPath(); ctx.arc(x,y,5,0,2*Math.PI); ctx.fill();
    }
    for (let y=66;y<=321;y+=18) for (const x of [1500,1718]) {
      ctx.beginPath(); ctx.arc(x,y,5,0,2*Math.PI); ctx.fill();
    }
    picture(1516,82,186,179);
    text('S O U V E N I R',1524,299,'bold 24px sans-serif',paper,168);
    ctx.save();
    ctx.translate(1393,207);
    ctx.rotate(-.17);
    ctx.globalAlpha = .85;
    ctx.strokeStyle = ink;
    ctx.lineWidth = 4;
    for (const r of [84,94]) { ctx.beginPath(); ctx.arc(0,0,r,0,2*Math.PI); ctx.stroke(); }
    ctx.textAlign = 'center';
    text('COOLCODE',0,-22,'bold 21px sans-serif');
    text(current.mark,0,14,'bold 29px Georgia,serif',ink,147);
    text('★',0,54,'28px serif',red);
    for (let y=-40;y<=40;y+=20) {
      ctx.beginPath(); ctx.moveTo(100,y); ctx.bezierCurveTo(145,y-30,185,y+30,242,y); ctx.stroke();
    }
    ctx.restore();
  }

  function note(value) {
    // Reflow to fit, including a long single word or pasted text with many breaks.
    let lines, size;
    const clean = value.trim().replace(/\n{3,}/g,'\n\n');
    for (size=58;size>=30;size-=2) {
      ctx.font = 'italic ' + size + 'px Georgia,serif';
      lines = [];
      for (const paragraph of clean.split('\n')) {
        let line = '';
        for (const word of paragraph.trim().split(/\s+/)) {
          if (line && ctx.measureText(line+' '+word).width > 759) {
            lines.push(line);
            line = '';
          }
          line += (line ? ' ' : '') + word;
        }
        lines.push(line);
      }
      if (lines.length*size*1.28 <= 337) break;
    }
    if (lines.length > 8) lines = [lines.slice(0,4).join(' '), ...lines.slice(4,10), lines.slice(10).join(' ')];
    lines.forEach((line,i) => text(line,944,612+i*size*1.28,'italic '+size+'px Georgia,serif',ink,759));
  }

  function paint() {
    if (!image) return;
    ctx.fillStyle = paper;
    ctx.fillRect(0,0,1800,1200);
    picture(56,55,820,963);
    stamp();
    text('P O S T   C A R D',944,144,'bold 30px sans-serif',red,323);
    text('Greetings from',944,390,'italic 62px Georgia,serif',red);
    text($('place').value,944,503,'bold 105px Georgia,serif',ink,765);
    note($('message').value);
    text($('credit').value,944,992,'italic 49px Georgia,serif',red,765);
    ctx.fillStyle = ink;
    ctx.fillRect(56,1057,1688,2);
    text(current.credit,56,1108,'30px sans-serif',ink,1300);
    text(current.reference,56,1151,'30px sans-serif',ink,1300);
    text('CoolCode.ca',1493,1132,'bold 40px Georgia,serif',ink,242);
    canvas.setAttribute('aria-label',[current.alt,'Greetings from '+$('place').value,$('message').value,
      $('credit').value,current.credit,current.reference].filter(Boolean).join(' '));
  }

  async function load() {
    const turn = ++generation, key = $('scene').value;
    image = null;
    $('save').disabled = $('print').disabled = true;
    $('status').textContent = 'Preparing the picture…';
    $('source').replaceChildren();
    ctx.clearRect(0,0,1800,1200);
    canvas.setAttribute('aria-label','No picture selected');
    $('local').hidden = key !== 'own';
    $('blank').hidden = key === 'own';
    $('crop').hidden = true;
    $('blank').href = '?card=' + key;
    $('position').value = 50;
    try {
      const item = await scene(key);
      if (turn !== generation) return;
      current = item;
      $('place').value = item.place;
      evidence();
      if (!item.file) {
        $('status').textContent = 'Choose a picture from your device to start.';
        return;
      }
      const img = new Image();
      img.src = item.file;
      await img.decode();
      if (turn !== generation) return;
      image = img;
      $('crop').hidden = false;
      paint();
      $('save').disabled = $('print').disabled = false;
      $('status').textContent = '';
    } catch {
      if (turn !== generation) return;
      $('status').textContent = 'This picture could not be opened. Try another picture.';
    }
  }

  $('file').addEventListener('change', () => {
    const file = $('file').files[0];
    if (!file) return;
    if (custom) URL.revokeObjectURL(custom);
    custom = ['image/jpeg','image/png','image/webp'].includes(file.type) ? URL.createObjectURL(file) : null;
    load();
  });
  for (const id of ['place','message','credit','position']) $(id).addEventListener('input',paint);
  $('scene').addEventListener('change', () => {
    const url = new URL(location.href);
    url.searchParams.set('card',$('scene').value);
    history.replaceState(null,'',url);
    load();
  });
  $('save').addEventListener('click', () => {
    const name = 'postcard-' + $('scene').value + '.png';
    canvas.toBlob(blob => {
      if (!blob) { $('status').textContent = 'Could not save the picture. Try printing it instead.'; return; }
      const url = URL.createObjectURL(blob), a = document.createElement('a');
      a.download = name;
      a.href = url;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url),60000);
    },'image/png');
  });
  $('scene').value = new URLSearchParams(location.search).get('card');
  if (!$('scene').value) $('scene').value = 'niagara';
  $('bench').hidden = false;
  load();
})();
