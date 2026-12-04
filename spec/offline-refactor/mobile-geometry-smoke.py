from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
css=(root/'public/css/app.css').read_text()+'\n'+(root/'index/android-offline/layout.css').read_text()
def tmpl(name): return (root/'src/templates'/name).read_text().split('`',2)[1]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 for w,h in [(320,640),(360,800),(390,844),(540,960)]:
  page=b.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)
  page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1"><style>'+css+'</style><body class="true--mobile" style="font-size:12px"><div class="wrap__content"><div class="scroll scroll--mask scroll--over"><div class="scroll__content">'+tmpl('full/start_new.js')+'</div></div></div>'+tmpl('navigation_bar.js')+'<section class="settings-param selector" data-type="toggle"><div class="settings-param__name">Кэширование запросов</div><div class="settings-param__value">Да</div><div class="settings-param__descr">Сохранять ответы от серверов в кэш</div></section></body>')
  r=page.evaluate('''()=>{const bar=document.querySelector('.full-start-new__buttons');bar.querySelector('.button--subscribe').classList.remove('hide');const a=[...bar.children].filter(e=>e.getClientRects().length);a.forEach((e,i)=>{const s=e.querySelector('span');if(s)s.textContent=['Смотреть','Избранное','Реакции','Подписаться'][i]||'Ещё'});const row=document.querySelector('section.settings-param'),n=row.querySelector('.settings-param__name'),v=row.querySelector('.settings-param__value'),d=row.querySelector('.settings-param__descr');return {equal: a.slice(1).every(e=>Math.abs(e.offsetWidth-a[1].offsetWidth)<=1),paired:a[3].offsetTop===a[4].offsetTop,primary:a[0].offsetWidth===bar.clientWidth,mask:getComputedStyle(document.querySelector('.wrap__content .scroll')).maskImage==='none',toggle:getComputedStyle(row).display==='grid'&&v.offsetLeft>=n.offsetLeft+n.offsetWidth-1&&d.offsetTop>=n.offsetTop+n.offsetHeight,hidden: !document.querySelector('.buttons--container').getClientRects().length};}''')
  print(w,h,r);assert all(r.values());page.close()
 b.close()
