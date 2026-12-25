// Use the same owner-only, compressed UTC-day archive as HTTP requests.
import {privateRequest} from './stats.mjs';
import {dateRange,unpack,calendar} from './edge-model.mjs';

export async function readBrowser(start,end,session) {
  const range=dateRange(start,end);
  const response=await privateRequest('/admin/edge?'+new URLSearchParams(range),session);
  const days=calendar(await unpack(response),range);
  return days.filter(row=>row.browser).map(row=>({day:row.day,...row.browser}));
}
