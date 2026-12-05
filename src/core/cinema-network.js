/* GPL-2.0-only — bounded HTTPS routing for catalogue metadata. */
const domains=['cub.best','cub.black','durex.monster','cubnotrip.top']
const health=new Map()
function parse(value){try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password&&!u.port?u:null}catch(e){return null}}
function rank(url,now){const h=health.get(new URL(url).hostname);return h&&h>now?1:0}
export function routeCandidates(value,kind,auto=true,now=Date.now()){
 const u=parse(value);if(!u)return []
 let urls=[u.href],host=u.hostname
 if(kind==='cub'&&domains.some(d=>host==='tmdb.'+d)){
  for(const d of domains){const v=new URL(u.href);v.hostname='tmdb.'+d;urls.push(v.href)}
 }else if(kind==='tmdb'){
  const direct=host==='api.themoviedb.org',builtin=domains.some(d=>host==='apitmdb.'+d)
  if(!(direct||builtin)||!/^\/3\//.test(u.pathname))return []
  const v=new URL(u.href);v.hostname='api.themoviedb.org';v.searchParams.delete('email')
  urls=[direct?v.href:u.href]
  if(auto){if(!direct)urls.push(v.href);for(const d of domains){const alt=new URL(v.href);alt.hostname='apitmdb.'+d;urls.push(alt.href)}}
 }else return []
 return [...new Set(urls)].sort((a,b)=>rank(a,now)-rank(b,now)).slice(0,3)
}
export function retryable(status,exception){return exception!=='abort'&&(status===0||status===403||status===408||status===429||status>=500)}
export function routeResult(url,ok,now=Date.now()){const u=parse(url);if(!u)return;if(ok)health.delete(u.hostname);else health.set(u.hostname,now+45000)}
