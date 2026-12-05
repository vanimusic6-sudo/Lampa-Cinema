/* GPL-2.0-only. Explicit HTTPS catalogue routes; no arbitrary host rewriting. */
const domains=['cub.best','cub.black','durex.monster','cubnotrip.top']
const hosts={cub:domains.map(d=>'tmdb.'+d),tmdb:['api.themoviedb.org',...domains.map(d=>'apitmdb.'+d)]}
const health=new Map()
function parse(value){try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password&&!u.port?u:null}catch(e){return null}}
function safeHost(u,kind){return Object.prototype.hasOwnProperty.call(hosts,kind)&&hosts[kind].includes(u.hostname)}
function rank(url,now){const h=health.get(new URL(url).hostname);return h&&h>now?1:0}
export function routeCandidates(value,kind,auto=true,now=Date.now()){
    const u=parse(value);if(!u||!safeHost(u,kind)||kind==='tmdb'&&!/^\/3\//.test(u.pathname))return []
    const choices=[u.hostname,...(kind==='cub'||auto?hosts[kind]:[])]
    if([...u.searchParams.keys()].some(k=>/^(?:token|access_token|password|authorization|session_id|uid)$/i.test(k)))return [u.href]
    return [...new Set(choices)].map(host=>{const copy=new URL(u.href);copy.hostname=host;if(kind==='tmdb')copy.searchParams.delete('email');return copy.href}).sort((a,b)=>rank(a,now)-rank(b,now)).slice(0,3)
}
export function retryable(status,exception){return exception!=='abort'&&(status===0||status===403||status===408||status===429||status>=500)}
export function routeResult(url,ok,now=Date.now()){
    const u=parse(url);if(!u||!Object.values(hosts).some(list=>list.includes(u.hostname)))return
    if(ok)health.delete(u.hostname)
    else health.set(u.hostname,now+45000)
}
export function runCatalogueRoutes(routes,transport,complete,fail,active=()=>true,now=Date.now){
    const deadline=now()+16000
    let index=0,finished=false
    function next(){
        if(finished||!active())return
        const remaining=deadline-now()
        if(index>=routes.length||remaining<=0){finished=true;fail({status:0},'timeout');return}
        const url=routes[index++]
        let settled=false
        const success=(value,cached)=>{
            if(settled||finished||!active())return
            settled=true;finished=true;if(!cached)routeResult(url,true,now());complete(value,cached)
        }
        const failure=(error,exception)=>{
            if(settled||finished||!active())return
            settled=true
            const xhr=error||{status:0}
            if(retryable(Number(xhr.status)||0,exception)){
                routeResult(url,false,now())
                if(index<routes.length&&now()<deadline){next();return}
            }
            finished=true;fail(xhr,exception)
        }
        try{transport(url,Math.min(5500,remaining),index===routes.length,success,failure)}catch(e){if(settled)throw e;failure({status:0},'error')}
    }
    next()
}
