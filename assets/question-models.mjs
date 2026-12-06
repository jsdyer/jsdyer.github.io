const money = n => n.toLocaleString('en-CA', {style:'currency',currency:'CAD'});
const num = n => n.toLocaleString('en-CA',{maximumSignificantDigits:5});
const duration = s => [Math.floor(Math.abs(s)/60) ? Math.floor(Math.abs(s)/60)+' min' : '', Math.abs(s)%60+' sec'].filter(Boolean).join(' ');
const offset = s => s ? duration(s)+(s<0?' early':' late') : 'on the timetable';
export const models = {
  grocery(a,n,b,m) {
    const count=n+m, total=a*n+b*m;
    return count ? ['Average paid '+money(total/count)+' per package',money(total)+' spent on '+count+' packages. '+num(100*m/count)+'% sold at the sale price.'] : ['Enter at least one package to calculate an average.'];
  },
  peering(a,b,c,d) {
    const gap=a+b-c-d;
    return ['Canadian route '+money(a+b)+' per month','US route '+money(c+d)+' per month',
      Math.abs(gap)<0.005 ? 'The quotes tie.' : 'The '+(gap<0?'Canadian':'US')+' route costs '+money(Math.abs(gap))+' less per month.'];
  },
  tuition(a,b,y) {
    return ['Annual difference '+money(b-a), 'Over '+y+' '+(y===1?'year':'years')+', domestic tuition totals '+money(a*y)+' and international tuition totals '+money(b*y)+'.',
      'International minus domestic over the full period equals '+money((b-a)*y)+'.'];
  },
  imports(value,rate,tax,ship,fees) {
    const duty=Math.round(value*rate)/100, sales=Math.round((value+duty)*tax)/100;
    return ['Estimated total '+money(value+duty+sales+ship+fees),'Goods '+money(value)+' · duty '+money(duty)+' · tax '+money(sales),
      'Shipping '+money(ship)+' · carrier charges '+money(fees)];
  },
  tide(predicted,measured) {
    const cm=(measured-predicted)*100;
    return [cm ? num(Math.abs(cm))+' cm '+(cm>0?'above':'below')+' prediction' : 'The heights match.',
      'Measured height minus predicted height gives the difference. It cannot tell you what caused it.'];
  },
  voltage(a,b) {
    return ['Current becomes '+num(100*a/b)+'% of the original.', 'Heat lost in the same wire becomes '+num(100*(a/b)**2)+'% of the original.'];
  },
  bus(seen,predicted) {
    return ['First sighting was '+offset(seen)+'. The prediction was '+offset(predicted)+'.',
      seen===predicted?'Sighting and prediction match.':'The first sighting was '+duration(seen-predicted)+(seen<predicted?' before':' after')+' the predicted time.',
      'The exact boarding time remains unknown.'];
  }
};
if (typeof document !== 'undefined') for (const form of document.querySelectorAll('[data-model]')) {
  const inputs=[...form.querySelectorAll('input')], output=form.querySelector('output');
  function update() {
    const lines=inputs.every(x=>x.validity.valid) ? models[form.dataset.model](...inputs.map(x=>x.valueAsNumber)) : ['Enter a valid number in every field.'];
    output.replaceChildren(...lines.map(line=>{const p=document.createElement('p');p.textContent=line;return p}));
  }
  form.addEventListener('submit',e=>e.preventDefault());
  form.addEventListener('input',update);
  form.addEventListener('reset',()=>requestAnimationFrame(update));
  form.hidden=false;
  update();
}
