from playwright.sync_api import sync_playwright
from pathlib import Path
from urllib.parse import urlsplit,unquote
root=Path('web/assets/lampa').resolve()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,user_agent='Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')
 errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
 def handle(r):
  url=urlsplit(r.request.url)
  path=root/unquote(url.path.lstrip('/'))
  if url.hostname=='lampa.test' and path.is_file() and path.resolve().is_relative_to(root):r.fulfill(path=str(path))
  else:r.abort()
 page.route('**/*',handle)
 try: page.goto('http://lampa.test/index.html',wait_until='domcontentloaded',timeout=5000)
 except Exception as e: print('Full startup blocked:',str(e).splitlines()[0]);page=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
 page.wait_for_timeout(1800)
 print('actual bundle startup',page.evaluate('({lampa:!!window.Lampa,templates:!!(window.Lampa&&Lampa.Template),body:document.body.className,head:!!document.querySelector(".head")})'),'page errors:',errors[:5])
 # Use actual stock template from source/bundle if it is registered. Layout fixtures isolate geometry from network APIs.
 css=(root/'css/app.css').read_text()+'\n'+(root/'layout.css').read_text()
 for w,h,touch in [(320,640,True),(390,844,True),(430,932,True),(844,390,True),(1280,720,False),(1920,1080,False)]:
  page.set_viewport_size({'width':w,'height':h})
  page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1"><style>'+css+'</style><body class="'+('true--mobile' if touch else '')+'" style="font-size:12px"><div class="head"><div class="head__body"><div class="head__title">Short</div><div class="head__actions"><div class="head__action">A</div></div></div></div><div style="padding-top:70px" class="full-start-new"><div class="full-start-new__buttons">'+''.join('<div class="full-start__button selector"><svg></svg><span>Доступное действие '+str(i)+'</span></div>' for i in range(7))+'</div></div></body>')
  result=page.evaluate('''()=>{const head=document.querySelector('.head__body'), title=document.querySelector('.head__title'),bar=document.querySelector('.full-start-new__buttons'), buttons=[...bar.children];const h=head.getBoundingClientRect().height, dims=buttons.map(x=>[x.offsetWidth,x.offsetHeight,x.offsetLeft,x.offsetTop]);title.textContent='Длинное название фильма '.repeat(30);buttons[2].classList.add('focus');return {head:h===head.getBoundingClientRect().height,focus:JSON.stringify(dims)===JSON.stringify(buttons.map(x=>[x.offsetWidth,x.offsetHeight,x.offsetLeft,x.offsetTop])),overflow:bar.scrollWidth<=bar.clientWidth+1}}''')
  print(w,h,result); assert all(result.values())
 b.close()
