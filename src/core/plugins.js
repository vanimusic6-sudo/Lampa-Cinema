import Utils from '../utils/utils'
import Storage from './storage/storage'
import Settings from '../interaction/settings/settings'
import Arrays from '../utils/arrays'
import Account from './account/account'
import Lang from './lang'
import Extensions from '../interaction/extensions/extensions'
import Noty from '../interaction/noty'
import Base64 from '../utils/base64'
import Request from '../utils/reguest'
import Cache from '../utils/cache'
import Manifest from './manifest'
import Status from '../utils/status'
import Offline from './offline'
import OfflinePluginCache from './offline_plugin_cache'
import ParentalControl from '../interaction/parental_control'

let _created = []
let _loaded  = []
let _network = new Request()
let _blacklist = []
let _awaits = []
let _noload = []

// Native Cinema release: local, versioned application modules only.
const builtins = Object.freeze(['./capsule/trailer.js','./capsule/artwork.js','./capsule/wiki.js','./capsule/online.js'])
const builtinOnly = () => window.capsule_builtin_only === true
let builtinPromise = null

function loadBuiltins(call){
    if(!builtinPromise){
        builtinPromise = Promise.all(builtins.map(url => new Promise(resolve => {
            const script = document.createElement('script')
            let settled = false
            let timer
            function finish(ok){
                if(settled) return
                settled = true
                clearTimeout(timer)
                script.onload = script.onerror = null
                if(ok) _created.push(url)
                else { _noload.push(url); script.remove() }
                resolve()
            }
            script.onload = () => finish(true)
            script.onerror = () => finish(false)
            script.src = url
            timer = setTimeout(() => finish(false), 4000)
            document.body.appendChild(script)
        })))
    }
    return builtinPromise.then(() => call())
}

function blacklist(saved){
    const list = Array.isArray(saved) ? saved.filter(url=>typeof url === 'string' && url.length > 0) : []

    return list.concat(['lipp.xyz', 'llpp.xyz', 'scabrum.github.io', 'bylampa.github.io',
        'tinyurl.com', 't.me/', '4pda.', 'teletype.in', 'yotube.com'])
}

/**
 * Запуск
 */
function init(){
    if(builtinOnly()){
        _loaded = []
        Settings.main().render().find('[data-component="plugins"]').remove()
        return
    }
    _loaded = Storage.get('plugins','[]')

    Settings.main().render().find('[data-component="plugins"]').attr('data-static','true').unbind('hover:enter').on('hover:enter',()=>{
        ParentalControl.personal('extensions',()=>{
            Extensions.show()
        }, false, true)
    })
}

function get(){
    return _loaded.map(a=>a)
}

function modify(){
    let list = Storage.get('plugins','[]')

    list = list.map(a=>{
        return typeof a == 'string' ? {url: a, status: 1} : a
    })

    list.forEach(a=>{
        a.url = (a.url + '').replace('cub.watch', Manifest.cub_domain).replace('bwa.to', 'bwa.ad')
    })

    console.log('Plugins','modify:', list)
    
    Storage.set('plugins', list)
}

function remove(plug){
    if(builtinOnly()) return false
    Arrays.remove(_loaded, plug)

    console.log('Plugins','remove:', plug, 'index:', _loaded.indexOf(plug) ,'from:', _loaded)

    Storage.set('plugins', _loaded)
    Cache.deleteData('plugins', plug.url).catch(()=>{})
    OfflinePluginCache.forget(plug.url).catch(()=>{})
}

function add(plug){
    if(builtinOnly()) return false
    _loaded.push(plug)

    console.log('Plugins','add:', plug)

    Storage.set('plugins', _loaded)

    push(plug)
}

function push(plug){
    if(builtinOnly()) return false
    let find = _created.find(a=>a == plug.url)

    if(!find && plug.status == 1){
        if(_blacklist.find(a=>plug.url.indexOf(a) >= 0)) return Noty.show(Lang.translate('torrent_error_connect'),{time: 8000})

        _created.push(plug.url)

        console.log('Plugins','push:', plug)

        Utils.putScriptAsync([addPluginParams(plug.url)],false,()=>{
            Noty.show(Lang.translate('plugins_check_fail'),{time: 8000})
        },()=>{
            updatePluginDB(plug.url, addPluginParams(plug.url))

            Noty.show(Lang.translate('plugins_add_success'))
        },false)
    }
}

function save(){
    if(builtinOnly()) return false
    console.log('Plugins','save:', _loaded)

    Storage.set('plugins', _loaded)
}

function updatePluginDB(name, url){
    const cacheUrl = Utils.addUrlComponent(url, 'cache=true')
    const fallback = ()=>OfflinePluginCache.remember(name).catch(error=>{
        console.warn('Plugins', 'offline cache unavailable:', error.message)
    })

    _network.native(cacheUrl, code=>{
        if(typeof code !== 'string' || !code.trim() || /^\s*</.test(code)) return fallback()

        Cache.rewriteData('plugins', name, code).catch(fallback)
    }, fallback, false, {
        dataType: 'text',
        timeout: 4500
    })
}

async function createPluginDB(name){
    try{
        const code = await Cache.getData('plugins', name).catch(()=>null)

        if(typeof code === 'string' && code.trim() && !/^\s*</.test(code)){
            const script = document.createElement('script')
            script.text = code
            document.body.appendChild(script)
            script.remove()
        }
        else if(!await OfflinePluginCache.replay(name)) return false

        if(_created.indexOf(name) < 0) _created.push(name)
        Arrays.remove(_noload, name)
        return true
    }
    catch(error){
        console.warn('Plugins', 'offline load failed:', error.message)
        return false
    }
}

