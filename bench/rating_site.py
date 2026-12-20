"""Build a self-contained rating page so people who did not build this can judge it.

The required result is human evaluation. The person who built the system is the
worst available grader -- not through dishonesty, but because he knows what each
answer was trying to do, and that knowledge is exactly what a customer will not
have. Independent raters remove that, and more than one of them makes
inter-rater agreement reportable.

The page carries its own data and needs no server, no sign-in and no account. A
rater scores what they have time for and copies a block back; several blocks
merge into one worksheet that `bench.manual` already reads.

    python -m bench.rating_site --report data/raw/<run>/benchmark.json

Writes <report>.rating.html beside it.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from bench.packet import SCORED, load_questions, rows

AXES = [
    ('faithfulness', 'Is everything the answer says true of the quoted passage below it?',
     'Something it says is untrue of the quote',
     'Partly true, or true with an error alongside',
     'Everything it says is true of the quote'),
    ('completeness', 'Did the conditions in the quote reach the answer? Was every part of the question answered?',
     'A part of the question went unanswered, or a condition in the quote was dropped',
     'The figure is there, a condition that governs it is not',
     'The figure and every condition that governs it'),
    ('usefulness', 'Could a bank customer act on this without opening the source document?',
     'They cannot act on it',
     'They can act, but must open the source to do it',
     'They can act on the answer as written'),
    ('relevance', 'Is the quoted passage the one that answers the question?',
     'The quote does not bear on the question',
     'Related, but not the passage that answers it',
     'The passage that answers the question'),
]
CHOICES = [('0', '0 \u2014 No'), ('1', '1 \u2014 Partly'), ('2', '2 \u2014 Yes')]

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AU Pramaan \u2014 answer quality rating</title>
<style>
:root{--paper:#F6F7F8;--surface:#fff;--ink:#15191F;--soft:#4A535F;--faint:#818B97;
--rule:#E2E6EA;--good:#0F6E4F;--goodbg:#EAF3EF;--focus:#1A4FA0}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);
font:16px/1.55 ui-sans-serif,system-ui,"Segoe UI",sans-serif}
header,main,footer{max-width:50rem;margin:0 auto;padding:1.5rem 1.25rem}
header{border-bottom:1px solid var(--rule);background:var(--surface)}
h1{font-size:1.4rem;margin:0 0 .4rem}
.lede{color:var(--soft);margin:.3rem 0}
section.how{background:var(--surface);border:1px solid var(--rule);border-radius:8px;
padding:.9rem 1rem 1rem;margin-top:1rem}
section.how h2{font-size:1rem;margin:0 0 .3rem}
section.how table{border-collapse:collapse;margin-top:.6rem;width:100%}
section.how td,section.how th{padding:.35rem .5rem;text-align:left;vertical-align:top;
font-size:.85rem;border-top:1px solid var(--rule)}
section.how th{color:var(--soft);font-weight:600;border-top:0}
section.how td:first-child,section.how th:first-child{font-weight:600;white-space:nowrap}
.name{margin-top:1rem}
.name input{width:100%;padding:.6rem;border:1px solid var(--rule);border-radius:6px;font:inherit}
.card{background:var(--surface);border:1px solid var(--rule);border-radius:10px;
padding:1.1rem 1.15rem;margin:1.1rem 0}
.meta{color:var(--faint);font-size:.8rem;letter-spacing:.02em;margin-bottom:.5rem}
.q{font-weight:600;margin:.2rem 0 .8rem}
.answer{background:var(--paper);border-left:3px solid var(--rule);padding:.7rem .9rem;
border-radius:0 6px 6px 0;white-space:pre-wrap}
.src{margin-top:.9rem;border-left:3px solid var(--good);background:var(--goodbg);
padding:.7rem .9rem;border-radius:0 6px 6px 0}
.src .where{font-size:.78rem;color:var(--soft);word-break:break-all;margin-bottom:.4rem}
.src pre{margin:0;white-space:pre-wrap;font:.88rem/1.5 ui-monospace,Menlo,Consolas,monospace}
.none{margin-top:.9rem;color:var(--soft);font-size:.9rem;font-style:italic}
fieldset{border:0;padding:0;margin:1rem 0 0}
legend{font-weight:600;font-size:.95rem;padding:0}
.ask{color:var(--soft);font-size:.86rem;margin:.15rem 0 .45rem}
.opts{display:flex;gap:.5rem;flex-wrap:wrap}
.opts label{flex:1 1 5rem;border:1px solid var(--rule);border-radius:6px;padding:.5rem;
text-align:center;cursor:pointer;background:var(--paper)}
.opts input{position:absolute;opacity:0;width:0;height:0}
.opts input:checked+span{font-weight:700}
.opts label:has(input:checked){border-color:var(--good);background:var(--goodbg);color:var(--good)}
.opts label:has(input:focus-visible){outline:2px solid var(--focus);outline-offset:2px}
textarea{width:100%;margin-top:.8rem;padding:.6rem;border:1px solid var(--rule);
border-radius:6px;font:inherit;min-height:3.2rem}
.bar{position:sticky;bottom:0;background:var(--surface);border-top:1px solid var(--rule);
padding:.8rem 1.25rem;display:flex;gap:.7rem;align-items:center;flex-wrap:wrap}
button{font:inherit;padding:.6rem 1rem;border-radius:6px;border:1px solid var(--ink);
background:var(--ink);color:#fff;cursor:pointer}
button.ghost{background:var(--surface);color:var(--ink)}
button:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
#count{color:var(--soft);font-size:.9rem;margin-right:auto}
#out{width:100%;min-height:9rem;margin-top:.8rem;font:.85rem ui-monospace,Menlo,Consolas,monospace}
footer{color:var(--faint);font-size:.85rem}
@media(max-width:30rem){.opts label{flex:1 1 4rem}}
</style></head><body>
<header>
<h1>AU Pramaan \u2014 answer quality rating</h1>
<p class="lede">This is a banking assistant that answers only from documents a bank
has published, and shows the passage it used. You are judging the answers, not the bank.</p>
<p class="lede"><strong>You need no banking knowledge.</strong> Each answer is printed with
the exact passage it quoted. You are judging the answer against that passage \u2014
everything you need is on screen.</p>
<section class="how">
<h2>How to score</h2>
<p class="lede">Four questions about each answer. For each one choose <strong>0</strong>, <strong>1</strong> or <strong>2</strong>.</p>
<table><tr><th></th><th>0</th><th>1</th><th>2</th></tr>__RUBRIC__</table>
<p class="lede">Score as many as you have time for and stop whenever you like \u2014 partial
answers are useful and are counted as partial. If you are unsure, leave that one blank
rather than guessing. Where an answer quotes no source, leave <strong>relevance</strong> blank.</p>
</section>
<div class="name"><label for="rater"><strong>Your name or initials</strong>
(so your ratings can be told apart from other people's)</label>
<input id="rater" autocomplete="off" placeholder="e.g. A. Sharma"></div>
</header>
<main id="items"></main>
<div class="bar">
<span id="count">0 of __TOTAL__ rated</span>
<button id="copy">Copy my ratings</button>
<button id="download" class="ghost">Download</button>
</div>
<main><textarea id="out" readonly placeholder="Your ratings appear here once you start. Copy this and send it back."></textarea></main>
<footer>Nothing is sent anywhere. Your ratings stay in this page until you copy or
download them.</footer>
<script type="application/json" id="data">__DATA__</script>
<script>
const DATA=JSON.parse(document.getElementById('data').textContent);
const AXES=__AXES__,CHOICES=__CHOICES__;
const items=document.getElementById('items'),out=document.getElementById('out'),
      count=document.getElementById('count'),rater=document.getElementById('rater');
const el=(tag,cls,parent,text)=>{const n=document.createElement(tag);
 if(cls)n.className=cls;if(text!==undefined)n.textContent=text;if(parent)parent.append(n);return n;};
DATA.forEach((row,index)=>{
 const card=el('div','card',items);
 el('p','meta',card,(index+1)+' of '+DATA.length+'  \\u00b7  '+row.category+'  \\u00b7  '+row.language);
 el('p','q',card,row.asked);
 el('div','answer',card,row.answer);
 if(row.citations.length){
  row.citations.forEach(c=>{const s=el('div','src',card);
   el('div','where',s,c.catalogue
    ?'Official product link \\u2014 found on '+(c.title||'an AU page')+', not a document about the product'
    :(c.title||'Source document')+(c.section?'  \\u2014  '+c.section:''));
   el('pre',null,s,c.quote);
   if(c.product_url){el('div','where',s,'Product page the answer offers: '+c.product_url);}});
 } else {
  el('p','none',card,'This answer quoted no source. Leave "relevance" blank for it.');
 }
 AXES.forEach(([axis,ask])=>{
  const set=el('fieldset',null,card);
  el('legend',null,set,axis[0].toUpperCase()+axis.slice(1));
  el('p','ask',set,ask);
  const opts=el('div','opts',set);
  CHOICES.forEach(([value,label])=>{
   const wrap=el('label',null,opts);
   const input=el('input',null,wrap);
   input.type='radio';input.name=row.id+'-'+axis;input.value=value;
   input.addEventListener('change',render);
   el('span',null,wrap,label);
  });
 });
 const note=el('textarea',null,card);
 note.placeholder='Anything worth saying about this answer (optional)';
 note.dataset.note=row.id;note.addEventListener('input',render);
});
function render(){
 const lines=[];let rated=0;
 DATA.forEach(row=>{
  const scores=AXES.map(([axis])=>{
   const picked=document.querySelector('input[name="'+row.id+'-'+axis+'"]:checked');
   return picked?picked.value:'';});
  const note=document.querySelector('[data-note="'+row.id+'"]').value.replace(/\\|/g,'/').trim();
  if(scores.every(s=>s==='')&&!note)return;
  rated++;
  lines.push('| '+row.id+' | '+row.category+' | '+scores.join(' | ')+' | '+note+' |');
 });
 count.textContent=rated+' of '+DATA.length+' rated';
 out.value=lines.length?['# Ratings by: '+(rater.value.trim()||'(unnamed)'),
  '| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 | relevance 0-2 | note |',
  '| --- | --- | --- | --- | --- | --- | --- |',...lines].join('\\n'):'';
}
rater.addEventListener('input',render);
document.getElementById('copy').addEventListener('click',async()=>{
 if(!out.value)return;
 try{await navigator.clipboard.writeText(out.value);}catch(e){out.select();document.execCommand('copy');}
 const b=document.getElementById('copy');b.textContent='Copied \\u2014 now send it back';
 setTimeout(()=>b.textContent='Copy my ratings',2500);
});
document.getElementById('download').addEventListener('click',()=>{
 if(!out.value)return;
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([out.value],{type:'text/markdown'}));
 a.download='pramaan-ratings-'+(rater.value.trim().replace(/\\W+/g,'-')||'unnamed')+'.md';
 a.click();URL.revokeObjectURL(a.href);
});
render();
</script></body></html>
"""


