(() => {
  const el = id => document.getElementById('mr-'+id);
  const {places,source} = JSON.parse(el('data').textContent);
  const provinces = {ON:'Ontario', QC:'Quebec', NB:'New Brunswick', NS:'Nova Scotia',
                     PE:'Prince Edward Island', MB:'Manitoba', BC:'British Columbia'};
  const select = el('office');
  for (const name of Object.keys(places).sort((a,b)=>a.localeCompare(b,'en-CA'))) {
    select.add(new Option(name+' ('+places[name].length+')',name));
  }
  select.value = 'Springfield';
  let target = 0;
  const location = ([province,district,,,way]) => district+' · '+provinces[province]+(way?' · way office':'');
  function letter(index) {
    target = index;
    const name = select.value, rows = places[name], row = rows[index];
    el('master').textContent = row[2];
    el('town').textContent = name;
    el('address').textContent = 'Province unknown';
    el('record').href = 'https://coolcode.ca/postmarkplaces/postal-directory-1874/?office='+encodeURIComponent(name);
    el('result').textContent = 'Which of these '+rows.length+' slots gets the letter?';
    el('page').hidden = true;
    el('key').replaceChildren(...[...rows].sort((a,b)=>a[2].localeCompare(b[2])).map(entry=>{
      const item = document.createElement('li');
      item.textContent = entry[2]+' · '+entry[1]+(rows.some(r=>r!==entry && r[1]===entry[1])?' · '+provinces[entry[0]]+(entry[4]?' (way office)':''):'');
      return item;
    }));
    const slots = rows.map(entry=>{
      const button = document.createElement('button'), label = document.createElement('strong');
      button.type = 'button';
      label.textContent = provinces[entry[0]];
      button.append(label,entry[1]+(entry[4]?' · way office':''));
      button.onclick = ()=>{
        if (button.getAttribute('aria-disabled')==='true') return;
        for (const message of el('slots').querySelectorAll('small')) message.remove();
        const feedback = document.createElement('small');
        button.append(feedback);
        if (entry!==row) {
          feedback.textContent = 'Try again. Find '+row[2]+'.';
          el('result').textContent = 'That slot goes to '+entry[2]+'. Look for '+row[2]+' in the directory and try again.';
          return;
        }
        feedback.textContent = 'Sorted for '+row[2]+'!';
        button.classList.add('sorted');
        for (const slot of slots) slot.setAttribute('aria-disabled','true');
        el('address').textContent = location(row);
        el('result').textContent = 'Sorted! '+row[2]+' is listed under '+location(row)+'. Try another letter or choose a new office name.';
        el('page').href = source+'#Page_'+row[3];
        el('page').textContent = 'See '+row[2]+' on page '+row[3];
        el('page').hidden = false;
      };
      return button;
    });
    el('slots').replaceChildren(...slots);
  }
  select.onchange = ()=>letter(Math.floor(Math.random()*places[select.value].length));
  el('again').onclick = ()=>letter((target+1)%places[select.value].length);
  el('next').onclick = ()=>{
    select.selectedIndex = (select.selectedIndex+1+Math.floor(Math.random()*(select.length-1)))%select.length;
    select.onchange();
  };
  letter(places.Springfield.findIndex(row=>row[2]==='Jessie Clarke'));
  el('static').hidden = true;
  el('play').hidden = false;
})();
