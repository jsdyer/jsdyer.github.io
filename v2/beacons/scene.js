// An imaginary coast drawn in layers, like a travel print. All geometry and
// colours come from this module. A visitor's name never enters the SVG markup.
export const colours = Object.freeze({
  warm: '#ffe391', red: '#ff6e63', green: '#6ff2ac', blue: '#75d7ff', violet: '#d9a0ff'
});

const paints = {
  red: ['#e45237','#b63229','#732432'],
  blue: ['#397bbb','#245483','#173950'],
  green: ['#259479','#11645d','#114547'],
  gold: ['#f4ac34','#ca721e','#994821'],
  black: ['#343943','#242633','#141725']
};
const palettes = {
  sunset: {
    sky:['#30436b','#aa6683','#ff9767','#ffda8a'], sea:['#b07678','#446079','#152f4b'],
    sun:'#fff5c1', clouds:'#763f69', edge:'#ffc57f', far:'#9b6375', near:'#60455f',
    surf:'#f6cfaa', water:'#92adb4', white:['#fff1cd','#dfb79f','#96808b']
  },
  dawn: {
    sky:['#4388a7','#85bdd1','#ffceb2','#ffebbc'], sea:['#81b8c1','#378196','#13526c'],
    sun:'#fffce2', clouds:'#768fa8', edge:'#ffe0c5', far:'#859eb0', near:'#547d90',
    surf:'#e2fbec', water:'#a6e2e4', white:['#fffefa','#d9e1da','#90abb6']
  },
  night: {
    sky:['#0c1837','#203c64','#356587','#927796'], sea:['#39607c','#163957','#091e39'],
    sun:'#fff5ce', clouds:'#18264d', edge:'#8292b2', far:'#314363', near:'#1d3151',
    surf:'#89b8cd', water:'#58849e', white:['#b7c9d5','#788ba8','#3d5674']
  }
};
const ink = '#10283b';
const path = (d,fill,other='') => `<path d="${d}" fill="${fill}" ${other}/>`;
const stroke = (d,c,w=1,opacity=1) => path(d,'none',`stroke="${c}" stroke-width="${w}" opacity="${opacity}"`);
const circle = (x,y,r,c,a=1) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" opacity="${a}"/>`;
const group = (s,attrs='') => `<g ${attrs}>${s}</g>`;
const repeat = (n,fn) => Array.from({length:n},(_,i)=>fn(i)).join('');
const pick = (map,key,fallback) => Object.hasOwn(map,key) ? map[key] : fallback;
const gradients = (id,list,attrs='x2="0" y2="1"') =>
  `<linearGradient id="${id}" ${attrs}>${list.map(([at,c,a=1]) =>
    `<stop offset="${at}" stop-color="${c}" stop-opacity="${a}"/>`).join('')}</linearGradient>`;
const url = id => 'url(#'+id+')';
let serial = 0;

// Keep waves, trees and stars fixed when a colour or signal setting changes.
function random(seed) {
  return (min,max) => {
    seed = (Math.imul(seed,1664525)+1013904223)>>>0;
    return Math.round((min+(max-min)*seed/4294967296)*10)/10;
  };
}

function sky(id,p,night) {
  const r=random(25);
  const stars = night ? repeat(106,i=>{
    const x=r(0,640), y=r(0,191);
    return i%14 ? circle(x,y,r(.3,1.1),p.sun,r(.4,1)) :
      path(`M${x} ${y-4}l.8 3.2 2.8.8-2.8.8-.8 3.2-.8-3.2-2.8-.8 2.8-.8z`,p.sun);
  }) : '';
  const disc = night
    ? path('M481 99a34 34 0 1 0 37 51 32 32 0 0 1-37-51',p.sun)
    : circle(486,181,38,p.sun);
  const clouds = [
    [-45,92,1.25],[535,71,.86],[269,153,.6],[408,204,1.18],[-31,188,.95],[221,207,.66]
  ].map(([x,y,s])=>group(
    path('M0 0q10-4 27-4l12-4 21 1q19-13 37-8 11-1 21 7l23 1 13 4 28 3z',p.clouds,'opacity=".56"')+
    path('M0 0l49-2 57 1 27-1 49 2-53 2-89-1zM65 6l48-1 16 1z',p.edge,'opacity=".84"'),
    `transform="translate(${x} ${y}) scale(${s})"`)).join('');
  const birds = [[328,106,1],[356,94,.64],[376,113,.45],[294,134,.39]].map(([x,y,s])=>
    group(path('M-17-5Q-5-6 0 1 6-9 17-10 5-5 1 5H-1Q-5-1-17-5',ink),
      `transform="translate(${x} ${y}) scale(${s})"`)).join('');
  return path('M0 0H640V239H0Z',url(id+'sky'))+stars+
    circle(486,night?131:181,142,url(id+'halo'),night?.24:.67)+disc+clouds+birds;
}

