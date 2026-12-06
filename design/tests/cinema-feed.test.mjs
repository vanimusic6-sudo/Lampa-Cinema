import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const source=readFileSync('src/core/api/cinema-feed.js','utf8')
const {default:feed}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))
const row=(source,page,id)=>({source,url:source==='tmdb'?'movie/popular':'?sort=latest',title:source,page,total_pages:2,results:[{id,source,title:source+' '+id}]})
const nextResult=next=>new Promise(resolve=>next(rows=>resolve({rows}),error=>resolve({error})))
test('mixed providers, first result independent, no synthetic category rows',async()=>{
 let delayed
 const p=[{name:'tmdb',main:(params,ok)=>{ok([row('tmdb',1,1)]);return(_,fail)=>fail({end:true})},get:(url,params,ok)=>ok(row('tmdb',params.page,2))},
 {name:'cub',main:(params,ok)=>{delayed=()=>ok([row('cub',1,3)]);return(_,fail)=>fail({end:true})},get:(url,params,ok)=>ok(row('cub',params.page,4))}]
 let next
 const first=await new Promise((resolve,reject)=>{next=feed(p,{},resolve,reject)})
 try{
  assert.equal(first[0].source,'tmdb')
  delayed()
  const all=[...first]
  for(let i=0;i<8;i++){const result=await nextResult(next);if(result.error){assert.equal(result.error.end,true);break}all.push(...result.rows)}
  assert.deepEqual(all.flatMap(r=>r.results.map(c=>c.id)).sort((a,b)=>a-b),[1,3])
 }finally{next.cancel()}
})
test('provider exhaustion does not fetch category pages',async()=>{
 const p=[{name:'tmdb',main:(params,ok)=>{ok([row('tmdb',1,1)]);return(_,fail)=>fail({end:true})},get:(url,params,ok)=>ok(null)}]
 let next
 await new Promise((resolve,reject)=>{next=feed(p,{},resolve,reject)})
 try{assert.equal((await nextResult(next)).error.end,true)}finally{next.cancel()}
})
test('cancellation ignores late results',async()=>{
 let late,called=false
 const p=[{name:'tmdb',main:(params,ok)=>{late=ok;return()=>{}},get:()=>{}}]
 const next=feed(p,{},()=>{called=true},()=>{called=true})
 await Promise.resolve();next.cancel();late([row('tmdb',1,1)]);await Promise.resolve();assert.equal(called,false)
})

test('continues well beyond five rails across both providers',async()=>{
 const provider=name=>{let page=1;return {name,main:(params,ok)=>{ok([row(name,1,name+'-1')]);return(ok,fail)=>{if(page>=9)return fail({end:true});page++;ok([{...row(name,page,name+'-'+page),total_pages:page}])}},get:(u,p,ok)=>ok({...row(name,p.page,name+'-'+p.page),total_pages:p.page})}}
 let next;const first=await new Promise((resolve,reject)=>{next=feed([provider('tmdb'),provider('cub')],{},resolve,reject)})
 try{const rows=[...first];for(let i=0;i<30;i++){const value=await nextResult(next);if(value.error)break;rows.push(...value.rows)}assert.equal(rows.length,18)}finally{next.cancel()}
})

test('the same film remains in distinct thematic collections',async()=>{
 const p={name:'tmdb',main:(params,ok)=>{ok([{...row('tmdb',1,7),title:'Popular',total_pages:1},{...row('tmdb',1,7),title:'Adventure',total_pages:1}]);return(_,fail)=>fail({end:true})},get:()=>{}};
 let next;const first=await new Promise((resolve,reject)=>{next=feed([p],{},resolve,reject)});
 try{assert.equal(first.length,1);const second=await nextResult(next);assert.equal(second.rows.length,1);assert.equal(first[0].results[0].id,second.rows[0].results[0].id);assert.equal(second.rows[0].title,'Adventure')}finally{next.cancel()}
})

