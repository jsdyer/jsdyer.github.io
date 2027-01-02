import {test} from 'node:test';
import assert from 'node:assert/strict';
import {classifyLanding, classifyReferrer} from '../services/cloudflare-edge/sharing-paths.mjs';

test('registered shared routes and public records survive without query or hash state',()=>{
  for(const [raw,expected] of [
    ['/','/'],['/index.html?secret=abc','/'],['/postmarkplaces','/postmarkplaces/'],
    ['/postmarkplaces/archive/#office=11370','/postmarkplaces/archive/'],
    ['/postmarkplaces/archive/index.html?fbclid=123#office=20331','/postmarkplaces/archive/'],
    ['/halifaxtimelens/records/cogswell-scotia-square/','/halifaxtimelens/records/cogswell-scotia-square/'],
    ['/arcadechronicle/pinballyears/','/arcadechronicle/pinballyears/'],
    ['/field-notes/saskatoon-postmarks-1902/','/field-notes/saskatoon-postmarks-1902/'],
    ['/carecompass/records/on-care-321790048/','/carecompass/records/on-care-321790048/'],
    ['/transitreceipt/feeds/86d2ac869ddc2945/','/transitreceipt/feeds/86d2ac869ddc2945/'],
    ['/bankrates/canada-bond-yields.html','/bankrates/canada-bond-yields.html']
  ])assert.equal(classifyLanding(raw),expected);
});

test('unknown, unsafe, counter-exempt and private destinations never supply link text',()=>{
  for(const raw of [null,{},1,'','/not-a-tool/','/pwncheck-kanon/','/noticeguide/',
      '/admin/','/api/keys/','/tools/login/abc','//coolcode.ca/','/postmarkplaces////',
      '/postmarkplaces/../../','/postmarkplaces/%2f%2fevil.com/','/postmarkplaces/%252e%252e/',
      '/postmarkplaces/records/%40user/','/postmarkplaces/records/abc@example.com/',
      '/postmarkplaces/records/27fd2bad53c4dfc7/','/postmarkplaces/records/12345678912345678/',
      '/postmarkplaces/records/reset-password/','/postmarkplaces/index.html/other/',
      '/postmarkplaces/records/unknown-session-id/','/postmarkplaces/records/'+ 'a'.repeat(260),
      'https://coolcode.ca/postmarkplaces/', '/postmarkplaces/\\evil/'])
    assert.equal(classifyLanding(raw),'',String(raw));
});

test('no internal or untrusted host. Facebook origins give domain only',()=>{
  for(const host of ['COOLCODE.CA','api.coolcode.ca.','127.0.0.1','localhost','com','co.uk',
      'bad..example.ca','example.com:123','https://example.com','example.com?abc',
      'www.example.com\\evil.com','me@example.com','foo.com%2fevil.com','xn--.ca',{},''])
    assert.equal(classifyReferrer(host,'https','/blog/test'),null,String(host));
  for(const host of ['facebook.com','LM.FACEBOOK.COM.','www.facebook.com','l.facebook.com','m.facebook.com'])
    for(const path of ['/','/?fbclid=123','',null])assert.deepEqual(classifyReferrer(host,'https',path),
      {domain:'facebook.com',url:'',status:'domain'});
});

test('use the exact safe host, scheme, case and supplied public path only',()=>{
  for(const [domain,url] of [
    ['github.com','https://github.com/jsdyer/postmarkplaces'],
    ['github.com','https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/referrer-test.md'],
    ['github.com','https://github.com/jsdyer/postmarkplaces/issues/125'],
    ['facebook.com','https://www.facebook.com/groups/History/posts/123456789012345/'],
    ['reddit.com','https://www.reddit.com/r/canada/comments/ab12cd/interesting_find/'],
    ['wikipedia.org','https://en.wikipedia.org/wiki/Library_and_Archives_Canada'],
    ['example.co.uk','http://blog.example.co.uk/2027/01/post-office-history/'],
    ['example.ca','https://www.example.ca/news/Saskatoon-post-office.html']
  ]){
    const u=new URL(url);
    assert.deepEqual(classifyReferrer(u.host.toUpperCase(),u.protocol,u.pathname+'?campaign=abc#detail'),
      {domain,url,status:'path'});
  }
});

test('untrusted source paths and hosts degrade to the registered domain only',()=>{
  for(const [host,path,scheme='https'] of [
    ['alice.github.io','/blog/hello/'],['mail.example.ca','/article/title'],
    ['github.com','/account/me'],['github.com','/jsdyer/postmarkplaces/settings'],
    ['github.com','/jsdyer/ghp_fakekey'],['github.com','/jsdyer/repo/blob/main/.env'],
    ['facebook.com','/groups/groupname'],['l.facebook.com','/l.php?u=secret'],
    ['facebook.com','/groups/groupname/posts/invalid'],['example.ca','/blog/test','unknown'],
    ['example.ca','/blog/test','javascript'],['example.ca','/blog/first/../post'],
    ['example.ca','/blog/first//post'],['example.ca','//evil.com/blog/'],
    ['example.ca','/BLOG/../exfiltrate'],['example.ca','/blog/first%2Fsecond'],
    ['example.ca','/blog/redirect/www-evil-org'],['example.ca','/blog\\evil.com/'],
    ['example.ca','/blog/first%252Fsecond'],['example.ca','/blog/alice@example.ca'],
    ['example.ca','/news/742789c0-2222-3333-4444-bdeadbeef321'],
    ['example.ca','/news/ABCDefghijklMNOPQRSTUVWXYZ'],['example.ca','/blog/access_token_blurb'],
    ['example.ca','/news/login'],['example.ca','/p/reset-password/my-email'],
    ['example.ca','/pages/u<script>'],['example.ca','/en/account/Alice'],['example.ca','/search?q=postal']
  ]){
    const domain=host.split('.').slice(-2).join('.');
    assert.deepEqual(classifyReferrer(host,scheme,path),{domain,url:'',status:'withheld'},host+path);
  }
});
