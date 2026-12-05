import Cache from '../utils/cache'
import Favorite from './favorite'
import Lang from './lang'
import Permit from './account/permit'
import Storage from './storage/storage'
import Manifest from './manifest'

const getNativeOnline = Object.getOwnPropertyDescriptor(navigator, 'onLine')?.get ||
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(navigator), 'onLine')?.get
const nativeOnline = ()=>getNativeOnline ? getNativeOnline.call(navigator) !== false : navigator.onLine !== false
let fallbackOffline = false
let setup
let retryTimer
let probing = false

function reachable(){
    const controller = new AbortController()
    const endpoints = ['https://api.themoviedb.org/3/configuration', 'https://' + Manifest.cub_domain + '/']
    let timeout

    return Promise.race([
        new Promise(resolve=>{
            timeout = setTimeout(()=>resolve(false), 1500)
        }),
        Promise.any(endpoints.map(url=>fetch(url, {
            mode: 'no-cors', credentials: 'omit', cache: 'no-store', signal: controller.signal
        }))).then(()=>true, ()=>false)
    ]).finally(()=>{
        clearTimeout(timeout)
        controller.abort()
    })
}

function scheduleRetry(){
    clearTimeout(retryTimer)
    if(fallbackOffline && nativeOnline() && !document.hidden) retryTimer = setTimeout(retry, 20000)
}

function retry(){
    if(!fallbackOffline || !nativeOnline() || document.hidden || probing) return
    probing = true

    reachable().then(available=>{
        probing = false
        if(available && nativeOnline()){
            fallbackOffline = false
            window.dispatchEvent(new Event('online'))
        }
        else scheduleRetry()
    })
}

function prepare(){
    // Native Cinema uses the actual transport state. A slow unauthenticated
    // probe must not switch an otherwise connected device to another catalogue.
    if(window.CinemaNative) return
    if(setup || !window.lampa_offline_bundle || !window.fetch || !window.AbortController ||
        !Promise.any || !nativeOnline()) return

    setup = reachable().then(available=>{
        if(available || !nativeOnline()) return

        fallbackOffline = true
        // Android can keep an Internet-capable network selected when it has
        // no working route. Expose the app's fallback to installed plugins.
        if(getNativeOnline && Object.getOwnPropertyDescriptor(navigator, 'onLine')?.configurable !== false){
            Object.defineProperty(navigator, 'onLine', {
                configurable: true,
                get: ()=>nativeOnline() && !fallbackOffline
            })
        }

        window.addEventListener('online', retry)
        document.addEventListener('visibilitychange', retry)
        scheduleRetry()
    })
}

function ready(call){
    if(setup) setup.then(call, call)
    else call()
}

function active(){
    return fallbackOffline || !nativeOnline()
}

function profileContext(){
    const profile=Permit.profile||{}
    return [profile.id||'',profile.age,Boolean(Permit.child),Storage.field('tmdb_lang')]
}
function key(type,...parts){return JSON.stringify(['offline',type,...profileContext(),...parts])}
function contextMatches(context){return JSON.stringify(context)===JSON.stringify(profileContext())}

function saveHome(source, rows, context=profileContext()){
    if(!contextMatches(context)||!Array.isArray(rows)) return

    const snapshot = rows.filter(row=>Array.isArray(row?.results)).slice(0, 8).map(row=>({
        title: row.title,
        results: row.results.filter(card=>card?.id && (card.title || card.name) && !card.blocked)
            .slice(0, 20).map(({params, ...card})=>card)
    })).filter(row=>row.results.length)

    if(snapshot.length) Cache.rewriteData('cards', key('home', source), snapshot).catch(()=>{})
}

function home(source, complete, error){
    const context=profileContext()
    Cache.getData('cards', key('home', source)).catch(()=>null).then(snapshot=>{
        if(!contextMatches(context))return error({offline:true,stale:true})
        const rows = ['history', 'book', 'like'].map(type=>({
            title: Lang.translate('title_' + type),
            results: Favorite.get({type}).slice(0, 20)
        })).filter(row=>row.results.length).concat(Array.isArray(snapshot)?snapshot.filter(row=>row&&Array.isArray(row.results)).map(row=>({...row,results:row.results.filter(card=>card&&card.id&&!card.blocked&&(card.title||card.name))})).filter(row=>row.results.length):[])

        if(rows.length) complete(rows)
        else error({offline: true})
    })
}

function saveFull(params, result, context=profileContext()){
    if(!contextMatches(context))return
    if(result?.movie && !result.movie.blocked){
        Cache.rewriteData('cards', key('full', params.source || 'tmdb', params.method, params.id), result.movie)
            .catch(()=>{})
    }
}

function full(params, complete, error){
    const context=profileContext()
    Cache.getData('cards', key('full', params.source || 'tmdb', params.method, params.id)).catch(()=>null).then(movie=>{
        if(!contextMatches(context))return error({offline:true,stale:true})
        if(movie&&!movie.blocked&&(movie.title||movie.name))return complete({movie})

        const card = params.card
        if(!card || Permit.child || card.blocked || !(card.title || card.name)) return error({offline: true})

        complete({movie: {
            ...card,
            genres: card.genres || [],
            production_companies: card.production_companies || []
        }})
    })
}

export default {active, prepare, ready, home, saveHome, full, saveFull, profileContext, contextMatches}
