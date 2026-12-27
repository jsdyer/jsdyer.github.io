// Only public menu options earn a value. A text field can signal that a
// feature was used, but its contents and actual results stay on the page.
const regions = {
  '00':'ca', '10':'nl', '11':'pe', '12':'ns', '13':'nb', '15':'atlantic',
  '24':'qc', '35':'on', '46':'mb', '47':'sk', '48':'ab', '49':'prairies',
  '59':'bc', '60':'yt', '63':'territories'
}
const industries = {
  11:'agriculture', 21:'mining', 22:'utilities', 23:'construction',
  31:'manufacturing', 32:'manufacturing', 33:'manufacturing', 41:'wholesale',
  44:'retail', 45:'retail', 48:'transport', 49:'transport', 51:'information',
  52:'finance', 53:'property', 54:'professional', 55:'management', 56:'support',
  61:'education', 62:'health', 71:'arts', 72:'hospitality', 81:'services'
}
const sectors = {
  'Animals and seafood':'animals', 'Chemicals and personal care':'chemicals',
  Clothing:'clothing', Electronics:'electronics', 'Food and drink':'food',
  'Glass, stone and jewellery':'glass', Household:'household', 'Leather and bags':'leather',
  'Machinery and computers':'machinery', 'Metals and tools':'metals',
  'Minerals and fuels':'minerals', 'Optics, instruments and clocks':'optics',
  'Other goods':'other', 'Plants and crops':'plants', 'Plastics and rubber':'plastics',
  Recreation:'recreation', Textiles:'textiles', Transport:'transport', 'Wood, paper and print':'wood'
}
const origins = {
  'United States':'us', China:'cn', Mexico:'mx', Japan:'jp', Germany:'de', 'United Kingdom':'gb',
  France:'fr', Italy:'it', 'Italy (incl. Vatican City State)':'it', Brazil:'br', India:'in',
  'South Korea':'kr', 'Korea, South':'kr', Vietnam:'vn', Taiwan:'tw', Netherlands:'nl',
  Spain:'es', Switzerland:'ch', Colombia:'co', Chile:'cl', Peru:'pe', Australia:'au',
  Thailand:'th', Indonesia:'id', Philippines:'ph', 'Costa Rica':'cr', Kenya:'ke', Ethiopia:'et'
}
const years = {2022:'y2022', 2023:'y2023', 2024:'y2024', 2025:'y2025'}
const authorities = ['aglc','agco','tobique','kahnawake','mgcb','ngc','njccc','ksa','ukgc','mga','acma','cga']
const recordTypes = ['licences','actions','repeat','foreign','all']

function choice(track, key, map, value) {
  if (Object.hasOwn(map,value)) track(key,map[value])
}
function fixed(track, key, list, value) {
  if (list.includes(value)) track(key,value)
}
function industry(track, code) {
  if (/^[0-9]{2,6}$/.test(code)) choice(track,'industry',industries,code.slice(0,2))
}
function origin(track, value) {
  if (!value) return
  if (Object.hasOwn(origins,value)) track('origin',origins[value])
  else if (/^[A-Z]{2}$/.test(value) && Object.values(origins).includes(value.toLowerCase()))
    track('origin',value.toLowerCase())
  else track('origin','other')
}

