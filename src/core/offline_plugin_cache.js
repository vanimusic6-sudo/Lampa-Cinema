const cacheName = 'lampa-offline-plugin-scripts-v1'
const maxEntries = 12
let registration
let writes = Promise.resolve()

function init(){
    if(window.lampa_offline_bundle && 'serviceWorker' in navigator && window.caches && window.crypto?.subtle){
        registration = navigator.serviceWorker.register('./plugin-worker.js').catch(()=>null)
    }
}

async function key(name){
    const digest = await window.crypto.subtle.digest('SHA-256', new TextEncoder().encode(name))
    const id = Array.from(new Uint8Array(digest), byte=>('0' + byte.toString(16)).slice(-2)).join('')
    return new URL('./_offline_plugin/' + id + '.js', location.href).href
}

async function remember(name){
    if(!registration) return

    const url = new URL(name)
    if(url.protocol === 'http:' && location.protocol === 'https:') url.protocol = 'https:'
    if(url.protocol !== 'https:' || url.username || url.password || url.hash ||
        /\{storage_/i.test(name)) return

    const controller = new AbortController()
    const timer = setTimeout(()=>controller.abort(), 6000)
    try{
        // A classic script can run without CORS. Preserve the same browser
        // boundary by storing an opaque response, with credentials omitted.
        const [response, target, cache] = await Promise.all([
            fetch(url.href, {mode: 'no-cors', credentials: 'omit', signal: controller.signal}),
            key(name),
            caches.open(cacheName)
        ])
        if(response.type !== 'opaque' && !response.ok) return

        writes = writes.catch(()=>{}).then(async ()=>{
            const entries = (await cache.keys()).filter(entry=>entry.url !== target)
            for(const entry of entries.slice(0, Math.max(0, entries.length - maxEntries + 1))) await cache.delete(entry)
            await cache.put(target, response)
        })
        await writes
    }
    finally{
        clearTimeout(timer)
    }
}

async function replay(name){
    if(!registration) return false

    const target = await key(name)
    const cache = await caches.open(cacheName)
    if(!await cache.match(target)) return false

    const current = navigator.serviceWorker
    if(!current.controller){
        await new Promise(resolve=>{
            const done = ()=>{
                clearTimeout(timer)
                current.removeEventListener('controllerchange', done)
                resolve()
            }
            const timer = setTimeout(done, 400)
            current.addEventListener('controllerchange', done, {once: true})
        })
    }

    if(!current.controller) return false

    return new Promise(resolve=>{
        const script = document.createElement('script')
        const finish = loaded=>{
            clearTimeout(timer)
            script.onload = script.onerror = null
            script.remove()
            resolve(loaded)
        }
        const timer = setTimeout(()=>finish(false), 650)
        script.onload = ()=>finish(true)
        script.onerror = ()=>finish(false)
        script.src = target
        document.body.appendChild(script)
    })
}

async function forget(name){
    if(registration) await caches.open(cacheName).then(async cache=>cache.delete(await key(name)))
}

export default {init, remember, replay, forget}
