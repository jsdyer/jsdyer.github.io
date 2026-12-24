// A browser-only readout of the ordinary About page event. Never fetch counts.
const test = document.getElementById('referrer-test');
if(test && location.hash==='#referrer-test'){
  const label=test.querySelector('output'), note=test.querySelector('[role=status]');
  if(navigator.globalPrivacyControl===true||navigator.doNotTrack==='1'||window.doNotTrack==='1'){
    label.textContent='Counting is off';
    note.textContent='Your browser sent a privacy preference. No pageview was requested.';
  }else{
    setTimeout(()=>{
      if(!test.dataset.observed){
        label.textContent='No counter response';
        note.textContent='The counter may be blocked or still loading. The referring site is unknown.';
      }
    },8000);
  }
}
