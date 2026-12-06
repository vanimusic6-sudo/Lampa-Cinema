/* GPL-2.0-only. Profile-local taste, bounded provider calls, deterministic ranking. */
const arr=v=>Array.isArray(v)?v:[]
const number=v=>Number.isFinite(Number(v))?Number(v):0
const type=c=>c&&((c.media_type==='tv'||c.name||c.first_air_date)?'tv':'movie')
const valid=c=>c&&/^[1-9][0-9]{0,11}$/.test(String(c.id))&&(!c.source||['tmdb','cub'].includes(c.source))&&c.media_type!=='person'
const key=c=>type(c)+':'+String(c.id)
const genres=c=>[...new Set(arr(c.genre_ids).concat(arr(c.genres).map(g=>g&&g.id)).map(Number).filter(g=>Number.isInteger(g)&&g>0))]
const clamp=v=>Math.max(0,Math.min(1,v))
export function tasteProfile(favorite){
 const weights=new Map(), seeds=new Map(), seen=new Set(), rejected=new Set(), affinity=new Map()
 const groups=[['like',5],['viewed',4],['book',3],['continued',2],['history',1],['thrown',-5]]
 for(const [kind,weight] of groups){
  let cards=[];try{cards=arr(favorite.get({type:kind})).slice(0,60)}catch(e){}
  cards.forEach((c,i)=>{
   if(!valid(c))return
   const id=key(c), w=weight/(1+i*.045)
   if(['like','viewed','book','continued','history','thrown'].includes(kind))seen.add(id)
   if(kind==='thrown')rejected.add(id)
   for(const genre of genres(c))weights.set(genre,(weights.get(genre)||0)+w)
   affinity.set(type(c),(affinity.get(type(c))||0)+w)
   if(weight>0){const old=seeds.get(id);if(!old||old.weight<w)seeds.set(id,{card:c,weight:w})}
  })
 }
 return {weights,seen,rejected,affinity,seeds:[...seeds.values()].filter(s=>!rejected.has(key(s.card))).sort((a,b)=>b.weight-a.weight).slice(0,4)}
}
export function rankRecommendations(pools,profile,now=Date.now()){
 const candidates=new Map(), maxGenre=Math.max(1,...profile.weights.values())
 for(const pool of pools){
  for(const c of arr(pool.results).slice(0,60)){
   if(!valid(c)||c.adult===true||!c.poster_path||profile.seen.has(key(c))||profile.rejected.has(key(c)))continue
   const date=Date.parse(c.release_date||c.first_air_date||'')
   if(Number.isFinite(date)&&date>now)continue
   const id=key(c), old=candidates.get(id)||{card:c,evidence:0,hits:0}
   old.evidence+=Math.max(0,pool.weight);old.hits++;candidates.set(id,old)
  }
 }
 const scores=[...candidates.values()].map(v=>{
  const c=v.card, gs=genres(c)
  const relevance=gs.length?gs.reduce((s,g)=>s+(profile.weights.get(g)||0)/maxGenre,0)/gs.length:0
  const votes=Math.max(0,number(c.vote_count)), rating=clamp(number(c.vote_average)/10)
  const quality=(rating*votes+.66*80)/(votes+80)
  const confidence=clamp(Math.log1p(votes)/8)
  const score=.34*clamp(v.evidence/8)+.24*relevance+.24*quality+.08*confidence+.06*clamp((v.hits-1)/2)+.04*clamp((profile.affinity.get(type(c))||0)/15)
  return {card:c,score,gs}
 })
 const result=[], counts=new Map(), usedTitles=new Set()
 while(scores.length&&result.length<20){
  let best=-1,bestScore=-Infinity
  scores.forEach((v,i)=>{
   const title=String(v.card.original_title||v.card.original_name||v.card.title||v.card.name||'').trim().toLowerCase()
   if(title&&usedTitles.has(title))return
   const repetition=v.gs.length?v.gs.reduce((s,g)=>s+(counts.get(g)||0),0)/v.gs.length:0
   const score=v.score-.033*repetition
   if(score>bestScore){best=i;bestScore=score}
  })
  if(best<0)break
  const v=scores.splice(best,1)[0],c=v.card
  result.push(c);const title=String(c.original_title||c.original_name||c.title||c.name||'').trim().toLowerCase();if(title)usedTitles.add(title)
  v.gs.forEach(g=>counts.set(g,(counts.get(g)||0)+1))
 }
 return result
}
export function recommendationProvider(favorite,tmdb,active){
 return {name:'tmdb',main(params,ok,fail){
  if(!active()){fail({end:true});return}
  const profile=tasteProfile(favorite), requests=profile.seeds.map(s=>({url:type(s.card)+'/'+s.card.id+'/recommendations',weight:s.weight}))
  if(!requests.length){fail({end:true});return}
  let closed=false,remaining=requests.length,timer=null,pools=[]
  const finish=()=>{if(closed)return;closed=true;clearTimeout(timer);if(!active())return fail({end:true});const results=rankRecommendations(pools,profile);if(results.length<3)return fail({end:true});ok([{source:'tmdb',title:'Для вас',results,total_pages:1,page:1}])}
  timer=setTimeout(finish,6500)
  requests.forEach(req=>{
   if(closed)return;
   let settled=false
   const done=data=>{if(settled||closed)return;settled=true;if(data&&Array.isArray(data.results))pools.push({results:data.results,weight:req.weight});if(--remaining===0)finish()}
   try{tmdb.get(req.url,{...params,source:'tmdb',cinemaFeed:true},done,()=>done(null),{life:60*24})}catch(e){done(null)}
  })
  const next=(_,end)=>end({end:true});next.cancel=()=>{closed=true;clearTimeout(timer)};return next
 }}
}