function pine(x,y,h,c) {
  return group(path('M-1 0v-12l-22 3 12-17-8 2 11-19-7 3 10-20-5 2 7-19-3 2 6-25 7 30-4-3 9 23-7-4 12 21-7-2 11 18-10-3 13 12-22-4V0Z',c),
    `transform="translate(${x} ${y}) scale(${h/100})"`);
}

function distance(scene,p) {
  const r=random(337);
  if(scene==="pacific") return mountains(p);
  if(scene==='island') return path('M0 232l57-13 68 3 33-5 44 3 54 12 30-1 47 5H0ZM499 236q31-7 64-5 37-16 77-15v22Z',p.far)+
    path('M565 237l35-7 12 1 28-5v12Z',p.near);
  return path('M0 192l70 12 37-3 44 14 39-4 49 10 43 2 28 8 40 5H0ZM379 236l57-6 18-5 63-5 37-11 19 2 36-10 31 1v36Z',p.far)+
    path('M460 237l36-6 26 1 25-7 30-1 13-6 19-1 31-9v30Z',p.near)+
    repeat(35,()=>{const x=r(581,640);return pine(x,228-(x-581)*.23,r(4,10),p.near);});
}

function mountains(p) {
  const r=random(67);
  return path('M0 139l68 32 42 3 41-22 54 34 36-10 41 24 37-16 26 9 54-38 13 7 18-14 46 40 19-4 22-14 24 8 43-40 13 7 16-17 27 19v91H0Z',p.far)+
    path('M356 185l43-30 13 7 18-14 28 24-23-9 1 7-14-9-9 8-18-5zm192-13 36-34 13 7 16-17 27 19-22-5 8 10-21-7-6 9-17-6-3 8z',p.white[1])+
    path('M0 170l69 22 44-6 100 28 65-15 58 22 40-13 31 6 45-19 50 13 69-26 69-8v65H0Z',p.near)+
    path('M392 237l66-11 40 1 55-17 41-1 46-18v48Z',ink)+
    repeat(145,()=>{const x=r(464,644);return pine(x,236-(x-464)*.21,r(7,18),ink);});
}

function water(id,p,night) {
  const r=random(520);
  return path('M0 237H640V400H0Z',url(id+'sea'))+
    repeat(220,()=>{
      const y=r(238,400), x=r(0,640), w=r(2,16+(y-237)*.26);
      return path(`M${x} ${y}l${w} -.7 ${-w*.55} ${r(.6,2.9)}z`,r(0,1)>.48?p.water:ink,`opacity="${r(.15,.6)}"`);
    })+
    repeat(82,()=>{
      const y=r(238,392), spread=7+(y-237)*.39, x=486+r(-spread,spread), w=r(2,11+spread*.45);
      return stroke(`M${x-w/2} ${y}h${w}`,p.sun,r(.5,2.1),(1-(y-238)/185)*(night?.6:.88));
    });
}

