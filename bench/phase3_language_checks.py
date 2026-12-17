"""Real API equality of verified facts, numeric literals and full citations."""
import json
from pathlib import Path
import httpx
from pramaan.guard import sanitize
from pramaan.translate import numbers

CASES={
 'eternity_replacement':[('AU Eternity debit card replacement charge','en-IN'),('AU Eternity डेबिट कार्ड बदलने का शुल्क कितना है','hi-IN'),('AU Eternity debit card replacement ka charge kitna hai','hinglish')],
 'savings_catalogue':[('what savings accounts do you offer','en-IN'),('कौनसे बचत खाते उपलब्ध हैं','hi-IN'),('kaunse savings accounts available hain','hinglish')],
 'replacement':[("what does it cost to replace my debit card",'en-IN'),('मेरा डेबिट कार्ड बदलने का शुल्क कितना है','hi-IN'),('mera debit card replacement ka charge kitna hai','hinglish')],
 'fd_24_months':[("What is AU's FD rate for a 24 month deposit?",'en-IN'),('24 महीने के एफडी की ब्याज दर क्या है','hi-IN'),('24 mahine FD ka interest rate kya hai','hinglish')],
 'fd_24_months_plus_day':[("What is AU's FD rate for 24 months and 1 day?",'en-IN'),('24 महीने और 1 दिन के एफडी की ब्याज दर क्या है','hi-IN'),('24 mahine aur 1 din FD ka interest rate kya hai','hinglish')],
}

def main() -> None:
    """Exercise English verification first and deterministic parallel rendering."""
    results={}
    with httpx.Client(base_url='http://127.0.0.1:8000',timeout=60,trust_env=False) as client:
        for name,queries in CASES.items():
            answers=[]
            for question,language in queries:
                response=client.post('/v1/ask',json={'question':question,'language':language});response.raise_for_status();a=response.json()
                assert a['verified'] and a['figures_preserved'],a
                answers.append(a);print(json.dumps({'case':name,'language':language,'answer':a['answer'],'citations':len(a['citations'])}),flush=True)
            assert all(a['facts']==answers[0]['facts'] and a['citations']==answers[0]['citations'] and numbers(a['answer'])==numbers(answers[0]['answer']) for a in answers)
            results[name]=answers
        refused=client.post('/v1/ask',json={'question':'फ्रांस की राजधानी क्या है','language':'hi-IN'}).json()
        assert refused['refused'] and not refused['citations'] and refused['route']=='coverage_limit'
    Path('bench/results/phase3_language_checks.json').write_text(json.dumps(sanitize({'cases':results,'outside_coverage':refused}),indent=2,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':main()
