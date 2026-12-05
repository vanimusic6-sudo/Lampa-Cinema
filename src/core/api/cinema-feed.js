/* GPL-2.0-only. Merge original Lampa row streams, never synthesize rows from category pages. */
export default function cinemaFeed(providers, params, onRows, onError){
    const states=providers.map((provider,index)=>({provider,index,next:null,started:false,busy:false,ended:false,paused:false,failures:0}))
    let ready=[],waiter=null,closed=false,scheduled=false
    const schedule=()=>{
        if(closed||scheduled)return
        scheduled=true
        Promise.resolve().then(()=>{scheduled=false;pump()})
    }
    function run(state){
        if(closed||state.busy||state.ended||state.paused)return
        state.busy=true
        let done=false
        const finish=(rows,error)=>{
            if(done||closed)return
            done=true;state.busy=false
            if(error){
                if(error.end===true)state.ended=true
                else {state.failures++;state.paused=true}
            }else{
                state.failures=0
                if(Array.isArray(rows))for(const row of rows){
                    if(row&&Array.isArray(row.results)&&row.results.length)ready.push(row.source?row:{...row,source:state.provider.name})
                }
            }
            schedule()
        }
        const fail=e=>finish(null,e||{end:true})
        try{
            if(!state.started){
                state.started=true
                state.next=state.provider.main({...params,source:state.provider.name,page:1,cinemaFeed:true,cinemaSecondary:state.index>0},rows=>finish(rows),fail)
                if(typeof state.next!=='function')state.ended=true
            }else if(typeof state.next==='function')state.next(rows=>finish(rows),fail)
            else finish(null,{end:true})
        }catch(e){finish(null,{end:false})}
    }
    function pump(){
        if(closed||!waiter)return
        if(ready.length){
            const w=waiter;waiter=null;w.ok(ready.splice(0,1));return
        }
        for(const state of states)run(state)
        if(states.some(s=>s.busy))return
        if(ready.length){schedule();return}
        const w=waiter;waiter=null
        w.fail({end:states.every(s=>s.ended)})
    }
    function next(ok,fail){
        if(closed)return fail({end:true})
        if(waiter)return
        if(!ready.length&&states.every(s=>s.ended||s.paused))for(const state of states)if(state.paused){state.paused=false;state.failures=0}
        waiter={ok,fail};schedule()
    }
    next.cancel=()=>{
        closed=true;waiter=null;ready=[]
        for(const s of states)if(s.next&&typeof s.next.cancel==='function')s.next.cancel()
    }
    next(onRows,onError)
    return next
}
