import { $, rows, mount } from '../experiments.js';

mount(async body=>{
  const [ads,budgets]=await Promise.all([
    rows('radio-shack','issue_date catalogue_number product cad scan'),
    rows('computer-budgets','geography vector period budget_cad')
  ]);
  const sale=ads.filter(r=>r.issue_date==='1985-11-06');
  const cents=value=>Math.round(100*value);
  const cash=n=>(n/100).toLocaleString('en-CA',{style:'currency',currency:'CAD'});
  body.innerHTML=`<div class="till">GANDER · 06 NOV 1985</div>
    <p>Start with the sticker price of one 8K Model 100 in Lewisporte in 1983. Can you fit two portables and a Colour Computer 2 (CC2) into the budget?</p>
    <div class="flex">
      <label>Buying power<select id="basis"><option value="same">Same dollars</option><option value="annual">Annual CPI</option><option value="May to November">CPI for the ad months</option></select></label>
      <label id="region-wrap" hidden>CPI region<select id="region"></select></label>
    </div>
    <div id="cart"></div>
    <div class="flex"><button id="pair">Two portables</button><button id="empty">Clear basket</button></div>
    <div class="slip"><div>Budget <b id="budget"></b></div><div>Subtotal <b id="subtotal"></b></div><output id="balance"></output></div>
    <p class="fine" id="vector"></p>
    <a id="flyer">Gander flyer · PDF p. 25</a>`;
  const region=$('region'),basis=$('basis');
  for(const place of new Set(budgets.map(b=>b.geography)))region.add(new Option(place,place));
  $('flyer').href=sale[0].scan;
  const items=sale.map(ad=>{
    const row=document.createElement('div');
    const product=document.createElement('div');
    product.textContent=ad.product.replace('Colour Computer 2 16K ','CC2 16K ').replace(' BASIC','');
    const price=document.createElement('small');
    price.textContent=ad.catalogue_number+' · '+cash(cents(ad.cad));
    product.append(price);
    const change=direction=>{
      const b=document.createElement('button');
      b.textContent=direction>0?'+':'−';
      b.setAttribute('aria-label',(direction>0?'Add ':'Remove ')+ad.product);
      b.onclick=()=>{item.n+=direction;draw();};
      return b;
    };
    const item={n:0,less:change(-1),more:change(1),qty:document.createElement('b'),price:cents(ad.cad)};
    row.append(product,item.less,item.qty,item.more);
    $('cart').append(row);
    return item;
  });
  function draw(){
    const entry=budgets.find(b=>b.geography===region.value&&b.period===basis.value);
    const limit=cents(entry?entry.budget_cad:ads.find(ad=>ad.issue_date==='1983-05-18'&&ad.catalogue_number==='26-3801').cad);
    $('region-wrap').hidden=!entry;
    const total=items.reduce((sum,item)=>{
      item.qty.textContent=item.n;
      item.less.disabled=item.n===0;
      item.more.disabled=item.n>=99;
      return sum+item.n*item.price;
    },0);
    $('budget').textContent=cash(limit);
    $('subtotal').textContent=cash(total);
    const units=items.reduce((n,i)=>n+i.n,0);
    $('balance').textContent=units+(units===1?' unit':' units')+' · '+cash(Math.abs(limit-total))+(total>limit?' over':' left');
    $('balance').classList.toggle('over',total>limit);
    $('vector').textContent=(entry?entry.geography+' · '+entry.vector+' · '+(entry.period==='annual'?'1983 to 1985 averages':'May 1983 to November 1985')+'. ':'')+
      'Only the budget changes. Canadian prices before tax, accessories and installation.';
  }
  $('empty').onclick=()=>{items.forEach(i=>i.n=0);draw();};
  function pair(){items.forEach((item,i)=>item.n=Number(sale[i].product.startsWith('Model 100')));draw();}
  $('pair').onclick=pair;
  region.onchange=basis.onchange=draw;
  pair();
});
