const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const read=path=>fs.readFileSync(path,'utf8').replace(/^import .*$/gm,'');
function dbFactory(){
 const requests=[],transactions=[];let opens=0,open;
 const db={objectStoreNames:['a','b'],close(){},transaction(stores,mode){
   const tx={stores,mode,abort(){this.onabort&&this.onabort()},objectStore(name){
      const make=(op,value)=>{const request={name,op,value};requests.push(request);return request};
      return {get:key=>make('get',key),getAll:()=>make('getAll'),put:value=>make('put',value),add:value=>make('add',value),delete:key=>make('delete',key),clear:()=>make('clear')};
   }};
   transactions.push(tx);return tx;
 }};
 const window={indexedDB:{open(){opens++;open={};return open}}};
 const Klass=new Function('Subscribe','window',read('src/utils/db.js').replace('export default class IndexedDB','return class IndexedDB'))(()=>({}),window);
 const adapter=new Klass('test',['a','b']);adapter.logs=false;
 return {adapter,db,requests,transactions,get opens(){return opens},get open(){return open}};
}
test('database open is shared and version change invalidates the handle',async()=>{
 const f=dbFactory(),a=f.adapter.openDatabase(),b=f.adapter.openDatabase();assert.equal(a,b);assert.equal(f.opens,1);f.open.onsuccess({target:{result:f.db}});await a;f.db.onversionchange();const c=f.adapter.openDatabase();assert.equal(f.opens,2);f.open.onsuccess({target:{result:f.db}});await c;
});
test('request success does not acknowledge an uncommitted write',async()=>{
 const f=dbFactory();f.adapter.db=f.db;let completed=false;
 const p=f.adapter.rewriteData('a','key','value').then(()=>completed=true);
 f.requests[0].onsuccess({target:{result:'key'}});await Promise.resolve();assert.equal(completed,false);
 f.transactions[0].oncomplete();await p;assert.equal(completed,true);
});
test('abort after request success rejects and does not acknowledge persistence',async()=>{
 const f=dbFactory();f.adapter.db=f.db;
 const p=f.adapter.rewriteData('a','key','value').then(()=>false,()=>true);
 f.requests[0].onsuccess({target:{result:'key'}});f.transactions[0].abort();assert.equal(await p,true);
});
test('clearAll waits for a single atomic transaction and preserves exclusions',async()=>{
 const f=dbFactory();f.adapter.db=f.db;let completed=false;
 const p=f.adapter.clearAll(['b']).then(()=>completed=true);assert.deepEqual(f.transactions[0].stores,['a']);
 f.requests[0].onsuccess({target:{result:undefined}});await Promise.resolve();assert.equal(completed,false);f.transactions[0].oncomplete();await p;assert.equal(completed,true);
});
function storageFactory(){
 const data=new Map(),writes=[],events=[];let quota=false,load;
 const localStorage={getItem:k=>data.has(k)?data.get(k):null,setItem(k,v){if(quota)throw Object.assign(new Error('quota'),{name:'QuotaExceededError'});data.set(k,String(v))},removeItem:k=>data.delete(k),clear:()=>data.clear()};
 const Cache={getData:()=>new Promise(r=>load=r),deleteData:()=>Promise.resolve(),rewriteData:()=>new Promise(r=>writes.push(r)),clearTable:()=>Promise.resolve()};
 const env={Subscribe:()=>({send:(type,value)=>events.push({type,value})}),Arrays:{isArray:Array.isArray,isObject:v=>!!v&&typeof v==='object'&&!Array.isArray(v),getKeys:Object.keys},Params:{},Workers:{},Noty:{show(){}},Lang:{translate:x=>x},Cache,Socket:{},Api:{},window:{localStorage,location:{reload(){}}},localStorage,setTimeout:()=>0,console:{log(){},warn(){}}};
 const api=new Function(...Object.keys(env),read('src/core/storage/storage.js').replace('export default {','return {'))(...Object.values(env));
 return {api,data,writes,events,setQuota:v=>quota=v,resolveLoad:v=>load(v)};
}
test('reserve commit cannot remove a newer local setting even if values match',async()=>{
 const f=storageFactory();f.setQuota(true);f.api.set('theme','dark');assert.equal(f.api.value('theme'),'dark');
 f.setQuota(false);f.api.set('theme','dark');f.writes[0]();await Promise.resolve();await Promise.resolve();assert.equal(f.data.get('theme'),'dark');
});
test('late reserve hydration cannot resurrect an erased setting',async()=>{
 const f=storageFactory();let ready=0;f.api.task(()=>ready++);f.api.erase('old');f.resolveLoad([{key:'old',value:'private'}]);await Promise.resolve();await Promise.resolve();await Promise.resolve();assert.equal(f.api.value('old'),'');assert.equal(ready,1);
});
test('malformed list and prototype-named storage keys are isolated',()=>{
 const f=storageFactory();f.api.set('list','bad');assert.equal(f.api.add('list','good'),true);assert.deepEqual(f.api.get('list'),['good']);
 f.api.set('__proto__','safe');assert.equal(f.api.get('__proto__'),'safe');assert.equal(Object.prototype.safe,undefined);
});