test('rolling partNext publishes the first row and does not report empty after two filtered batches',()=>{
 const api=readFileSync('src/core/api/api.js','utf8')
 const code=api.slice(api.indexOf('const cinemaFeeds='),api.indexOf('function partNext('))
 const timers=new Map();let id=0
 const partNext=new Function('setTimeout','clearTimeout',code+';return nativePartNext')((fn,ms)=>{timers.set(++id,{fn,ms});return id},i=>timers.delete(i))
 function drain(){for(let i=0;i<100;i++){const task=[...timers].find(t=>t[1].ms===0);if(!task)return;timers.delete(task[0]);task[1].fn()}throw Error('timer loop')}
 const callbacks=[],rows=[];let ended=0
 const parts=Array.from({length:12},(_,i)=>cb=>callbacks.push({i,cb}))
 const request=()=>partNext(parts,4,r=>rows.push(...r),()=>ended++)
 request();assert.equal(callbacks.length,3)
 callbacks[0].cb({results:[1]});drain();assert.equal(rows.length,1)
 request();assert.equal(callbacks.length,4)
 for(let i=1;i<12;i++){callbacks[i].cb(i===11?{results:[2]}:undefined);drain();if(i<11)assert.equal(ended,0)}
 assert.equal(rows.length,2);request();assert.equal(ended,1);assert.equal(timers.size,0)
})

test('named rows and static plugin rows are preserved',()=>{
 const api=readFileSync('src/core/api/api.js','utf8');const code=api.slice(api.indexOf('const cinemaFeeds='),api.indexOf('function partNext('));const timers=new Map();let id=0;
 const next=new Function('setTimeout','clearTimeout',code+';return nativePartNext')((fn,ms)=>{timers.set(++id,{fn,ms});return id},i=>timers.delete(i));
 const piece=cb=>cb({results:[{id:1}]});piece.row_name='original';const parts=[piece,{row_name:'plugin',results:[{id:2}]}];const rows=[];const drain=()=>{for(const [id,t] of [...timers])if(t.ms===0){timers.delete(id);t.fn()}};
 next(parts,3,r=>rows.push(...r),()=>{});drain();next(parts,3,r=>rows.push(...r),()=>{});drain();assert.deepEqual(rows.map(r=>r.row_name),['original','plugin']);assert.equal(parts.every(p=>p.part_loaded),true)
})


test('a failing provider does not restart while another continues',async()=>{
 let attempts=0,page=0,next;
 const broken={name:'cub',main:(_,ok,fail)=>{attempts++;fail({end:false});return(_,fail)=>{attempts++;fail({end:false})}}};
 const healthy={name:'tmdb',main:(_,ok)=>{ok([row('tmdb',1,++page)]);return(ok,fail)=>page<4?ok([row('tmdb',1,++page)]):fail({end:true})}};
 const first=await new Promise((ok,fail)=>{next=feed([broken,healthy],{},ok,fail)});
 try{assert.equal(first[0].source,'tmdb');for(let i=0;i<3;i++)assert.equal((await nextResult(next)).rows[0].source,'tmdb');assert.equal(attempts,1);assert.equal((await nextResult(next)).error.end,false);assert.equal((await nextResult(next)).error.end,false);assert.equal(attempts,2)}finally{next.cancel()}
});

test('three failed row requests stop a provider instead of scanning the whole catalogue',()=>{
 const api=readFileSync('src/core/api/api.js','utf8');const code=api.slice(api.indexOf('const cinemaFeeds='),api.indexOf('function partNext('));const timers=new Map();let id=0;
 const next=new Function('setTimeout','clearTimeout',code+';return nativePartNext')((fn,ms)=>{timers.set(++id,{fn,ms});return id},i=>timers.delete(i));
 const callbacks=[],parts=Array.from({length:30},()=>cb=>callbacks.push(cb));let error;
 next(parts,3,()=>assert.fail('unexpected row'),e=>error=e);assert.equal(callbacks.length,3);callbacks.forEach(cb=>cb({cinemaFailure:true}));
 for(const [id,t] of [...timers])if(t.ms===0){timers.delete(id);t.fn()}
 assert.equal(callbacks.length,3);assert.deepEqual(error,{end:false});assert.equal(timers.size,0);
});


test('native startup fills the viewport from completed rows without polling',async()=>{
 const src=readFileSync('src/interaction/items/main/module/next.js','utf8');const module= new Function('window','document',src.replace('export default','return'))({CinemaNative:{}},{hidden:false});
 const comp={activity:{is_started:true},items:[{}],loaded:[],cinemaInitialRows:6,limit_view:6,scroll:{},emit(name,...args){if(name==='next'){this.requests++;args[0]([{results:[1]}])}else if(name==='pushLoaded'){this.items.push(this.loaded.shift())}else {const handler='on'+name[0].toUpperCase()+name.slice(1);if(module[handler])module[handler].apply(this,args)}},requests:0};
 module.onInit.call(comp);module.onCinemaFill.call(comp);for(let i=0;i<12;i++)await Promise.resolve();assert.equal(comp.items.length,6);assert.equal(comp.requests,5);assert.equal(comp.next_wait,false);module.onCinemaFill.call(comp);assert.equal(comp.requests,5);
});

