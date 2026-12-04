from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
css=(root/'public/css/app.css').read_text()+'\n'+(root/'index/android-offline/layout.css').read_text()
def template(name):return (root/'src/templates'/name).read_text().split('`',2)[1]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 for w,h,mobile in [(320,640,True),(390,844,True),(540,960,True),(844,390,True),(1280,720,False),(1920,1080,False)]:
  page=b.new_page(viewport={'width':w,'height':h},has_touch=mobile,is_mobile=mobile,reduced_motion='reduce')
  cls=('true--mobile '+('orientation--landscape' if w>h else '') if mobile else '')
  page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1"><style>'+css+'</style><body class="'+cls+'" style="font-size:12px">'+template('head.js')+template('navigation_bar.js')+'<section style="position:absolute;top:80px;left:0;right:0;max-width:620px">'+template('settings/player.js')+'</section></body>')
  r=page.evaluate('''()=>{const h=document.querySelector('.head__body'),t=document.querySelector('.head__title');const height=h.offsetHeight;t.textContent='Очень длинное название фильма '.repeat(20);const rows=[...document.querySelectorAll('section .settings-param')].filter(e=>e.getClientRects().length);rows.forEach((e,i)=>{e.querySelector('.settings-param__name').textContent='Настройка с длинным названием '+i;const v=e.querySelector('.settings-param__value');if(v)v.textContent='Встроенный плеер';const d=e.querySelector('.settings-param__descr');if(d)d.textContent='Описание параметра, которое необходимо корректно переносить на узком экране.'});let dims=rows.map(e=>[e.offsetWidth,e.offsetHeight]);rows[0].classList.add('focus');const nav=document.querySelector('.navigation-bar__body');return {header:height===h.offsetHeight,focus:JSON.stringify(dims)===JSON.stringify(rows.map(e=>[e.offsetWidth,e.offsetHeight])),settings:rows.every(e=>e.scrollWidth<=e.clientWidth+1),hidden:[...document.querySelectorAll('section .settings-param.hide')].every(e=>!e.getClientRects().length),nav:!nav.getClientRects().length||nav.scrollWidth<=nav.clientWidth+1,motion:getComputedStyle(rows[0]).transitionDuration==='0s'} }''')
  print(w,h,r);assert all(r.values());page.close()
 b.close()
