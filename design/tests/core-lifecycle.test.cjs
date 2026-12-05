const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
function load(path,name,env={}){
    const src=fs.readFileSync(path,'utf8').replace(/^import .*$/gm,'').replace('export default '+name,'return '+name);
    return new Function(...Object.keys(env),src)(...Object.values(env));
}
const Task=load('src/utils/task.js','Task');
const Progress=load('src/utils/progress.js','Progress',{Arrays:{isArray:Array.isArray}});
test('serial task handles synchronous completion without stack overflow or duplicates',()=>{
 const count=20000,t=new Task(Array.from({length:count},(_,i)=>i));let visited=0,finished=0;
 t.onProgress=(value,next)=>{assert.equal(value,visited++);next();next()};
 t.onComplite=()=>finished++;t.start();t.start();assert.equal(visited,count);assert.equal(finished,1);
});
test('serial task waits for callback and ignores a stale duplicate',()=>{
 const t=new Task([1,2]);let callbacks=[],done=0;t.onProgress=(v,next)=>callbacks.push(next);t.onComplite=()=>done++;
 t.start();assert.equal(callbacks.length,1);callbacks[0]();callbacks[0]();assert.equal(callbacks.length,2);callbacks[1]();assert.equal(done,1);
});
test('parallel progress completes empty and nonempty runs exactly once',()=>{
 const p=new Progress();let results=[];p.start(x=>results.push(x));assert.deepEqual(results,[[]]);
 p.append([done=>{done(1);done(2)},done=>done(3)]);p.start(x=>results.push(x));p.start(x=>results.push(x));assert.deepEqual(results,[[],[1,3],[1,3]]);
});
test('startup ignores late callbacks, timeout and repeated start',()=>{
 let pending=[],timers=new Map(),next=0,secondary=0,token=0;
 const loader=load('src/core/loading.js','{queue,secondary,start}',{Task,setTimeout:fn=>{timers.set(++token,fn);return token},clearTimeout:id=>timers.delete(id)});
 loader.queue(done=>pending.push(done));loader.queue(done=>{next++;done();done()});loader.secondary(()=>secondary++);
 loader.start();loader.start();assert.equal(pending.length,1);[...timers.values()][0]();pending[0]();assert.equal(next,1);assert.equal(secondary,1);assert.equal(timers.size,0);
});
test('offline cache refuses stale profile delivery and writes',async()=>{
 let resolve,profile={id:'adult',age:30},writes=0,errors=[];
 const permit={get profile(){return profile},get child(){return profile.age<18}};
 const api=load('src/core/offline.js','{active, prepare, ready, home, saveHome, full, saveFull, profileContext, contextMatches}',{navigator:{onLine:true},window:{},Cache:{getData:()=>new Promise(r=>resolve=r),rewriteData:()=>{writes++;return Promise.resolve()}},Favorite:{get:()=>[]},Lang:{translate:s=>s},Permit:permit,Storage:{field:()=> 'ru'},Manifest:{}});
 const context=api.profileContext();api.full({id:1,method:'movie'},()=>assert.fail('stale profile read'),e=>errors.push(e));
 profile={id:'child',age:10};resolve({id:1,title:'Adult movie'});await Promise.resolve();await Promise.resolve();await Promise.resolve();
 assert.equal(errors.length,1);assert.equal(errors[0].stale,true);
 api.saveHome('tmdb',[{results:[{id:1,title:'old'}]}],context);api.saveFull({id:1},{movie:{title:'old'}},context);assert.equal(writes,0);
});
test('settings registry rejects prototype keys and retains independent valid entries',()=>{
 const templates=new Map();const api=load('src/interaction/settings/api.js','{',{Template:{string:key=>templates.get(key),add:(key,value)=>templates.set(key,value)},Params:{select(){},trigger(){}}});
 api.addComponent({component:'__proto__'});api.addComponent({component:'player'});assert.equal(api.getComponent('__proto__'),undefined);
 api.addParam({component:'player',param:{name:'constructor',type:'trigger'}});
 api.addParam({component:'player',param:{name:'animation',type:'trigger'}});
 api.addParam({component:'player',param:{name:'animation',type:'trigger',default:true}});
 assert.equal(api.getParam('player').length,1);assert.equal(api.getParam('player')[0].param.default,true);
});
