const origin = 'https://appassets.androidplatform.net'
const timeout = 2500
const choiceTimeout=62000
let port
let pending
let nextId = 0
let nativeSession = null

function available(){
    return typeof window !== 'undefined' && window.lampa_offline_bundle === true &&
        window.location.origin === origin
}

function acceptPort(event){
    // A frame can post its own MessagePort, but it always has a window source.
    if(event.source!==null||event.data!=='lampa-offline-player'||!event.ports||!event.ports[0])return

    window.removeEventListener('message', acceptPort)
    port = event.ports[0]
    port.onmessage = ({data})=>{
        try{
            const reply = JSON.parse(data)
            if(reply.playback===true&&nativeSession&&reply.id===nativeSession.id){
                const session=nativeSession;nativeSession=null
                const duration=Number(reply.duration),time=Number(reply.position)
                if(Number.isFinite(duration)&&duration>0&&Number.isFinite(time)&&time>=0&&session.timeline&&!session.timeline.stop_recording&&typeof session.timeline.handler==='function'){
                    const current=Math.min(time,duration)
                    session.timeline.handler(Math.round(current/duration*100),current,duration)
                }
                return
            }
            if(pending&&reply.id===pending.id){if(reply.pending===true)pending.waitForChoice();else pending.finish(reply.opened===true)}
        }catch(ignored){}
    }
}

if(available()) window.addEventListener('message', acceptPort)

function open(data, youtube = false, native = false){
    if(!port||!data||typeof data.url!=='string')return Promise.resolve(false)

    let url
    try{ url = new URL(data.url) }
    catch(ignored){ return Promise.resolve(false) }

    if(url.protocol !== 'https:' || url.origin === origin || url.username || url.password)
        return Promise.resolve(false)

    if(pending || nativeSession) return Promise.resolve(false)

    const id = ++nextId
    if(native)nativeSession={id,timeline:data.timeline}
    let resolve
    const promise = new Promise(complete=>{ resolve = complete })
    let timer=setTimeout(()=>finish(false),timeout),waiting=false
    function finish(opened){
        if(!pending||pending.id!==id)return
        clearTimeout(timer);pending=null;if(!opened&&nativeSession?.id===id)nativeSession=null;resolve(opened)
    }
    function waitForChoice(){if(waiting)return;waiting=true;clearTimeout(timer);timer=setTimeout(()=>finish(false),choiceTimeout)}
    pending={id,promise,finish,waitForChoice}
    try{
        const seconds = Number(data.timeline?.time) || 0
        port.postMessage(JSON.stringify({
            id,
            expires: Date.now() + timeout - 250,
            url: url.href,
            youtube,
            ...(native?{action:'native'}:{}),
            title: String(data.title || '').slice(0, 160),
            position: Math.round(Math.max(0, Math.min(seconds, 2147483)) * 1000)
        }))
    }catch(ignored){
        finish(false)
    }
    return promise
}

function reset(){
    if(!port||pending)return false
    try{port.postMessage(JSON.stringify({id:++nextId,expires:Date.now()+1500,action:'reset'}));return true}catch(e){return false}
}
// Native Android playback belongs to Cinema's task. Only explicit external mode leaves it.
function cinemaPlaybackMode(requested, stored){
    const mode=requested||stored
    if(mode==='android_external')return mode
    if(mode==='inner'||mode==='lampa')return 'inner'
    return 'android_native'
}
export default {available, open, reset, cinemaPlaybackMode}
