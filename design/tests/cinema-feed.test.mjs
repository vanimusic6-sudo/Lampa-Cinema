import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const source=readFileSync('src/core/api/cinema-feed.js','utf8')
const {default:feed}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))
const row=(source,page,id)=>({source,url:source==='tmdb'?'movie/popular':'?sort=latest',title:source,page,total_pages:2,results:[{id,source,title:source+' '+id}]})
const nextResult=next=>new Promise(resolve=>next(rows=>resolve({rows}),error=>resolve({error})))
test('mixed providers, first result independent, actual next pages',async()=>{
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
  assert.deepEqual(all.flatMap(r=>r.results.map(c=>c.id)).sort((a,b)=>a-b),[1,2,3,4])
 }finally{next.cancel()}
})
test('invalid response bounded',async()=>{
 const p=[{name:'tmdb',main:(params,ok)=>{ok([row('tmdb',1,1)]);return(_,fail)=>fail({end:true})},get:(url,params,ok)=>ok(null)}]
 let next
 await new Promise((resolve,reject)=>{next=feed(p,{},resolve,reject)})
 try{assert.equal((await nextResult(next)).error.end,false)}finally{next.cancel()}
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
 try{assert.equal(first.length,2);assert.equal(first[0].results[0].id,first[1].results[0].id)}finally{next.cancel()}
})