function visitor(extra,p) {
  if(extra==='sailboat') return group(
    path('M-31 0h60l-10 9h-39z',ink)+path('M-30 1h57l-4 3h-48z','#e46e47')+
    stroke('M-3 0v-70',ink,1.6)+path('M-6-64Q-23-39-26-10H-6Z',p.white[0])+
    path('M0-55L22-9H0Z',p.white[1])+path('M-6-43q-5 9-9 21h9z',p.white[2])+
    path('M-3-69l-13 3 13 3z','#ef6240')+stroke('M-40 10h64m-33 4h18m-37 2h11',p.surf,1.7),
    'transform="translate(541 282)"');
  if(extra==='whale') return group(
    path('M-8 1C-4-11-9-22-22-26Q-44-30-47-49Q-38-40-23-41Q-7-41 0-29Q10-43 25-42Q39-41 47-51Q45-32 24-27Q6-21 7 1Z',ink)+
    path('M-39-41Q-22-37-16-39Q-6-37-1-28Q-10-33-21-33ZM5-29Q14-40 26-39L40-42Q22-34 17-34Z',p.water)+
    stroke('M-40 1h25l5-4 4 2 6-5 4 5 8-3 4 5h15m-57 5h30m9 0h22m-39 4h9',p.surf,2)+
    stroke('M-28-27v5m3-3v9m46-8v5m6-8v8',p.surf,1.3),
    'transform="translate(521 302)"');
  return '';
}

function coast(scene,p,night) {
  const r=random(56), island=scene==='island', pacific=scene==='pacific';
  const cliff = pacific ? ['#49606a','#324654','#172f40'] :
    island ? ['#f2b974','#c77741','#804335'] : ['#a47367','#79525b','#413644'];
  const grass = pacific ? ['#518375','#246058','#173e43'] :
    island ? ['#c8b54f','#92853f','#585933'] : ['#9e9f50','#647241','#374c3b'];
  const trees = pacific
    ? repeat(26,()=>{const x=r(-10,115);return pine(x,259,r(45,159)*(1-x/210),x>85?grass[2]:ink);})
    : '';
  const shore = island
    ? path('M0 251Q87 216 161 244Q219 241 270 273C374 293 282 327 461 347L600 400H0Z',cliff[0])+
      path('M0 266Q170 229 264 281C326 315 249 320 421 400H0Z',cliff[1])+
      path('M0 309Q107 242 218 282L190 291Q272 312 310 400H0Z',cliff[2])+
      stroke('M270 275C369 295 285 323 462 345Q544 358 610 400M350 316q32 18 97 20M470 341l38 9',p.surf,3)
    : path('M0 218l54 13 52-2 31 11 74 1 48 19 16 25 32 8 8 19 33 8 19 28 61 23 21 29H0Z',cliff[0])+
      path('M0 273l132-20 66 1 61 6-16 10 21 13-36-5 49 19 30-4-10 13 18 6-31 8 64 0 19 28 61 23 21 29H0Z',cliff[1])+
      path('M0 302l110-38 77-4-36 13 45-2-12 12 53 11-38 6 79 18-8 8 42 13-4 19 58-10-13 13 75 10 21 29H0Z',cliff[2])+
      path('M230 253l24 6-16 2-13 7zm24 21 10 6-9-1-6-5zm-36 27 33-4 19 6-25-2zm110 26 18-4 13 18-15-9-24 4zm52 34 30 8-27 2z',cliff[0])+
      stroke('M272 280l7 4 18 2m13 12 13 9 20 2m17 18 6 1 5 10 21 5m-19 6 8 4 28 7m-13-11 9 2m27 17 21 9 12 1',p.surf,2.6);
  const surface = path('M0 220Q66 237 123 237L205 240 259 260 196 253 135 259 89 274 0 310Z',grass[0])+
    path('M0 230l90 8 54 3-40 10 69-6 46 6-84 9-76 33L0 315Z',grass[1]);
  const blades = repeat(90,()=>{
    const x=r(-8,108), y=238+(x-80)*.08+r(-3,9), h=r(3,16);
    return path(`M${x} ${y}l${-h*.4} ${-h} 6 ${h*.8} 3 ${-h*.5} -1 ${h*.8}z`,grass[1]);
  });
  return trees+group(shore+surface+blades,night?'opacity=".83"':'')+
    (night?path('M0 236l171 4 75 20 43 39 29 19 36 18 47 31 48 33H0Z','#091935','opacity=".49"'):'');
}

