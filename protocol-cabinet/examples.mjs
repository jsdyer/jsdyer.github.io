// All records are authored teaching examples using reserved names and addresses.
const stamp = '2025-03-04T12:00:00.000Z';
const json = value => JSON.stringify(value, null, 2) + '\n';
const headers = fields => Object.entries(fields).map(([name,value]) => ({name,value}));
function request(path,status,wait,receive,fields,offset=0,extra={}) {
  const method='GET', httpVersion='HTTP/1.1';
  const url='https://shop.example'+path;
  const base={httpVersion,cookies:[],headersSize:-1,bodySize:-1};
  return {
    startedDateTime:new Date(Date.parse(stamp)+offset).toISOString(),
    time:1+wait+receive,
    request:{...base,method,url,headers:headers(extra),queryString:[]},
    response:{...base,status,statusText:({200:'OK',304:'Not Modified',404:'Not Found'})[status],
      headers:headers(fields),content:{size:0,mimeType:fields['Content-Type']||'application/octet-stream'},redirectURL:''},
    cache:{},timings:{blocked:-1,dns:-1,connect:-1,send:1,wait,receive,ssl:-1}
  };
}
const har = entries => json({log:{version:'1.2',creator:{name:'Protocol Cabinet example',version:'1'},entries}});
const mail = lines => [...lines,'From: Pat <pat@sender.example>','To: Sam <sam@reader.example>',
  'Date: Tue, 4 Mar 2025 12:00:00 +0000','Subject: Sample delivery','','Fictional teaching message.',''].join('\r\n');

export const examples = {
  'http/slow': {
    title:'Find the slow request',file:'slow-page.har',
    task:'Sort by Slowest first. Which request takes the longest, and how much of that time passes before the response starts?',
    raw:har([
      request('/',200,34,5,{'Content-Type':'text/html'}),
      request('/menu.json',200,850,49,{'Content-Type':'application/json'},45),
      request('/banner.webp',404,11,2,{'Content-Type':'text/html'},48)
    ]),
    notes:[
      'The HTML arrived in 40 ms. A fast first request can still lead to a page that feels slow. Compare the other two entries.',
      'The menu takes 900 ms, including 850 ms waiting for the response to begin. Network travel and server work can both contribute to that wait.',
      'The banner request finishes in 14 ms, but the server returns 404. The quickest response here is the missing image. Try filtering for 404.'
    ]
  },
  'http/cached': {
    title:'Why did 200 become 304?',file:'cache-check.har',
    task:'Compare the two requests for the same stylesheet. Open the sample text and find If-None-Match on the second request.',
    raw:har([
      request('/theme.css',200,45,18,{'Content-Type':'text/css','Cache-Control':'max-age=60',ETag:'"blue"'}),
      request('/theme.css',304,18,0,{ETag:'"blue"','Cache-Control':'max-age=60'},75000,{'If-None-Match':'"blue"'})
    ]),
    notes:[
      'The first response supplies the stylesheet and a version tag called an ETag. The cache can treat this response as fresh for 60 seconds.',
      'After 75 seconds the browser checks its saved version. The tag still matches. A 304 response lets the browser reuse the stored stylesheet without downloading its contents again.'
    ]
  },
  'dns/alias': {
    title:'Follow a DNS alias',file:'alias.json',
    task:'Read this DNS-over-HTTPS reply from top to bottom. Which name owns the address? Which answer has the shorter cache lifetime?',
    raw:json({Status:0,TC:false,AD:false,Question:[{name:'www.shop.example.',type:1}],Answer:[
      {name:'www.shop.example.',type:5,TTL:300,data:'edge.example.'},
      {name:'edge.example.',type:1,TTL:60,data:'192.0.2.24'}
    ]}),
    notes:['The CNAME points www.shop.example to edge.example. Its TTL is 300 seconds. The A record for edge.example gives the IPv4 address and a shorter TTL of 60 seconds. A resolver can refresh the address while retaining the alias.']
  },
  'dns/nxdomain': {
    title:'Three empty DNS answers',file:'empty-answers.json',
    task:'Step through three questions in a sample DNS Lens export. All have zero answer rows. Which one says the name does not exist?',
    raw:json({observed:stamp,dns:[
      {name:'shop.example.',type:'AAAA',status:0,answers:[],validated:false,truncated:false},
      {name:'typo.example.',type:'A',status:3,answers:[],validated:false,truncated:false},
      {name:'busy.example.',type:'A',status:2,answers:[],validated:false,truncated:false}
    ]}),
    notes:[
      'NOERROR means the query completed without a DNS error. This sample has no IPv6 address in its answer section. The name could still have an IPv4 address.',
      'NXDOMAIN is the reply that says the queried name does not exist. Check the spelling. You can also filter these entries by typing NXDOMAIN.',
      'SERVFAIL means the resolver could not complete the query. This reply alone leaves the name’s existence and the cause of the failure unresolved.'
    ]
  },
  'smtp/delay': {
    title:'Spot a delivery delay',file:'delivery.eml',
    task:'Step through the three Received fields. Which pair of handoffs is separated by nearly five minutes? Compare the order here with the sample text.',
    raw:mail([
      'Received: from relay.example by inbox.example with ESMTP;',
      ' Tue, 4 Mar 2025 12:05:00 +0000',
      'Received: from submit.example by relay.example with ESMTP; Tue, 4 Mar 2025 12:00:04 +0000',
      'Received: from laptop.example by submit.example with ESMTP; Tue, 4 Mar 2025 12:00:00 +0000'
    ]),
    notes:[
      'The submission server recorded the first handoff at noon UTC. It appears last among the Received fields in the raw message because receiving servers prepend new fields.',
      'The relay recorded the next handoff four seconds later. Compare its timestamp with the final receiving server’s timestamp.',
      'The recorded gap from relay to inbox is 4 minutes 56 seconds. Queueing, transfer time and clock differences can all affect the gap. The headers alone cannot isolate the cause.'
    ]
  },
  'smtp/zones': {
    title:'Did the message travel backwards?',file:'time-zones.eml',
    task:'The wall clock appears to move backwards between Halifax and Vancouver. Check the numeric offsets, then compare the UTC times.',
    raw:mail([
      'Received: from halifax.example by vancouver.example; Tue, 4 Mar 2025 04:00:12 -0800',
      'Received: from laptop.example by halifax.example; Tue, 4 Mar 2025 08:00:00 -0400'
    ]),
    notes:[
      'The first stamp reads 08:00 with an offset of −04:00. Add four hours to express it as 12:00 UTC.',
      'The second stamp reads 04:00:12 with an offset of −08:00. That is 12:00:12 UTC, just 12 seconds after the previous recorded handoff.'
    ]
  }
};
