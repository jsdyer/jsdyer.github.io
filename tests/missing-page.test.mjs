import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {runInNewContext} from 'node:vm';
import {missingKind} from '../assets/missing-page.mjs';

const examples={
  page:['/','/with%20spaces/','/old.html','/archive/2017/','/sitemap-history','/wordpress-news','/apiary','/administrator-guide','/notes.htpasswd','/old?path=.env#hidden'],
  asset:['/images/tile.AVIF','/theme.woff2','/bundle.min.js.map','/music.ogg'],
  config:['/.env.local','/sub/.HTACCESS','/.htpasswd.bak','/service-config.yaml','/web.config','/server.pem','/wp-config.php'],
  repository:['/.git/HEAD','/project/.svn/entries','/dir/%2egitignore'],
  hidden:['/code/.custom-manifest.json','/.htpasswdguide','/old/.github/workflows/test.yml','/.gitbook','/.well-known-extra'],
  backup:['/reports/old-file.bak','/file.txt~','/copy.sql.gz','/spring-backup-2026.tar.gz','/backups/site.zip'],
  cms:['/wp-login.php','/wordpress/','/content/wp-includes/code.php','/drupal/index.php'],
  admin:['/admin/','/project/login.aspx','/project/manager/','/auth/entry'],
  api:['/api/v1/tools.json','/tools/api-v2/data','/graphql','/openapi.yaml'],
  script:['/index.PHP','/tools/example.jsp','/cgi-bin/form','/page.py/info'],
  data:['/reports/series.json','/archive/atlas.zip','/weather.CSV.gz','/release.pdf','/boundaries.geojson'],
  discovery:['/robots.txt','/sitemap-index.xml','/sitemap2.xml.gz','/.well-known/anything.json','/feed.xml'],
  malformed:['/unreadable/%FF','/bad%2','/ab%00cd','///repeated','/one/%2e%2e/path','/folder%5Citem','/'+'a'.repeat(8192),'/a'.repeat(129)]
};
for (const [kind,paths] of Object.entries(examples)) {
  test('missing path families · '+kind,()=>{
    for (const path of paths) assert.equal(missingKind(path),kind,path.slice(0,70));
  });
}

// Exercise the actual browser entry logic without a network or a live origin.
const source=readFileSync(new URL('../assets/missing-page.mjs',import.meta.url),'utf8')
  .replace("import {SERVICE} from './service.mjs';","const SERVICE='https://collector.invalid';")
  .replace('export function missingKind','function missingKind');
function browser(pathname,{origin='https://coolcode.ca',nested=false,gpc=false,dnt=null,windowDnt=null,prerender=false}={}) {
  const posts=[],window={doNotTrack:windowDnt},navigator={globalPrivacyControl:gpc,doNotTrack:dnt};
  window.top=nested?{}:window;
  let activate;
  const document={prerendering:prerender,addEventListener(name,callback,options){
    assert.equal(name,'prerenderingchange');
    assert.equal(options.once,true);
    activate=callback;
  }};
  const location={pathname,origin,search:'?private=secret',hash:'#visitor'};
  runInNewContext(source,{window,navigator,document,location,fetch(url,options){
    posts.push({url,...options});
    return Promise.resolve();
  }});
  return {posts,activate,navigator};
}

test('only the fixed group is sent and no path, query, fragment or credentials leave the page',()=>{
  for (const [kind,paths] of Object.entries(examples)) {
    const {posts}=browser('/tool/private-name'+paths[0]);
    assert.equal(posts.length,1,kind);
    const [post]=posts;
    assert.equal(post.url,'https://collector.invalid/event');
    assert.equal(post.credentials,'omit');
    assert.equal(post.referrerPolicy,'no-referrer');
    assert.deepEqual(JSON.parse(post.body),{type:'missing',kind});
    assert.doesNotMatch(JSON.stringify(post),/private-name|secret|visitor/);
  }
});

test('encoded private prefixes, hidden sections, non-production pages, privacy signals and frames stay silent',()=>{
  for (const path of ['/404','/404.html','/admin/page','/noticeguide/record','/pwncheck-kanon','/metrics/','/report',
    '/%61dmin/bad%','//ADMIN/test','/%72eport%2Fpage','/metrics%5citem','/404%2ehtml/'])
    assert.equal(browser(path).posts.length,0,path);
  for (const options of [{gpc:true},{dnt:'1'},{windowDnt:'1'},{nested:true},{origin:'https://preview.invalid'}])
    assert.equal(browser('/path',options).posts.length,0);
});

test('prerendered errors wait for activation and recheck privacy signals',()=>{
  const deferred=browser('/old',{prerender:true});
  assert.equal(deferred.posts.length,0);
  deferred.activate();
  assert.equal(deferred.posts.length,1);
  const optedOut=browser('/old',{prerender:true});
  optedOut.navigator.globalPrivacyControl=true;
  optedOut.activate();
  assert.equal(optedOut.posts.length,0);
});