// Listeners run in the shared frame during capture. Inspect only the
// presence of the tool's success element after its own handlers have run.
function after(doc, read) {
  doc.defaultView?.setTimeout(() => {
    if (!doc.hidden && doc.defaultView) read()
  },0)
}
function business(el, type, track) {
  const doc=el.ownerDocument
  if (type==='change') {
    if (el.matches('#industry-find')) track('industry-search')
    if (el.matches('select#region, select#book-region, select#rent-area, select#both-region'))
      choice(track,'region',regions,el.value)
    if (el.matches('select#book-industry, select#rent-industry')) industry(track,el.value)
    if (el.matches('#book-region, #book-industry')) track('puzzle-start')
    if (el.matches('#both-region')) track('compare')
    if (el.matches('select#history-period')) fixed(track,'lease-unit',['month','year'],el.value)
    if (el.matches('#rent-rate')) track('rent')
  }
  if (type==='click') {
    if (el.matches('#industry-go, #industry-matches button')) track('industry-search')
    if (el.matches('#try-example')) track('margin-demo')
    if (el.matches('#print-profile')) track('print')
    if (el.matches('#duo-swap, #left-matches button, #right-matches button')) track('compare')
    if (el.matches('button[data-region]')) choice(track,'region',regions,el.dataset.region)
    if (el.matches('button[data-example]')) industry(track,el.dataset.example)
    if (el.matches('a')) {
      const code=el.pathname.match(/^\/businessbench\/records\/(\d{2,6})\/?$/)?.[1]
      if (code && el.origin===doc.location.origin) industry(track,code)
    }
    if (el.matches('#books [data-example], #book-random, #book-hide, a.books-jump, #guess button'))
      track('puzzle-start')
    if (el.matches('#guess button[data-sign]')) after(doc,()=>{
      if (doc.querySelector('#guess[hidden]') && doc.querySelector('#book-hide:not([hidden])'))
        track('puzzle-done')
    })
    if (el.matches('button[data-rate]')) track('rent')
    if (el.matches('#lease:not([open]) > summary, a[href="#lease"]')) track('lease-start')
  }
  if ((type==='input' && el.matches('#scenario input')) || (type==='click' && el.matches('#scenario .trial-field button')))
    track('scenario')
  if ((type==='input' && el.matches('#compare input:is(#revenue,#expenses,#cost-sales,#operating,#rent-subtotal)')) ||
      (type==='submit' && el.matches('form#compare'))) {
    // Try an example also fires a trusted submit. Exclude it, and mixed demos.
    after(doc,()=>{
      if (!doc.querySelector('#demo-label[hidden]')) return
      track('margin-start')
      if (doc.querySelector('#margin-bars:not([hidden]) .margin-label')) track('margin-done')
    })
  }
  if ((type==='input' && el.matches('#history-sales, #history-rent, #history-goal, #history-slider')) ||
      (type==='click' && el.matches('#use-figures'))) {
    track('lease-start')
    after(doc,()=>{
      if (doc.querySelector('#history-result > strong')) track('lease-done')
    })
  }
}

function imports(el, type, track, submitter) {
  // A preset can run a search too. Count a deliberate submission separately.
  if (type==='submit' && el.matches('form#catalog-filter') && submitter?.id==='run-search')
    track('catalog-search')
  if (type==='change' && el.matches('select')) {
    if (el.matches('#catalog-filter [name=sector]')) choice(track,'sector',sectors,el.value)
    if (el.matches('#catalog-filter [name=year], #compare-from, #compare-to, #pickers #from, #pickers #to'))
      choice(track,'year',years,el.value)
    if (el.matches('#catalog-filter [name=origin], #list-choice, #compare-origin, #pickers #origin, #pickers #peer'))
      origin(track,el.value)
    if (el.matches('#compare-from, #compare-to, #compare-origin')) track('compare-start')
    if (el.matches('#pickers select')) track('shares')
  }
  if (type==='input' && el.matches('#firms-filter input[name=name], #entry-find, #comparison-find')) track('firm-filter')
  if (type!=='click') return
  if (el.matches('#suggestions button[data-product]')) track('catalog-example')
  if (el.matches('button[data-aisle]'))
    fixed(track,'aisle',['apples','strawberries','tomatoes','pineapples'],el.dataset.aisle)
  if (el.matches('button[data-pick]')) choice(track,'year',years,el.dataset.pick)
  if (el.matches('#result-types button[data-kind]')) fixed(track,'results',['lists','values','all'],el.dataset.kind||'all')
  if (el.matches('#matches button[aria-haspopup=dialog]')) track('preview')
  if (el.matches('details.origin:not([open]) > summary')) origin(track,el.parentElement.dataset.country)
  if (el.matches('#edition-comparison:not([open]) > summary')) track('compare-start')
  if (el.matches('#compare-body button[data-group], #compare-body button[data-part]')) {
    // A direct link can open the panel without a click on its summary.
    track('compare-start')
    fixed(track,'compare-group',['earlier','later','both'],el.dataset.group||el.dataset.part)
  }
  if (el.matches('#export-search')) track('export','results')
  if (el.matches('#list-download')) track('export','list')
  if (el.matches('#compare-body .links > button')) track('export','comparison')
  if (el.matches('#share-mode, #cad-mode, #swap-origin, #comparison .choose-origin, #comparison .compare-origin'))
    track('shares')
  if (el.matches('#share-mode, #cad-mode')) track('units',el.id==='share-mode'?'share':'cad')
  if (el.matches('#download') && el.ownerDocument.getElementById('share-mode')) track('export','shares')
}

