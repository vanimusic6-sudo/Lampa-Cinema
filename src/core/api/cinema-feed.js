/* GPL-2.0-only. One feed, independent providers, real page boundaries. */
export default function cinemaFeed(providers, params, onRows, onError){
    const states=providers.map(p=>({p,next:null,started:false,busy:false,ended:false,paused:false,failures:0}))
    const tracks=new Map(),rowSeen=new Map(),ready=[]
    let waiter=null,closed=false,cursor=0,scheduled=false
    const timers=new Set()
    function schedule(){
        if(closed||scheduled)return
        scheduled=true
        Promise.resolve().then(()=>{scheduled=false;pump()})
    }
    function identity(item,source){
        const type=item.media_type||(item.first_air_date||item.original_name||item.name&&!item.title?'tv':'movie')
        return item.id==null?null:(item.source||source)+':'+type+':'+item.id
    }
    function addRows(rows,state,track){
        if(!Array.isArray(rows))return
        for(const row of rows){
            if(!row||!Array.isArray(row.results))continue
            const source=row.source||state.p.name
            const url=typeof row.url==='string'?row.url:''
            // Only continue provider-owned, relative catalogue endpoints; never invoke a plugin URL.
            const safe=source===state.p.name&&url.length<500&&!url.includes('://')&&!url.includes('..')&&
                (source==='tmdb'?/^(movie|tv|trending|discover)\//.test(url):/^(\?|top\/|collections\/)/.test(url))
            const page=Number(row.page||1),total=Math.min(500,Number(row.total_pages)||0)
            if(!track&&safe&&Number.isInteger(page)&&page>=1&&total>page){
                const key=source+'|'+url+'|'+(row.title||'')
                if(!tracks.has(key))tracks.set(key,{key,state,url,title:row.title||'',page,total,busy:false,failures:0,ended:false})
            }
            // Don't deduplicate special plugin cards, trailers, or layout-specific rows.
            const ordinary=!!url&&!row.params?.createInstance&&!row.params?.type
            const rowKey=track?.key||source+'|'+url+'|'+(row.title||'')
            if(ordinary&&!rowSeen.has(rowKey))rowSeen.set(rowKey,new Set())
            const seen=ordinary?rowSeen.get(rowKey):new Set()
            const results=row.results.filter(item=>{
                if(!item||typeof item!=='object')return false
                if(!ordinary)return true
                const id=identity(item,source)
                if(!id)return true
                if(seen.has(id))return false
                seen.add(id)
                return true
            })
            if(results.length)ready.push({...row,source,results})
        }
    }
    function run(state,track=null){
        if(closed)return
        const target=track||state
        target.busy=true
        let done=false
        const finish=(rows,error)=>{
            if(done||closed)return
            done=true;clearTimeout(timer);timers.delete(timer);target.busy=false
            if(error){
                if(error.end===true)target.ended=true
                else if(++target.failures>=2)target.paused=true
            }else{
                if(!track)target.failures=0
                if(track){
                    const row=rows
                    if(!row||!Array.isArray(row.results)){if(++target.failures>=2)target.paused=true}
                    else{
                        target.failures=0
                        const returned=Number(row.page)||track.page+1
                        track.page=Math.max(track.page+1,returned)
                        if(Number.isFinite(Number(row.total_pages)))track.total=Math.min(500,Number(row.total_pages))
                        if(track.page>=track.total)track.ended=true
                        const before=ready.length
                        addRows([{...row,title:track.title,url:track.url,source:state.p.name}],state,track)
                        track.empty=ready.length===before?(track.empty||0)+1:0
                        if(track.empty>=3)track.ended=true
                    }
                }else addRows(rows,state,null)
            }
            schedule()
        }
        const timer=setTimeout(()=>finish(null,{end:false}),52000)
        timers.add(timer)
        try{
            if(track)state.p.get(track.url,{...params,source:state.p.name,page:track.page+1,cinemaFeed:true},row=>finish(row),()=>finish(null,{end:false}))
            else if(!state.started){
                state.started=true
                state.next=state.p.main({...params,source:state.p.name,page:1,cinemaFeed:true},rows=>finish(rows),e=>finish(null,e||{end:false}))
                if(typeof state.next!=='function')state.ended=true
            }else if(typeof state.next==='function')state.next(rows=>finish(rows),e=>finish(null,e||{end:false}))
            else finish(null,{end:true})
        }catch(e){finish(null,{end:false})}
    }
    function pump(){
        if(closed||!waiter)return
        if(ready.length){
            const w=waiter;waiter=null
            w.ok(ready.splice(0,4));return
        }
        // The two providers run independently. One slow provider never blocks the other.
        let count=states.filter(s=>s.busy).length+[...tracks.values()].filter(t=>t.busy).length
        for(let i=0;i<states.length;i++){
            const s=states[(cursor+i)%states.length]
            if(!s.busy&&!s.ended&&!s.paused){run(s);count++}
        }
        cursor=(cursor+1)%states.length
        // A finished provider can continue pages even while the other provider is slow.
        const next=[...tracks.values()].filter(t=>!t.ended&&!t.busy&&!t.paused&&(t.state.ended||t.state.paused))
        if(next.length&&count<2){
            next.sort((a,b)=>a.page-b.page||a.state.p.name.localeCompare(b.state.p.name))
            next.slice(0,2-count).forEach(t=>run(t.state,t))
            return
        }
        if(count)return
        const w=waiter;waiter=null;
        const retry=states.some(s=>s.paused&&!s.ended)||[...tracks.values()].some(t=>t.paused&&!t.ended)
        w.fail({end:!retry})
    }
    function next(ok,fail){
        if(closed)return fail({end:true})
        if(waiter)return fail({end:false})
        for(const s of [...states,...tracks.values()])if(s.paused){s.paused=false;s.failures=0}
        waiter={ok,fail};schedule()
    }
    next.cancel=()=>{closed=true;waiter=null;timers.forEach(clearTimeout);timers.clear();ready.length=0;tracks.clear();rowSeen.clear()}
    next(onRows,onError)
    return next
}
