/* GPL-2.0-only. A bounded lifecycle for each original Lampa provider. */
export default function cinemaFeed(providers, params, onRows, onError){
    const streams=providers.map((provider,index)=>({provider,index,phase:'new',next:null,empty:0,timer:null}))
    let buffer=[],demand=null,closed=false,scheduled=false
    function schedule(){
        if(closed||scheduled)return
        scheduled=true
        Promise.resolve().then(()=>{scheduled=false;pump()})
    }
    function start(stream){
        if(closed||!['new','idle'].includes(stream.phase))return
        const first=stream.phase==='new'
        stream.phase='busy'
        let settled=false
        function finish(rows,error){
            if(settled||closed)return
            settled=true
            if(stream.timer!==null){clearTimeout(stream.timer);stream.timer=null}
            if(error){stream.phase=error.end===true?'ended':'paused';schedule();return}
            const valid=Array.isArray(rows)?rows.filter(r=>r&&Array.isArray(r.results)&&r.results.length):[]
            stream.empty=valid.length?0:stream.empty+1
            stream.phase=stream.empty>=3?'paused':!first&&typeof stream.next!=='function'?'ended':'idle'
            for(const row of valid)buffer.push(row.source?row:{...row,source:stream.provider.name})
            schedule()
        }
        const fail=e=>finish(null,e||{end:true})
        try{
            if(typeof setTimeout==='function')stream.timer=setTimeout(()=>fail({end:false}),26000)
            if(first){
                stream.next=stream.provider.main({...params,source:stream.provider.name,page:1,cinemaFeed:true,cinemaSecondary:stream.index>0},rows=>finish(rows),fail)
                if(typeof stream.next!=='function'&&stream.phase==='idle')stream.phase='ended'
            }else if(typeof stream.next==='function')stream.next(rows=>finish(rows),fail)
            else finish(null,{end:true})
        }catch(e){finish(null,{end:false})}
    }
    function pump(){
        if(closed||!demand)return
        if(buffer.length){const request=demand;demand=null;request.ok(buffer.splice(0,1));return}
        for(const stream of streams)start(stream)
        if(buffer.length){schedule();return}
        if(streams.some(s=>s.phase==='busy'))return
        if(streams.some(s=>s.phase==='idle')){schedule();return}
        const request=demand;demand=null
        request.fail({end:streams.every(s=>s.phase==='ended')})
    }
    function next(ok,fail){
        if(closed){fail({end:true});return false}
        if(demand)return false
        if(!buffer.length&&streams.every(s=>s.phase==='ended'||s.phase==='paused'))
            for(const stream of streams)if(stream.phase==='paused'){stream.phase=stream.next?'idle':'new';stream.empty=0}
        demand={ok,fail};schedule();return true
    }
    next.cancel=()=>{
        if(closed)return
        closed=true;demand=null;buffer=[]
        for(const stream of streams){
            if(stream.timer!==null){clearTimeout(stream.timer);stream.timer=null}
            if(stream.next&&typeof stream.next.cancel==='function')try{stream.next.cancel()}catch(e){}
        }
    }
    next(onRows,onError)
    return next
}
