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
export const actionCoverage='Covered opens had a supported control or feature counter when checked. A read-only answer can be useful without an action. Zero means no action was reported on measured traffic. A dash means no usable estimate. Earlier opens cannot be recovered.';
export const actionHeaders=['Estimated unique IPs with a meaningful action (filtered opens)','First meaningful actions by action time',
  'Filtered opens covered by action counting','Meaningful action counting began UTC'];
export const actionValues=(row,began)=>[row.actionIps,row.actionSignals,row.actionOpens,began];
export function actionEstimates(report) {
  const {hours,days,actionReach,actionReachBegan}=report;
  if(days>1)return dailyEstimates(report);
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

export const signalRank='Most first meaningful actions';
export const signalScope='One supported action per filtered page load, counted when it happens. Repeat visits can count again. Use up to seven UTC days for distinct action IPs.';
export const burstScope='The short burst check looks at one tool and one browser family over up to 3 consecutive minutes. With 8 or more filtered opens we set the minutes aside if first presses total zero or exactly match opens. With 16 or more opens, an identified browser family and at least 4 known networks (ASNs), we also flag one first press or one fewer press than opens. The distributed check looks for one browser family across at least 3 tools and 30 networks. It requires at least 60 opens spanning 20 minutes or more. It skips minutes within 3 minutes of a first press or meaningful action on that tool. Shared links can look similar. We estimate IPs again outside flagged minutes. Later actions can still count. Original totals stay intact. Older dates can have only the short burst check.';
export const burstSorts=[['kept','Opens outside suspicious bursts'],['keptIps','Unique IPs outside suspicious bursts'],['keptActionIps','Action IPs outside suspicious bursts']];
export const burstHeaders=['Filtered opens set aside','Filtered opens outside suspicious bursts','Estimated IPs outside suspicious bursts','Estimated action IPs outside suspicious bursts'];
export const burstValues=r=>[r.held,r.kept,r.keptIps,r.keptActionIps];
export function burstRows(report){
  if(!(report.hours || (count(report.days)&&report.days>=1&&report.days<=7)) || modeOf(report)!=='opens'||!Array.isArray(report.burstReview))return null;
  const rows=new Map();
  for(const item of report.burstReview){
    const {tool,held,kept,estimate,actionEstimate}=item||{};
    if(typeof tool!=='string'||excluded.has(tool)||rows.has(tool)||!count(held)||!count(kept)||
       (estimate!==null&&(!count(estimate)||estimate>kept||Boolean(estimate)!==Boolean(kept)))||
       (actionEstimate!==null&&!count(actionEstimate)))return null;
    rows.set(tool,{held,kept,keptIps:estimate,keptActionIps:actionEstimate});
  }
  return rows.size?rows:null;
}
const weeklyReported=report=>report.days>=2&&report.days<=7&&Array.isArray(report.weeklyActionReach)&&
  typeof report.weeklyBegan==='string'&&Number.isFinite(Date.parse(report.weeklyBegan));
export const weeklyAvailable=(report,rows=dailyEstimates(report))=>weeklyReported(report)&&rows?.size===report.weeklyActionReach.length&&
  [...rows.values()].every(r=>r.weekCovered!==undefined);
export function dailyEstimates(report){
  if(report.hours!==undefined||!count(report.days)||report.days<=1||report.days>365||
     isBreakdown(modeOf(report))||!Array.isArray(report.dailyActions))return null;
  const rows=new Map();
  if(report.dailyActions.length&&!Number.isFinite(Date.parse(report.actionReachBegan)))return null;
  for(const item of report.dailyActions){
    const {tool,opens,measured}=item||{};
    if(typeof tool!=='string'||!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool)||excluded.has(tool)||
       rows.has(tool)||!count(opens)||!count(measured)||(!opens&&!measured))return null;
    rows.set(tool,{actionSignals:measured,actionOpens:opens,actionIps:null});
  }
  if(weeklyReported(report)){
    // A damaged weekly IP report cannot invalidate the independent daily
    // counts. Publish estimates only when the complete set reconciles.
    const weekly=new Map();
    for(const item of report.weeklyActionReach){
      const {tool,covered,estimate}=item||{},row=rows.get(tool);
      if(!row||weekly.has(tool)||!count(covered)||covered>row.actionSignals||
        (estimate!==null&&(!count(estimate)||estimate>covered||Boolean(estimate)!==Boolean(covered)||
        (row.actionSignals>0&&!covered))))return rows;
      weekly.set(tool,{...row,actionIps:estimate,weekCovered:covered});
    }
    if(weekly.size===rows.size)return weekly;
  }
  return rows;
}
export const weekNote=began=>'Weekly IP estimates began '+began+' UTC. Earlier actions can still have estimates when their full window fits the remaining 48-hour counters. Repeat addresses count once per tool across the selected dates.';
export const weekHeaders=['Actions covered by weekly IP estimate','Weekly IP counting began UTC'];
