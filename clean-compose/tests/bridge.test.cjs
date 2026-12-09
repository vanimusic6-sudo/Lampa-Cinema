// SPDX-License-Identifier: GPL-2.0-only
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/clean-ui.js'),'utf8');
function node(label='',classes=[], children={}, lists={}){
  const c=new Set(classes);
  return {textContent:label,isConnected:true,classList:{contains:x=>c.has(x)},getClientRects:()=>[{}],
    getBoundingClientRect:()=>({width:100,height:100,top:0,bottom:100,left:0,right:100}),
    closest:()=>null,matches:()=>false,querySelector:k=>children[k]||null,querySelectorAll:k=>lists[k]||[],
    events:[],dispatchEvent(e){this.events.push(e.type)},getAttribute:()=>null};
}
const card=(name,src)=>node('', ['card','selector'],{'.card__title':node(name),'.card__age':node('2026'),'.card__img':{src}});
const cards=[card('One','https://image.tmdb.org/t/p/w342/a.jpg'),card('Two','https://untrusted.example/t/p/w342/b.jpg'),card('Three','https://image.tmdb.org/t/p/w342/c.jpg?token=secret')];
const more=node('More',['selector']);
const line=node('',[],{'.items-line__title':node('New'),'.items-line__more.selector':more},{'.card.selector':cards});
const root=node('',[],{}, {'.items-line':[line]});
let controller='content',component='main',loads=0,searches=0,menus=0,back=0;
const active={get component(){return component},title:'Catalogue',activity:{component:{scroll:{onEnd(){loads++}}}}};
const body=node(); const doc={body,querySelector(k){return k==='.activity--active'?root:k==='.head__title'?node('Catalogue'):null;},
  createEvent(){return {initEvent(type){this.type=type}}}};
const window={appready:true,show_app:true,Lampa:{Controller:{enabled:()=>({name:controller}),back:()=>back++},Activity:{active:()=>active},Lang:{translate:k=>k},Menu:{open:()=>menus++},Search:{open:()=>searches++}}};
const context=vm.createContext({window,document:doc,URL,getComputedStyle:()=>({visibility:'visible',opacity:'1'}),innerWidth:400,innerHeight:800});
vm.runInContext(source,context);
const bridge=window.__lampaCleanUI;
const read=()=>JSON.parse(bridge.read());
let m=read().menu;
assert.equal(m.kind,'browse');
assert.equal(m.rows[1].image,'https://image.tmdb.org/t/p/w342/a.jpg');
assert.equal(m.rows[2].image,'');
assert.equal(m.rows[3].image,'');
assert.equal(bridge.action(m.version,1,'enter'),true);
assert.deepEqual(cards[0].events,['hover:enter']);
assert.equal(bridge.action(m.version,0,'enter'),true);
assert.deepEqual(more.events,['hover:enter']);
assert.equal(bridge.action(m.version,4,'enter'),true);
assert.equal(loads,1);
assert.equal(bridge.action(m.version,-1,'menu'),true);
assert.equal(bridge.action(m.version,-1,'search'),true);
assert.equal(menus,1);assert.equal(searches,1);
assert.equal(bridge.action(m.version+100,1,'enter'),false);
controller='player';
assert.equal(read().menu,null);
assert.equal(bridge.action(m.version,1,'enter'),false);
controller='content';component='full';active.card={adult:true};
assert.equal(read().menu,null);
console.log('Clean projection: native browse, original callbacks, stale actions, unsafe image URLs and blocked detail fallback passed');
