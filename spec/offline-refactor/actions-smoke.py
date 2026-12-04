from pathlib import Path
import sys,zipfile
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
with zipfile.ZipFile(sys.argv[1]) as z:
    stock=z.read('assets/lampa/css/app.css').decode(); jquery=z.read('assets/lampa/vender/jquery/jquery.js').decode()
css=(root/'index/android-offline/layout.css').read_text(); js=(root/'index/android-offline/hero.js').read_text()
fixture='''<div id="root"><div class="full-start-new"><div class="full-start-new__body"><div class="full-start-new__left"><div class="full-start-new__poster background--poster"><img class="full-start-new__img"></div></div><div class="full-start-new__right"><div class="full-start-new__head">2025 · Россия</div><div class="full-start-new__title">Очень длинное название фильма</div><div class="full-start-new__rate-line"><div class="full-start__rate">8.2</div><div class="full-start__status">Выпущенный</div></div><div class="full-start-new__details">Фантастика · Приключения</div><div class="full-start-new__reactions">Нет реакций</div><div class="full-start-new__buttons"><div class="full-start__button selector button--play"><svg></svg><span>Смотреть</span></div><div class="full-start__button selector button--book"><svg></svg><span>Избранное</span></div><div class="full-start__button selector button--reaction"><svg></svg><span>Реакции</span></div><div class="full-start__button selector button--options"><svg></svg></div><div class="full-start__button selector button--subscribe hide"><span>Подписаться</span></div></div></div></div><div class="buttons--container hide"><div class="full-start__button view--online selector"><span>Capsule Online</span></div><div class="full-start__button view--trailer selector"><span>Трейлер</span></div><div class="full-start__button view--hidden hide"><span>Скрыто</span></div></div></div></div><div class="navigation-bar"><div class="navigation-bar__body"><div class="navigation-bar__item"><div class="navigation-bar__icon"></div><div class="navigation-bar__label">Главная</div></div></div></div>'''
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for w,h,mobile in [(320,640,True),(390,844,True),(540,900,True),(720,1280,True),(1280,720,False),(1920,1080,False)]:
        page=browser.new_page(viewport={'width':w,'height':h});page.set_content('<html><body class="'+('true--mobile' if mobile else '')+'" style="font-size:16px">'+fixture+'</body></html>')
        page.add_style_tag(content=stock);page.add_style_tag(content=css);page.add_script_tag(content=jquery)
        page.evaluate('''()=>{let store={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v}});window.count=0;window.stockCount=0;$('.view--online').on('hover:enter',()=>count++);$('.button--book').on('hover:enter',()=>stockCount++);window.Lampa={Listener:{follow:(k,fn)=>window.testFn=fn},Storage:{field:()=>false},Select:{show:(opts)=>window.menu=opts},Controller:{toggle:()=>{}}};}''')
        page.add_script_tag(content=js);page.evaluate("testFn({type:'complite',body:[document.querySelector('#root')],data:{movie:{}}})")
        page.wait_for_timeout(80)
        assert page.locator('.offline-action-main').inner_text()=='Смотреть'
        assert page.locator('.button--subscribe').is_hidden()
        page.evaluate("document.querySelector('.button--play').dispatchEvent(new Event('hover:long',{cancelable:true}));")
        assert page.evaluate("menu.items.some(x=>x.title==='Capsule Online') && !menu.items.some(x=>x.title==='Скрыто')")
        assert not page.evaluate("document.querySelector('.button--play').dispatchEvent(new MouseEvent('click',{cancelable:true,bubbles:true}))")
        page.evaluate("menu.onSelect(menu.items.find(x=>x.title==='Capsule Online'))")
        page.wait_for_timeout(70)
        assert page.locator('.offline-action-main').inner_text()=='Capsule Online'
        page.evaluate("document.querySelector('.offline-action-main').dispatchEvent(new Event('hover:enter'))")
        assert page.evaluate('count')==1
        page.evaluate("document.querySelector('.button--book').dispatchEvent(new Event('hover:enter'))")
        assert page.evaluate('stockCount')==1
        page.evaluate("document.querySelector('.button--subscribe').classList.remove('hide')")
        page.wait_for_timeout(80)
        assert page.locator('.button--subscribe').is_visible()
        sizes=page.evaluate("Array.from(document.querySelectorAll('.full-start-new__buttons > .full-start__button:not(.hide)')).map(x=>{let r=x.getBoundingClientRect();return [r.x,r.right,r.height]})")
        assert all(a>=-1 and b<=w+1 and c>=45 for a,b,c in sizes),(w,sizes)
        if mobile:
            assert page.locator('.navigation-bar__body').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgba(0, 0, 0, 0)'
            assert page.locator('.offline-action-main').evaluate("e=>getComputedStyle(e).gridColumnStart")=='1'
            assert page.locator('.button--play').evaluate("e=>getComputedStyle(e).gridColumnStart")=='auto'
        assert page.evaluate("JSON.parse(localStorage.getItem('offline_hero_actions_v1_'+(document.body.classList.contains('true--mobile')?'mobile':'tv')))[0]")=='source:view--online:Capsule Online'
        page.evaluate("document.querySelector('.view--online').classList.add('hide')")
        page.wait_for_timeout(80)
        assert page.locator('[data-offline-source]').count()==0
        assert page.locator('.offline-action-main').inner_text()=='Смотреть'
        page.evaluate("document.querySelector('.offline-action-main').dispatchEvent(new Event('hover:long'));menu.onSelect(menu.items.find(x=>x.reset))")
        page.wait_for_timeout(80)
        assert page.locator('.offline-action-main').inner_text()=='Смотреть'
        print(w,h,'OK',len(sizes),'visible actions')
        page.close()
    browser.close()
