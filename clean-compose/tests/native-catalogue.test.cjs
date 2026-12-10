// SPDX-License-Identifier: GPL-2.0-only
const assert=require("node:assert/strict");
const create=require("../app/src/main/assets/native-catalogue.js");
let pending=[],more,blocked=false;
const movie={id:1,title:"Film",poster_path:"/abc.jpg",adult:false};
const core={
  Account:{Permit:{get child(){return blocked}}},
  Utils:{dcma:(kind,id)=>id==="99"},
  Api:{
    img:path=>"https://image.tmdb.org/t/p/w500"+path,
    main:(params,ok,fail)=>{pending.push({params,ok,fail});return (ok,fail)=>{more={ok,fail}}},
    search:(params,ok)=>pending.push({params,ok}),
  },
  Favorite:{get:()=>[movie]}
};
let timers=new Map(),counter=0;
const api=create(core,fn=>{timers.set(++counter,fn);return counter},id=>timers.delete(id));
const state=()=>JSON.parse(api.read());
assert.equal(api.home("invalid"),false);
api.home("tmdb");api.home("cub");
pending[0].ok([{title:"Stale",results:[movie]}]);
assert.equal(state().status,"loading");
pending[1].ok([{title:"CUB",results:[movie,movie,{id:2,title:"Adult",adult:true},{id:99,title:"Blocked"},{id:3,name:"Actor",media_type:"person"}]}]);
assert.equal(state().source,"cub");assert.equal(state().rows[0].cards.length,1);assert.equal(state().more,true);
assert.equal(api.loadMore(),true);assert.equal(api.loadMore(),false);
more.ok([{title:"More",results:[{id:4,title:"Second"}]}]);
assert.equal(state().rows.length,2);
api.search("test");pending[2].ok({movie:{title:"Movies",results:[movie]}});
assert.equal(state().screen,"search");assert.equal(state().rows.length,1);
api.library();assert.equal(state().rows.length,2);
blocked=true;assert.equal(state().rows.length,0);assert.equal(state().error,"profile");
blocked=false;api.home("tmdb");[...timers.values()].forEach(fn=>fn());assert.equal(state().error,"timeout");
console.log("native catalogue checks passed");
