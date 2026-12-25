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

// Previously cached error pages may still import this module on a live origin.
test('a stale 404 page can load the classifier without reporting anything',()=>{
  const source=readFileSync(new URL('../assets/missing-page.mjs',import.meta.url),'utf8')
    .replace('export function missingKind','function missingKind');
  const window={};
  window.top=window;
  const fail=()=>assert.fail('404 pages must not contact the visitor service');
  const kind=runInNewContext(source+'\nmissingKind(location.pathname)',{
    window,document:{addEventListener:fail},navigator:{sendBeacon:fail},fetch:fail,
    location:{pathname:'/old/private',origin:'https://coolcode.ca',search:'?private=secret',hash:'#visitor'}
  });
  assert.equal(kind,'page');
});

test('the static error page keeps navigation and does not load counter scripts',()=>{
  const html=readFileSync(new URL('../404.html',import.meta.url),'utf8');
  assert.match(html,/src="\/assets\/tool-finder\.js"/);
  assert.doesNotMatch(html,/missing-page\.mjs|service\.mjs|page-views\.js|tool-metrics\.js|\/event\b/);
});