test('settings registrations are idempotent and preserve built-in templates',()=>{
 const src=readFileSync('src/interaction/settings/api.js','utf8').replace(/^import .*$/gm,'').replace('export default','return');
 const templates={settings_interface:'<div>stock</div>'};const api=new Function('Template','Params',src)({string:n=>templates[n]||'',add:(n,v)=>templates[n]=v},{trigger(){},select(){}});
 api.addComponent({component:'interface',name:'Interface'});assert.equal(templates.settings_interface,'<div>stock</div>');
 const first={component:'interface',param:{name:'animation',type:'trigger',default:true},field:{name:'First'}};const second={...first,field:{name:'Updated'}};
 api.addParam(first);api.addParam(second);assert.equal(api.getParam('interface').length,1);assert.equal(api.getParam('interface')[0].field.name,'Updated');
});


test('viewport look-ahead advances in bounded rows, not per-page gestures',async()=>{
 const src=readFileSync('src/interaction/items/main/module/next.js','utf8');const doc={hidden:false};const mod=new Function('window','document',src.replace('export default','return'))({CinemaNative:{}},doc);
 const comp={activity:{is_started:true},items:[{}],loaded:[],cinemaInitialRows:4,limit_view:6,scroll:{},requests:0,callbacks:[],emit(name,...args){if(name==='next'){this.requests++;this.callbacks.push(args)}else if(name==='pushLoaded')this.items.push(this.loaded.shift());else{const handler='on'+name[0].toUpperCase()+name.slice(1);if(mod[handler])mod[handler].apply(this,args)}}};
 mod.onInit.call(comp);mod.onCinemaFill.call(comp);assert.equal(comp.requests,1);
 const complete=async()=>{comp.callbacks.shift()[0]([{results:[1]}]);await Promise.resolve();await Promise.resolve()};
 for(let i=0;i<3;i++)await complete();assert.equal(comp.items.length,4);assert.equal(comp.requests,3);
 assert.equal(comp.cinemaPage(true,8),true);assert.equal(comp.requests,4);assert.equal(comp.cinemaPage(true,8),true);assert.equal(comp.requests,4);
 for(let i=0;i<4;i++)await complete();assert.equal(comp.items.length,8);assert.equal(comp.requests,7);
 comp.cinemaPage(true,400);assert.equal(comp.cinemaInitialRows,16);assert.equal(comp.requests,8);doc.hidden=true;await complete();assert.equal(comp.requests,8);assert.equal(comp.items.length,9);
 doc.hidden=false;mod.onCinemaFill.call(comp);assert.equal(comp.requests,9);comp.callbacks.shift()[1]({end:false});mod.onCinemaFill.call(comp);assert.equal(comp.requests,9);
});


test('native metadata route health is bounded, HTTPS-only and does not rewrite arbitrary hosts',()=>{
 const src=readFileSync('src/core/cinema-network.js','utf8').replace(/export function/g,'function');const r=new Function('URL',src+';return {routeCandidates,retryable,routeResult}')(URL);
 const u='https://tmdb.cub.best/movie/popular?language=ru';let routes=r.routeCandidates(u,'cub',true,100);assert.equal(routes.length,3);assert.equal(routes[0],u);r.routeResult(u,false,100);routes=r.routeCandidates(u,'cub',true,101);assert.equal(routes[0].includes('cub.best'),false);assert.equal(r.routeCandidates(u,'cub',true,50000)[0],u);
 const tm='https://apitmdb.cub.best/3/movie/popular?email=test%40example.com';assert.equal(r.routeCandidates(tm,'tmdb',true,50000).find(x=>x.includes('api.themoviedb.org')).includes('email='),false);assert.equal(r.routeCandidates('https://evil.test/tmdb.cub.best','cub').length,0);assert.equal(r.routeCandidates('http://tmdb.cub.best/movie','cub').length,0);assert.equal(r.retryable(403,'error'),true);assert.equal(r.retryable(404,'error'),false);assert.equal(r.retryable(0,'abort'),false);
});