function foreground(scene,night) {
  const r=random(639);
  const accent=scene==='island'?'#dda544':scene==='pacific'?'#4d8472':'#ba6380';
  return group(path('M0 319l46-15 39 7 33-7 48 26 29-1 64 41 70 30H0Z',ink)+
    repeat(140,()=>{
      const x=r(-10,257), y=314+Math.max(0,x-88)*.48+r(0,62), h=r(12,52);
      return path(`M${x} ${y}q1 ${-h*.5} ${-h*.36} ${-h}q${h*.53} ${h*.41} ${h*.36+4} ${h}z`,r(0,1)>.5?'#215052':'#35605a');
    })+repeat(38,()=>{
      const x=r(-3,225),y=318+Math.max(0,x-83)*.46+r(-10,32);
      return stroke(`M${x} ${y+33}l-4-33`,'#477368',1.4)+circle(x-4,y,2.9,accent)+circle(x-1,y-2,1.7,'#edb287');
    }),night?'opacity=".76"':'');
}

function house(p,paint,night) {
  const glass=night?'#ffcd73':ink;
  return group(
    path('M0 45V13L22-9 44 13V45Z',p.white[1])+
    path('M44 13H91V45H44Z',p.white[0])+
    path('M66-4V-17h8v14z',p.white[1])+path('M64-17h12v4H64z',paint[1])+
    path('M-6 15L21-12H73L96 15H42L21-5 0 15Z',paint[1])+
    path('M25-10H73L94 13H45Z',paint[0])+
    stroke('M38-9l17 21m-5-21 17 21m-5-21 17 21',paint[1],1)+
    path('M15 45V21H28V45Z',paint[1])+path('M18 24h7v7h-7z',glass)+
    repeat(2,i=>group(path('M0 0h11v15H0Z',glass)+stroke('M5.5 0v15M0 7h11',p.white[0],1)+
      stroke('M-2 16h15',paint[1],2),`transform="translate(${51+i*24} 21)"`))+
    circle(21,9,4,glass)+stroke('M0 45h92',ink,3),
    'transform="translate(47 203)"');
}

function tower(id,p,paint,style,night) {
  const white=p.white, wall=style==='solid'?paint:white;
  const panels = shades =>
    path('M134 117H213V253H134Z',shades[1])+
    path('M157 117H166L155 253H133Z',shades[2])+
    path('M177 117H191L212 253H177Z',shades[0]);
  const bands = style==='solid'||style==='plain' ? '' : group(panels(paint),`clip-path="${url(id+'bands')}"`);
  const windows = [152,194].map(y=>group(
    path('M0 12V0a5 5 0 0 1 10 0v12Z',night?'#ffd282':ink)+
    stroke('M5-4v15M0 4h10M-2 13h14',white[0],1.4),
    `transform="translate(172 ${y})"`)).join('');
  return group(panels(wall)+bands+windows,`clip-path="${url(id+'wall')}"`)+
    stroke('M137 250L157 121H192L212 250',ink,1.5)+
    path('M134 252l2-9h77l2 9z',ink)+
    path('M164 251v-23a10 10 0 0 1 20 0v23Z',white[0])+
    path('M167 251v-22a7 7 0 0 1 14 0v22Z',paint[2])+
    circle(178,238,1,'#ffde81')+
    stroke('M160 251h27m-29 3h31',white[1],2)+
    path('M137 109H211V115L192 127H157L137 115Z',ink)+
    path('M145 116H204L191 123H164Z',paint[1])+
    path('M154 108V95H194V108Z',paint[0])+
    path('M154 108V95H171V108Z',paint[2])+
    path('M156 97V76H192V97Z','#223c4a')+
    path('M159 78h7v17h-7zm10 0h11v17h-11zm14 0h6v17h-6z','#50717d')+
    path('M150 77v-4Q153 70 157 69Q162 57 174 56Q186 57 191 69L198 73V77Z',paint[1])+
    path('M174 57Q186 59 190 70H178Z',paint[0])+
    path('M150 74h48v4h-48zM172 56V44h4v12Z',ink)+circle(174,44,3,paint[0])+
    stroke('M138 110V99H210V110M138 104H210'+repeat(7,i=>`M${147+i*9} 99v11`),ink,1.4);
}

