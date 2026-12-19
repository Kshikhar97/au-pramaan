/* Render real ledger state into the supplied admin structure. */
export function readableDate(value,includeTime=true){
 if(!value)return '';
 const date=new Date(value);if(Number.isNaN(date.getTime()))return value;
 const options={day:'numeric',month:'short',year:'numeric',timeZone:'Asia/Kolkata'};
 if(includeTime && value.includes('T'))Object.assign(options,{hour:'2-digit',minute:'2-digit',hour12:true});
 return new Intl.DateTimeFormat('en-IN',options).format(date)+(includeTime && value.includes('T')?' IST':'');
}
export function subjectLabel(value){
 return {'debit_card.replacement':'Debit card replacement charge','credit_card.replacement':'Credit card replacement charge'}[value] || value;
}
export function startAdmin(readToken,onUnauthorized){
const text=(tag,value,parent,cls)=>{const n=document.createElement(tag);n.textContent=value;if(cls)n.className=cls;parent.append(n);return n;};
const date=(tag,value,parent,cls,fallback='Undated')=>{const n=text(tag,readableDate(value,tag!=='td') || fallback,parent,cls);if(value)n.title=value;return n;};
const expanded=new Set();
const expandable=(value,parent,label='section')=>{
 const full=value || 'Unknown section';
 if(full.length<=160)return text('div',full,parent);
 const details=text('details','',parent);text('summary',full.slice(0,160)+'… [truncated — expand full '+label+']',details);
 details.open=expanded.has(full);details.addEventListener('toggle',()=>{if(details.open)expanded.add(full);else expanded.delete(full);});
 const content=text('div',full,details,'note');content.style.whiteSpace='pre-wrap';return details;
};
const link=(url,label,parent)=>{try{const u=new URL(url);if(!['http:','https:'].includes(u.protocol))throw Error('URL');const a=text('a',label,parent);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';}catch(error){text('span','Unavailable source link',parent);}};
const json=async(url,options={})=>{const r=await fetch(url,{...options,cache:'no-store',headers:{...options.headers,Authorization:'Bearer '+readToken()}});if(r.status===401){onUnauthorized();throw Error('Unauthorized');}if(!r.ok)throw Error('HTTP '+r.status);return r.json();};
let refreshing=false;const button=document.querySelector('.refresh');const queue=document.querySelector('.queue');const message=text('p','',document.querySelector('.masthead > div'),'note');message.setAttribute('role','status');
async function load(){try{
 const [state,conflicts]=await Promise.all([json('/v1/crawl/status'),json('/v1/conflicts')]);
 const values=[state.indexed_documents,state.link_only_pdfs,state.refresh?.last_successful_refresh || state.last_successful_update || 'No successful run recorded',conflicts.families.length+(conflicts.subject_conflicts || []).length,state.scanned_documents];
 document.querySelectorAll('.state dd').forEach((dd,i)=>{dd.textContent=i===2?(readableDate(values[i]) || values[i]):(values[i]??'Not recorded');if(i===2)dd.title=values[i];});button.disabled=!state.manual_refresh_enabled || refreshing || !!state.refresh?.active;
 const lastSuccess=document.querySelectorAll('.state dd')[2];if(lastSuccess){lastSuccess.style.fontSize='0.875rem';lastSuccess.style.lineHeight='1.6';}
 button.textContent=state.manual_refresh_enabled?'Refresh now':'Manual refresh disabled';
 button.title=state.manual_refresh_enabled?'Starts an authenticated network refresh':'Intentionally off: manual network refresh is disabled by configuration';
 button.style.cursor=button.disabled?'not-allowed':'pointer';
 message.replaceChildren();text('span','Last source check: ',message);date('span',state.last_checked,message,null,'not recorded');
 const schedule=state.refresh?.enabled===false?'Scheduled refresh paused':state.refresh?.enabled===true?'Scheduled refresh enabled':'Scheduled refresh status unknown';
 text('span',' · '+schedule+' · Last refresh job: '+(state.refresh?.status || 'not recorded'),message);
 queue.replaceChildren();
 for(const change of state.content_changes || []){const article=text('article','',queue,'item');text('h3',change.previous_hash?'Source content changed':'Initial source capture (no prior hash)',article);link(change.url,change.url,article);const note=text('p','Effective: ',article,'note');date('span',change.effective_date,note);text('span',' · Checked: ',note);date('span',change.detected_at,note,null,'Not recorded');text('p','Previous hash: '+(change.previous_hash || 'not recorded')+' · New hash: '+change.new_hash,article,'note');}
 for(const group of conflicts.subject_conflicts || []){
  const article=text('article','',queue,'item');const head=text('div','',article,'item-head');text('h3',subjectLabel(group.subject),head).title=group.subject;text('span','Different published figures',head,'tag disputed');
  const table=text('table','',article);const tr=text('tr','',text('thead','',table));for(const h of ['Value','Document / section','Effective','Checked'])text('th',h,tr);const body=text('tbody','',table);
  for(const row of group.members){const tr=text('tr','',body,row.url===group.preferred_url?'current':'superseded');text('td',row.unit+' '+row.value,tr,'val');const cell=text('td','',tr);link(row.url,row.title || row.url,cell);expandable(row.section,cell);date('td',row.effective_date,tr,'date');date('td',row.last_checked,tr,'date','Not recorded');}
  text('p','Compare product variants and printed conditions before treating differing figures as like-for-like conflicts.',article,'note');
 }
 for(const family of conflicts.families){const article=text('article','',queue,'item is-stale');const head=text('div','',article,'item-head');text('h3',family.title,head);text('span','Live superseded versions',head,'tag stale');link(family.current_url,'Preferred dated source: '+(readableDate(family.current_date) || 'unknown'),article);article.querySelector('a').title=family.current_date || 'unknown';for(const old of family.superseded){const p=text('p','',article,'note');date('span',old.date,p);text('span',' · '+old.path_class+' · ',p);link(old.url,old.url,p);}}
 for(const op of state.operations_queue || []){const article=text('article','',queue,'item');text('h3','Evidence instruction flag',article);const note=text('p','',article,'note');date('span',op.created_at,note);text('span',' · '+op.count+' pattern(s) removed',note);text('p',op.details,article,'note');}
 const failures=document.querySelector('.fails ul');failures.replaceChildren();
 for(const f of [...state.failures,...(state.robots_exclusions || []).map(r=>({url:r.url,http_status:'robots',fetch_error:r.reason}))]){const li=text('li','',failures);text('span',String(f.http_status || 'Unknown'),li,'code');const span=text('span','',li,'url');link(f.url,f.url,span);text('div',f.fetch_error || 'No error details recorded',span);}
 if(state.refresh?.last_job?.error)text('span',' · '+state.refresh.last_job.error,message);
}catch(error){message.textContent='Unable to read live operations: '+error.message;}}
button.addEventListener('click',async()=>{refreshing=true;button.disabled=true;try{const result=await json('/v1/refresh',{method:'POST'});message.textContent='Refresh job '+result.job_id+' '+result.status;}catch(error){message.textContent='Refresh failed: '+error.message;}finally{refreshing=false;await load();}});
load();const timer=setInterval(load,10000);return ()=>clearInterval(timer);
}
