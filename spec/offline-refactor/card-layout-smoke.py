from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
css=(root/'public/css/app.css').read_text()+'\n'+(root/'index/android-offline/layout.css').read_text()
template=(root/'src/templates/full/start_new.js').read_text().split('`',2)[1].replace('{title}','Очень длинное название фильма с несколькими словами').replace('{tagline}','').replace('{rating}','8.3').replace('#{title_watch}','Смотреть').replace('#{settings_input_links}','Избранное').replace('#{title_reactions}','Реакции').replace('#{title_subscribe}','Подписаться')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for w,h,mobile in [(320,640,True),(360,800,True),(390,844,True),(480,900,True),(540,960,True),(844,390,True),(1280,720,False),(1920,1080,False)]:
        page=b.new_page(viewport={'width':w,'height':h},has_touch=mobile,is_mobile=mobile)
        fs=max(10.6,min(13,min(w,h)/35)) if mobile else max(10.6,w/84.17)
        page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1"><style>'+css+'</style><body class="'+('true--mobile' if mobile else '')+'" style="font-size:'+str(fs)+'px">'+template+'</body>')
        page.evaluate('''()=>{ const el=document.querySelector('.full-start-new__reactions'); el.innerHTML=['5.3K','647','136','112','49'].map(x=>'<div><div class="reaction"><img class="reaction__icon"><div class="reaction__count">'+x+'</div></div></div>').join('');document.querySelector('.full-start-new__head').textContent='2025, Великобритания';document.querySelector('.full-start-new__details').textContent='02:01 • Драма | История • Качество: WEBDL';document.querySelector('.full-start__status').classList.remove('hide');document.querySelector('.full-start__status').textContent='Выпущенный'; }''')
        def test():
            return page.evaluate('''()=>{const bar=document.querySelector('.full-start-new__buttons');const btns=[...bar.children].filter(e=>e.getClientRects().length);const dims=()=>btns.map(e=>[e.offsetLeft,e.offsetTop,e.offsetWidth,e.offsetHeight]);const before=dims();btns[1].classList.add('focus');const stable=JSON.stringify(before)===JSON.stringify(dims());btns[1].classList.remove('focus');return {stable,overflow:bar.scrollWidth<=bar.clientWidth+1, pageOverflow:document.documentElement.scrollWidth<=innerWidth+1, mainHeight:btns[0].offsetHeight,mainWidth:btns[0].offsetWidth,barWidth:bar.clientWidth,minHeight:Math.min(...btns.map(e=>e.offsetHeight)),reactionRows:new Set([...document.querySelectorAll('.full-start-new__reactions > div')].map(e=>e.offsetTop)).size}}''')
        base=test(); print(w,h,'stock',base);assert base['stable'] and base['overflow'] and base['pageOverflow'];
        if mobile and w<=580: assert base['mainHeight']>=54 and base['minHeight']>=48 and base['mainWidth']>=base['barWidth']-2 and base['reactionRows']==1
        page.evaluate('''()=>{const bar=document.querySelector('.full-start-new__buttons'); for(let i=0;i<7;i++){const e=document.createElement('div');e.className='full-start__button selector';e.innerHTML='<svg></svg><span>Дополнительное действие плагина '+i+'</span>';bar.append(e);} }''')
        added=test(); print(w,h,'plugins',added); assert added['stable'] and added['overflow'] and added['pageOverflow'];
        if mobile and w<=580: assert added['minHeight']>=48
        page.close()
    b.close()