// A two-storey keeper's residence with a low roof and a covered entrance.
// The right wall runs behind the tower, even on the narrow cylindrical design.
function residence(p,paint,night) {
  const glass=night?'#ffce71':ink;
  return path('M40 249v-79h86l34 10v69Z',p.white[0])+
    path('M126 170l34 10v69h-34Z',p.white[2])+
    repeat(16,i=>stroke('M40 '+(174+4.5*i)+'h86l34 '+(10-i*.6),ink,.7,.22))+
    path('M61 168v-19h12v19Zm41 0v-15h11v15Z',paint[1])+
    path('M59 148h16v4H59zm41 4h15v4h-15z',ink)+
    path('M35 164h94l34 11v9l-34-9H35Z',paint[1])+
    path('M35 164h94v6H35Z',paint[0])+
    stroke('M36 175h92l31 9',ink,2)+
    repeat(3,i=>windowFrame(55+i*28,184,p,paint,glass))+
    [55,111,137].map(x=>windowFrame(x,218,p,paint,glass)).join('')+
    windowFrame(137,190,p,paint,glass)+
    path('M75 248v-26h16v26Z',paint[2])+path('M79 226h8v9h-8Z',glass)+
    stroke('M71 220v29m24-29v29',paint[1],2.8)+
    path('M66 221l6-8h22l7 8Z',paint[0])+stroke('M66 221h35M37 249h120',ink,3)+
    stroke('M68 249h30m-32 3h34',p.white[1],2);
}

function windowFrame(x,y,p,paint,glass) {
  return group(path('M-7-2h14v20H-7Z',paint[1])+
    path('M-5 0h10v15H-5Z',glass)+stroke('M0 0v15M-5 7H5',p.white[0],1)+
    stroke('M-9-2H9M-8 18H8',paint[2],2),`transform="translate(${x} ${y})"`);
}

// Keep the panes at the same coordinates on every roof so the lamp, beam
// and reflection use one clock. The gallery beneath follows the tower plan.
function lantern(paint,shape) {
  const cap=shape==='round' ? 'M148 75Q150 51 174 51T200 75Z' :
    shape==='square' ? 'M144 74L174 49L204 74Z' : 'M146 74L155 66L174 52L193 66L202 74Z';
  return path('M153 110V75H195V110Z',ink)+
    path('M159 78h7v17h-7zm10 0h11v17h-11zm14 0h6v17h-6z','#50717d')+
    path('M155 98h38v10h-38Z',paint[1])+path('M176 98h17v10h-17Z',paint[0])+
    path(cap,paint[1])+path('M174 53l20 20h-15Z',paint[0])+
    stroke('M144 75h60M174 53V39',ink,3)+circle(174,39,3,paint[0]);
}

function doorway(x,p,paint,glass) {
  return group(path('M-12 250v-33h24v33Z',p.white[0])+
    path('M-9 250v-30H9v30Z',paint[2])+path('M-6 223H6v10H-6Z',glass)+
    stroke('M0 223v10M-6 228H6',p.white[0],1)+circle(6,238,1.2,'#ffda77')+
    stroke('M-14 217h28',paint[1],3)+stroke('M-14 250h28m-30 3h32',p.white[1],2),
    `transform="translate(${x} 0)"`);
}

