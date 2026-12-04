/* GPL-2.0-only. Read-only semantic projection; no privileged native JS interface. */
(function(){
'use strict';
if(window.CinemaNative)return;
var ids=new WeakMap(), seq=0, targets=new Map(), activeContext=null, htmlRequests=new Map(), leaseSeq=0;
var catalog=['main','category','category_full','favorite','bookmarks','feed','watch_history','recomend','recommendations','relise','person','company','myperson','subscribes','timetable'];
var normal=['content','items_line','head','full_start','full_descr'];
function q(root,s){return root&&root.querySelector(s);}
function all(root,s){return root?Array.from(root.querySelectorAll(s)):[];}
function text(el,limit){return el?String(el.textContent||'').trim().replace(/\s+/g,' ').slice(0,limit||500):'';}
function label(el,s,limit){return text(q(el,s),limit);}
function available(el){
 if(!el||!el.isConnected||el.closest('.hide,[hidden],[aria-hidden="true"]'))return false;
 for(var n=el;n&&n!==document.body;n=n.parentElement){var s=getComputedStyle(n);if(s.display==='none'||s.visibility==='hidden')return false;}
 return true;
}
function key(el){if(!ids.has(el))ids.set(el,String(++seq));return ids.get(el);}
function state(){
 try{var a=Lampa.Activity.active();var ctl=Lampa.Controller.enabled().name||'';return {a:a,ctl:ctl,root:a&&a.activity&&a.activity.render(true)};}catch(e){return {ctl:'',root:null};}
}
function remember(el,context,kind){
 var id=key(el);targets.set(id,{el:el,a:context.a,ctl:context.ctl,kind:kind||'enter'});return id;
}
function picture(path,wide){
 return typeof path==='string'&&/^\/[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)$/i.test(path)?'https://image.tmdb.org/t/p/'+(wide?'w780':'w342')+path:'';
}
function action(el,c){
 var title=label(el,'.settings-folder__name,.settings-param__name,.menu__text,.search-source__tab,span,.tooltip')||text(el,300)||el.getAttribute('aria-label')||el.getAttribute('title')||'';
 if(!title){
  if(el.classList.contains('button--options'))title='Ещё';
  else if(el.classList.contains('open--search'))title='Поиск';
  else if(el.classList.contains('open--settings'))title='Настройки';
 }
 if(!title)return null;
 return {id:remember(el,c),title:title.slice(0,300),value:label(el,'.settings-param__value,.search-source__count',300),description:label(el,'.settings-param__descr,.settings-param__description',400),kind:el.getAttribute('data-type')||el.getAttribute('data-component')||el.getAttribute('data-action')||'',selected:el.classList.contains('active')};
}
function card(el,c){
 var d=el.card_data||{}, title=label(el,'.card__title',400)||String(d.title||d.name||'').slice(0,400);
 if(!title)return null;
 return {id:remember(el,c),title:title,meta:label(el,'.card__age',80)||String(d.release_date||d.first_air_date||'').slice(0,4),poster:picture(d.poster_path,false),backdrop:picture(d.backdrop_path,true),description:typeof d.overview==='string'?d.overview.slice(0,1200):'',rating:Number.isFinite(Number(d.vote_average))&&Number(d.vote_average)>0?Number(d.vote_average).toFixed(1):''};
}
function actions(root,selector,c){return all(root,selector).filter(available).map(function(e){return action(e,c);}).filter(Boolean).slice(0,180);}
function rows(root,c){
 var used=new Set(), result=[];
 all(root,'.items-line').filter(available).slice(0,35).forEach(function(line){
  var tiles=all(line,'.card.selector').filter(available).slice(0,80).map(function(e){used.add(e);return card(e,c);}).filter(Boolean);
  var more=actions(line,'.items-line__more.selector,.more.selector',c);
  if(tiles.length||more.length)result.push({id:key(line),title:label(line,'.items-line__title',250),cards:tiles,actions:more});
 });
 var rest=all(root,'.card.selector').filter(function(e){return available(e)&&!used.has(e);}).slice(0,180).map(function(e){return card(e,c);}).filter(Boolean);
 if(rest.length)result.push({id:key(root),title:'',cards:rest,actions:[]});
 return result;
}
// Plugins may request an original HTML surface for their current activity.
function requestHtml(){
 var c=state(), id=++leaseSeq;
 htmlRequests.set(id,{a:c.a,ctl:c.ctl});
 return function(){htmlRequests.delete(id);};
}
function needsHtml(c){
 for(var entry of htmlRequests){if(entry[1].a!==c.a||entry[1].ctl!==c.ctl)htmlRequests.delete(entry[0]);}
 return htmlRequests.size>0;
}
function playerVideo(c){
 try{
  if(!Lampa.Player.opened()||['player','player_panel'].indexOf(c.ctl)<0)return null;
  var el=q(document,'.player');
  if(!el||el.matches('.iptv,.tv,.youtube,.player--loading')||q(el,'.player-info__error:not(.hide)'))return null;
  var v=Lampa.PlayerVideo.video();
  return v instanceof HTMLVideoElement&&Number.isFinite(v.duration)&&v.duration>0&&v.readyState>=1?v:null;
 }catch(e){return null;}
}
function chrome(show){
 document.body.classList.toggle('cinema-native-player',!!show&&!!playerVideo(state()));
}
function snapshot(){
 targets.clear();var c=state();activeContext=c;
 var result={ready:!!window.show_app,route:'web',title:'Lampa',rows:[],actions:[],description:'',poster:'',backdrop:'',meta:'',query:'',notice:''};
 if(!window.appready||!window.Lampa||!result.ready)return result;
 var root=c.root, a=c.a||{}, ctl=c.ctl;
 var video=playerVideo(c), custom=needsHtml(c);
 if(!video||custom)chrome(false);
 if(custom)return result;
 if(video){result.route='player';result.title=label(document,'.player-info__title',400)||label(document,'.player-info__name',400);result.position=Number.isFinite(video.currentTime)?Math.max(0,video.currentTime):0;result.duration=video.duration;result.paused=!!video.paused;return result;}
 if(document.body.classList.contains('player--viewing'))return result;
 if(navigator.onLine===false)return result;
 if(document.body.classList.contains('search--open')&&['search','search_history','search_sources','search_results','keyboard'].indexOf(ctl)>=0){
  root=q(document,'.main-search .search__body');
  if(!root)return result;
  result.route='search';result.title=Lampa.Lang.translate('search');result.rows=rows(q(root,'.search__results'),c);
  result.actions=actions(root,'.search-source.selector,.search__history .selector,.search__results .selector:not(.card):not(.items-line__more):not(.more)',c);
  result.notice=label(root,'.search-looking__text,.broadcast__text',300);
  return result;
 }
 if(ctl==='settings'||ctl==='settings_component'){
  root=q(document,'.settings__body');if(!root)return result;
  var selectors=all(root,'.selector').filter(available);
  // Custom widgets/inputs remain HTML. Do not discard unknown controls.
  if(selectors.some(function(e){return !e.matches('.settings-folder,.settings-param')||q(e,'input,textarea,select,canvas,video,iframe');}))return result;
  result.actions=actions(root,'.settings-folder.selector,.settings-param.selector',c);
  if(!result.actions.length)return result;
  result.route='settings';result.title=label(document,'.settings__title',200)||Lampa.Lang.translate('title_settings');return result;
 }
 if(ctl==='menu'||(ctl==='modal'&&q(document,'.menu-modal'))){
  root=q(document,ctl==='modal'?'.menu-modal .menu':'.menu');if(!root)return result;
  result.actions=actions(root,'.menu__item.selector',c);if(!result.actions.length)return result;
  result.route='menu';result.title=Lampa.Lang.translate('title_menu');return result;
 }
 if(!root||normal.indexOf(ctl)<0||document.body.classList.contains('menu--open')||document.body.classList.contains('settings--open')||document.body.classList.contains('search--open'))return result;
 result.title=String(a.title||'Lampa').slice(0,300);
 if(a.component==='full'){
  var h=q(root,'.full-start-new');if(!h)return result;
  var d=a.card||{};
  result.route='detail';result.title=label(h,'.full-start-new__title',400)||String(d.title||d.name||result.title);
  result.poster=picture(d.poster_path,false);result.backdrop=picture(d.backdrop_path,true);
  result.meta=label(h,'.full-start-new__details',300)||String(d.release_date||d.first_air_date||'').slice(0,4);
  result.description=label(root,'.full-descr__text',4000)||String(d.overview||'').slice(0,4000);
  result.actions=actions(root,'.selector:not(.card):not(.items-line__more):not(.more)',c);
  result.rows=rows(root,c);
  if(!result.actions.length)return Object.assign(result,{route:'web'});
  return result;
 }
 if(catalog.indexOf(a.component)>=0){
  result.rows=rows(root,c);
  result.actions=actions(root,'.selector:not(.card):not(.items-line__more):not(.more)',c);
  if(result.rows.length){
   result.route=a.component==='main'?'home':'catalog';
   // Existing V2 web featured card may duplicate the same original catalogue item.
   if(result.route==='home'&&result.rows.length>1&&q(root,'.cinema-feature-card')&&result.rows[0].cards.length===1)result.rows.shift();
  }
 }
 return result;
}
function activate(id,longPress){
 var t=targets.get(String(id)),c=state();
 if(!t||!activeContext||t.a!==c.a||t.ctl!==c.ctl||!available(t.el))return false;
 targets.clear();
 t.el.dispatchEvent(new Event(longPress?'hover:long':'hover:enter',{bubbles:false,cancelable:true}));
 return true;
}
function command(name,value){
 if(!window.appready||!window.Lampa)return false;
 var c=state();
 if(name==='query')return c.ctl&&typeof value==='string'&&Lampa.Search.setNativeQuery(value,true);
 if(name==='back'){Lampa.Controller.back();return true;}
 var v=playerVideo(c);
 if(v){
  if(name==='playpause'){Lampa.PlayerVideo.playpause();return true;}
  if(name==='skipback'){Lampa.PlayerVideo.rewind(false);return true;}
  if(name==='skipforward'){Lampa.PlayerVideo.rewind(true);return true;}
  if(name==='seek'){var pos=Number(value);if(!Number.isFinite(pos)||pos<0||pos>v.duration)return false;Lampa.PlayerVideo.to(pos);return true;}
  if(name==='playeroptions'){chrome(false);if(c.ctl==='player')Lampa.PlayerPanel.toggle();return true;}
 }
 if(normal.indexOf(c.ctl)<0)return false;
 if(name==='menu'){Lampa.Menu.toggle();return true;}
 if(name==='home'){
  Lampa.Activity.push({url:'',title:Lampa.Lang.translate('title_main')+' - '+Lampa.Storage.field('source').toUpperCase(),component:'main',source:Lampa.Storage.field('source')});return true;
 }
 if(name==='search'){Lampa.Search.open();return true;}
 if(name==='settings'){
  var el=q(document,'.head .open--settings');
  if(el){el.dispatchEvent(new Event('hover:enter',{bubbles:false,cancelable:true}));return true;}
 }
 return false;
}
window.CinemaNative=Object.freeze({version:1,snapshot:snapshot,activate:activate,command:command,requestHtml:requestHtml,chrome:chrome});
})();
