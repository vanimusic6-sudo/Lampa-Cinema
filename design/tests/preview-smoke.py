from playwright.sync_api import sync_playwright
from pathlib import Path
import json,base64,re
root=Path(__file__).resolve().parents[2]; out=root/'design/examples/screenshots';out.mkdir(exist_ok=True)
report=[]
html=(root/'design/examples/index.html').read_text()
html=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:'<style>'+((root/'design/examples'/m.group(1)).resolve()).read_text()+'</style>',html)
js=(root/'design/examples/lab.js').read_text()
# route local artwork requests via data URIs, preserving all CSS and markup.
art={i:'data:image/jpeg;base64,'+base64.b64encode((root/f'design/examples/art/photo-{i}.jpg').read_bytes()).decode() for i in range(6)}
html=html.replace('art/photo-0.jpg',art[0])
js=js.replace('art/photo-${i}.jpg','${art[i]}').replace('art/photo-${selected}.jpg','${art[selected]}')
js='const art='+json.dumps(art)+';'+js
html=html.replace('<script src="lab.js"></script>','<script>'+js+'</script>')
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 for width,height in [(360,800),(390,844),(1280,720)]:
  page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1)
  errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  page.set_content(html,wait_until='domcontentloaded');page.wait_for_selector('.lab-hero');
  assert page.locator('.lab-hero').is_visible()
  page.locator('[data-category=series]').click();assert page.locator('#results .card').count()==3
  page.keyboard.press('Escape');assert page.locator('.lab-hero').is_visible()
  page.locator('[data-watch]').click();assert page.locator('.lab-player').is_visible();assert not page.locator('.head').is_visible()
  page.keyboard.press('Escape');assert page.locator('.lab-hero').is_visible()
  assert page.locator('#screen').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
  if width>=800:
   assert page.locator('.lab-rail .menu__text').evaluate_all('(els)=>els.every(e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1)')
  if width in [390,1280]:page.screenshot(path=str(out/f'home-{width}.png'))
  page.locator('.lab-hero [data-film]').first.click();assert page.locator('.full-start-new__title').inner_text()=='Горизонт'
  assert page.locator('#screen').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
  page.locator('.full-start-new__title').evaluate('(e)=>e.textContent="Невероятная история путешествия за границы неизведанной вселенной"');assert page.locator('.full-start-new__title').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1');page.locator('.full-start-new__title').evaluate('(e)=>e.textContent="Горизонт"')
  if width==390:page.screenshot(path=str(out/'details-390.png'))
  page.locator('[data-save]').click();assert 'В коллекции' in page.locator('[data-save]').inner_text()
  page.locator('.button--play').click();assert page.locator('.lab-player').is_visible()
  page.locator('[data-pause]').click();assert 'panel--paused' not in page.locator('.player-panel').get_attribute('class')
  page.locator('.player-panel [data-quality]').click();assert page.locator('.lab-sheet').is_visible();page.locator('[data-pick="2160p"]').click();assert page.locator('.player-panel__quality').text_content()=='2160p'
  if width in [390,1280]:page.screenshot(path=str(out/f'player-{width}.png'))
  page.locator('.lab-exit').click();page.locator('.head [data-screen="settings"]').click();assert page.locator('.lab-panel').first.is_visible()
  if width==390:page.screenshot(path=str(out/'settings-390.png'))
  page.locator('.lab-panel [data-screen="downloads"]').click();assert page.locator('.lab-list-item').count()==3
  if width==390:page.screenshot(path=str(out/'downloads-390.png'))
  page.locator('.head [data-screen="search"]').click();page.locator('#query').fill('северный');assert page.locator('#results .card').count()==1
  page.locator('#query').fill('не найдено');assert page.locator('#results .card').count()==0
  assert not errors,errors
  report.append({'viewport':f'{width}x{height}','status':'PASS','checks':'home, category filter, direct play, full-screen exit, detail, long Russian title, save, playback mock, quality picker, settings, downloads, search, overflow; no JS errors'});page.close()
 browser.close()
(root/'design/tests/browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
