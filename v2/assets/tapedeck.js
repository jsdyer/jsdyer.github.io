(() => {
  const root = document.getElementById('dd-tapedeck');
  const $ = selector => root.querySelector(selector);
  const tape=$('#td-tape'),deck=$('#td-deck'),msg=$('#td-msg');
  const name=el=>el.selectedOptions[0].text;
  function check(play){
    const a=tape.value,b=deck.value;
    $('#td-title').textContent=name(tape)+' · Home movies';
    $('#td-link').href='https://coolcode.ca/analogbench/#mode=tapes&recording='+a+'&player='+b;
    const ok=a===b || (a==='video8'&&b==='hi8') || (a==='digital8'&&b==='trv280');
    $('.td-window').classList.remove('td-playing');
    msg.toggleAttribute('data-check',play&&!ok);
    if(!play){msg.textContent='Ready · '+name(tape)+' → '+name(deck);return;}
    if(ok){
      void $('.td-window').offsetWidth;
      $('.td-window').classList.add('td-playing');
      msg.textContent='Playing · '+name(deck)+' supports this '+name(tape)+' format.';
    }else if(b==='digital8')msg.textContent='Check the model · Look for analogue 8 mm playback in the manual.';
    else if(b==='trv280')msg.textContent='No picture · This model reads Digital8 recordings only.';
    else msg.textContent='No picture · A '+name(deck)+' player cannot decode '+name(tape)+'.';
  }
  tape.onchange=deck.onchange=()=>check(false);
  $('#td-play').onclick=()=>check(true);
  $('#td-match').onclick=()=>{deck.value=tape.value==='digital8'?'trv280':tape.value;check(true);};
})();