function regulators(el, type, track, submitter) {
  const doc=el.ownerDocument
  if (type==='input') {
    if (el.matches('#query')) track('operator')
    if (el.matches('#site-input')) track('website-start')
    if (el.matches('#action-query')) track('actions')
  }
  if (type==='submit' && el.matches('#quick-search')) track('quick')
  if (type==='submit' && el.matches('#site-form') && submitter?.form===el) {
    // The example buttons outside this form also call requestSubmit().
    track('website-start')
    after(doc,()=>{
      if (doc.querySelector('#site-result .host-columns')) track('website-done')
    })
  }
  if (type==='change' && el.matches('select')) {
    if (el.matches('#fold-day, #fold-select')) track('directory')
    if (el.matches('#regulator-filter, #compare-a, #compare-b, #action-regulator'))
      fixed(track,'regulator',authorities,el.value)
    if (el.matches('#record-filter')) fixed(track,'records',recordTypes,el.value||'all')
    if (el.matches('#compare-a, #compare-b')) track('compare')
    if (el.matches('#action-regulator, #action-year')) track('actions')
  }
  if (type==='click') {
    if (el.matches('#fold-next, #fold-grid button')) track('directory')
    if (el.matches('#operator-list button[data-operator]')) track('preview')
    if (el.matches('#chosen-filters button[data-filter]')) fixed(track,'records',recordTypes,el.dataset.filter||'all')
    if (el.matches('#example-site, #example-warning, #example-licence, #site-examples button')) track('example')
    if (el.matches('#fold-rows, #fold-groups')) track('grouping',el.id==='fold-groups'?'operator':'site')
    if (el.matches('#swap-regulators')) track('compare')
    if (el.matches('#action-bars button')) track('actions')
    if (el.matches('.action-row:not([open]) > summary')) track('detail')
    if (el.matches('#action-download, #export')) track('export',el.id==='export'?'operators':'actions')
    if (el.matches('a') && el.origin===doc.location.origin) {
      if (el.pathname==='/gamblingregulatorwatch/licence-fees/') track('fees')
      const reg=el.pathname.match(/^\/gamblingregulatorwatch\/regulators\/([a-z]+)\/?$/)?.[1]
      fixed(track,'regulator',authorities,reg)
    }
  }
  if ((type==='input' && el.matches('.fee-card input')) || (type==='click' && el.matches('.fee-card button[data-value]'))) {
    const card=el.closest('.fee-card')
    track('fee-start')
    after(doc,()=>{
      if (card.querySelector('input[aria-invalid=false]') && card.querySelector('.fee-result strong')) track('fee-done')
    })
  }
}

export function commercial(tool, event, track) {
  const {type,target}=event
  const el=type==='click'?target?.closest?.('button, summary, a[href]'):target
  if (!el?.matches || el.disabled) return
  if (tool==='businessbench') business(el,type,track)
  if (tool==='importtrail') imports(el,type,track,event.submitter)
  if (tool==='gamblingregulatorwatch') regulators(el,type,track,event.submitter)
}