// Timber courses turn the corner at a single ridge. The edge slopes reverse
// towards the foot of the building, giving the square tower two distinct faces.
function squareTower(p,paint,style,glass) {
  const corner=y=>181+(y-120)*.106;
  const left=y=>144-(y-120)*.22, right=y=>204+(y-120)*.22;
  const rise=y=>6-(y-120)*.058;
  function course(a,b,palette) {
    return path(`M${left(a)} ${a}L${corner(a)} ${a+rise(a)}L${corner(b)} ${b+rise(b)}L${left(b)} ${b}Z`,palette[0])+
      path(`M${corner(a)} ${a+rise(a)}L${right(a)} ${a-2}L${right(b)} ${b-2}L${corner(b)} ${b+rise(b)}Z`,palette[2]);
  }
  const bands=style==='bands' ? [[126,140],[158,173],[191,206],[224,239]] : style==='stripe' ? [[159,198]] : [];
  return course(117,250,style==='solid'?paint:p.white)+
    bands.map(([a,b])=>course(a,b,paint)).join('')+
    repeat(32,i=>{
      const y=122+4*i;
      return stroke(`M${left(y)} ${y}L${corner(y)} ${y+rise(y)}L${right(y)} ${y-2}`,ink,.75,.24);
    })+
    stroke('M115 250L144 119M233 248L204 117',ink,1.5)+
    stroke('M181 125L195 248',p.white[0],1.5,.6)+
    path('M115 246h79l39-2v6l-39 2h-79Z',ink)+
    windowFrame(164,144,p,paint,glass)+windowFrame(160,177,p,paint,glass)+
    windowFrame(205,180,p,paint,glass)+doorway(156,p,paint,glass)+
    path('M129 110l56 5 34-8v8l-15 9-20 6-41-4-14-9Z',ink)+
    path('M133 116l52 5 30-8-12 8-19 6-40-4Z',paint[0])+
    lantern(paint,'square')+
    stroke('M129 113V96l56 5 34-8v17M129 103l56 5 34-8M129 110l56 5 34-8',ink,2)+
    repeat(7,i=>stroke(`M${137+i*8} ${97+i*.68}v15`,ink,1.45))+
    repeat(3,i=>stroke(`M${193+i*9} ${99-i*2}v15`,ink,1.45));
}

function roundTower(id,p,paint,style,glass) {
  const shade=(key,c)=>gradients(id+key,[[0,c[2]],[.24,c[2]],[.45,c[1]],[.75,c[0]],[.9,c[0]],[1,c[1]]],'x2="1" y2="0"');
  const curve=(a,b)=>`M143 ${a}Q174 ${a+11} 205 ${a}V${b}Q174 ${b+11} 143 ${b}Z`;
  const bands=style==='bands' ? [[132,148],[162,178],[192,208]] : style==='stripe' ? [[152,191]] : [];
  return '<defs>'+shade('stone',p.white)+shade('colour',paint)+'</defs>'+
    path(curve(111,246),url(id+(style==='solid'?'colour':'stone')))+
    bands.map(([a,b])=>path(curve(a,b),url(id+'colour'))).join('')+
    repeat(18,i=>stroke(`M143 ${118+7*i}q31 11 62 0m${i%2?-18:-33} 5v7m-23-9v7`,ink,.7,.19))+
    stroke('M143 118v128M205 118v128',ink,1.5)+
    path('M137 240q37 12 74 0l3 8q-40 12-80 0Z',ink)+
    [140,181].map(y=>group(
      path('M-7 14V0a7 7 0 0 1 14 0v14Z',p.white[0])+
      path('M-5 12V0a5 5 0 0 1 10 0v12Z',glass)+
      stroke('M0-5v17M-5 4H5',p.white[0],1)+stroke('M-8 14H8',paint[1],2),
      `transform="translate(179 ${y})"`)).join('')+
    doorway(179,p,paint,glass)+
    path('M131 105q43 12 86 0v9q-43 17-86 0Z',ink)+
    path('M134 114q40 12 80 0l-9 10q-31 11-62 0Z',paint[1])+
    lantern(paint,'round')+
    stroke('M131 109V94q43 12 86 0v15M131 102q43 12 86 0M131 109q43 12 86 0',ink,2)+
    repeat(11,i=>stroke(`M${134+i*8} ${100-5.2*((i-5)/5)**2}v14`,ink,1.5));
}

