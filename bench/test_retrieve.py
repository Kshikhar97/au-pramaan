"""Live corpus acceptance checks and measured hybrid-retrieval latency."""
import json
from pathlib import Path
import re
import time
import unittest
import numpy as np
from pramaan.index import model,stats,tokenize
from pramaan.retrieve import Retriever,query_variants,search,search_for_arbitration

QUERIES=['what does it cost to replace my debit card','what does it cost to replace my debit card','minimum balance for savings account','replac my debt card','what is the capital of France']


class RetrievalUnitChecks(unittest.TestCase):
    """Check lexical invariants without inventing any banking facts."""

    def test_numeric_currency_tokens(self) -> None:
        """Numeric separators normalize consistently while currency survives."""
        self.assertEqual(tokenize('TEST_PRODUCT: ₹1,399 / $300!'),['test','product','₹','1399','$','300'])

    def test_expansion_preserves_numeric_terms(self) -> None:
        """Expansion changes banking language, never amounts or product names."""
        variants=query_variants('TEST_PRODUCT minimum balance 1399')
        self.assertTrue(any('MAB' in v for v in variants))
        self.assertTrue(all('1399' in v and 'test_product' in v for v in variants))
        self.assertEqual(query_variants('replac my debt card',False),['replac my debt card'])


def replacement_evidence(hit) -> dict | None:
    """Read a debit replacement amount explicitly printed after its charge label.

    Do not treat annual fees, arbitrary numbers, or a credit-only row as debit
    replacement evidence. Preserve the matching source passage for inspection.
    """
    context=(str(hit.section)+' '+hit.text).lower()
    if not re.search(r'debit\s+cards?',context):
        return None
    for line in hit.text.splitlines():
        match=re.search(r'(?:replacement|reissuance|reissue)[^|]{0,160}?(?:\u20b9|rs\.?|inr)\s*(\d[\d,]*(?:\.\d+)?)',line,re.I)
        if match:
            return {'chunk_id':hit.chunk_id,'url':hit.url,'section':hit.section,
                    'effective_date':hit.effective_date,'path_class':hit.path_class,
                    'replacement_value':match.group(1).replace(',',''),
                    'evidence':line,'candidate_origin':hit.candidate_origin}
    return None


def main() -> None:
    """Run the revised seven gates, with steady-state timing after a warm-up."""
    start=time.perf_counter()
    # Warm the public search path, including model and index loading.
    search(QUERIES[0])
    cold=time.perf_counter()-start
    results=[]
    latencies=[]
    for query in QUERIES:
        start=time.perf_counter()
        hits=search(query)
        latencies.append((time.perf_counter()-start)*1000)
        results.append(hits)
    dated=[h.effective_date for h in results[0] if h.effective_date is not None]
    newest=max(dated) if dated else None
    survives=any(h.path_class=='old' or (h.effective_date is not None and newest is not None and h.effective_date<newest) for h in results[0])
    savings=lambda h:'saving' in (str(h.section)+' '+str(h.title)+' '+h.text).lower() and not any(t in (str(h.section)+' '+str(h.title)).lower() for t in ('loan','card'))
    candidates=search_for_arbitration(QUERIES[0])
    evidence=[value for h in candidates if (value:=replacement_evidence(h)) is not None]
    different=any(a['url']!=b['url'] and a['replacement_value']!=b['replacement_value'] for a in evidence for b in evidence)
    p50=float(np.percentile(latencies,50))
    p95=float(np.percentile(latencies,95))
    inside=results[0][0].fused_score if results[0] else 0.0
    outside=results[4][0].fused_score if results[4] else 0.0
    checks={
        '1_debit_replacement_top3_section':any(h.section is not None and bool(h.section.strip()) and replacement_evidence(h) is not None for h in results[0][:3]),
        '2_superseded_content_top12':survives,
        '3_savings_top5':len(results[2])>=5 and all(savings(h) for h in results[2][:5]),
        '4_typo_debit_replacement_top3':any(replacement_evidence(h) is not None for h in results[3][:3]),
        '5_score_thresholds':outside<0.05 and inside>0.10,
        '6_two_documents_different_replacement_values':different,
        '7_steady_state_p50_under_800ms':p50<800,
    }
    report={'chunk_count':stats()['chunk_count'],'cold_load_and_warmup_seconds':cold,
            'checks':checks,'p50_ms':p50,'p95_ms':p95,
            'in_domain_best_score':inside,'out_of_corpus_best_score':outside,
            'expanded_candidate_count':len(candidates),'replacement_evidence':evidence,
            'queries':[{'query':q,'variant_count':len(query_variants(q)),'latency_ms':ms,'hits':[vars(h) for h in hits]} for q,hits,ms in zip(QUERIES,results,latencies)]}
    Path('data/raw/retrieval_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='queries'},indent=2),flush=True)
    for query,hits,ms in zip(QUERIES,results,latencies):
        print(json.dumps({'query':query,'latency_ms':ms,'top3':[{'section':h.section,'url':h.url,'text':h.text[:500]} for h in hits[:3]]},indent=2),flush=True)
    assert all(checks.values()),f'Acceptance checks failed: {[key for key,value in checks.items() if not value]}'


if __name__=='__main__':
    main()
