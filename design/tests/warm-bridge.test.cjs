const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync('index/android-offline/cinema-native.js','utf8');
function runtime({component='custom_plugin',controller='content',ready=true,hasRoot=true,style=()=>({display:'block',visibility:'visible'})}={}){
 function el(parent=null){const classes=new Set();return {nodeType:1,isConnected:true,parentElement:parent,children:[],tagName:'DIV',classList:{contains:x=>classes.has(x),toggle:(x,v)=>v?classes.add(x):classes.delete(x),add:x=>classes.add(x),remove:x=>classes.delete(x)},closest:()=>null,querySelector:()=>null,querySelectorAll:()=>[],getAttribute:()=>null,textContent:'',matches:()=>false};}
 const body=el(),root=el(body),sibling=el(body);body.children=[root,sibling];
 const current={component,title:'Plugin',activity:{render:()=>hasRoot?root:null}};
 const window={show_app:ready,appready:ready};
 const Lampa={Activity:{active:()=>current},Controller:{enabled:()=>({name:controller})},Player:{opened:()=>false},Lang:{translate:x=>x}};
 window.Lampa=Lampa;
 const document={body,querySelector:()=>null,querySelectorAll:()=>[]};
 const context={window,Lampa,document,navigator:{onLine:true},getComputedStyle:style};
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

test('unknown controller displays its own registered container and restores it on return',()=>{
 const r=runtime({component:'main',controller:'plugin_panel'});
 r.Lampa.Controller.cinemaRoot=()=>r.sibling;
 let view=r.api.snapshot();
 assert.equal(view.route,'surface');
 assert.equal(r.sibling.classList.contains('cinema-local-surface'),true);
 assert.equal(r.root.classList.contains('cinema-scope-hidden'),true);
 r.Lampa.Controller.enabled=()=>({name:'content'});
 view=r.api.snapshot();assert.equal(view.route,'home');
 assert.equal(r.root.classList.contains('cinema-scope-hidden'),false);
});
test('invalid HTML lease cannot expose the entire document',()=>{
 const r=runtime({component:'main'});
 r.api.requestHtml(r.body);
 assert.equal(r.api.snapshot().route,'home');
});
test('explicit HTML lease is released without replacing the underlying screen',()=>{
 const r=runtime({component:'main'});
 const release=r.api.requestHtml(r.sibling);
 assert.equal(r.api.snapshot().route,'surface');
 assert.equal(r.sibling.classList.contains('cinema-local-surface'),true);
 release();assert.equal(r.api.snapshot().route,'home');
});
test('third party store has distinct metadata even while the catalog is loading',()=>{
 const r=runtime({controller:'extensions'});
 r.root.getAttribute=n=>({'data-cinema-loading':'true','data-cinema-store':'true','data-cinema-title':'My store'})[n]||null;
 r.Lampa.Extensions={render:()=>r.root};
 const view=r.api.snapshot();assert.equal(view.route,'extensions');assert.equal(view.customStore,true);assert.equal(view.title,'My store');assert.equal(view.loading,true);
});
test('plugin header widget opens only its original subtree and closes back to home',()=>{
 const r=runtime({component:'main'});
 r.sibling.textContent='Radio';
 r.sibling.querySelector=s=>s.includes('__button')?{nodeType:1}:null;
 r.document.querySelectorAll=s=>s.startsWith('.head__actions')?[r.sibling]:[];
 const view=r.api.snapshot();assert.equal(view.headerActions.length,1);assert.equal(view.headerActions[0].kind,'plugin_widget');
 assert.equal(r.api.activate(view.headerActions[0].id),true);
 const widget=r.api.snapshot();assert.equal(widget.route,'surface');assert.equal(widget.widget,true);
 assert.equal(r.root.classList.contains('cinema-scope-hidden'),true);
 assert.equal(r.api.command('back',''),true);
 assert.equal(r.api.snapshot().route,'home');
});
test('unknown catalog with canonical media data uses the native catalogue',()=>{
 const r=runtime();
 const film={...r.sibling,card_data:{id:7,title:'Movie',poster_path:'/test.jpg'},textContent:'Movie'};
 r.root.querySelectorAll=s=>s==='.selector'||s==='.card.selector,.full-person,.full-episode'?[film]:[];
 const view=r.api.snapshot();assert.equal(view.route,'catalog');assert.equal(view.rows[0].cards[0].title,'Movie');
});
test('unknown catalogue with external artwork is not silently flattened',()=>{
 const r=runtime();
 const film={...r.sibling,card_data:{id:7,title:'Movie',poster:'https://example.org/movie.jpg'},textContent:'Movie'};
 r.root.querySelectorAll=s=>s==='.selector'||s==='.card.selector,.full-person,.full-episode'?[film]:[];
 assert.equal(r.api.snapshot().route,'surface');
});

test('canonical TMDB poster paths survive a duplicate slash and a proxy prefix',()=>{
 const r=runtime({component:'main'});
 const film={...r.sibling,card_data:{id:7,title:'Movie',poster_path:'https://proxy.example/https://image.tmdb.org/t/p/w500//test.jpg'},textContent:'Movie'};
 r.root.querySelectorAll=s=>s==='.card.selector,.full-person,.full-episode'?[film]:[];
 const view=r.api.snapshot();assert.equal(view.rows[0].cards[0].poster,'https://image.tmdb.org/t/p/w342/test.jpg');
});

test('16 catalogue rails survive inherited legacy viewport visibility',()=>{
 const r=runtime({component:'main',style:e=>({display:'block',visibility:e.offscreen?'hidden':'visible'})});
 const lines=Array.from({length:16},(_,i)=>{const line={...r.sibling,parentElement:r.root,offscreen:i>=5};const card={...r.sibling,parentElement:line,offscreen:i>=5,card_data:{id:i+1,title:'Film '+i,poster_path:'/test.jpg'}};line.querySelectorAll=s=>s==='.card.selector,.full-person,.full-episode'?[card]:[];return line});
 r.root.querySelectorAll=s=>s==='.items-line'?lines:[];
 let clicked=false;r.Lampa.Utils={trigger:(el,event)=>{if(event==='hover:enter')clicked=true}};
 const view=r.api.snapshot();assert.equal(view.rows.length,16);assert.equal(view.rows[15].cards[0].title,'Film 15');assert.equal(r.api.activate(view.rows[15].cards[0].id),true);assert.equal(clicked,true);
});
test('explicitly hidden catalogue rows remain excluded',()=>{
 const r=runtime({component:'main'});const line={...r.sibling,closest:()=>({}),querySelectorAll:()=>[]};r.root.querySelectorAll=s=>s==='.items-line'?[line]:[];assert.equal(r.api.snapshot().rows.length,0);
});

test('CUB mirror poster and remote plugin poster have separate restricted routes',()=>{
 const r=runtime({component:'main'});
 const films=[{...r.sibling,card_data:{id:7,title:'CUB',poster:'https://cub.best/img/poster.jpg'}},{...r.sibling,card_data:{id:8,title:'Other',poster:'https://example.org/poster.jpg'}}];
 r.root.querySelectorAll=s=>s==='.card.selector,.full-person,.full-episode'?films:[];
 const view=r.api.snapshot();assert.equal(view.rows[0].cards[0].poster,'https://cub.best/img/poster.jpg');assert.equal(/^webart:[0-9]+$/.test(view.rows[0].cards[1].poster),true);
});

test('local address cannot be projected as remote artwork',()=>{
 const r=runtime({component:'main'});
 const film={...r.sibling,card_data:{id:7,title:'Local',poster:'https://127.0.0.1/poster.jpg'}};
 r.root.querySelectorAll=s=>s==='.card.selector,.full-person,.full-episode'?[film]:[];
 assert.equal(r.api.snapshot().rows[0].cards[0].poster,'');
});
test('native refresh keeps the existing activity instead of reloading WebView',()=>{
 const r=runtime({component:'main'});let calls=0;r.current.activity.refresh=()=>calls++;
 assert.equal(r.api.command('refresh',''),true);assert.equal(calls,1);
});

test('SURS sorted category exposes original sorting controls and native pagination',()=>{
 const r=runtime({component:'surs_sorted'});
 const button={...r.sibling,textContent:'Новые'};
 r.root.querySelectorAll=s=>s==='.selector:not(.card):not(.items-line__more):not(.more)'?[button]:[];
 r.current.activity.component={cinemaPage:()=>({more:true,loading:false})};
 const view=r.api.snapshot();assert.equal(view.route,'catalog');assert.equal(view.actions[0].title,'Новые');assert.equal(view.canLoadMore,true);
});
test('SURS custom logo uses the original image and landscape shape',()=>{
 const r=runtime({component:'main'});
 const film={...r.sibling,card_data:{source:'custom',title:'Studio'},querySelector:s=>s.includes('.surs-tile__icon img')?{getAttribute:n=>n==='src'?'https://image.tmdb.org/t/p/w300/logo.png':null}:null};
 film.classList.add('surs-tile');r.root.querySelectorAll=s=>s==='.card.selector,.full-person,.full-episode'?[film]:[];
 const view=r.api.snapshot();assert.equal(view.rows[0].cards[0].shape,'logo');assert.equal(view.rows[0].cards[0].poster,'https://image.tmdb.org/t/p/w300/logo.png');
});

test('plugin settings action uses its original image rather than a generic gear',()=>{
 const r=runtime({component:'main'});
 const button={...r.sibling,textContent:'Studio',querySelector:s=>s.includes('.settings-folder__icon img')?{getAttribute:n=>n==='src'?'https://image.tmdb.org/t/p/w300/studio.png':null}:null};
 r.root.querySelectorAll=s=>s==='.selector:not(.card):not(.items-line__more):not(.more)'?[button]:[];
 assert.equal(r.api.snapshot().actions[0].icon,'https://image.tmdb.org/t/p/w300/studio.png');
});

test('settings entries hidden only by viewport visibility remain accessible',()=>{
 const r=runtime({controller:'settings',style:e=>({display:'block',visibility:e.offscreen?'hidden':'visible'})});
 const el={...r.sibling,parentElement:r.root,offscreen:true,textContent:'More settings',matches:s=>s.includes('.settings-folder'),getAttribute:n=>n==='data-component'?'interface':null};
 r.document.querySelector=s=>s==='.settings__body'?r.root:null;
 r.root.querySelectorAll=s=>s==='.selector'||s.includes('.settings-folder.selector')?[el]:[];
 let clicked=false;r.Lampa.Utils={trigger:(e,n)=>{if(e===el&&n==='hover:enter')clicked=true}};
 const v=r.api.snapshot();assert.equal(v.route,'settings');assert.equal(v.actions.length,1);assert.equal(r.api.activate(v.actions[0].id),true);assert.equal(clicked,true);
});
test('sidebar close uses the original menu rather than popping the activity',()=>{
 const r=runtime({controller:'menu'});let closed=0;r.Lampa.Menu={close:()=>closed++};
 assert.equal(r.api.command('menuclose',''),true);assert.equal(closed,1);
});


test('native preferences reflect live Lampa storage values',()=>{
 const r=runtime({component:'main'});const values={animation:true,advanced_animation:false,interface_size:'bigger',card_interfice_poster:true,card_interfice_cover:false,card_interfice_reactions:true,poster_size:'w500'};
 r.Lampa.Storage={field:name=>values[name]};
 const film={...r.sibling,card_data:{id:7,title:'Movie',poster_path:'/test.jpg'}};
 r.root.querySelectorAll=s=>s==='.card.selector,.full-person,.full-episode'?[film]:[];
 let frame=r.api.snapshot();assert.equal(frame.ui.animation,true);assert.equal(frame.ui.cover,false);assert.equal(frame.ui.size,'bigger');assert.equal(frame.rows[0].cards[0].poster,'https://image.tmdb.org/t/p/w500/test.jpg');
 values.animation=false;values.poster_size='w200';frame=r.api.snapshot();assert.equal(frame.ui.animation,false);assert.equal(frame.rows[0].cards[0].poster,'https://image.tmdb.org/t/p/w200/test.jpg');
});


test('built-in settings icons are local and toggle state is read from the canonical storage',()=>{
 const r=runtime({controller:'settings_component'});let value=false;
 const attrs={'data-name':'animation','data-type':'toggle'};
 const row={...r.sibling,parentElement:r.root,textContent:'Animations',matches:s=>s.includes('.settings-param'),getAttribute:n=>attrs[n]||null};
 r.document.querySelector=s=>s==='.settings__body'?r.root:null;
 r.root.querySelectorAll=s=>s==='.selector'||s.includes('.settings-folder.selector')?[row]:[];
 r.Lampa.Params={values:{animation:{true:'On',false:'Off'}}};r.Lampa.Storage={field:()=>value};
 r.Lampa.Utils={trigger:(el,event)=>{if(el===row&&event==='hover:enter')value=!value}};
 let frame=r.api.snapshot();assert.equal(frame.actions[0].kind,'switch');assert.equal(frame.actions[0].selected,false);assert.equal(frame.actions[0].value,'Off');
 assert.equal(r.api.activate(frame.actions[0].id),true);frame=r.api.snapshot();assert.equal(frame.actions[0].selected,true);assert.equal(frame.actions[0].value,'On');
 row.getAttribute=n=>({'data-cin-builtin':'true','data-component':'interface'})[n]||null;row.matches=s=>s.includes('.settings-folder');
 frame=r.api.snapshot();assert.equal(frame.actions[0].glyph,'display');assert.equal(frame.actions[0].icon,'');
});


test('look-ahead is limited to the main catalogue and valid row targets',()=>{
 const r=runtime({component:'main'});const calls=[];r.current.activity.component={cinemaPage:(...args)=>{calls.push(args);return true}};
 assert.equal(r.api.command('nextpage','8'),true);assert.equal(calls[0][1],8);
 assert.equal(r.api.command('nextpage','401'),false);assert.equal(r.api.command('nextpage','1e2'),false);r.current.component='category';assert.equal(r.api.command('nextpage','8'),false);assert.equal(r.api.command('nextpage',''),true);assert.equal(calls.length,2);
});


test('online model uses data only, scoped revision checked actions, no stream URLs',()=>{
 const r=runtime({component:'capsuleamedia'});let revision=1,clicks=[];
 r.current.activity.component={cinemaOnlineSnapshot:()=>({version:1,revision,title:'Series',mode:'series',seasons:[{key:'s:1',title:'Season 1'}],entries:[{key:'ep:1',title:'Episode',art:'/still.jpg',url:'https://secret.test/token',progress:30},{key:'ep:2',title:'Future',disabled:true}]}),cinemaOnlineAction:(...args)=>{clicks.push(args);return true}};
 let view=r.api.snapshot();assert.equal(view.route,'online');assert.equal(view.onlineEntries.length,2);assert.equal(view.onlineEntries[0].progress,30);assert.equal(JSON.stringify(view).includes('secret.test'),false);assert.equal(r.api.activate(view.onlineEntries[1].id),false);revision++;assert.equal(r.api.activate(view.onlineEntries[0].id),false);view=r.api.snapshot();assert.equal(r.api.activate(view.onlineEntries[0].id),true);assert.deepEqual(clicks,[['ep:1',2,false]]);view=r.api.snapshot();r.current.component='main';assert.equal(r.api.activate(view.onlineEntries[0].id),false);
});


test('film cancel is scoped to its original activity',()=>{const r=runtime({component:'full'});let canceled=0;r.window.__capsuleCinemaFilmState={activity:r.current,progress:30,cancel:()=>canceled++};assert.equal(r.api.command('cancel_online',''),true);r.current.component='main';assert.equal(r.api.command('cancel_online',''),false);assert.equal(canceled,1);});


test('explicit native player close cannot navigate out of the activity while playing',()=>{const r=runtime({component:'full',controller:'content'});let closed=0,backs=0;r.Lampa.Player={opened:()=>true,close:()=>closed++};r.Lampa.Controller.back=()=>backs++;assert.equal(r.api.command('close_player',''),true);assert.equal(r.api.command('back',''),true);assert.equal(closed,2);assert.equal(backs,0);r.Lampa.Player.opened=()=>false;assert.equal(r.api.command('close_player',''),false);});


test('offline playback exposes the video surface outside the activity anchor and restores scope',()=>{const r=runtime({component:'capsuleoffline'});const v={...r.sibling,querySelector:s=>s==='video.cso-op-video'?{}:null};r.body.children=[r.root,v];r.document.querySelectorAll=s=>s==='.cso-op'?[v]:[];assert.equal(r.api.snapshot().route,'offline_player');assert.equal(v.classList.contains('cinema-local-surface'),true);assert.equal(r.root.classList.contains('cinema-scope-hidden'),true);r.current.component='main';assert.equal(r.api.snapshot().route,'home');assert.equal(v.classList.contains('cinema-local-surface'),false);assert.equal(r.root.classList.contains('cinema-scope-hidden'),false);});


test('offline native model keeps scoped playback and queue actions without exporting file URLs',()=>{const r=runtime({component:'capsuleoffline'});const v={...r.sibling,querySelector:s=>s==='video.cso-op-video'?{}:null};r.body.children=[r.root,v];r.document.querySelectorAll=s=>s==='.cso-op'?[v]:[];let revision=3,calls=[];const id='a'.repeat(32);r.current.activity.component={cinemaOfflineSnapshot:()=>({version:1,revision,title:'Local movie',position:12,duration:90,paused:false,next:true,settings:[{key:'speed',title:'Speed',value:'1×'}],episodes:[{key:'episode:'+id,title:'Episode 1',url:'blob:private'}]}),cinemaOfflineCommand:(...args)=>{calls.push(args);return true;}};let frame=r.api.snapshot();assert.equal(frame.route,'offline_player');assert.equal(frame.onlineMode,'offline-native');assert.equal(frame.position,12);assert.equal(frame.offlineNext,true);assert.equal(JSON.stringify(frame).includes('blob:private'),false);assert.equal(r.body.classList.contains('cinema-offline-native'),true);assert.equal(r.api.command('playpause',''),true);assert.deepEqual(calls[0],['playpause','',3]);revision++;assert.equal(r.api.activate(frame.extraActions[0].id),false);frame=r.api.snapshot();assert.equal(r.api.activate(frame.extraActions[0].id),true);assert.deepEqual(calls[1],['episode',id,4]);r.current.component='main';assert.equal(r.api.command('offline_next',''),false);r.api.snapshot();assert.equal(r.body.classList.contains('cinema-offline-native'),false);});


test('native commands validate live route, scope and offline revision before dispatch',()=>{const r=runtime({component:'main'});let frame=r.api.snapshot();assert.equal(r.api.matchesScope(frame.route,frame.scope,0),true);assert.equal(r.api.matchesScope(frame.route,frame.scope,1),false);r.current.component='full';assert.equal(r.api.matchesScope(frame.route,frame.scope,0),false);});

test('Gemini play rejects unknown, malformed and stale catalogue action tokens',()=>{
 const r=runtime({component:'main'});
 r.api.snapshot();
 for(const value of ['https://example.org/video.mp4','0','99999999999999','1e3','-1'])assert.equal(r.api.command('card_play',value),false);
 r.current.component='full';r.api.snapshot();
 assert.equal(r.api.command('card_play','123'),false);
});
test('built-in services never use the external plugins entry point',()=>{
 const r=runtime({component:'main'});
 r.window.capsule_builtin_only=true;
 assert.equal(r.api.command('plugins',''),false);
 // No settings root exists in this fixture: do not create a dummy service screen.
 assert.equal(r.api.command('services',''),false);
});
test('Gemini UI routes and bounded bridge recovery remain installed',()=>{
 const base='native-android/app/src/main/java/';
 const host=fs.readFileSync(base+'com/vanimusic/lampa/offline/CinemaActivity.kt','utf8');
 const catalogue=fs.readFileSync(base+'com/vanimusic/lampa/offline/CinemaCatalogue.kt','utf8');
 const shell=fs.readFileSync(base+'com/vanimusic/lampa/offline/CinemaShell.kt','utf8');
 const player=fs.readFileSync(base+'com/example/ui/screens/PlayerScreen.kt','utf8');
 const chrome=fs.readFileSync(base+'com/vanimusic/lampa/offline/CinemaPlayback.kt','utf8');
 assert.ok(catalogue.includes('com.example.ui.screens.HomeScreen('));
 assert.ok(catalogue.includes('com.example.ui.screens.CollectionScreen('));
 assert.ok(shell.includes('GeminiServices(s,wide,act)'));
 assert.ok(chrome.includes('com.example.ui.screens.PlayerScreen('));
 assert.doesNotMatch(player,/AndroidView\s*\(|VideoView\s*\(/);
 assert.match(player,/onValueChangeFinished\s*=\s*\{[^\n]*onSeekTo/);
 assert.ok(host.includes('delay(12000L)'));
 assert.ok(host.includes('bridgeBlocked=true'));
 assert.ok(host.includes('if(ticket!=bridgeTicket||bridgeBlocked)return false'));
 assert.ok(host.includes('artworkBridgePermits=Semaphore(2)'));
});

test('play intent waits for selected detail metadata and invokes its own approved action exactly once',()=>{
 const r=runtime({component:'main'});
 const data={id:7,title:'Movie',original_title:'Movie'};
 const film={...r.sibling,card_data:data,parentElement:r.root};
 const detailRoot={...r.sibling,parentElement:r.body,querySelectorAll:()=>[]};
 const play={...r.sibling,parentElement:detailRoot};
 const next={component:'full',title:'Movie',activity:{render:()=>detailRoot}};
 let current=r.current,plays=0,buttonReady=false;
 detailRoot.querySelector=selector=>buttonReady&&selector.includes('[data-capsule-online="1"]')?play:null;
 r.Lampa.Activity.active=()=>current;
 r.root.querySelectorAll=selector=>selector==='.card.selector,.full-person,.full-episode'?[film]:[];
 r.Lampa.Utils={trigger:(el,event)=>{
  if(event!=='hover:enter')return;
  if(el===film)current=next;
  if(el===play)plays++;
 }};
 const frame=r.api.snapshot();
 assert.equal(r.api.command('card_play',frame.rows[0].cards[0].id),true);
 r.api.readFrame(true);
 assert.equal(plays,0);
 next.card=data;buttonReady=true;
 r.api.readFrame(true);
 r.api.readFrame(true);
 assert.equal(plays,1);
});
test('catalogue scope validation avoids rebuilding all projected rows before an action',()=>{
 const r=runtime({component:'main'});
 let scans=0;
 r.root.querySelectorAll=()=>{scans++;return []};
 const frame=r.api.snapshot(),before=scans;
 assert.equal(r.api.matchesScope(frame.route,frame.scope,0),true);
 assert.equal(scans,before);
 r.current.component='full';
 assert.equal(r.api.matchesScope(frame.route,frame.scope,0),false);
});
test('horizontal catalogue geometry is stable and internal playback does not need external bridge',()=>{
 const root='native-android/app/src/main/java/';
 const rail=fs.readFileSync(root+'com/example/ui/components/AdaptiveNavigationChrome.kt','utf8');
 const chrome=fs.readFileSync(root+'com/vanimusic/lampa/offline/CinemaNavigation.kt','utf8');
 const adapter=fs.readFileSync(root+'com/vanimusic/lampa/offline/GeminiUi.kt','utf8');
 const player=fs.readFileSync('src/interaction/player.js','utf8');
 assert.doesNotMatch(rail,/\.width\(if\s*\(railFocused/);
 assert.ok(chrome.includes('val swipe=Modifier'));
 assert.ok(adapter.includes('isSpecial={item->'));
 assert.ok(player.includes("const cinema = !!window.CinemaNative && need!=='iptv'"));
});
