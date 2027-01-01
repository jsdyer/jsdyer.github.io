import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {Script, createContext} from 'node:vm';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');
const expected = {
  noticegarage: 'recallradar',
  colocheck: 'edge-map',
  domainsales: 'domainalmanac',
  plancost: 'internetbills',
  'oldnews-oddities': 'headlinevault',
  applianceplate: 'tariffbench',
  mealreceipt: 'priceatlas',
  consolechronicle: 'analogbench',
  atippopularity: 'atip',
  opendatagraveyard: 'datasetexplorer',
  stampshelf: 'collectorcatalogue',
  doctorcompass: 'directory',
  unreleased: 'screencredits',
  labnextdoor: 'sciencearcade',
  lastpayphone: 'telecompulse',
  seabusclock: 'ferrycountss',
  clamcounter: 'donairafterdark',
  torontofireplates: 'mapeditions',
  chirproom: 'sciencearcade',
  printproof: 'photolab',
  starlisten: 'skygeometry',
  pinballyears: 'arcadechronicle',
  firstonline: 'householdrewind',
  cordcutbench: 'subscriptionaudit',
  browserwars: 'webhistory',
  pluginera: 'webhistory',
  tapechange: 'formatshift',
  ferrywindow: 'ferrycountss',
  mailhistory: 'webhistory',
  directorydays: 'webhistory',
  tldtimeline: 'domainalmanac',
  libraryperks: 'libraryworkbench',
  stillplayable: 'internetgraveyard',
  plaskettplates: 'sciencearcade',
  sparecycles: 'sciencearcade',
  streaminghistory: 'formatshift',
  usenetatlas: 'bbsatlas',
  skinparade: 'sharewareshelf',
  businesssurvival: 'businessbench',
  heatbench: 'tariffbench',
  radioid: 'gearautopsy',
  illusionlab: 'photolab',
  yesterdaysgroceries: 'priceatlas',
};
const tools = JSON.parse(read('data/tools.json')).filter(t => t.access === 'browser').map(t => t.id);
const merged = Object.fromEntries(JSON.parse(read('data/unlisted-tools.json'))
  .filter(t => t.parent).map(t => [t.id, t.parent]));
const counter = new Script(read('assets/tool-metrics.js').replace('/*COUNT_ROUTES*/null',
  JSON.stringify({tools, merged, sections:['about','directory'],
    extra:{borderpulse:[['crossings/daily/','border-daily'],['queues/','border-queues']]}})));

// Exercise the same page twice, including a slow counter bridge that fires load twice.
function open(path, {redirect = false, privacy = {}, embedded=false} = {}) {
  const frames = [], events = [];
  const window = {sessionStorage:{getItem:() => null}};
  window.top = embedded ? {} : window;
  const document = {
    querySelector: selector => redirect && selector.includes('html[data-coolcode-redirect]') ? {} : null,
    body: {appendChild(frame) { frames.push(frame); }},
    createElement(name) {
      assert.equal(name, 'iframe');
      return {addEventListener(type, callback) {
        assert.equal(type, 'load');
        this.ready = callback;
      }};
    },
  };
  const context = createContext({window, document, navigator:privacy,
    location:new URL(path, 'https://coolcode.ca')});
  counter.runInContext(context);
  counter.runInContext(context);
  assert.ok(frames.length <= 1, 'duplicate counter iframe for ' + path);
  for (const frame of frames) {
    assert.equal(frame.src, '/metrics/bridge.html?v=direct-4');
    assert.equal(frame.referrerPolicy, 'no-referrer');
    frame.contentWindow = {countToolEvent(event) { events.push({...event}); }};
    frame.ready();
    frame.ready();
  }
  return events;
}

for (const [id, parent] of Object.entries(expected)) {
  test(id + ' keeps one historical pageview on both routes, separate from ' + parent, () => {
    assert.equal(merged[id], parent);
    assert.ok((tools.includes(parent) || parent === 'directory') && !tools.includes(id));
    const original = '/' + id + '/';
    const nested = '/' + parent + original;
    const view = [{type:'pageview', tool:id}];
    for (const root of [original, nested]) {
      for (const suffix of ['', 'index.html', 'topics/one/?q=private#selection']) {
        assert.deepEqual(open(root + suffix), view, root + suffix);
      }
    }
    for (const path of ['/' + parent + '/', nested.slice(0, -1) + '-other/', '/' + parent + '/other/' + id + '/']) {
      assert.deepEqual(open(path), [{type:'pageview', tool:parent === 'directory' ? 'site' : parent}], path);
    }
    assert.deepEqual(open('/other/' + id + '/'), []);
    const redirect = open(original + '?q=private#selection', {redirect:true});
    assert.deepEqual([...redirect, ...open(nested + '?q=private#selection')], view);
    assert.deepEqual(open(nested, {privacy:{globalPrivacyControl:true}}), []);
    assert.deepEqual(open(nested, {privacy:{doNotTrack:'1'}}), []);
  });
}

test('a listed tool can split named subdirectories without a merger or second hit', () => {
  for (const [path,tool] of [
    ['/borderpulse/', 'borderpulse'],
    ['/borderpulse/crossings/daily/?city=private#detail', 'border-daily'],
    ['/borderpulse/crossings/daily/index.html', 'border-daily'],
    ['/borderpulse/crossings/daily-other/', 'borderpulse'],
    ['/borderpulse/?path=queues/#queues/', 'borderpulse'],
    ['/borderpulse/queues', 'border-queues'],
    ['/borderpulse/queues/one/', 'border-queues'],
    ['/webhistory/queues/', 'webhistory'],
  ]) assert.deepEqual(open(path), [{type:'pageview',tool}], path);
  assert.deepEqual(open('/borderpulse/queues/', {embedded:true}), []);
  assert.deepEqual(open('/borderpulse/queues/', {privacy:{globalPrivacyControl:true}}), []);
  assert.deepEqual(open('/border-queues/'), []);
});