function octagonalTower(id,p,paint,style,glass) {
  const faces=c=>path('M119 251L146 121H202L229 251Z',c[2])+
    path('M136 251L155 121H193L212 251Z',c[1])+
    path('M157 251L166 121H183L191 251Z',c[0]);
  return faces(style==='solid'?paint:p.white)+
    (style==='stripe'||style==='bands'?group(faces(paint),`clip-path="${url(id+'bands')}"`):'')+
    stroke('M119 251L146 121M229 251L202 121',ink,1.5)+
    stroke('M136 251L155 121M157 251L166 121M191 251L183 121M212 251L193 121',ink,2,.4)+
    path('M118 246l18 2h76l18-2v6H118Z',ink)+
    windowFrame(174,148,p,paint,glass)+windowFrame(174,187,p,paint,glass)+
    doorway(174,p,paint,glass)+
    path('M124 105l18 6h64l18-6v9l-22 15h-56l-22-15Z',ink)+
    path('M131 114l14 4h58l14-4-17 11h-52Z',paint[0])+
    lantern(paint,'octagonal')+
    stroke('M124 108V91l18 6h64l18-6v17M124 99l18 6h64l18-6M124 106l18 6h64l18-6M142 97v16M206 97v16',ink,2)+
    repeat(7,i=>stroke(`M${150+i*8} 97v15`,ink,1.4))+
    stroke('M133 94v15M215 94v15',ink,1.4);
}

function buildings(id,p,paint,design,night) {
  const glass=night?'#ffd282':ink;
  let building;
  switch (design.shape) {
    case 'square': building=squareTower(p,paint,design.tower,glass); break;
    case 'round': building=roundTower(id,p,paint,design.tower,glass); break;
    case 'octagonal': building=octagonalTower(id,p,paint,design.tower,glass); break;
    default: building=tower(id,p,paint,design.tower,night);
  }
  let home='';
  if (design.house==='attached') home=residence(p,paint,night);
  else if (design.house!=='none') {
    home=house(p,paint,night);
    if (design.shape==='square'||design.shape==='octagonal') home=group(home,'transform="translate(-25 0)"');
  }
  return home+building;
}

export function setLit(svg,lit) {
  const glow=svg.querySelector('[data-beacon-light]');
  if(glow) glow.setAttribute('visibility',lit?'visible':'hidden');
}

export function renderScene(svg,design={}) {
  const id='coast'+(++serial)+'-';
  const p=pick(palettes,design.sky,palettes.sunset);
  const night=design.sky==='night';
  const scene=design.scene;
  const paint=pick(paints,design.paint,paints.red);
  const light=pick(colours,design.lamp,colours.warm);
  const defs = gradients(id+'sky',[[0,p.sky[0]],[.45,p.sky[1]],[.76,p.sky[2]],[1,p.sky[3]]])+
    gradients(id+'sea',[[0,p.sea[0]],[.43,p.sea[1]],[1,p.sea[2]]])+
    gradients(id+'beam',[[0,light,.34],[.42,light,.11],[1,light,0]],'x2="1" y2="0"')+
    ['halo','lamp'].map((key,i)=>{
      const c=i?light:p.sun;
      return `<radialGradient id="${id+key}"><stop stop-color="${c}"/><stop offset=".32" stop-color="${c}" stop-opacity=".38"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></radialGradient>`;
    }).join('')+
    `<clipPath id="${id}wall"><path d="M137 250L157 121H192L212 250Z"/></clipPath>`+
    `<clipPath id="${id}bands"><path d="${design.tower==='bands'?'M120 143h110v15H120ZM120 177h110v15H120ZM120 211h110v15H120Z':'M120 160h110v37H120Z'}"/></clipPath>`;
  const glow = path('M184 81L503 35V137L184 94Z',url(id+'beam'))+
    circle(174,87,46,url(id+'lamp'))+
    path('M159 78h7v17h-7zm10 0h11v17h-11zm14 0h6v17h-6z',light)+
    circle(174,87,5,'#fffef1')+
    stroke('M320 272h11m-21 7h21m-9 5h25m-17 7h8m-17 8h18m-7 8h5',light,1.5,.65);
  svg.setAttribute('viewBox','0 0 640 400');
  svg.innerHTML = '<defs>'+defs+'</defs>'+sky(id,p,night)+distance(scene,p)+water(id,p,night)+
    visitor(design.extra,p)+coast(scene,p,night)+buildings(id,p,paint,design,night)+
    foreground(scene,night)+group(glow,'data-beacon-light=""');
}
