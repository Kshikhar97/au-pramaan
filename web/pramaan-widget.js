/* Embeddable, dependency-free evidence viewer. Source content is always text. */
class PramaanWidget extends HTMLElement {
  constructor() {
    super(); this.attachShadow({mode: 'open'}); this.recognition = null;
    this.shadowRoot.innerHTML = `
      <style>
        :host{display:block;max-width:850px;font:16px/1.5 system-ui,sans-serif;color:#182f36}
        *{box-sizing:border-box}section{background:#fff;border:1px solid #cddad8;border-radius:18px;padding:clamp(16px,4vw,28px);box-shadow:0 12px 36px #143c3210}
        h2{font-size:1.4rem;margin:0 0 6px}p{margin:8px 0}small{color:#526b70}label{display:block;font-weight:600;margin-top:16px}
        textarea,select,button{font:inherit;border-radius:9px;border:1px solid #9bb2af;padding:10px}textarea{width:100%;resize:vertical;min-height:100px;background:#fbfdfc;color:inherit}
        .controls{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}select{flex:1;min-width:100px;background:white}button{cursor:pointer;background:#075b51;color:white;font-weight:600}button.secondary{background:#eff6f3;color:#075b51}button:disabled{opacity:.55;cursor:wait}
        :focus-visible{outline:3px solid #e5ac3e;outline-offset:3px}.status{min-height:28px;color:#435f64}.status.error{color:#a12525}
        article{border-top:1px solid #dbe5e2;margin-top:18px;padding-top:18px;min-width:0}a{color:#075b51;overflow-wrap:anywhere}blockquote{margin:12px 0;padding:12px 16px;border-left:3px solid #e5ac3e;background:#f6f9f7;white-space:pre-wrap;overflow-wrap:anywhere;font-size:.94rem}
        .meta{font-size:.85rem;color:#526b70;overflow-wrap:anywhere}.cell{padding:8px 0;border-top:1px solid #edf1ef;white-space:pre-wrap;overflow-wrap:anywhere}.cell strong{display:block;font-size:.9rem}
        @media(max-width:420px){.controls button{flex:1}section{border-radius:12px}h2{font-size:1.25rem}}
      </style>
      <section aria-label="AU Pramaan banking search">
        <h2>AU Pramaan</h2><small>Find published banking information with source evidence.</small>
        <form><label for="question">Your question</label><textarea id="question" maxlength="2000" required placeholder="What does it cost to replace my debit card?"></textarea>
        <div class="controls"><select aria-label="Voice input language"><option value="en-IN">English (India)</option><option value="hi-IN">Hindi (हिन्दी)</option></select><button type="button" class="secondary voice" aria-label="Start voice input">Speak</button><button type="submit" class="ask">Ask</button></div></form>
        <p class="status" role="status" aria-live="polite"></p><div class="results" aria-live="polite"></div>
      </section>`;
  }
  connectedCallback() {
    this.shadowRoot.querySelector('form').addEventListener('submit', e => {e.preventDefault();this.ask();});
    this.shadowRoot.querySelector('.voice').addEventListener('click', () => this.listen());
  }
  disconnectedCallback() { if (this.recognition) this.recognition.abort(); }
  status(message, error=false) {const el=this.shadowRoot.querySelector('.status');el.textContent=message;el.classList.toggle('error',error);}
  async listen() {
    const Recognition=window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition || !navigator.mediaDevices?.getUserMedia) {this.status('Voice input is unavailable in this browser. You can type your question.',true);return;}
    const button=this.shadowRoot.querySelector('.voice');button.disabled=true;
    try {
      this.status('Requesting microphone access…');
      const stream=await navigator.mediaDevices.getUserMedia({audio:true});
      stream.getTracks().forEach(track => track.stop());
      this.recognition=new Recognition();this.recognition.lang=this.shadowRoot.querySelector('select').value;
      this.recognition.interimResults=false;this.recognition.continuous=false;
      this.recognition.onresult=event=>{this.shadowRoot.querySelector('textarea').value=Array.from(event.results).map(result=>result[0].transcript).join(' ');this.status('Check your question, then select Ask.');};
      this.recognition.onerror=event=>this.status('Voice input: '+event.error+'. Please try again or type your question.',true);
      this.recognition.onend=()=>{button.disabled=false;};
      this.recognition.start();this.status('Listening…');
    } catch(error) {button.disabled=false;this.status('Microphone access failed: '+error.message,true);}
  }
  async ask() {
    const question=this.shadowRoot.querySelector('textarea').value.trim();if (!question) return;
    const button=this.shadowRoot.querySelector('.ask');button.disabled=true;this.status('Searching published sources…');
    const root=this.shadowRoot.querySelector('.results');root.replaceChildren();
    try {
      const base=(this.getAttribute('api-base') || '').replace(/\/$/,'');
      const response=await fetch(base+'/v1/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,language:this.shadowRoot.querySelector('select').value}),signal:AbortSignal.timeout(45000)});
      if (!response.ok) throw new Error('Search returned HTTP '+response.status);
      const data=await response.json();
      if (data.status==='clarify') {const text=document.createElement('p');text.textContent=data.answer;root.append(text);this.status('Please add this detail to your question.');return;}
      if (data.refused) {const text=document.createElement('p');text.textContent=data.answer;root.append(text);this.status('No sufficiently supported answer found.');return;}
      const answer=document.createElement('p');answer.style.whiteSpace='pre-wrap';answer.textContent=data.answer;root.append(answer);
      this.status('Published evidence — check the card or account variant and effective date.');
      for (const citation of data.citations) {
        const article=document.createElement('article');
        const heading=document.createElement('strong');heading.textContent=citation.section || 'Section unavailable';article.append(heading);
        const meta=document.createElement('p');meta.className='meta';meta.textContent='Effective date: '+(citation.effective_date || 'Unknown — no accepted date')+' · '+(citation.row?.label ? 'Row: '+citation.row.label : 'Source passage');article.append(meta);
        const quote=document.createElement('blockquote');quote.textContent=citation.quote;article.append(quote);
        for (const cell of citation.row?.cells || []) {const item=document.createElement('div');item.className='cell';const label=document.createElement('strong');label.textContent=cell.column || 'Column attribution unavailable';const value=document.createElement('span');value.textContent=cell.value;item.append(label,value);article.append(item);}
        const link=document.createElement('a');
        try {const url=new URL(citation.url);if (!['https:','http:'].includes(url.protocol)) throw new Error('Unsupported source URL');if (citation.row?.page) url.hash='page='+citation.row.page;link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent=citation.title || 'Open source document';article.append(link);}catch(error){const note=document.createElement('p');note.textContent='Source link unavailable: '+error.message;article.append(note);}
        root.append(article);
      }
    } catch(error) {this.status('Unable to complete the search: '+error.message,true);}
    finally {button.disabled=false;}
  }
}
if (!customElements.get('pramaan-widget')) customElements.define('pramaan-widget',PramaanWidget);
