// Shared with the generated visitor Worker. Keep the stored display labels
// stable so older minute, incident and daily counts remain comparable.
export const missingKinds=new Map([
  ['page','404 · missing page'],['asset','404 · missing asset'],
  ['config','404 · configuration path'],['cms','404 · CMS path'],['admin','404 · admin path'],
  ['repository','404 · version control'],['hidden','404 · hidden path'],
  ['backup','404 · backup or dump'],['script','404 · server script'],
  ['api','404 · API path'],['data','404 · data or document'],
  ['discovery','404 · site discovery'],['malformed','404 · malformed path']
]);
export const serviceKinds=new Set(['Worker error','Rate limited','Rejected event origin',
  'Oversized event','Rejected event','Unknown route','Unsupported method']);
