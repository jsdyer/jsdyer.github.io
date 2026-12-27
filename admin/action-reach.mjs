// This estimate follows the first qualifying action on a page, by action
// time. Its window need not include the open. Never join it to pageviews,
// estimate an action rate or sum the estimates across different tools.
import {isBreakdown,modeOf} from './traffic-filter.mjs';

const count=n=>Number.isSafeInteger(n)&&n>=0;
const excluded=new Set(['site','noticeguide','pwncheck-kanon']);
export const waitingForActions='Waiting for the first covered open. Earlier traffic cannot supply these estimates.';
export const actionRank='Most IPs with a meaningful action';
export const actionExplanation='A meaningful action uses a tool, for example by changing a filter, submitting a search or choosing a download. A tap on blank space, a swipe or pressing Tab alone won’t count.';
export const actionScope='Each tool estimates distinct IPs on filtered opens only. The first qualifying action per page counts when it happens, within 30 minutes of opening. A page can open before this window. Shared networks and automation can affect estimates.';
export const actionCoverage='Covered opens used the new counter. Zero means no action was reported on measured traffic. A dash means no usable estimate. Earlier opens cannot be recovered.';
export const actionHeaders=['Estimated unique IPs with a meaningful action (filtered opens)','First meaningful actions by action time',
  'Filtered opens covered by action counting','Meaningful action counting began UTC'];
export const actionValues=(row,began)=>[row.actionIps,row.actionSignals,row.actionOpens,began];
export function actionEstimates(report) {
  const {hours,days,actionReach,actionReachBegan}=report;
  if(isBreakdown(modeOf(report)) || !(hours===undefined?days===1:count(hours)&&hours>=1&&hours<=48) ||
      !Array.isArray(actionReach))return null;
  if(actionReachBegan===null&&!actionReach.length)return new Map();
  if(typeof actionReachBegan!=='string'||!Number.isFinite(Date.parse(actionReachBegan)))return null;
  const rows=new Map();
  for(const item of actionReach) {
    const {tool,opens,measured,estimate}=item||{};
    if(typeof tool!=='string'||!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool)||excluded.has(tool)||
       rows.has(tool)||!count(opens)||!count(measured)||(!opens&&!measured)||
       (estimate!==null && (!count(estimate)||estimate>measured||Boolean(estimate)!==Boolean(measured))))return null;
    rows.set(tool,{actionIps:estimate,actionSignals:measured,actionOpens:opens});
  }
  return rows;
}
