const clock = minutes => String(12+Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');

// Each row gives a time, the actors and the message or decision.
export const models = {
  dns({ttl,elapsed}) {
    const cached=elapsed<ttl;
    const old='192.0.2.10', fresh='192.0.2.20';
    const rows=[['12:00','Your resolver','Saves '+old+' until '+clock(ttl)+'.'],
      ['12:01','Site owner → authoritative server','Changes the address to '+fresh+'.']];
    if (!cached) rows.push([clock(elapsed),'Your resolver → authoritative server','Cached answer expired at '+clock(ttl)+'. A new lookup returns '+fresh+'.']);
    rows.push([clock(elapsed),'Your resolver → you',cached?old+' · '+(ttl-elapsed)+' min of cache life left.':fresh+' · fresh lookup.'],
      [clock(elapsed),'Friend’s resolver → authoritative server','No cached answer. Looks up '+fresh+' and passes it to your friend.']);
    return {headline:cached?'You get the old address. Your friend gets the new one.':'Both get the new address.',rows};
  },
  http({age,logo}) {
    const rows=[['0 min','Server → browser','200 OK · blue logo · Cache-Control: max-age=600 · ETag: "blue"']];
    const at=age+' min';
    if (age<10) {
      rows.push([at,'Browser cache','Copy still fresh. Display blue without contacting the server.']);
      return {headline:'Blue logo · no new request · 0 kB downloaded',rows};
    }
    rows.push([at,'Browser → server','GET /logo · If-None-Match: "blue"']);
    const changed=logo!=='blue';
    rows.push([at,'Server → browser',changed?'200 OK · ETag: "green" · replace the old logo.':'304 Not Modified · reuse the saved blue logo.']);
    return {headline:changed?'Green logo · 200 OK · 200 kB downloaded':'Blue logo · 304 Not Modified · 0 kB of body data',rows};
  },
  smtp({recovery,interval}) {
    const accepted=Math.ceil(recovery/interval)*interval;
    const rows=[];
    for (let t=0;t<accepted;t+=interval)
      rows.push([clock(t),'Receiver → sender','451 · temporary failure. Keep the message queued.']);
    rows.push([clock(recovery),'Receiver ready','Can accept mail again. The sender learns this on its next attempt.'],
      [clock(accepted),'Receiver → sender','250 · message accepted after transfer.']);
    return {headline:'Accepted at '+clock(accepted)+' UTC · '+(accepted-recovery)+' min after recovery',rows};
  },
  tcp({rtt,work,connection}) {
    const setup=connection==='new'?2*rtt:0;
    const rows=setup?[
      ['0 ms','Browser → server','Begin TCP setup with SYN.'],
      [rtt+' ms','Browser ↔ server','SYN-ACK received. Acknowledge and start the TLS handshake.'],
      [setup+' ms','Browser ↔ server','Server handshake received. Finish TLS and send the request.']
    ]:[['0 ms','Browser → server','Send the request on the open connection.']];
    rows.push([(setup+rtt+work)+' ms','Server → browser','First response byte arrives after one request round trip and '+work+' ms of server work.']);
    return {headline:(setup+rtt+work)+' ms to the first byte · reuse saves '+2*rtt+' ms compared with opening a new connection',rows,
      bars:[['TCP',setup?rtt:0],['TLS',setup?rtt:0],['Request round trip',rtt],['Server work',work]]};
  }
};