test('empty providers stop rather than spinning and retry on explicit demand',async()=>{
 let attempts=0,next;const p={name:'tmdb',main:(_,ok)=>{attempts++;ok([]);return ok=>{attempts++;ok([])}}};
 const first=await new Promise(resolve=>{next=feed([p],{},rows=>resolve({rows}),error=>resolve({error}))});
 try{assert.equal(first.error.end,false);assert.equal(attempts,3);assert.equal((await nextResult(next)).error.end,false);assert.equal(attempts,6)}finally{next.cancel()}
});
test('one-shot provider ignores duplicate callbacks and keeps its last row',async()=>{
 let next;const p={name:'cub',main:(_,ok,fail)=>{ok([row('cub',1,1)]);ok([row('cub',1,2)]);fail({end:false})}};
 const first=await new Promise((ok,fail)=>{next=feed([p],{},ok,fail)});try{assert.equal(first[0].results[0].id,1);assert.equal((await nextResult(next)).error.end,true)}finally{next.cancel()}
});
test('catalogue transport retries once per route and ignores duplicate or cancelled callbacks',()=>{
 const src=readFileSync('src/core/cinema-network.js','utf8').replace(/export function/g,'function');const r=new Function('URL',src+';return {runCatalogueRoutes}')(URL);
 const routes=['https://tmdb.cub.best/movie','https://tmdb.cub.black/movie'];let calls=[],ok=[],errors=[],active=true,now=0;
 r.runCatalogueRoutes(routes,(url,timeout,last,success,fail)=>calls.push({url,timeout,last,success,fail}),v=>ok.push(v),e=>errors.push(e),()=>active,()=>now);
 assert.equal(calls.length,1);assert.equal(calls[0].timeout,5500);calls[0].fail({status:403},'error');assert.equal(calls.length,2);calls[0].success('late');assert.equal(ok.length,0);calls[1].success('fresh');calls[1].fail({status:500},'error');assert.deepEqual(ok,['fresh']);assert.equal(errors.length,0);
 calls=[];ok=[];r.runCatalogueRoutes(routes,(url,timeout,last,success,fail)=>calls.push({success,fail}),v=>ok.push(v),e=>errors.push(e),()=>active,()=>now);active=false;calls[0].fail({status:0},'timeout');assert.equal(calls.length,1);assert.equal(ok.length,0);
});
test('metadata tokens never move to another host',()=>{
 const src=readFileSync('src/core/cinema-network.js','utf8').replace(/export function/g,'function');const r=new Function('URL',src+';return {routeCandidates}')(URL);
 const url='https://tmdb.cub.best/movie?access_token=private';assert.deepEqual(r.routeCandidates(url,'cub'),[url]);assert.deepEqual(r.routeCandidates(url,'toString'),[]);
});

const recSource=readFileSync('src/core/api/cinema-recommendations.js','utf8')
const rec=await import('data:text/javascript;base64,'+Buffer.from(recSource).toString('base64'))
test('recommendations exclude watched, rejected, adult and future cards; diversify and use taste',()=>{
 const card=(id,genre,extra={})=>({id,title:'Film '+id,source:'tmdb',poster_path:'/p.jpg',genre_ids:[genre],vote_average:8,vote_count:500,...extra});
 const profile=rec.tasteProfile({get:({type})=>type==='like'?[card(1,28)]:type==='history'?[card(2,28)]:type==='thrown'?[card(3,28)]:[]});
 const result=rec.rankRecommendations([{weight:5,results:[card(2,28),card(3,28),card(4,28),card(5,18),card(6,28,{adult:true}),card(7,28,{release_date:'2099-01-01'})]}],profile,Date.UTC(2026,11,6));
 assert.deepEqual(result.map(c=>c.id),[4,5]);
});
test('recommendations provider uses existing profile, returns only once, skips empty profile',()=>{
 let calls=0,rows=[];const card=id=>({id,title:'Film '+id,poster_path:'/p.jpg',genre_ids:[28],vote_average:8,vote_count:200});
 const p=rec.recommendationProvider({get:({type})=>type==='like'?[card(1)]:[]},{get:(url,params,ok)=>{calls++;ok({results:[card(2),card(3),card(4)]});ok({results:[card(5)]})}},()=>true);
 const next=p.main({},r=>rows.push(...r),()=>assert.fail());assert.equal(calls,1);assert.equal(rows.length,1);assert.equal(rows[0].results.length,3);next.cancel();
 rec.recommendationProvider({get:()=>[]},{get:()=>assert.fail()},()=>true).main({},()=>assert.fail(),e=>assert.equal(e.end,true));
});
