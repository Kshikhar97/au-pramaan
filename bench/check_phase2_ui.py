"""Live phone UI, shadow-root embedding, voice permissions and real operations data."""
import asyncio,json
from pathlib import Path
from playwright.async_api import async_playwright

async def main():
 out=Path('data/raw/phase2_ui');out.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
  context=await browser.new_context(viewport={'width':390,'height':844},is_mobile=True)
  await context.add_init_script('window.micCalls=[]; const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=async c=>{window.micCalls.push(c);return original(c);};')
  page=await context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto('http://127.0.0.1:8000/',wait_until='domcontentloaded');await page.locator('pramaan-widget .composer textarea').wait_for()
  assert await page.locator('pramaan-widget .clarify .chip').count()>=3
  assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  await page.screenshot(path=str(out/'starters.png'))
  await page.locator('pramaan-widget textarea').fill('Where can I find the latest schedule of charges?');await page.locator('pramaan-widget .send').click()
  await page.locator('pramaan-widget .evidence').first.wait_for(timeout=60000)
  assert await page.locator('pramaan-widget .evidence a').count()>0
  await page.evaluate("document.querySelector('pramaan-widget').shadowRoot.querySelector('.transcript').scrollTop=0")
  await page.screenshot(path=str(out/'answer.png'))
  languages=[]
  for language in ['en-IN','hi-IN']:
   await page.locator('pramaan-widget select').select_option(language);await page.locator('pramaan-widget [aria-label="Ask by voice"]').click()
   await page.wait_for_function("language=>document.querySelector('pramaan-widget').recognition?.lang===language",arg=language)
   languages.append(await page.evaluate("document.querySelector('pramaan-widget').recognition.lang"));await page.evaluate("document.querySelector('pramaan-widget').recognition.abort()")
  assert languages==['en-IN','hi-IN']
  mic=await page.evaluate('window.micCalls');assert mic==[{'audio':True},{'audio':True}]
  # Renderer fixtures are obviously TEST data; the live page above used real HTTP.
  await page.evaluate("document.querySelector('pramaan-widget').render({status:'clarify',verified:true,answer:'TEST_EVIDENCE. Which TEST_PRODUCT?',chips:['TEST_A','TEST_B'],citations:[]})")
  assert await page.locator('pramaan-widget .chip',has_text='TEST_A').count()==1
  await page.evaluate("document.querySelector('pramaan-widget').render({status:'escalated',route:'human_help',route_url:'https://test.invalid',answer:'TEST_ROUTE',citations:[]})")
  assert await page.locator('pramaan-widget .provenance a',has_text='Open AU').count()==1
  await page.goto('http://127.0.0.1:8000/admin',wait_until='domcontentloaded');await page.wait_for_function("!document.querySelector('.state').innerText.includes('Loading')")
  assert await page.locator('.queue article').count()>0
  await page.set_viewport_size({'width':1280,'height':900});await page.screenshot(path=str(out/'admin.png'),full_page=True)
  report={'phone_viewport':[390,844],'shadow_root':True,'voice_languages':languages,'microphone_calls':mic,'synthetic_microphone':True,'transcription_tested':False,'admin_items':await page.locator('.queue article').count(),'browser_errors':errors}
  assert not errors
  (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
  await browser.close()

if __name__=='__main__':asyncio.run(main())
