const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync('index/android-offline/cinema-native.js','utf8');
function runtime({component='custom_plugin',controller='content',ready=true,hasRoot=true}={}){
 function el(parent=null){const classes=new Set();return {nodeType:1,isConnected:true,parentElement:parent,children:[],tagName:'DIV',classList:{contains:x=>classes.has(x),toggle:(x,v)=>v?classes.add(x):classes.delete(x),add:x=>classes.add(x),remove:x=>classes.delete(x)},closest:()=>null,querySelector:()=>null,querySelectorAll:()=>[],getAttribute:()=>null,textContent:'',matches:()=>false};}
 const body=el(),root=el(body),sibling=el(body);body.children=[root,sibling];
 const current={component,title:'Plugin',activity:{render:()=>hasRoot?root:null}};
 const window={show_app:ready,appready:ready};
 const Lampa={Activity:{active:()=>current},Controller:{enabled:()=>({name:controller})},Player:{opened:()=>false},Lang:{translate:x=>x}};
 window.Lampa=Lampa;
 const document={body,querySelector:()=>null,querySelectorAll:()=>[]};
 const context={window,Lampa,document,navigator:{onLine:true},getComputedStyle:()=>({display:'block',visibility:'visible'})};
 vm.runInNewContext(source,context);
 return {api:window.CinemaNative,body,root,sibling,window,Lampa,document,current};
}
test('plugin content has a bounded root, not the entire original application',()=>{
 const r=runtime();const view=r.api.snapshot();assert.equal(view.route,'surface');assert.equal(view.ready,true);
 assert.equal(r.body.classList.contains('cinema-scoped'),true);
 assert.equal(r.sibling.classList.contains('cinema-scope-hidden'),true);
 assert.equal(r.root.classList.contains('cinema-local-surface'),true);
 r.current.component='main';assert.equal(r.api.snapshot().route,'home');
 assert.equal(r.sibling.classList.contains('cinema-scope-hidden'),false);
});
test('missing root remains pending, never shows the old interface',()=>{
 const r=runtime({hasRoot:false});assert.equal(r.api.snapshot().route,'pending');assert.equal(r.body.classList.contains('cinema-scoped'),false);
});
test('bridge failures produce explicit recovery',()=>{
 const r=runtime();r.Lampa.Activity.active=()=>{throw new Error('plugin failure')};assert.equal(r.api.snapshot().route,'error');
});
test('native action tokens cannot target arbitrary URLs',()=>{
 const r=runtime();r.api.snapshot();assert.equal(r.api.activate('https://example.org/'),false);assert.equal(r.api.command('eval','alert(1)'),false);
});
test('missing runtime data remains a non-destructive pending state',()=>{
 const r=runtime({ready:false});assert.equal(r.api.snapshot().route,'pending');assert.equal(r.body.classList.contains('cinema-scoped'),false);
});
test('first-run language selection is exposed before appready',()=>{
 const r=runtime({ready:false,controller:'language'});assert.equal(r.api.snapshot().route,'choice');assert.equal(r.api.snapshot().ready,true);
});

test('keybord controller keeps search native and uses the real query pipeline',()=>{
 const r=runtime({controller:'keybord'});
 r.body.classList.add('search--open');
 let query='';
 r.Lampa.Search={render:()=>r.root,nativeQuery:()=>query,setNativeQuery:v=>{query=v;return true;}};
 assert.equal(r.api.snapshot().route,'search');
 assert.equal(r.api.command('query','test'),true);
 assert.equal(r.api.snapshot().query,'test');
});
test('catalogue pagination reflects component state instead of scroll handler',()=>{
 const r=runtime({component:'main'});
 let requests=0;
 r.current.activity.component={cinemaPage:request=>{if(request){requests++;return true;}return {more:false,loading:false,error:false};}};
 assert.equal(r.api.snapshot().canLoadMore,false);
 assert.equal(r.api.command('nextpage',''),true);
 assert.equal(requests,1);
});

test('unchanged native frames are not sent repeatedly',()=>{
 const r=runtime({component:'main'});
 assert.equal(r.api.readFrame(true).route,'home');
 assert.equal(r.api.readFrame(false),null);
 r.current.title='Updated';assert.equal(r.api.readFrame(false).title,'Updated');
});
test('search keeps the same scope across controller changes',()=>{
 const r=runtime({controller:'keybord'});
 let controller='keybord';
 r.Lampa.Controller.enabled=()=>({name:controller});
 r.body.classList.add('search--open');r.Lampa.Search={render:()=>r.root,nativeQuery:()=>''};
 const scope=r.api.snapshot().scope;controller='items_line';
 assert.equal(r.api.snapshot().scope,scope);
});

test('extensions_line exposes installed plugins and add action without switching renderer',()=>{
 const r=runtime({controller:'extensions_line'});
 const root=r.root, block={...r.sibling,parentElement:root}, add={...r.sibling,parentElement:block,textContent:'Добавить'}, item={...r.sibling,parentElement:block};
 add.classList={...add.classList,contains:x=>x==='extensions__block-add'};
 item.classList={...item.classList,contains:()=>false};
 item.cinemaExtension={data:{name:'Example plugin',status:1,author:'Author'},params:{type:'installs'}};
 root.querySelectorAll=s=>s==='.extensions__block'?[block]:[];
 block.querySelectorAll=s=>s==='.selector'?[add,item]:[];
 block.querySelector=s=>s==='.extensions__block-title'?{textContent:'Установленные'}:null;
 r.Lampa.Extensions={render:()=>root};
 r.Lampa.Utils={trigger:(el,event)=>{if(event==='hover:enter')r.clicked=el;}};
 const view=r.api.snapshot();
 assert.equal(view.route,'extensions');assert.equal(view.rows.length,1);
 assert.equal(view.rows[0].actions[0].kind,'extension_add');
 assert.equal(view.rows[0].actions[1].title,'Example plugin');
 assert.equal(view.rows[0].actions[1].selected,true);
 assert.equal(r.api.activate(view.rows[0].actions[1].id),true);
 assert.equal(r.clicked,item);
});
test('extensions view exposes local content during remote store loading',()=>{
 const r=runtime({controller:'extensions'});
 r.root.getAttribute=n=>n==='data-cinema-loading'?'true':null;
 r.Lampa.Extensions={render:()=>r.root};
 const view=r.api.snapshot();
 assert.equal(view.route,'extensions');assert.equal(view.loading,true);
 assert.equal(r.body.classList.contains('cinema-scoped'),false);
});

test('catalogue starts in its own loading route rather than a generic pending screen',()=>{
 const r=runtime({component:'main'});
 r.root.classList.add('activity--load');
 const view=r.api.snapshot();
 assert.equal(view.route,'home');assert.equal(view.loading,true);
});
test('artwork bridge refuses non-TMDB URLs and disabled proxy',()=>{
 const r=runtime();
 r.Lampa.Storage={field:()=>false};
 assert.equal(r.api.artStart('https://127.0.0.1/x.jpg'),null);
 assert.equal(r.api.artStart('https://image.tmdb.org/t/p/w342/test.jpg'),null);
});
