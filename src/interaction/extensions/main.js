import Template from '../template'
import Scroll from '../scroll'
import Controller from '../../core/controller'
import Status from '../../utils/status'
import Line from './line'
import Layer from '../../core/layer'
import Arrays from '../../utils/arrays'
import Plugins from '../../core/plugins'
import Account from '../../core/account/account'
import Lang from '../../core/lang'
import Add from './add'
import Extension from './extension'
import HeadBackward from '../head/backward'
import Reguest from '../../utils/reguest'
import Noty from '../noty'
import CUB from '../../core/api/sources/cub'
import Storage from '../../core/storage/storage'
import Offline from '../../core/offline'

class Main{
    constructor(params){
        this.items  = []
        this.active = 0
        this.params = params
        this.destroyed=false
        this.timers=[]
    }

    create(){
        this.html = Template.js('extensions')
        if(this.params.store)this.html.setAttribute('data-cinema-store','true')
        this.html.setAttribute('data-cinema-title',String(this.params.title|| (this.params.store?'Каталог расширений':Lang.translate('settings_main_plugins'))).slice(0,200))

        this.scroll = new Scroll({
            mask: true
        })

        this.scroll.onWheel = (step)=>{
            if(step > 0) this.down()
            else this.up()
        }

        this.scroll.append(HeadBackward(Lang.translate('settings_main_plugins'),true))

        this.scroll.height()

        this.html.querySelector('.extensions__body').appendChild(this.scroll.render(true))

        if(this.params.store) this.loadCustomStore()
        else this.load()
    }

    add(){
        let add = new Add()
        let line = this.items[0]

        add.onAdd = (url)=>{
            if(url){
                if(url.length > 300){
                    line.toggle()

                    Noty.show(Lang.translate('account_export_fail_600'))

                    return 
                }

                if(!/^https?:\/\/[^\s]+$/i.test(url)){
                    Noty.show(Lang.translate('extensions_set_url'))
                    line.toggle()
                    return
                }
                if(Plugins.get().some(p=>p.url===url)){
                    Noty.show(Lang.translate('extensions_ready'))
                    line.toggle()
                    return
                }
                let data = {url:url, status: 1}
                Plugins.add(data)
                line.data.push(data)
                line.append(data)
                let plugin=line.items[line.items.length-1]
                $(add.render()).after(plugin.render())

                line.last = add.render()

                Layer.visible(line.render())

                line.toggle()
            }
            else{
                line.toggle()
            }
        }

        line.scroll.body(true).prepend(add.render())
    }

