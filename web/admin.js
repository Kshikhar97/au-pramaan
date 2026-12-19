/* Render real ledger state into the supplied admin structure. */
export function startAdmin(readToken,onUnauthorized){
const text=(tag,value,parent,cls)=>{const n=document.createElement(tag);n.textContent=value;if(cls)n.className=cls;parent.append(n);return n;};
const link=(url,label,parent)=>{try{const u=new URL(url);if(!['http:','https:'].includes(u.protocol))throw Error('URL');const a=text('a',label,parent);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';}catch(error){text('span','Unavailable source link',parent);}};
const json=async(url,options={})=>{const r=await fetch(url,{...options,cache:'no-store',headers:{...options.headers,Authorization:'Bearer '+readToken()}});if(r.status===401){onUnauthorized();throw Error('Unauthorized');}if(!r.ok)throw Error('HTTP '+r.status);return r.json();};
let refreshing=false;const button=document.querySelector('.refresh');const queue=document.querySelector('.queue');const message=text('p','',document.querySelector('.masthead > div'),'note');message.setAttribute('role','status');
async function load(){try{
 const [state,conflicts]=await Promise.all([json('/v1/crawl/status'),json('/v1/conflicts')]);
 const values=[state.indexed_documents,state.link_only_pdfs,state.refresh?.last_successful_refresh || state.last_successful_update || 'No successful run recorded',conflicts.families.length+(conflicts.subject_conflicts || []).length,state.scanned_documents];
 document.querySelectorAll('.state dd').forEach((dd,i)=>dd.textContent=values[i]??'Not recorded');button.disabled=!state.manual_refresh_enabled || refreshing || !!state.refresh?.active;
 button.textContent=state.manual_refresh_enabled?'Refresh now':'Manual refresh disabled';
 message.textContent='Last source check: '+(state.last_checked || 'not recorded')+' · Refresh: '+(state.refresh?.status || 'not recorded');
 queue.replaceChildren();
 for(const change of state.content_changes || []){const article=text('article','',queue,'item');text('h3',change.previous_hash?'Source content changed':'Initial source capture (no prior hash)',article);link(change.url,change.url,article);text('p','Effective: '+(change.effective_date || 'Undated')+' · Checked: '+change.detected_at,article,'note');text('p','Previous hash: '+(change.previous_hash || 'not recorded')+' · New hash: '+change.new_hash,article,'note');}
 for(const group of conflicts.subject_conflicts || []){
  const article=text('article','',queue,'item');const head=text('div','',article,'item-head');text('h3',group.subject,head);text('span','Different published figures',head,'tag disputed');
  const table=text('table','',article);const tr=text('tr','',text('thead','',table));for(const h of ['Value','Document / section','Effective','Checked'])text('th',h,tr);const body=text('tbody','',table);
  for(const row of group.members){const tr=text('tr','',body,row.url===group.preferred_url?'current':'superseded');text('td',row.unit+' '+row.value,tr,'val');const cell=text('td','',tr);link(row.url,row.title || row.url,cell);text('div',row.section || 'Unknown section',cell);text('td',row.effective_date || 'Undated',tr,'date');text('td',row.last_checked?.slice(0,10) || 'Not recorded',tr,'date');}
  text('p','Compare product variants and printed conditions before treating differing figures as like-for-like conflicts.',article,'note');
 }
 for(const family of conflicts.families){const article=text('article','',queue,'item is-stale');const head=text('div','',article,'item-head');text('h3',family.title,head);text('span','Live superseded versions',head,'tag stale');link(family.current_url,'Preferred dated source: '+(family.current_date || 'unknown'),article);for(const old of family.superseded){const p=text('p',(old.date || 'Undated')+' · '+old.path_class+' · ',article,'note');link(old.url,old.url,p);}}
 for(const op of state.operations_queue || []){const article=text('article','',queue,'item');text('h3','Evidence instruction flag',article);text('p',op.created_at+' · '+op.count+' pattern(s) removed',article,'note');text('p',op.details,article,'note');}
 const failures=document.querySelector('.fails ul');failures.replaceChildren();
 for(const f of [...state.failures,...(state.robots_exclusions || []).map(r=>({url:r.url,http_status:'robots',fetch_error:r.reason}))]){const li=text('li','',failures);text('span',String(f.http_status || 'Unknown'),li,'code');const span=text('span','',li,'url');link(f.url,f.url,span);text('div',f.fetch_error || 'No error details recorded',span);}
 if(state.refresh?.last_job?.error)message.textContent+=' · '+state.refresh.last_job.error;
}catch(error){message.textContent='Unable to read live operations: '+error.message;}}
button.addEventListener('click',async()=>{refreshing=true;button.disabled=true;try{const result=await json('/v1/refresh',{method:'POST'});message.textContent='Refresh job '+result.job_id+' '+result.status;}catch(error){message.textContent='Refresh failed: '+error.message;}finally{refreshing=false;await load();}});
load();const timer=setInterval(load,10000);return ()=>clearInterval(timer);
}