function addPluginParams(url){
    let encode = url

    encode = encode.replace('cub.watch', Manifest.cub_domain)

    encode = Utils.fixMirrorLink(encode)
        
    if(!/[0-9]{1,3}[.][0-9]{1,3}[.][0-9]{1,3}[.][0-9]{1,3}/.test(encode)){
        encode = encode.replace(/\{storage_(\w+|\d+|_|-)\}/g,(match,key)=>{
            return encodeURIComponent(Base64.encode(Storage.value(key)))
        })

        if(Account.Permit.access) encode = Utils.addUrlComponent(encode, 'email='+encodeURIComponent(Base64.encode(Account.Permit.account.email)))

        encode = Utils.addUrlComponent(encode, 'logged='+encodeURIComponent(Account.Permit.access ? 'true' : 'false'))
        encode = Utils.addUrlComponent(encode, 'reset='+Math.random())
        encode = Utils.addUrlComponent(encode, 'origin='+encodeURIComponent(Base64.encode(window.location.host)))

        encode = Utils.rewriteIfHTTPS(encode)
    }

    return encode
}

function loadBlackList(call){
    if(window.lampa_settings.disable_features.blacklist) return call([])
    
    let status = new Status(2)
        status.onComplite = (res)=>{
            call([].concat(res.cub, res.custom))
        }

    _network.silent(Utils.protocol() + Manifest.cub_domain + '/api/plugins/blacklist',(result)=>{
        let list = result.map(a=>a.url)

        Storage.set('plugins_blacklist', list)

        status.append('cub', list)
    },()=>{
        status.append('cub', Storage.get('plugins_blacklist','[]'))
    }, false, {
        timeout: 1000 * 5
    })

    _network.silent('./plugins_black_list.json',(list)=>{
        status.append('custom', list)
    },()=>{
        status.append('custom', [])
    }, false, {
        timeout: 1000 * 5
    })
}

/**
 * Загрузка всех плагинов
 */
function load(call){
    if(builtinOnly()) return loadBuiltins(call)
    if(Offline.active()){
        const loads = _awaits.map(async url=>{
            if(!await createPluginDB(url) && _noload.indexOf(url) < 0) _noload.push(url)
        })

        return Promise.all(loads).then(()=>{
            call()
            if(_noload.length) Noty.show(Lang.translate('offline_plugins_missing'))
        })
    }

    let errors   = []
    let original = {}
    let include  = []

    if(!_awaits.length) return call()

    _awaits.forEach(url=>{
        let encode = addPluginParams(url)

        include.push(encode)

        original[encode] = url
    })

    Utils.putScriptAsync(include,()=>{
        call()

        if(errors.length){
            setTimeout(()=>{
                Noty.show(Lang.translate('plugins_no_loaded') + ' ('+errors.join(', ')+')',{time: 6000})
            },2000)
        }
    },(u)=>{
        if(u.indexOf('modification.js') == -1){
            console.warn('Extensions','error:', original[u])

            errors.push(original[u])

            _noload.push(original[u])

            createPluginDB(original[u], u)
        }
    },(u)=>{
        console.log('Extensions','include:', original[u])

        _created.push(original[u])

        updatePluginDB(original[u], u)
    },false)
}

function task(call){
    if(builtinOnly()){
        _loaded = []
        _awaits = []
        return call()
    }
    modify()

    _loaded = Storage.get('plugins','[]')

    if(Offline.active()){
        _blacklist = blacklist(Storage.get('plugins_blacklist','[]'))
        const account = Account.Permit.access ? Storage.get('account_plugins', '[]') : []
        const installed = window.lampa_settings.plugins_use ?
            _loaded.concat(Array.isArray(account) ? account : []) : []
        _awaits = installed.filter(plugin=>plugin?.status && typeof plugin.url === 'string' && /^https?:\/\//i.test(plugin.url) &&
            !_blacklist.some(blocked=>plugin.url.toLowerCase().indexOf(blocked) >= 0))
            .map(plugin=>plugin.url).filter((url,index,urls)=>urls.indexOf(url) === index)

        return call()
    }

    loadBlackList((black_list)=>{
        Account.Api.plugins((plugins)=>{
            let puts = window.lampa_settings.plugins_use ? plugins.filter(plugin=>plugin.status).map(plugin=>plugin.url).concat(Storage.get('plugins','[]').filter(plugin=>plugin.status).map(plugin=>plugin.url)) : []

            puts.push('./plugins/modification.js')

            puts = puts.filter((element, index) => {
                return puts.indexOf(element) === index
            })
            
            console.log('Plugins','load list:', puts)

            black_list = blacklist(black_list)

            _blacklist = black_list

            console.log('Plugins','black list:', black_list)

            black_list.forEach(b=>{
                puts = puts.filter(p=>p.toLowerCase().indexOf(b) == -1)
            })

            console.log('Plugins','clear list:', puts)

            _awaits = puts

            call()
        })
    })
}

function awaits(){
    return _awaits
}

export default {
    init,
    load,
    remove,
    loaded: ()=>_created,
    errors: ()=>_noload,
    add,
    get,
    save,
    push,
    task,
    awaits
}