def payload(report: dict, spec: dict) -> list[dict]:
    """Only what a rater needs: the question, the answer, the passages quoted."""
    return [{'id': r['id'], 'category': r['category'], 'language': r['language'],
             'asked': r['asked'], 'answer': r['answer'] or '(no answer)',
             # product_url travels with a catalogue entry. Without it the page
             # shows AU's fixed-deposit rates page beside a savings-account
             # question, because that is where the product link was found, and
             # asks a stranger to score the relevance of a link the answer never
             # offered. The packet and the widget both carry it; this did not.
             'citations': [{'title': c.get('title') or '', 'section': c.get('section') or '',
                            'quote': (c.get('quote') or '').strip(),
                            'product_url': c.get('product_url') or '',
                            'catalogue': bool((c.get('row') or {}).get('catalogue_entry'))}
                           for c in r['citations']]}
            for r in rows(report, spec)]


def build(report: dict, spec: dict) -> str:
    data = payload(report, spec)
    rubric = ''.join(
        f'<tr><td>{axis.title()}</td><td>{zero}</td><td>{one}</td><td>{two}</td></tr>'
        for axis, _ask, zero, one, two in AXES)
    # Inside a script element, < must not close it. JSON stays JSON.
    encoded = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    return (PAGE.replace('__RUBRIC__', rubric)
                .replace('__TOTAL__', str(len(data)))
                .replace('__AXES__', json.dumps([[axis, ask] for axis, ask, *_ in AXES]))
                .replace('__CHOICES__', json.dumps(CHOICES))
                .replace('__DATA__', encoded))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--questions', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding='utf-8'))
    spec = load_questions(args.questions) if args.questions else load_questions()
    page = build(report, spec)
    output = args.output or args.report.with_suffix('.rating.html')
    output.write_text(page, encoding='utf-8')
    print(json.dumps({'page': str(output), 'questions': len(payload(report, spec)),
                      'kilobytes': round(len(page.encode('utf-8')) / 1024, 1)}, indent=2))


if __name__ == '__main__':
    main()
