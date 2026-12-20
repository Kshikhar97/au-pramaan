/* Supplied design CSS and structure are retained; source strings are never HTML. */
(()=>{
const script=document.currentScript;
const assets=new URL('.',script?.src || new URL('/web/',location.href));
const demo=script?.hasAttribute('data-pramaan-demo');
const documentName=citation=>{
 // 249 of AU's PDFs print no title, so `title` is legitimately absent. The
 // filename AU published is not a constructed name: compose.py already falls
 // back to it inside the answer sentence, and a link reading "Open source
 // document" beside a sentence naming "Debit-Card-SOC.pdf" describes one
 // document two ways.
 if(citation.title)return citation.title;
 try{const name=decodeURIComponent(new URL(citation.url).pathname.split('/').filter(Boolean).pop() || '');
  if(name)return name;}catch(error){}
 return 'Open source document';
};
const STATE={
 // The deck names four states and their colours: green for a verified claim,
 // amber where something needs the customer's attention, grey for an honest
 // refusal. Never red -- declining to guess is not an error. Until now the
 // state lived only in the JSON, and a verified clarification on screen was
 // indistinguishable from a settled answer.
 clarify:['Clarification','is-disputed'],
 cannot_confirm:['Cannot confirm','is-unknown'],
 escalated:['Official support','is-unknown'],
 refused:['Refused','is-unknown'],
 warming_up:['Starting up','is-unknown'],
 unavailable:['Unavailable','is-unknown'],
 queue_full:['Busy','is-unknown'],
 timeout:['Timed out','is-unknown'],
};
const stateOf=(data,conflict)=>{
 if(conflict)return ['Conflict disclosed','is-disputed'];
 if(data.status==='answered')return data.verified?['Verified','']:['Answer — not verified','is-unknown'];
 return STATE[data.status] || [data.status || 'Response','is-unknown'];
};
const text=(tag,value,parent,cls)=>{const node=document.createElement(tag);node.textContent=value;if(cls)node.className=cls;if(parent)parent.append(node);return node;};
const link=(url,label,parent)=>{try{const parsed=new URL(url);if(!['http:','https:'].includes(parsed.protocol))throw Error('Unsupported URL');const a=text('a',label,parent);a.href=parsed.href;a.target='_blank';a.rel='noopener noreferrer';return a;}catch(error){return text('span','Source link unavailable',parent);}};
class PramaanWidget extends HTMLElement {
 constructor(){super();this.attachShadow({mode:'open'});this.session=null;this.recognition=null;this.started=false;}
 connectedCallback(){if(!this.started){this.started=true;this.mount().catch(error=>text('p','Unable to load the search interface: '+error.message,this.shadowRoot));}}
 async mount(){
  const response=await fetch(new URL('index.html',assets));if(!response.ok)throw Error('HTTP '+response.status);
  const doc=new DOMParser().parseFromString(await response.text(),'text/html');
  for(const style of doc.querySelectorAll('head style'))this.shadowRoot.append(style.cloneNode(true));
  const css=doc.querySelector('style').textContent;const vars=css.match(/:root\s*\{([\s\S]*?)\}/)?.[1] || '';
  // Shadow-host bridge only; the original stylesheet above remains unchanged.
  const bridge=document.createElement('style');bridge.textContent=`:host{${vars}display:block;color:var(--ink);font-family:'IBM Plex Sans',system-ui,sans-serif;font-size:var(--step-0);line-height:1.55}.answer p{white-space:pre-wrap;overflow-wrap:anywhere}`;this.shadowRoot.append(bridge);
  for(const font of doc.querySelectorAll('link[rel="stylesheet"]'))this.shadowRoot.append(font.cloneNode(true));
  const frame=doc.querySelector('.frame');this.shadowRoot.append(frame);
  this.transcript=frame.querySelector('.transcript');this.input=frame.querySelector('textarea');this.input.maxLength=2000;this.form=frame.querySelector('form');
  const controls=text('div','',this.form,'clarify');this.language=document.createElement('select');this.language.setAttribute('aria-label','Voice input language');
  for(const [value,label] of [['en-IN','English (India)'],['hi-IN','Hindi (भारत)']]){const option=text('option',label,this.language);option.value=value;}this.language.className='chip';controls.append(this.language);this.form.insertBefore(controls,this.form.querySelector('.foot'));
  this.status=text('p','',this.form,'foot');this.status.setAttribute('role','status');this.status.setAttribute('aria-live','polite');
  this.transcript.setAttribute('aria-live','polite');
  const starters=text('div','',this.transcript,'answer');text('p','Ask about AU’s published banking information.',starters);
  const chips=text('div','',starters,'clarify');for(const q of ['What does it cost to replace my debit card?','What documents are required to open an account?','Where can I find the schedule of charges?'])this.chip(q,chips);
  this.form.addEventListener('submit',event=>{event.preventDefault();this.ask();});frame.querySelector('[aria-label="Ask by voice"]').addEventListener('click',()=>this.listen());
 }
 chip(label,parent){const button=text('button',label,parent,'chip');button.type='button';button.addEventListener('click',()=>{this.input.value=label;this.ask();});}
 async listen(){
  const Recognition=window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!Recognition || !navigator.mediaDevices?.getUserMedia){this.status.textContent='Voice input is unavailable in this browser. You can type your question.';return;}
  try{this.status.textContent='Requesting microphone access…';const stream=await navigator.mediaDevices.getUserMedia({audio:true});stream.getTracks().forEach(track=>track.stop());
   this.recognition=new Recognition();this.recognition.lang=this.language.value;this.recognition.interimResults=false;
   this.recognition.onresult=event=>{this.input.value=Array.from(event.results).map(r=>r[0].transcript).join(' ');this.status.textContent='Check your question, then send it.';};
   this.recognition.onerror=event=>{this.status.textContent='Voice input: '+event.error+'. You can type your question.';};this.recognition.start();this.status.textContent='Listening…';
  }catch(error){this.status.textContent='Microphone access failed: '+error.message;}
 }
 async ask(){
  const question=this.input.value.trim();if(!question || this.pending)return;this.pending=true;
  const send=this.form.querySelector('[type="submit"]');send.disabled=true;const asked=text('div','Checking your question…',this.transcript,'asked');this.input.value='';this.status.textContent='Checking published evidence…';
  try{const base=(this.getAttribute('api-base') || assets.origin).replace(/\/$/,'');const response=await fetch(base+'/v1/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,language:this.language.value,session_id:this.session}),signal:AbortSignal.timeout(45000)});
   const data=await response.json();asked.textContent=data.display_question || '[Question withheld]';if(!response.ok && !data.answer)throw Error('HTTP '+response.status);this.session=data.session_id || this.session;this.render(data);this.status.textContent='';
  }catch(error){this.render({status:'cannot_confirm',answer:'I cannot complete the request right now. Please try again. '+error.message,citations:[]});this.status.textContent='Request failed.';}
  finally{this.pending=false;send.disabled=false;this.reveal();}
 }
 reveal(){
  // Bring the start of the new answer to the top of the transcript, not the
  // bottom of the scroll. Evidence rails are taller than the answer they
  // support, so scrolling to the end left the answer above the viewport and
  // the reader looking at provenance for a sentence they had not seen.
  const answer=this.answer;
  if(!answer){this.transcript.scrollTop=this.transcript.scrollHeight;return;}
  const offset=answer.getBoundingClientRect().top-this.transcript.getBoundingClientRect().top;
  this.transcript.scrollTop=Math.max(0,this.transcript.scrollTop+offset);
 }
 render(data){
  const root=text('div','',this.transcript,'answer');this.answer=root;
  const amounts=new Set((data.facts || []).map(f=>(f.fields || {}).amount).filter(Boolean));
  const [label,tone]=stateOf(data,amounts.size>1);
  text('span',label,root,tone?'stamp '+tone:'stamp');
  text('p',data.answer,root);
  const unknown=!data.verified || data.status==='cannot_confirm';
  for(const citation of data.citations || []){
   const rail=text('div','',root,'evidence'+(unknown?' is-unknown':''));text('p',citation.quote,rail,'quote');const dl=text('dl','',rail,'provenance');
   // A catalogue entry is an official product link. It has no section to
   // attribute — saying the attribution is unreliable there reports a defect
   // that is not one, on every product in the list — and its url is the page
   // the link was found on, not a document about the product. Calling that
   // 'Document' puts a fixed-deposit rates page under a savings-account
   // question and reads as a mis-citation the answer did not make.
   const catalogue=Boolean(citation.row && citation.row.catalogue_entry);
   text('dt',catalogue?'Found on':'Document',dl);link(citation.url,documentName(citation),text('dd','',dl));
   if(citation.product_url){text('dt','Product page',dl);link(citation.product_url,'View account details',text('dd','',dl));}
   const section=citation.section || (catalogue?'Official product link — no section applies':'Unknown — no reliable section attribution');
   for(const [label,value] of [['Section',section],['Effective',citation.effective_date || 'Unknown — not substituted'],['Checked',citation.last_checked || 'Not recorded']]){text('dt',label,dl);text('dd',value,dl);}
  }
  // Structural, not textual: the English sentence test lost this panel in the
  // Hindi and Hinglish frames, on the one question built to demonstrate it.
  if(amounts.size>1){
   const details=text('details','',root,'conflict');text('summary','Published figures differ — review product conditions and dates',details);const body=text('div','',details,'conflict-body');
   for(const c of data.citations || []){const p=text('p',(c.effective_date || 'Undated')+' · '+(c.section || 'Unknown section')+' · ',body);link(c.url,documentName(c),p);}
  }
  if(data.status==='clarify'){
   const choices=data.chips || ['Compare published features','Explain minimum balance','Show the schedule of charges'];const holder=text('div','',root,'clarify');for(const choice of choices)this.chip(choice,holder);
  }
  if(data.route==='secure_channel' || data.route==='human_help'){
   const rail=text('div','',root,'evidence is-unknown');const dl=text('dl','',rail,'provenance');text('dt','Next step',dl);link(data.route_url,'Open AU’s official channel',text('dd','',dl));text('dt','Privacy',dl);text('dd','Do not share account numbers, PINs or OTPs here.',dl);
  }else if(!(data.citations || []).length && unknown){const rail=text('div','',root,'evidence is-unknown');text('p','No sufficiently supported answer is being asserted.',rail,'quote');}
 }
 disconnectedCallback(){this.recognition?.abort();}
}
if(!customElements.get('pramaan-widget'))customElements.define('pramaan-widget',PramaanWidget);
if(demo){const frame=document.querySelector('.frame');const host=document.createElement('pramaan-widget');frame?.replaceWith(host);}
})();