    loadCustomStore(){
        if(this.params.with_installed){
            this.appendLine(Plugins.get().slice().reverse(),{title:Lang.translate('extensions_from_memory'),type:'installs',autocheck:true})
            this.items[0].display()
            this.add()
        }
        this.appendLoader()
        this.html.setAttribute('data-cinema-loading','true')
        const net=new Reguest()
        this.storeNetwork=net
        let settled=false
        const finish=(data,failed)=>{
            if(settled||this.destroyed)return
            settled=true
            clearTimeout(timer)
            this.loader.remove()
            this.html.removeAttribute('data-cinema-loading')
            const groups=Array.isArray(data&&data.results)?data.results:Array.isArray(data)?[{title:'Каталог',results:data}]:[]
            let added=0
            groups.forEach(group=>{
                if(!group||!Array.isArray(group.results))return
                const entries=group.results.filter(p=>p&&typeof p==='object'&&typeof(p.link||p.url)==='string'&&/^https?:\/\//i.test(p.link||p.url)).map(p=>({...p,link:p.link||p.url,descr:typeof p.descr==='string'?p.descr:''}))
                const before=this.items.length
                this.appendLine(entries,{title:group.title||Lang.translate('player_unknown'),type:'extensions',hpu:group.hpu,noedit:true})
                if(this.items.length>before){this.items[this.items.length-1].display();added++}
            })
            if(!added)this.html.setAttribute('data-cinema-notice',failed?'Не удалось получить каталог магазина':'В магазине нет доступных расширений')
            Layer.visible(this.html)
            const name=Controller.enabled().name
            if(name==='extensions'||name==='extensions_line')this.toggle()
        }
        const timer=setTimeout(()=>finish(null,true),12000)
        this.timers.push(timer)
        net.timeout(10000)
        try{net.silent(this.params.store,data=>finish(data,false),()=>finish(null,true))}catch(e){finish(null,true)}
    }

    load(){
        this.appendLine(Plugins.get().slice().reverse(), {
            title: Lang.translate('extensions_from_memory'), type: 'installs', autocheck: true
        })
        this.items[0].display()
        this.add()
        Layer.visible(this.html)
        this.toggle()

        let remaining=window.lampa_settings.plugins_store?2:1
        this.html.setAttribute('data-cinema-loading','true')
        const finish=()=>{if(--remaining===0&&!this.destroyed)this.html.removeAttribute('data-cinema-loading')}
        const safeArray=value=>Array.isArray(value)?value.filter(x=>x&&typeof x==='object'):[]
        const addGroup=(data,params)=>{
            if(this.destroyed)return
            const before=this.items.length
            this.appendLine(safeArray(data),params)
            if(this.items.length>before)this.items[this.items.length-1].display()
        }
        const account=items=>{
            addGroup(safeArray(items).slice().reverse(),{title:Lang.translate('extensions_from_cub'),cub:true,type:'plugins',autocheck:true})
        }
        const store=data=>{
            data=data&&typeof data==='object'?data:{}
            if(Array.isArray(data.results)){
                data.results.forEach(row=>{
                    if(!row||!Array.isArray(row.results))return
                    const results=safeArray(row.results)
                    results.forEach(this.translate.bind(this))
                    addGroup(results,{title:this.lineTitle(row),cub:true,type:'extensions',hpu:row.hpu,card:['recomend','theme','screensaver'].includes(row.hpu)?'':'store'})
                })
            }else{
                addGroup(data.best,{title:Lang.translate('extensions_from_popular'),cub:true,type:'extensions'})
                addGroup(safeArray(data.plugins).slice().reverse(),{title:Lang.translate('extensions_from_lib'),cub:true,type:'extensions'})
            }
        }
        const request=(start,fallback,apply)=>{
            let done=false,timer
            const receive=(value,failed=false)=>{
                if(done||this.destroyed)return
                done=true;clearTimeout(timer)
                try{apply(value)}finally{
                    if(failed)this.html.setAttribute('data-cinema-notice','Часть каталога недоступна. Установленные расширения доступны отдельно.')
                    finish()
                    Layer.visible(this.html)
                }
            }
            timer=setTimeout(()=>receive(fallback(),true),10000)
            this.timers.push(timer)
            try{start(value=>receive(value))}catch(e){receive(fallback(),true)}
        }
        const cachedAccount=()=>Account.Permit.access?Storage.get('account_plugins','[]'):[]
        const cachedStore=()=>Storage.get('account_extensions','{}')
        if(Offline.active()){
            account(cachedAccount());finish()
            if(window.lampa_settings.plugins_store){store(cachedStore());finish()}
        }else{
            request(cb=>Account.Api.plugins(cb),cachedAccount,account)
            if(window.lampa_settings.plugins_store)request(cb=>CUB.extensions(cb),cachedStore,store)
        }
    }

    /**
     * Название строки магазина. Категории приходят с сервера с переводами (lang),
     * служебные группы (recomend, best, остальное) — только из переводов Lampa
     */
    lineTitle(data){
        let code    = Storage.field('language')
        let key     = 'extensions_hpu_' + data.hpu
        let builtin = Lang.translate(key)

        if(builtin == key) builtin = ''

        if(data.lang && typeof data.lang == 'object'){
            if(data.lang[code]) return data.lang[code]
            if(code == 'ru') return data.title || builtin

            return builtin || data.title
        }

        return builtin || data.title || key
    }

    /**
     * Название, описание и инструкция на языке интерфейса, если автор указал перевод
     */
    translate(item){
        if(!item.lang || typeof item.lang !== 'object') return

        if(!item.lang_ru) item.lang_ru = {name: item.name, descr: item.descr, instruction: item.instruction}

        let tr   = item.lang[Storage.field('language')] || {}
        let keys = ['name','descr','instruction']

        keys.forEach(key=>{
            item[key] = tr[key] || item.lang_ru[key]
        })
    }

    appendLoader(){
        this.loader = document.createElement('div')
        this.loader.classList.add('broadcast__scan')
        this.loader.appendChild(document.createElement('div'))

        this.scroll.body(true).appendChild(this.loader)
    }

    error(){
        let empty = new Lampa.Empty()

        this.scroll.body(true).appendChild(empty.render(true))
    }

    appendLine(data, params){
        let line = new Line(Array.isArray(data)?data.filter(item=>item&&typeof item==='object'):[], params)

        // Строку магазина, где на этом устройстве нечего показать, не добавляем (в «памяти» — кнопка «Добавить плагин»)
        if(params.type != 'installs' && !line.filtered().length) return

        line.onBack = this.onBack.bind(this)
        line.onUp   = this.up.bind(this)
        line.onDown = this.down.bind(this)

        line.onToggle = ()=>{
            this.active = this.items.indexOf(line)

            this.scroll.update(line.render(), true)
        }

        line.create()

        this.scroll.body(true).appendChild(line.render())

        this.items.push(line)
    }

    down(){
        this.active++

        if(this.active <= this.items.length-1) this.items[this.active].toggle()

        this.active = Math.min(this.items.length-1,this.active)
    }

    up(){
        this.active--

        if(this.active >= 0) this.items[this.active].toggle()

        this.active = Math.max(0,this.active)
    }

    render(){
        return this.html
    }

    toggle(){
        Controller.add('extensions',{
            toggle: ()=>{
                Controller.collectionSet(this.html)

                if(this.items.length){
                    this.items[this.active].toggle()
                }
            },
            back: this.onBack
        })
        
        Controller.toggle('extensions')
    }

    destroy(){
        this.destroyed=true
        if(this.storeNetwork)this.storeNetwork.clear()
        this.timers.forEach(clearTimeout)
        this.timers=[]
        Arrays.destroy(this.items)

        this.scroll.destroy()

        this.html.remove()
    }
}

export default Main