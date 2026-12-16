"""Live Section A checks against a running API and a phone-sized Chromium page."""
import argparse
import asyncio
import json
from pathlib import Path
import time
import httpx
from playwright.async_api import async_playwright


async def check(base: str,output: Path) -> dict:
    """Exercise actual API evidence, concurrent handlers, mobile UI and microphone calls."""
    output.mkdir(parents=True,exist_ok=True)
    report={}
    async with httpx.AsyncClient(base_url=base,timeout=120) as client:
        health=(await client.get('/v1/health'));health.raise_for_status()
        report['health_before']=health.json()
        async def ask(question):
            response=await client.post('/v1/ask',json={'question':question})
            response.raise_for_status();return response.json()
        clock=time.perf_counter()
        answers=await asyncio.gather(ask('What replacement fees do the published debit card documents state?'),ask('minimum balance for savings account'))
        report['concurrent_two_asks_ms']=(time.perf_counter()-clock)*1000
        report['answer_citation_counts']=[len(a['citations']) for a in answers]
        assert all(a['citations'] and a['mode']=='verified_extractive' and not a['refused'] for a in answers)
        assert any('200' in c['quote'] and 'Replacement' in (c['section'] or '') for c in answers[0]['citations'])
        outside=await ask('what is the capital of France')
        assert outside['refused'];report['out_of_corpus_refused']=True
        report['debit_answer']=answers[0]
        report['crawl']=(await client.get('/v1/crawl/status')).json()
        report['conflicts']=(await client.get('/v1/conflicts')).json()
        report['health_after']=(await client.get('/v1/health')).json()
        assert report['health_after']['startup_index_loads']==1
        assert report['crawl']['documents']>0
        assert report['conflicts']['families']
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
        context=await browser.new_context(viewport={'width':390,'height':844},is_mobile=True,device_scale_factor=1)
        await context.add_init_script('''
          window.micCalls=[];
          const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
          navigator.mediaDevices.getUserMedia=async constraints=>{
            window.micCalls.push(constraints);return original(constraints);
          };
        ''')
        page=await context.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        await page.goto(base,wait_until='networkidle')
        await page.locator('pramaan-widget textarea').fill('What replacement fees do the published debit card documents state?')
        await page.locator('pramaan-widget .ask').click()
        await page.locator('pramaan-widget article').first.wait_for(timeout=120000)
        assert await page.locator('pramaan-widget article a').count()>0
        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        await page.screenshot(path=str(output/'mobile_widget.png'),full_page=True)
        report['voice']={'test_device':'Chromium synthetic microphone; speech transcription not simulated','languages':[]}
        assert await page.evaluate('!!(window.SpeechRecognition || window.webkitSpeechRecognition)')
        for language in ['en-IN','hi-IN']:
            await page.locator('pramaan-widget select').select_option(language)
            await page.locator('pramaan-widget .voice').click()
            await page.wait_for_function('''language=>document.querySelector('pramaan-widget').recognition?.lang===language''',arg=language)
            actual=await page.evaluate("document.querySelector('pramaan-widget').recognition.lang")
            report['voice']['languages'].append(actual)
            await page.evaluate("document.querySelector('pramaan-widget').recognition.abort()")
            await page.wait_for_function("!document.querySelector('pramaan-widget').shadowRoot.querySelector('.voice').disabled")
        report['voice']['getUserMedia_calls']=await page.evaluate('window.micCalls')
        assert report['voice']['getUserMedia_calls']==[{'audio':True},{'audio':True}]
        await page.goto(base+'/admin',wait_until='networkidle')
        await page.wait_for_function("document.querySelectorAll('#summary .card').length===6")
        report['admin']={'summary':await page.locator('#summary').inner_text(),'failure_rows':await page.locator('#failures tr').count(),'families':await page.locator('#families article').count()}
        assert report['admin']['families']==len(report['conflicts']['families'])
        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        await page.screenshot(path=str(output/'mobile_admin.png'),full_page=True)
        await page.goto(base+'/docs',wait_until='networkidle')
        await page.locator('.swagger-ui .opblock').first.wait_for()
        report['openapi_rendered']=True;report['browser_errors']=errors
        assert not errors
        await browser.close()
    (output/'serving_checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('debit_answer','crawl','conflicts')},indent=2))
    return report


def main() -> None:
    """Validate a running local instance without triggering a live corpus refresh."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',default='http://127.0.0.1:8000')
    parser.add_argument('--output',type=Path,default=Path('data/raw/serving_checks'))
    args=parser.parse_args();asyncio.run(check(args.base_url,args.output))


if __name__=='__main__': main()
