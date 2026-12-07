/* GPL-2.0-only. Read-only semantic projection; no privileged native JS interface. */
(function(){
'use strict';
if(window.CinemaNative)return;
var ids=new WeakMap(), seq=0, targets=new Map(), activeContext=null, htmlRequests=new Map(), leaseSeq=0, surfaceRoot=null, scoped=[];
var catalog=['main','surs_sorted','category','category_full','favorite','bookmarks','feed','watch_history','recomend','recommendations','relise','person','company','myperson','subscribes','timetable','episodes','mytorrents','torrents','discuss','facts','friend'];
var normal=['content','items_line','head','full_start','full_descr','full_person','full_episode'];
var lastSnapshot='',lastRead=0,lastContext=null,lastPage='',dirty=true,observer=null;
var svgCache=new WeakMap();
var artJobs=new Map(),artSequence=0,artUrls=new Map(),artIds=new Map(),artId=0;
var catalogVisibility=new WeakMap();
var playerControllers=['player','player_panel'];
var headerWidget=null;
var extensionControllers=['extensions','extensions_line'];
var searchControllers=['search','search_history','search_sources','search_results','keyboard','keybord','items_line','content'];
function inSearch(c){return document.body.classList.contains('search--open')&&searchControllers.indexOf(c.ctl)>=0;}
function nativeCard(el){return !!(el.card_data||el.cinema_card_data);}
function controllerRoot(){try{var root=node(Lampa.Controller.cinemaRoot&&Lampa.Controller.cinemaRoot());return root&&root!==document.body&&root!==document.documentElement&&available(root)?root:null;}catch(e){return null;}}
function interactive(root){return !!q(root,'input,textarea,select,canvas,video,audio,iframe,button,a[href],[contenteditable],[role=slider],[role=switch]');}
function standardChoice(el){return el.matches('.selectbox-item,.settings-param,.modal__button');}
function completeList(root,items){var selectors=all(root,'.selector').filter(available);return !!items.length&&items.length===selectors.length&&!interactive(root)&&selectors.every(function(el){return standardChoice(el)&&!q(el,'.selector');});}
function paging(c){var comp=c.a&&c.a.activity&&c.a.activity.component;return comp&&typeof comp.cinemaPage==='function'?comp:null;}
function q(root,s){return root&&root.querySelector(s);}
function all(root,s){return root?Array.from(root.querySelectorAll(s)):[];}
function text(el,limit){return el?String(el.textContent||'').trim().replace(/\s+/g,' ').slice(0,limit||500):'';}
function label(el,s,limit){return text(q(el,s),limit);}
function available(el){
 if(!el||!el.isConnected||el.closest('.hide,[hidden],[aria-hidden="true"]'))return false;
 for(var n=el;n&&n!==document.body;n=n.parentElement){var s=getComputedStyle(n);if(s.display==='none'||(s.visibility==='hidden'&&n.visibility!=='hidden'))return false;}
 return true;
}
// The legacy layer virtualizes by CSS visibility relative to its own scroll viewport.
// Compose has a different viewport; only explicit hidden/display-none content is excluded.
function catalogueAvailable(el){
 if(!el||!el.isConnected||el.closest('.hide,[hidden],[aria-hidden="true"]'))return false;
 function displayed(n){if(!n||n===document.body)return true;if(catalogVisibility.has(n))return catalogVisibility.get(n);var value=getComputedStyle(n).display!=='none'&&displayed(n.parentElement);catalogVisibility.set(n,value);return value;}
 return displayed(el);
}
function key(el){if(!ids.has(el))ids.set(el,String(++seq));return ids.get(el);}
function state(){
 try{var a=Lampa.Activity.active();var ctl=Lampa.Controller.enabled().name||'';return {a:a,ctl:ctl,root:node(a&&a.activity&&a.activity.render(true))};}catch(e){return {ctl:'',root:null,failed:true};}
}
function remember(el,context,kind){
 var id=key(el);targets.set(id,{el:el,a:context.a,ctl:context.ctl,kind:kind||(el.matches('button,a[href]')&&!el.classList.contains('selector')?'click':'enter')});return id;
}
function artworkToken(value){
 var id=artIds.get(value);if(id){artUrls.delete(id);artUrls.set(id,value);return 'webart:'+id;}
 id=String(++artId);artUrls.set(id,value);artIds.set(value,id);
 if(artUrls.size>5000){var old=artUrls.keys().next().value;artIds.delete(artUrls.get(old));artUrls.delete(old);}
 return 'webart:'+id;
}
function externalPicture(path){
 if(typeof path!=='string'||path.length>1600||/[\s\\#]/.test(path))return '';
 var m=path.match(/^https:\/\/([a-z0-9.-]+)(\/[^#]*)$/i);
 if(!m||!m[1].includes('.')||m[1].endsWith('.')||/^[0-9.]+$/.test(m[1])||/\.(?:local|localhost|internal|lan|home|test|invalid)$/i.test(m[1]))return '';
 // Native fetch is limited to exact built-in mirror domains and image paths.
 if(/^(?:cub\.best|cub\.black|durex\.monster|cubnotrip\.top|(?:img|image|images|cdn|tmdb)\.(?:cub\.best|cub\.black|durex\.monster|cubnotrip\.top))$/i.test(m[1])&&/^\/[A-Za-z0-9_./-]+\.(jpg|jpeg|png|webp)$/i.test(m[2])&&!m[2].includes('..'))return path;
 // Other image URLs remain within the existing WebView and its CORS policy.
 return artworkToken(path);
}
// Only inert SVG geometry is exported. No script, events, external references or foreignObject.
function svgPicture(svg){
 if(!svg||typeof svg.cloneNode!=='function'||!document.createElementNS)return '';
 var markup=svg.outerHTML||'',cached=svgCache.get(svg);
 if(cached&&cached.markup===markup&&artUrls.has(cached.token.slice(7)))return cached.token;
 try{
  var ns='http://www.w3.org/2000/svg',out=document.createElementNS(ns,'svg'),budget=160;
  var tags=new Set(['svg','g','path','rect','circle','ellipse','line','polyline','polygon','symbol','use']);
  var attrs=new Set(['d','x','y','x1','x2','y1','y2','cx','cy','r','rx','ry','width','height','viewBox','points','transform','fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','fill-rule','clip-rule','opacity','fill-opacity','stroke-opacity']);
  function append(source,parent,depth){
   if(!source||depth>8||--budget<0)return;
   var tag=source.localName;
   if(!tags.has(tag))return;
   if(tag==='use'){
    var href=source.getAttribute('href')||source.getAttribute('xlink:href');
    if(href&&/^#[A-Za-z0-9_-]+$/.test(href)&&document.getElementById){var ref=document.getElementById(href.slice(1));if(ref){if(!out.hasAttribute('viewBox')&&ref.getAttribute('viewBox'))out.setAttribute('viewBox',ref.getAttribute('viewBox'));Array.from(ref.children||[]).forEach(function(ch){append(ch,parent,depth+1);});}}return;
   }
   var dest=tag==='svg'&&depth===0?out:document.createElementNS(ns,tag==='symbol'?'g':tag);
   Array.from(source.attributes||[]).forEach(function(at){if(attrs.has(at.name)&&at.value.length<=10000&&!/url\s*\(|javascript:|[<>]/i.test(at.value))dest.setAttribute(at.name,at.value.replace(/currentColor/g,'#f4eee4'));});
   if(dest!==out)parent.appendChild(dest);
   Array.from(source.children||[]).forEach(function(ch){append(ch,dest,depth+1);});
  }
  append(svg,out,0);
  if(!out.children.length)return '';
  if(!out.hasAttribute('viewBox'))out.setAttribute('viewBox','0 0 24 24');
  out.setAttribute('xmlns',ns);out.setAttribute('width','128');out.setAttribute('height','128');out.setAttribute('color','#f4eee4');
  if(!out.hasAttribute('fill'))out.setAttribute('fill','#f4eee4');
  var data=new XMLSerializer().serializeToString(out);
  if(data.length>20000)return '';
  var token=artworkToken('data:image/svg+xml;charset=utf-8,'+encodeURIComponent(data));svgCache.set(svg,{markup:markup,token:token});return token;
 }catch(e){return '';}
}
function elementArt(el){
 if(!el)return '';
 var img=q(el,'.surs-tile__icon img,.card__svg-icon img,.settings-folder__icon img,.menu__ico img,.menu__icon img,.extensions__item-icon img,img');
 var src=img&&typeof img.getAttribute==='function'&&(img.getAttribute('src')||img.currentSrc);
 if(src){var p=picture(src,false);if(p)return p;}
 return svgPicture(q(el,'.surs-tile__icon svg,.settings-folder__icon svg,.menu__ico svg,.menu__icon svg,svg'));
}
function picture(path,wide){
 if(typeof path!=='string')return '';
 // Resolve only the canonical TMDB portion of an existing proxy URL; native fetch remains restricted.
 var wrapped=path.match(/(?:^|\/)(https:\/\/image\.tmdb\.org\/t\/p\/(?:original|w\d+)\/+[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp))$/i);
 if(wrapped)path=wrapped[1];
 var absolute=path.match(/^https:\/\/image\.tmdb\.org\/t\/p\/(?:original|w\d+)\/+([A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp))$/i);
 if(absolute&&/\/w300\//.test(path))return 'https://image.tmdb.org/t/p/w300/'+absolute[1];
 if(absolute)path='/'+absolute[1];
 if(/^\/+[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)$/i.test(path))path='/'+path.replace(/^\/+/, '');
 var size='w342';try{var preferred=String(Lampa.Storage.field('poster_size'));if(['w200','w300','w500'].includes(preferred))size=preferred;}catch(e){}
 return /^\/[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)$/i.test(path)?'https://image.tmdb.org/t/p/'+(wide?'w780':size)+path:externalPicture(path);
}
function artStart(canonical){
 var match=typeof canonical==='string'&&canonical.match(/^https:\/\/image\.tmdb\.org\/t\/p\/(w200|w300|w342|w500|w780)(\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp))$/i);
 if(artJobs.size>=8)return null;
 var url;
 if(typeof canonical==='string'&&/^webart:[0-9]{1,14}$/.test(canonical))url=artUrls.get(canonical.slice(7));
 else if(match){try{if(!['true','1'].includes(String(Lampa.Storage.field('proxy_tmdb'))))return null;url=Lampa.Api.img(match[2],match[1]);}catch(e){return null;}}
 if(!url||url===canonical||!(/^(https:\/\/|data:image\/svg\+xml;charset=utf-8,)/i.test(url)))return null;
 var id=String(++artSequence),job={data:null,done:false},img=new Image();
 artJobs.set(id,job);
 var cleanup=function(){img.onload=null;img.onerror=null;clearTimeout(timer);};
 var fail=function(){cleanup();job.done=true;};
 var timer=setTimeout(fail,6500);
 setTimeout(function(){artJobs.delete(id);},15000);
 if(/^https:\/\//i.test(url))img.crossOrigin='anonymous';
 img.onload=function(){try{
  var w=img.naturalWidth,h=img.naturalHeight;
  if(!w||!h||w>8192||h>8192)return fail();
  var ratio=Math.min(1,1200/Math.max(w,h)),canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(w*ratio));canvas.height=Math.max(1,Math.round(h*ratio));
  canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);
  var encoded=canvas.toDataURL(/^webart:/.test(canonical)?'image/png':'image/jpeg',.86).split(',')[1];
  if(encoded&&encoded.length<1800000)job.data=encoded;
 }catch(e){}finally{cleanup();job.done=true;}};
 img.onerror=fail;img.src=url;
 return id;
}
function artRead(id){
 var job=artJobs.get(String(id));if(!job)return {done:true,data:null};
 if(!job.done)return {done:false};
 artJobs.delete(String(id));return {done:true,data:job.data};
}
// Built-in symbols are drawn locally in Compose, independently of poster I/O.
var settingsGlyphs={account:'account',interface:'display',player:'player',parser:'parser',server:'server',tmdb:'database',plugins:'plugin',parental_control:'shield',more:'settings',content_rows:'channels'};
var menuGlyphs={main:'home',feed:'feed',movie:'movie',cartoon:'cartoon',tv:'channels',catalog:'collection',filter:'parser',relise:'calendar',anime:'cartoon',history:'history',favorite:'bookmark',bookmarks:'bookmark',timetable:'calendar',mytorrents:'download',settings:'settings',about:'info',console:'terminal',edit:'sort',search:'search'};
function action(el,c){
 var title=el.getAttribute('data-cinema-title')||label(el,'.settings-folder__name,.settings-param__name,.menu__text,.search-source__tab,.selectbox-item__title,span,.tooltip')||text(el,300)||el.getAttribute('aria-label')||el.getAttribute('title')||'';
 if(!title){
  if(el.classList.contains('button--options'))title='Ещё';
  else if(el.classList.contains('open--search'))title='Поиск';
  else if(el.classList.contains('open--settings'))title='Настройки';
 }
 if(el.matches('.full-review'))title=label(el,'.full-review__text',300)||'Комментарий';
 if(el.matches('.full-review-add'))title='Написать комментарий';
 if(!title){
  var use=q(el,'svg use'), href=use&&(use.getAttribute('href')||use.getAttribute('xlink:href'));
  if(href&&href.indexOf('#sprite-')===0) title=href.slice(8).replace(/[-_]/g,' ');
 }
 if(!title){
  var cls=String(el.className||'');
  if(/button--play/.test(cls))title='Смотреть';
  else if(/view--torrent/.test(cls))title='Торренты';
  else if(/view--trailer/.test(cls))title='Трейлер';
  else if(/button--book/.test(cls))title='Избранное';
  else if(/button--reaction/.test(cls))title='Реакции';
  else if(/button--subscribe/.test(cls))title='Подписаться';
  else if(q(el,'svg,img'))title=el.getAttribute('data-cinema-title')||'Действие расширения';
  else return null;
 }
 var kind=el.getAttribute('data-type')||el.getAttribute('data-component')||el.getAttribute('data-action')||'';
 var settingName=el.getAttribute('data-name')||'', toggle=null;
 var settingRow=el.matches('.settings-param,.settings-folder'), menuRow=el.matches('.menu__item');
 var nativeGlyph='';
 if(settingRow&&Object.prototype.hasOwnProperty.call(settingsGlyphs,kind))nativeGlyph=settingsGlyphs[kind];
 if(settingRow&&!nativeGlyph&&el.matches('.settings-folder'))nativeGlyph=/capsule/i.test(kind)?'movie':'plugin';
 if(menuRow&&Object.prototype.hasOwnProperty.call(menuGlyphs,kind))nativeGlyph=menuGlyphs[kind];
 var value=label(el,'.settings-param__value,.search-source__count',300);
 if(settingName&&(kind==='toggle'||kind==='select')){
  try{var options=Lampa.Params.values[settingName],current=String(Lampa.Storage.field(settingName));
   if(options&&Object.prototype.hasOwnProperty.call(options,current))value=Lampa.Lang.translate(options[current]);
   if(kind==='toggle'&&options&&Object.keys(options).sort().join(',')==='false,true'){toggle=current==='true';kind='switch';}
  }catch(e){}
 }
 // Native projection must not display stored passwords, tokens or API keys.
 if(kind==='input'||/password|token|secret|key/i.test(settingName))value=value?'••••••':'';

 if(!settingRow&&!menuRow){
 if(el.matches('.full-review'))kind='comment';
 else if(el.matches('.full-review-add'))kind='comment_add';
 else if(el.matches('.items-line__more,.card-more,.more')&&el.closest('.items-line')&&q(el.closest('.items-line'),'.full-review,.full-review-add'))kind='comments';
 else if(el.classList.contains('cinema-notifications'))kind='notification';
 else if(el.getAttribute('data-capsule-online')==='1'||el.classList.contains('capsule-online--button'))kind='online';
 else if(el.classList.contains('view--torrent'))kind='torrent';
 else if(el.classList.contains('button--play'))kind='play';
 else if(el.classList.contains('button--book'))kind='bookmark';
 else if(el.classList.contains('button--options'))kind='more';
 else if(el.classList.contains('view--trailer'))kind='trailer';
 else if(el.classList.contains('button--reaction'))kind='reaction';
 else if(el.classList.contains('button--subscribe'))kind='subscribe';
 else if(/download|скачать/i.test(title))kind='download';
 else if(/online|онлайн|смотреть/i.test(title))kind='online';
 if(el.classList.contains('search-source'))kind='source';
 if(el.classList.contains('surs-sortbar__btn'))kind='sort';
 if(el.classList.contains('search-history-key'))kind='history';
 if(el.classList.contains('selectbox-item--checkbox'))kind='checkbox';
 }
 var description=label(el,'.settings-param__descr,.settings-param__description,.selectbox-item__subtitle',400);
 if(settingRow&&settingName==='scroll_type')description='Тип прокрутки веб-экранов; нативные используют Compose';
 if(settingRow&&settingName==='mask')description='Приглушение элементов вне фокуса на телевизоре';
 return {id:remember(el,c),title:title.slice(0,300),value:value,description:description,kind:kind,glyph:nativeGlyph,settingKey:settingRow?settingName:'',icon:nativeGlyph?'':elementArt(el),selected:toggle!==null?toggle:el.classList.contains('active')||el.classList.contains('selected')||el.classList.contains('picked')||el.classList.contains('selectbox-item--checked')};
}
function resumeCard(el,c){
 var f=card(el,c);if(!f||f.shape!=='poster'||f.disabled)return f;
 var d=el.card_data||el.cinema_card_data||{}, view=null, ep='';
 try{
  if(d.original_name){
   var last=Lampa.Storage.get('online_watched_last','{}'), entry=last&&last[Lampa.Utils.hash(d.original_name)];
   if(entry&&Number.isInteger(Number(entry.season))&&Number(entry.season)>=0&&Number.isInteger(Number(entry.episode))&&Number(entry.episode)>0){
    view=Lampa.Timeline.watchedEpisode(d,Number(entry.season),Number(entry.episode),true);
    if(view&&Number(view.percent)>0)ep='Сезон '+Number(entry.season)+' · Серия '+Number(entry.episode);
   }
   if(!view||!(Number(view.percent)>0)){
    var episodes=Lampa.Timeline.watched(d,true);
    if(Array.isArray(episodes)&&episodes.length){
     var item=episodes.filter(function(e){return e&&e.view&&Number(e.view.percent)>0;}).sort(function(a,b){return (Number(b.view.updated)||0)-(Number(a.view.updated)||0);})[0];
     if(item){view=item.view;ep='Сезон 1 · Серия '+item.ep;}
    }
   }
  }else if(d.original_title)view=Lampa.Timeline.watched(d,true);
 }catch(e){}
 var percent=view?Number(view.percent):NaN;
 if(Number.isFinite(percent)&&percent>0&&percent<=100){f.progress=percent;f.resumeLabel=ep||('Просмотрено '+Math.round(percent)+'%');}
 return f;
}
function downloadsEntry(){
 try{
  return all(node(Lampa.Menu.render()),'.menu__item.selector').find(function(el){
   var action=el.getAttribute('data-action')||'', title=label(el,'.menu__text',100).trim().toLowerCase();
   return el.isConnected&&!el.closest('.hide,[hidden],[aria-hidden="true"]')&&(['capsuledownloads','capsule_downloads'].includes(action)||['загрузки','скачанное','скачанные','скачанные фильмы','downloads'].includes(title));
  })||null;
 }catch(e){return null;}
}
function card(el,c){
 var d=el.card_data||el.cinema_card_data||{}, tile=el.classList.contains('surs-tile')||el.classList.contains('card--button-compact')||d.source==='custom'&&!!q(el,'.card__view'), title=label(el,'.card__title',400)||String(d.title||d.name||'').slice(0,400);
 if(!title)return null;
 var bookmark=false,canBookmark=false;
 try{canBookmark=!tile&&!d.profile_path&&!d.episode_number&&Number.isSafeInteger(Number(d.id))&&Number(d.id)>0&&!!(d.original_title||d.original_name);if(canBookmark)bookmark=!!Lampa.Favorite.check(d).book;}catch(e){canBookmark=false;}
 return {id:remember(el,c,'catalogue'),bookmarked:bookmark,canBookmark:canBookmark,title:title,meta:label(el,'.card__age',80)||String(d.character||d.job||(d.episode_number?'Серия '+d.episode_number:'')||d.release_date||d.first_air_date||'').slice(0,80),poster:(tile?elementArt(el):'')||([d.poster_path,d.profile_path,d.still_path,d.poster,d.img,d.icon_img,d.logo].map(function(p){return picture(p,false);}).find(Boolean)||''),backdrop:picture(d.backdrop_path||d.background_image||d.backdrop,true),description:typeof d.overview==='string'?d.overview.slice(0,360):'',rating:Number.isFinite(Number(d.vote_average))&&Number(d.vote_average)>0?Number(d.vote_average).toFixed(1):'',shape:tile?'logo':d.episode_number?'episode':d.profile_path?'person':'poster',disabled:!!d.comeing};
}
function actions(root,selector,c){return all(root,selector).filter(available).map(function(e){return action(e,c);}).filter(Boolean).slice(0,500);}
function rows(root,c){
 var used=new Set(), result=[];
 all(root,'.items-line').filter(catalogueAvailable).slice(0,400).forEach(function(line){
  var title=label(line,'.items-line__title',250), resume=false;
  try{resume=title===Lampa.Lang.translate('title_continue')||title===Lampa.Lang.translate('title_watched');}catch(e){}
  var tiles=all(line,'.card.selector,.full-person,.full-episode').filter(function(e){return catalogueAvailable(e)&&nativeCard(e);}).slice(0,500).map(function(e){used.add(e);return resume?resumeCard(e,c):card(e,c);}).filter(Boolean);
  var more=all(line,'.items-line__more.selector,.more.selector,.card-more.selector').filter(catalogueAvailable).map(function(e){var a=action(e,c);if(a)remember(e,c,'catalogue');return a;}).filter(Boolean);
  if(all(line,'.card.selector').some(function(el){return catalogueAvailable(el)&&!nativeCard(el)&&!el.matches('.card-more,.more,.items-line__more');})){more.push({id:remember(line,c,'localWidget'),title:'Открыть раздел',kind:'plugin_widget',value:'',description:'',selected:false});}
  if(tiles.length||more.length)result.push({id:key(line),title:title,cards:tiles,actions:more,media:resume?'continue':line.getAttribute('data-cinema-media')||''});
 });
 var rest=all(root,'.card.selector,.full-person,.full-episode').filter(function(e){return catalogueAvailable(e)&&nativeCard(e)&&!used.has(e);}).slice(0,1800).map(function(e){return card(e,c);}).filter(Boolean);
 if(rest.length)result.push({id:key(root),title:'',cards:rest,actions:[]});
 return result;
}
// Plugins may request an original HTML surface for their current activity.
function requestHtml(element){
 var c=state(), id=++leaseSeq;
 var root=element&&element.nodeType===1?element:(element&&element[0]&&element[0].nodeType===1?element[0]:null);
 if(element&&!root)return function(){};
 if(root&&(root===document.body||root===document.documentElement||!root.isConnected))return function(){};
 htmlRequests.set(id,{a:c.a,ctl:c.ctl,root:root});
 return function(){htmlRequests.delete(id);};
}
function needsHtml(c){
 for(var entry of htmlRequests){if(entry[1].a!==c.a||entry[1].ctl!==c.ctl||(entry[1].root&&!entry[1].root.isConnected))htmlRequests.delete(entry[0]);}
 return htmlRequests.size>0;
}
function node(value){return value&&value.nodeType===1?value:(value&&value[0]&&value[0].nodeType===1?value[0]:null);}
function visibleLast(selector){return all(document,selector).filter(available).pop()||null;}
function offlinePlayerRoot(c){
 if(!c.a||c.a.component!=='capsuleoffline')return null;
 var roots=all(document,'.cso-op').filter(function(el){return el.isConnected&&q(el,'video.cso-op-video');});
 return roots.length===1?roots[0]:null;
}
function offlineOwner(c){
 if(!offlinePlayerRoot(c)||normal.indexOf(c.ctl)<0)return null;
 var owner=c.a.activity&&c.a.activity.component;
 return owner&&typeof owner.cinemaOfflineSnapshot==='function'&&typeof owner.cinemaOfflineCommand==='function'?owner:null;
}
function offlineFrame(c,result,root){
 var owner=offlineOwner(c);if(!owner)return null;
 var model=owner.cinemaOfflineSnapshot();if(!model||model.version!==1||!Number.isSafeInteger(model.revision))return null;
 function str(v,n){return typeof v==='string'?v.slice(0,n):'';}
 function time(v){return Number.isFinite(v)?Math.max(0,Math.min(356400,v)):0;}
 var ids=onlineIds.get(owner);if(!ids){ids=new Map();onlineIds.set(owner,ids);}
 var live=new Set();
 function item(row,episode){
  if(!row||typeof row.key!=='string'||!(episode?/^episode:[a-f0-9]{32}$/:/^(fit|speed|auto)$/.test(row.key))||live.has(row.key))return null;
  var title=str(row.title,300);if(!title)return null;
  live.add(row.key);if(!ids.has(row.key))ids.set(row.key,String(++seq));var id=ids.get(row.key);
  if(episode)targets.set(id,{kind:'offlineData',a:c.a,owner:owner,revision:model.revision,key:row.key.slice(8)});
  return {id:id,title:title,value:str(row.value,120),description:'',kind:episode?'episode':row.key,selected:row.selected===true};
 }
 result.route='offline_player';result.scope='offline:'+key(root);result.surface=root;result.onlineMode='offline-native';result.title=str(model.title,400);result.meta=str(model.meta,300);
 result.position=time(model.position);result.duration=time(model.duration);result.paused=model.paused===true;result.loading=model.loading===true;
 result.notice=str(model.error,300);result.description=str(model.notice,300);result.offlinePrevious=model.previous===true;result.offlineNext=model.next===true;result.offlineRevision=model.revision;
 result.actions=(Array.isArray(model.settings)?model.settings:[]).slice(0,3).map(function(row){return item(row,false);}).filter(Boolean);
 result.extraActions=(Array.isArray(model.episodes)?model.episodes:[]).slice(0,500).map(function(row){return item(row,true);}).filter(Boolean);
 for(var k of ids.keys())if(!live.has(k))ids.delete(k);
 return result;
}
function localRoot(c){
 if(headerWidget&&headerWidget.a===c.a&&headerWidget.ctl===c.ctl&&available(headerWidget.root))return headerWidget.root;
 headerWidget=null;
 for(var lease of htmlRequests.values()){if(lease.root&&available(lease.root))return lease.root;}
 if(document.body.classList.contains('keyboard-input--visible')&&c.ctl!=='select')return visibleLast('.settings-input');
 if(c.ctl==='select')return node(Lampa.Select.render(true));
 var offline=offlinePlayerRoot(c);if(offline&&normal.indexOf(c.ctl)>=0)return offline;
 if(c.ctl==='modal')return node(Lampa.Modal.render());
 if(c.ctl==='settings'||c.ctl==='settings_component')return visibleLast('.settings__body');
 if(c.ctl.indexOf('player')===0||c.ctl==='youtube')return visibleLast('.player,.youtube-player');
 var owner=controllerRoot();
 if(owner&&normal.indexOf(c.ctl)<0&&(!c.root||!owner.contains||!owner.contains(c.root)||owner===c.root))return owner;
 var overlay=visibleLast('.modal.animate,.selectbox.animate,.iframe,.keyboard,.keybord,.console,.explorer');
 return overlay||node(c.root)||owner;
}
function applyScope(root){
 root=root&&root.isConnected?root:null;
 var next=[];
 if(root)for(var n=root;n&&n!==document.body;n=n.parentElement){
  if(!n.parentElement)break;
  Array.from(n.parentElement.children).forEach(function(sibling){if(sibling!==n&&!/^(SCRIPT|STYLE|LINK|SVG)$/.test(sibling.tagName))next.push(sibling);});
 }
 var nextSet=new Set(next),oldSet=new Set(scoped);
 scoped.forEach(function(el){if(!nextSet.has(el))el.classList.remove('cinema-scope-hidden');});
 next.forEach(function(el){if(!oldSet.has(el))el.classList.add('cinema-scope-hidden');});
 scoped=next;
 if(surfaceRoot!==root&&surfaceRoot){surfaceRoot.classList.remove('cinema-local-surface');surfaceRoot.classList.remove('cinema-header-widget');}
 surfaceRoot=root;
 document.body.classList.toggle('cinema-scoped',!!root);
 if(root){root.classList.add('cinema-local-surface');root.classList.toggle('cinema-header-widget',!!headerWidget&&headerWidget.root===root);}
}
function localSurface(result,c){
 var root=localRoot(c);
 if(!root||root===document.body||root===document.documentElement){result.route='pending';result.notice='Раздел ещё не готов';return result;}
 result.route=offlinePlayerRoot(c)===root?'offline_player':'surface';result.title=label(root,'.modal__title,.selectbox__title,.settings__title,.head-backward__title',300)||root.getAttribute('data-cinema-title')||String((c.a&&c.a.title)||'Расширение').slice(0,300);
 if(headerWidget&&headerWidget.root===root){result.title=headerWidget.title||'Панель расширения';result.widget=true;}
 result.surface=root;
 result.scope='local:'+key(root);
 return result;
}
function playerVideo(c){
 try{
  if(!Lampa.Player.opened()||playerControllers.indexOf(c.ctl)<0)return null;
  var el=q(document,'.player');
  if(!el||el.matches('.iptv,.tv,.youtube'))return null;
  var v=Lampa.PlayerVideo.video();
  return typeof HTMLVideoElement!=='undefined'&&v instanceof HTMLVideoElement?v:null;
 }catch(e){return null;}
}
function chrome(show){
 document.body.classList.toggle('cinema-native-player',!!show&&!!playerVideo(state()));
}
// Versioned, activity-scoped data contract. No playback URL, credentials or native API is exported.
var onlineIds=new WeakMap();
function onlineFilm(c){var f=window.__capsuleCinemaFilmState;return f&&c.a&&f.activity===c.a&&c.a.component==='full'&&typeof f.cancel==='function'&&normal.indexOf(c.ctl)>=0?f:null;}
function onlineOwner(c){
 if(!c.a||!c.root||!['capsuleamedia','capsuledownloads','capsuletitledownloads'].includes(c.a.component)||normal.indexOf(c.ctl)<0)return null;
 var comp=c.a.activity&&c.a.activity.component;
 return comp&&typeof comp.cinemaOnlineSnapshot==='function'&&typeof comp.cinemaOnlineAction==='function'?comp:null;
}
function onlineFrame(c,result){
 var owner=onlineOwner(c);if(!owner)return null;
 var model=owner.cinemaOnlineSnapshot();if(!model||model.version!==1||!Number.isSafeInteger(model.revision))return null;
 var ids=onlineIds.get(owner);if(!ids){ids=new Map();onlineIds.set(owner,ids);}
 var live=new Set();
 function string(v,n){return typeof v==='string'?v.slice(0,n):'';}
 function convert(row,group){
  if(!row||typeof row!=='object'||typeof row.key!=='string'||!/^[a-zA-Z0-9:_-]{1,100}$/.test(row.key)||live.has(row.key))return null;
  var title=string(row.title,300);if(!title)return null;live.add(row.key);
  if(!ids.has(row.key))ids.set(row.key,String(++seq));var id=ids.get(row.key);
  if(!row.disabled)targets.set(id,{kind:'onlineData',a:c.a,ctl:c.ctl,owner:owner,key:row.key,revision:model.revision});
  return {id:id,title:title,value:string(row.value,120),description:string(row.description,1000),kind:group==='season'?'season':string(row.kind,32),selected:row.selected===true,disabled:row.disabled===true,icon:'',art:picture(string(row.art,1600),true),progress:Number.isFinite(row.progress)?Math.max(0,Math.min(100,row.progress)):-1};
 }
 result.route='online';result.scope='online:'+key(c.root);result.title=string(model.title,300)||'Capsule Online';
 result.poster=picture(string(model.poster,1600),false);result.backdrop=picture(string(model.backdrop,1600),true);
 result.meta=string(model.meta,300);result.notice=string(model.notice,300);result.loading=model.loading===true;
 result.onlineMode=['series','download','library','manage'].includes(model.mode)?model.mode:'series';
 result.onlineControls=(Array.isArray(model.controls)?model.controls:[]).slice(0,100).map(function(row){return convert(row,'control');}).filter(Boolean);
 result.onlineSeasons=(Array.isArray(model.seasons)?model.seasons:[]).slice(0,80).map(function(row){return convert(row,'season');}).filter(Boolean);
 result.onlineEntries=(Array.isArray(model.entries)?model.entries:[]).slice(0,500).map(function(row){return convert(row,'entry');}).filter(Boolean);
 for(var k of ids.keys())if(!live.has(k))ids.delete(k);
 return result;
}
function snapshotCore(){
 targets.clear();catalogVisibility=new WeakMap();var c=state();activeContext=c;
 var result={ready:!!window.show_app,route:'pending',title:'Lampa',rows:[],actions:[],description:'',poster:'',backdrop:'',meta:'',query:'',notice:''};
 if(!window.Lampa)return result;
 if(c.failed){result.route='error';result.notice='Не удалось прочитать состояние приложения';return result;}
 if(c.ctl==='language'){
  result.ready=true;result.route='choice';result.title='Язык интерфейса';result.scope='language';
  result.actions=actions(document,'.lang__selector-item.selector',c);return result;
 }
 if(!window.appready||!result.ready)return result;
 var root=c.root, a=c.a||{}, ctl=c.ctl;
 result.scope=(root?key(root):'boot')+':'+ctl;
 if(normal.indexOf(ctl)>=0)result.scope=(root?key(root):'boot')+':content';
 var video=playerVideo(c), custom=needsHtml(c);
 if(a.component==='capsuleoffline'&&normal.indexOf(ctl)>=0){var offline=offlinePlayerRoot(c);if(offline)return offlineFrame(c,result,offline)||localSurface(result,c);result.notice='Подготавливаем локальное видео';return result;}
 if(headerWidget&&(headerWidget.a!==c.a||headerWidget.ctl!==ctl||!available(headerWidget.root)))headerWidget=null;
 if(headerWidget)return localSurface(result,c);
 if(document.body.classList.contains('keyboard-input--visible')&&ctl!=='select'&&Lampa.Input&&Lampa.Input.nativeState){
  var editor=Lampa.Input.nativeState();
  if(editor){result.route='input';result.title=editor.title;result.query=editor.value;result.secret=editor.secret;result.canLoadMore=editor.links;result.scope='input:'+editor.id;return result;}
 }
 if(!video||custom)chrome(false);
 if(custom)return localSurface(result,c);
 if(root&&root.getAttribute('data-cinema-html')==='true')return localSurface(result,c);
 if(video){
  result.route='player';result.scope='player:'+key(video);result.title=label(document,'.player-panel__filename',400)||label(document,'.player-info__title',400);
  var data=Lampa.Player.playdata()||{};
  if(!result.title&&typeof data.title==='string')result.title=data.title.slice(0,400);
  result.position=Number.isFinite(video.currentTime)?Math.max(0,video.currentTime):0;
  result.duration=Number.isFinite(video.duration)?Math.max(0,video.duration):0;result.paused=!!video.paused;
  result.loading=video.readyState<3&&!video.ended&&!video.error;
  result.notice=video.error?'Не удалось воспроизвести видео (код '+video.error.code+')':q(document,'.player-video--error')?'Не удалось загрузить видеопоток':'';
  if(result.notice)result.loading=false;
  result.playbackSpeed=Number.isFinite(video.playbackRate)?video.playbackRate:1;
  result.playbackVolume=Number.isFinite(video.volume)?video.volume:1;
  result.playbackFit=Lampa.PlayerVideo.nativeSize();
  result.playbackAuto=Lampa.Storage.field('playlist_next')===true||Lampa.Storage.field('playlist_next')==='true';
  result.buffered=result.position;
  try{for(var i=0;i<video.buffered.length;i++){if(video.buffered.start(i)<=result.position+.2&&video.buffered.end(i)>=result.position){result.buffered=video.buffered.end(i);break;}}}catch(e){}
  var list=Lampa.PlayerPlaylist;list.active();
  var queue=list.get(),current=list.position();
  result.offlinePrevious=current>0;result.offlineNext=current>=0&&current<queue.length-1;
  var from=Math.max(0,Math.min(current-200,queue.length-500));
  result.extraActions=queue.slice(from,from+500).map(function(item,i){return {id:key(item),title:typeof item.title==='string'?item.title.replace(/<[^>]*>/g,'').slice(0,300):'Эпизод '+(from+i+1),value:String(from+i+1),kind:'episode',selected:from+i===current};});
  var panel=node(Lampa.PlayerPanel.render());
  result.actions=[['quality','Качество'],['tracks','Аудиодорожка'],['subs','Субтитры'],['flow','Видеопоток'],['playinfo','Информация о видео']].map(function(entry){
   var el=q(panel,'.player-panel__'+entry[0]);
   if(!el||el.closest('.hide'))return null;
   return {id:remember(el,c,'panelAction'),title:entry[1],value:entry[0]==='quality'?text(el,30):'',kind:entry[0],selected:false};
  }).filter(Boolean);
  return result;
 }
 if(document.body.classList.contains('player--viewing')||ctl.indexOf('player')===0||ctl==='youtube')return localSurface(result,c);
 var online=onlineFrame(c,result);if(online)return online;
 if(ctl==='select'){
  root=node(Lampa.Select.render(true));
  if(!root)return result;
  result.route='choice';result.title=label(root,'.selectbox__title',300);
  result.scope='choice:'+key(q(root,'.scroll__content')||root)+':'+result.title;
  if(interactive(root))return localSurface(result,c);
  var choices=all(root,'.selector').filter(available);
  result.actions=all(root,'.settings-param-title,.selector').filter(available).slice(0,180).map(function(el){
   if(el.classList.contains('settings-param-title'))return {id:key(el),title:text(el,300),kind:'heading',value:'',description:'',selected:false};
   return action(el,c);
  }).filter(function(a){return a&&a.title;});
  if(!completeList(root,result.actions.filter(function(a){return a.kind!=='heading';})))return localSurface(result,c);
  return result;
 }
 if(extensionControllers.indexOf(ctl)>=0){
  root=node(Lampa.Extensions.render(true));if(!root)return result;
  result.route='extensions';result.scope='extensions:'+key(root);result.title=root.getAttribute('data-cinema-title')||Lampa.Lang.translate('settings_main_plugins');result.customStore=root.getAttribute('data-cinema-store')==='true';
  result.loading=root.getAttribute('data-cinema-loading')==='true'||!!q(root,'.broadcast__scan');
  result.notice=root.getAttribute('data-cinema-notice')||label(root,'.empty__title,.empty__text',300);
  result.rows=all(root,'.extensions__block').map(function(block){
   var list=all(block,'.selector').filter(available).map(function(el){
    if(el.classList.contains('extensions__block-add'))return {id:remember(el,c),title:text(el,300),kind:'extension_add',value:'',description:'',selected:false};
    var item=el.cinemaExtension;if(!item||item.removed)return null;
    var data=item.data||{},params=item.params||{};
    var title=String(data.name||label(el,'.extensions__item-name',300)||'Расширение');
    var desc=typeof data.descr==='string'?data.descr.slice(0,400):'';
    var installed=params.type==='installs'||params.type==='plugins';
    var already=false;try{already=!installed&&Lampa.Plugins.get().some(function(p){return p.url===(data.link||data.url);});}catch(e){}
    var stateText=installed?(data.status?'Включено':'Выключено'):already?'Установлено':label(el,'.extensions__item-price',80);
    var status=label(el,'.extensions__item-status:not(.hide)',120);
    var author=String(data.author||label(el,'.extensions__item-author',100)||'').slice(0,100);
    return {id:remember(el,c,'extension'),title:title.slice(0,300),kind:installed?'extension_installed':'extension_store',value:[author,stateText,status].filter(Boolean).join(' · ').slice(0,300),description:desc,selected:installed&&!!data.status||already,icon:picture(data.icon||data.image||data.img||'',false)||elementArt(el)};
   }).filter(Boolean);
   return {id:key(block),title:label(block,'.extensions__block-title',250),cards:[],actions:list};
  }).filter(function(row){return row.actions.length;});
  return result;
 }
 if(inSearch(c)){
  root=node(Lampa.Search.render(true));
  if(!root)return result;
  result.scope='search:'+key(root);
  result.query=typeof Lampa.Search.nativeQuery==='function'?Lampa.Search.nativeQuery():'';
  result.route='search';result.title=Lampa.Lang.translate('search');result.rows=rows(q(root,'.search__results'),c);
  result.actions=actions(root,'.search__sources .selector,.search__history .search-history-key.selector,.search__results .selector:not(.card):not(.items-line__more):not(.more)',c);
  var searchUsed=new Set();result.rows.forEach(function(r){r.cards.concat(r.actions).forEach(function(a){searchUsed.add(a.id);});});result.actions=result.actions.filter(function(a){return !searchUsed.has(a.id);});
  var order={movie:0,tv:1,anime:2,person:3};result.rows.sort(function(a,b){return (order[a.media]??4)-(order[b.media]??4);});
  result.notice=label(root,'.search-looking__text,.broadcast__text',300);
  result.loading=!!q(root,'.broadcast__scan');
  return result;
 }
 if(ctl==='settings'||ctl==='settings_component'){
  root=q(document,'.settings__body');if(!root)return result;
  var selectors=all(root,'.selector').filter(catalogueAvailable);
  if(interactive(root)||selectors.some(function(e){return !e.matches('.settings-folder,.settings-param')||q(e,'.selector');}))return localSurface(result,c);
  result.actions=all(root,'.settings-param-title,.settings-folder.selector,.settings-param.selector').filter(catalogueAvailable).slice(0,500).map(function(el){
   if(el.classList.contains('settings-param-title'))return {id:key(el),title:text(el,300),kind:'heading',value:'',description:'',selected:false};
   var item=action(el,c);if(item)remember(el,c,'panelAction');return item;
  }).filter(function(item){return item&&item.title;});
  if(!result.actions.length||result.actions.filter(function(item){return item.kind!=='heading';}).length!==selectors.length)return localSurface(result,c);
  result.route='settings';result.settingsRoot=ctl==='settings'||(selectors.length>0&&selectors.every(function(el){return el.matches('.settings-folder');}));result.title=root.getAttribute('data-cinema-title')||label(document,'.settings__title',200)||Lampa.Lang.translate('title_settings');
  result.scope='settings:'+key(root.firstElementChild||root);if(servicesMode&&ctl==='settings')result.destination='services';return result;
 }
 if(ctl==='menu'||(ctl==='modal'&&q(document,'.menu-modal'))){
  root=q(document,ctl==='modal'?'.menu-modal .menu':'.menu');if(!root)return result;
  result.actions=all(root,'.menu__item.selector').filter(catalogueAvailable).map(function(el){var item=action(el,c);if(item)remember(el,c,'panelAction');return item;}).filter(Boolean);
  if(!result.actions.length)return localSurface(result,c);
  result.route='menu';result.title=Lampa.Lang.translate('title_menu');return result;
 }
 if(ctl==='modal'){
  var modal=node(Lampa.Modal.render());
  var content=q(modal,'.modal__body .scroll__content');
  if(content&&!interactive(content)&&!q(content,'img,svg')){
   var options=all(modal,'.selector').filter(available);
   if(options.length&&options.every(function(e){return e.matches('.modal__button');})){
    result.route='dialog';result.title=label(modal,'.modal__title',300);
    var copy=content.cloneNode(true);all(copy,'.modal__footer,.modal__button').forEach(function(e){e.remove();});
    result.description=text(copy,4000);result.actions=actions(modal,'.modal__button.selector',c);return result;
   }
  }
  return localSurface(result,c);
 }
 if(root&&root.classList.contains('activity--load')&&(catalog.indexOf(a.component)>=0||a.component==='full')&&(normal.indexOf(ctl)>=0||ctl==='loading')){
  result.scope=key(root)+':content';result.title=String(a.title||'Кинотека');result.route=a.component==='main'?'home':a.component==='full'?'pending':'catalog';result.loading=true;result.offline=navigator.onLine===false;
  if(a.component==='full'){result.notice='Открываем карточку';result.detailPending=true;}else result.rows=rows(root,c);
  return result;
 }
 if(!root||normal.indexOf(ctl)<0||document.body.classList.contains('menu--open')||document.body.classList.contains('settings--open')||document.body.classList.contains('search--open')){
  if(ctl==='loading'||!ctl){result.route='pending';return result;}
  return localSurface(result,c);
 }
 result.title=String(a.title||'Lampa').slice(0,300);
 if(a.component==='full'){
  var h=q(root,'.full-start-new');if(!h){if(q(root,'.empty')){result.route='error';result.notice=label(root,'.empty__title,.empty__text',300)||'Не удалось открыть карточку';}return result;}
  var d=a.card||{};
  result.route='detail';result.title=label(h,'.full-start-new__title',400)||String(d.title||d.name||result.title);
  result.poster=[d.poster_path,d.poster,d.img].map(function(p){return picture(p,false);}).find(Boolean)||'';result.backdrop=[d.backdrop_path,d.background_image,d.backdrop].map(function(p){return picture(p,true);}).find(Boolean)||'';
  result.meta=[label(h,'.full-start-new__head',100),label(h,'.full-start-new__details',220).replace(/\s*●\s*/g,' · '),label(h,'.full-start__pg',20)].filter(Boolean).join('  ·  ').slice(0,350)||String(d.release_date||d.first_air_date||'').slice(0,4);
  result.description=label(root,'.full-descr__text',4000)||String(d.overview||'').slice(0,4000);
  result.rating=Number.isFinite(Number(d.vote_average))&&Number(d.vote_average)>0?Number(d.vote_average).toFixed(1):'';
  result.tagline=String(d.tagline||'').slice(0,250);
  result.actions=actions(h,'.selector:not(.card):not(.items-line__more):not(.more)',c);
  result.rows=rows(root,c);
  var used=new Set(result.actions.map(function(a){return a.id;}));
  result.rows.forEach(function(r){r.cards.forEach(function(a){used.add(a.id);});r.actions.forEach(function(a){used.add(a.id);});});
  result.extraActions=actions(root,'.selector:not(.card):not(.items-line__more):not(.more)',c).filter(function(a){return !used.has(a.id);});
  result.rows.forEach(function(row){row.actions.filter(function(a){return a.kind==='comments';}).forEach(function(a){result.extraActions.push(a);});row.actions=row.actions.filter(function(a){return a.kind!=='comments';});});
  result.rows=result.rows.filter(function(row){return row.cards.length||row.actions.length;});
  if(!result.actions.length&&!result.rows.length)result.notice='Загрузка информации…';
  // Stock film detail is always native. Unlabelled actionable elements retain a token.
  var represented=new Set(result.actions.concat(result.extraActions).map(function(a){return a.id;}));
  result.rows.forEach(function(r){r.cards.forEach(function(a){represented.add(a.id);});r.actions.forEach(function(a){represented.add(a.id);});});
  all(root,'.selector:not(.card):not(.items-line__more):not(.more)').filter(function(el){return !represented.has(key(el))&&available(el);}).forEach(function(el,i){result.extraActions.push({id:remember(el,c),title:el.getAttribute('aria-label')||el.getAttribute('title')||'Действие '+(i+1),kind:'more',value:'',description:'',selected:false});});
  return result;
 }
 if(catalog.indexOf(a.component)>=0){
  result.rows=rows(root,c);
  result.actions=actions(root,'.selector:not(.card):not(.items-line__more):not(.more)',c);
  var rowIds=new Set();result.rows.forEach(function(r){r.cards.concat(r.actions).forEach(function(a){rowIds.add(a.id);});});
  result.actions=result.actions.filter(function(a){return !rowIds.has(a.id);});
  all(root,'[data-cinema-html="true"]').filter(catalogueAvailable).slice(0,30).forEach(function(el){if(el===root)return;result.actions.push({id:remember(el,c,'localWidget'),title:el.getAttribute('data-cinema-title')||label(el,'h1,h2,h3,.title',100)||'Интерфейс расширения',kind:'plugin_widget',value:'',description:'',selected:false});});
  // Partial/lazy cards are not a reason to swap the renderer. Preserve extra actions.
  var represented=new Set(result.actions.map(function(a){return a.id;}));
  result.rows.forEach(function(r){r.cards.forEach(function(card){represented.add(card.id);});r.actions.forEach(function(a){represented.add(a.id);});});
  all(root,'.selector:not(.card):not(.items-line__more):not(.more)').filter(function(el){return !represented.has(key(el))&&available(el);}).forEach(function(el,i){result.actions.push({id:remember(el,c),title:el.getAttribute('title')||el.getAttribute('aria-label')||'Действие '+(i+1),kind:'more',value:'',description:'',selected:false});});
  {
   result.route=a.component==='main'?'home':'catalog';
   result.destination=['favorite','bookmarks','watch_history','subscribes','mytorrents'].includes(a.component)?'collection':'home';
   if(result.destination==='collection')result.collectionSection=a.component==='watch_history'||a.component==='favorite'&&String(a.type||a.url||'').includes('history')?'history':a.component==='subscribes'?'subscribes':a.component==='mytorrents'?'mytorrents':'favorite';
   var comp=paging(c), page=comp&&comp.cinemaPage();result.canLoadMore=!!(page&&page.more)&&result.rows.length<400;result.loading=!!(page&&page.loading);result.pageError=!!(page&&page.error);result.pageRevision=page&&page.revision||0;
   result.offline=navigator.onLine===false;result.notice=result.rows.length?'':(result.offline?'Нет подключения к интернету':label(root,'.empty__title,.empty__text',300)||'Пока нет материалов');
   // Existing V2 web featured card may duplicate the same original catalogue item.
   if(result.route==='home'&&result.rows.length>1&&q(root,'.cinema-feature-card')&&result.rows[0].cards.length===1){var featured=q(root,'.cinema-feature-card');if(featured&&key(featured)===result.rows[0].cards[0].id)result.rows.shift();}
  }
  return result;
 }
 // Unknown activities may be rendered natively only when all meaningful controls are covered.
 if(root&&!interactive(root)&&!q(root,'[data-cinema-html],form,table')){
  var projected=rows(root,c), flat=actions(root,'.selector:not(.card):not(.items-line__more):not(.more)',c);
  var covered=new Set();projected.forEach(function(r){r.cards.concat(r.actions).forEach(function(x){covered.add(x.id);});});flat.forEach(function(x){covered.add(x.id);});
  var controls=all(root,'.selector').filter(available);
  var safeCards=controls.every(function(el){if(!nativeCard(el))return el.matches('.items-line__more,.more,.card-more,.settings-param,.selectbox-item');var d=el.card_data||el.cinema_card_data||{},p=d.poster_path||d.profile_path||d.still_path||d.poster||d.img;return !p||/^https:\/\/image\.tmdb\.org\/t\/p\//.test(picture(p,false));});
  if(projected.some(function(r){return r.cards.length;})&&safeCards&&controls.length&&controls.every(function(el){return covered.has(key(el))&&!q(el,'.selector');})){
   result.route='catalog';result.rows=projected;result.actions=flat.filter(function(a){return !projected.some(function(r){return r.cards.concat(r.actions).some(function(x){return x.id===a.id;});});});var p=paging(c),pg=p&&p.cinemaPage();result.canLoadMore=!!(pg&&pg.more);result.loading=!!(pg&&pg.loading);result.pageError=!!(pg&&pg.error);result.pageRevision=pg&&pg.revision||0;return result;
  }
  if(!projected.length&&completeList(root,flat)) {result.route='settings';result.actions=flat;return result;}
 }
 return localSurface(result,c);
}
function snapshot(){
 var result;
 try{result=snapshotCore();}catch(e){targets.clear();result={ready:!!window.show_app,route:'error',notice:'Не удалось обновить экран'};}
 var root=result.surface||null;
 var film=onlineFilm(activeContext||state());if(result.route==='detail'&&film){result.onlineMode='film';result.loading=true;result.position=Number.isFinite(film.progress)?Math.max(0,Math.min(100,film.progress)):0;}
 // Read the actual Lampa settings, never mirror preference writes in native state.
 try{var field=function(n){return Lampa.Storage.field(n);};var enabled=function(n){return String(field(n))==='true';};var size=String(field('interface_size'));result.ui={animation:enabled('animation'),advanced:enabled('advanced_animation'),size:['small','normal','bigger'].includes(size)?size:'normal',poster:enabled('card_interfice_poster'),cover:enabled('card_interfice_cover'),reactions:enabled('card_interfice_reactions'),background:enabled('background'),backgroundType:String(field('background_type')),black:enabled('black_style'),glass:enabled('glass_style'),glassOpacity:String(field('glass_opacity')),mask:enabled('mask'),menuAlways:enabled('menu_always'),light:enabled('light_version'),cardStyle:String(field('card_interfice_type'))};}catch(e){}
 if(['home','catalog'].includes(result.route))result.downloadsAvailable=!!downloadsEntry();
 delete result.surface;
 // The app has one native shell. Only a concrete active HTML subtree may be displayed.
 if((result.route==='surface'||result.route==='offline_player')&&!root)result.route='pending';
 applyScope(result.route==='surface'||result.route==='offline_player'?root:null);
 document.body.classList.toggle('cinema-offline-native',result.route==='offline_player'&&result.onlineMode==='offline-native');
 chrome(result.route==='player');
 try{result.tmdbProxy=['true','1'].includes(String(Lampa.Storage.field('proxy_tmdb')));}catch(e){result.tmdbProxy=false;}
 if(['home','catalog','detail'].indexOf(result.route)>=0){
  var head=all(document,'.head__actions .selector,.head__actions > [data-cinema-title],.head__actions > button,.head__actions > [role=button]').filter(available).filter(function(el){return !el.closest('.cinema-scope-hidden')&&!el.matches('.open--search,.open--settings,.full--screen');});
  head=head.filter(function(el){return !head.some(function(parent){return parent!==el&&parent.contains&&parent.contains(el);});});
  result.headerActions=head.slice(0,50).map(function(el){
   var a=action(el,activeContext);
   if(a&&(a.title==='bell'||a.kind==='notification')){a.title='Уведомления';a.kind='notification';return a;}
   if(a&&a.title==='fullscreen')return null;
   if(interactive(el)||q(el,'.selector,[class$="__button"],[role=button]')||!a)return {id:remember(el,activeContext,'headerWidget'),title:(a&&a.title)||'Панель расширения',kind:'plugin_widget',value:'',description:'',selected:false,icon:elementArt(el)};
   a.kind='plugin_header';return a;
  }).filter(Boolean);
 }
 return result;
}
function matchesScope(route,scope,revision){
 if(typeof route!=='string'||typeof scope!=='string'||!Number.isSafeInteger(revision))return false;
 // Catalogue commands can validate their live activity without serializing
 // thousands of cards and mutating the visible HTML surface a second time.
 var c=state();
 if((route==='home'||route==='catalog'||route==='detail')&&revision===0&&window.appready&&window.show_app&&activeContext&&c.a===activeContext.a&&c.root===activeContext.root&&c.root&&normal.indexOf(c.ctl)>=0&&!inSearch(c)&&!playerVideo(c)&&!Lampa.Player.opened()&&!onlineOwner(c)&&!headerWidget&&!needsHtml(c)&&!document.body.classList.contains('menu--open')&&!document.body.classList.contains('settings--open')&&!document.body.classList.contains('keyboard-input--visible')&&!c.root.classList.contains('activity--load')){
  var expected=c.a.component==='main'?'home':c.a.component==='full'?'detail':catalog.indexOf(c.a.component)>=0?'catalog':'';
  return expected===route&&scope===key(c.root)+':content';
 }
 var now=snapshot();return now.ready===true&&now.route===route&&now.scope===scope&&(now.offlineRevision||0)===revision;
}
var pendingCardPlay=null;
var servicesMode=false;
function advanceCardPlay(c){
 var pending=pendingCardPlay;if(!pending)return false;
 if(Date.now()>pending.expires||!c.a){pendingCardPlay=null;return false;}
 if(c.a===pending.from)return false;
 if(c.a.component!=='full'||(pending.target&&pending.target!==c.a)){pendingCardPlay=null;return false;}
 pending.target=c.a;
 // Lampa assigns activity.card only after Api.full has completed. Waiting
 // here preserves the user's intent without bypassing any checks or gates.
 if(!c.a.card)return false;
 if(String(c.a.card.id)!==pending.id|| (!!c.a.card.original_name)!==pending.series){pendingCardPlay=null;return false;}
 if(normal.indexOf(c.ctl)<0||!c.root)return false;
 var button=q(c.root,'.capsule-online--button.selector,[data-capsule-online="1"]');
 if(!button||!available(button))return false;
 pendingCardPlay=null;
 Lampa.Utils.trigger(button,'hover:enter');dirty=true;return true;
}
function activate(id,longPress){
 pendingCardPlay=null;
 catalogVisibility=new WeakMap();
 var t=targets.get(String(id)),c=state();
 if(t&&t.kind==='offlineData'){
  if(!activeContext||t.a!==c.a||offlineOwner(c)!==t.owner||longPress)return false;
  var model=t.owner.cinemaOfflineSnapshot();if(!model||model.revision!==t.revision)return false;
  targets.clear();return t.owner.cinemaOfflineCommand('episode',t.key,t.revision)===true;
 }
 if(t&&t.kind==='onlineData'){
  if(!activeContext||t.a!==c.a||onlineOwner(c)!==t.owner)return false;
  var current=t.owner.cinemaOnlineSnapshot();if(!current||current.revision!==t.revision)return false;
  targets.clear();return t.owner.cinemaOnlineAction(t.key,t.revision,longPress===true)===true;
 }
 if(!t||!activeContext||t.a!==c.a||!(t.ctl===c.ctl||(normal.indexOf(t.ctl)>=0&&normal.indexOf(c.ctl)>=0)||(inSearch(c)&&searchControllers.indexOf(t.ctl)>=0)||(extensionControllers.indexOf(t.ctl)>=0&&extensionControllers.indexOf(c.ctl)>=0))||!((t.kind==='catalogue'||t.kind==='panelAction')?catalogueAvailable(t.el):available(t.el)))return false;
 targets.clear();
 if(t.kind==='catalogue'&&!t.el.called_visible){t.el.called_visible=true;if(Lampa.Utils&&typeof Lampa.Utils.trigger==='function')Lampa.Utils.trigger(t.el,'visible');}
 if(t.kind==='headerWidget'||t.kind==='localWidget'){headerWidget={a:c.a,ctl:c.ctl,root:t.el,title:t.el.getAttribute('data-cinema-title')||t.el.getAttribute('aria-label')||t.el.getAttribute('title')||text(t.el,100)};return true;}
 if(t.kind==='click'){if(longPress||typeof t.el.click!=='function')return false;t.el.click();return true;}
 if(t.kind==='extension'&&!t.el.called_visible){t.el.called_visible=true;Lampa.Utils.trigger(t.el,'visible');}
 // Use the application's event utility (jQuery and native handlers both rely on it).
 if(Lampa.Utils&&typeof Lampa.Utils.trigger==='function') Lampa.Utils.trigger(t.el,longPress?'hover:long':'hover:enter');
 else t.el.dispatchEvent(new Event(longPress?'hover:long':'hover:enter',{bubbles:false,cancelable:true}));
 return true;
}
function command(name,value){
 if(!window.Lampa)return false;
 var c=state();
 if(name!=='nextpage')pendingCardPlay=null;
 if(name==='services'){var opened=command('settings','');if(opened){servicesMode=true;dirty=true;}return opened;}
 if(['home','search','collection','genre','settings','menu'].includes(name))servicesMode=false;
 if(name==='card_play'){
  if(!window.appready||!c.a||normal.indexOf(c.ctl)<0||!/^[0-9]{1,14}$/.test(String(value)))return false;
  catalogVisibility=new WeakMap();
  var t=targets.get(String(value));
  if(!t||t.kind!=='catalogue'||t.a!==c.a||!catalogueAvailable(t.el)||!nativeCard(t.el))return false;
  var data=t.el.card_data||t.el.cinema_card_data;
  if(!data||data.comeing||data.profile_path||data.episode_number||!Number.isSafeInteger(Number(data.id))||Number(data.id)<=0||!(data.original_title||data.original_name))return false;
  var intent={from:c.a,id:String(data.id),series:!!data.original_name,expires:Date.now()+15000,target:null};
  if(!activate(value,false))return false;
  pendingCardPlay=intent;return true;
 }
 if(name==='inputSubmit'||name==='inputCancel'||name==='inputLinks'){
  if(!Lampa.Input||!Lampa.Input.nativeState||!Lampa.Input.nativeState()||c.ctl==='select')return false;
  if(name==='inputSubmit')return typeof value==='string'&&value.length<=4096&&Lampa.Input.nativeSubmit(value);
  if(name==='inputCancel')return Lampa.Input.nativeCancel();
  return Lampa.Input.nativeLinks();
 }
 if(!window.appready)return false;
 if(name==='card_bookmark'){
  if(!/^[0-9]{1,14}$/.test(String(value))||normal.indexOf(c.ctl)<0||!c.a)return false;
  catalogVisibility=new WeakMap();
  var t=targets.get(String(value));if(!t||t.kind!=='catalogue'||t.a!==c.a||!catalogueAvailable(t.el)||!nativeCard(t.el))return false;
  var data=t.el.card_data||t.el.cinema_card_data;
  if(!data||data.comeing||data.profile_path||data.episode_number||!Number.isSafeInteger(Number(data.id))||Number(data.id)<=0||!(data.original_title||data.original_name))return false;
  Lampa.ParentalControl.personal('bookmarks',function(){
   var current=state();if(current.a!==c.a||!t.el.isConnected)return;
   Lampa.Favorite.toggle('book',data);dirty=true;
  },false,true);return true;
 }
 if(name==='query')return inSearch(c)&&typeof value==='string'&&Lampa.Search.setNativeQuery(value,true);
 if((name==='menuclose'||name==='menu_settings')&&(c.ctl==='menu'||(c.ctl==='modal'&&q(document,'.menu-modal')))){
  Lampa.Menu.close();if(name==='menuclose')return true;
  var entry=q(document,'.head .open--settings');if(entry){Lampa.Utils.trigger(entry,'hover:enter');return true;}return false;
 }
 var offline=offlineOwner(c);
 if(offline&&['back','close_player','playpause','skipback','skipforward','seek','offline_previous','offline_next','offline_fit','offline_speed','offline_auto'].includes(name)){
  var model=offline.cinemaOfflineSnapshot();if(!model||!Number.isSafeInteger(model.revision))return false;
  var op=name==='close_player'?'back':name.replace(/^offline_/,'');
  return offline.cinemaOfflineCommand(op,value,model.revision)===true;
 }
 if(name==='cancel_online'){var film=onlineFilm(c);if(!film)return false;film.cancel();return true;}
 if(name==='back'){if(headerWidget){headerWidget=null;return true;}if(Lampa.Player&&Lampa.Player.opened()&&normal.indexOf(c.ctl)>=0&&typeof Lampa.Player.close==='function'){Lampa.Player.close();return true;}Lampa.Controller.back();return true;}
 if(name==='close_player'){if(!Lampa.Player||!Lampa.Player.opened()||typeof Lampa.Player.close!=='function')return false;Lampa.Player.close();return true;}
 var v=playerVideo(c);
 if(v){
  if(name==='playpause'){Lampa.PlayerVideo.playpause();return true;}
  if(name==='media_play'){if(v.paused)Lampa.PlayerVideo.play();return true;}
  if(name==='media_pause'){if(!v.paused)Lampa.PlayerVideo.pause();return true;}
  if(name==='skipback'||name==='skipforward'){if(!Number.isFinite(v.duration))return false;try{v.currentTime=Math.max(0,Math.min(v.duration,v.currentTime+(name==='skipback'?-10:10)));return true;}catch(e){return false;}}
  if(name==='player_episode'){var list=Lampa.PlayerPlaylist,queue=list.get(),index=queue.findIndex(function(item){return key(item)===String(value);});return list.selectAt(index);}
  if(name==='player_previous'||name==='player_next'){var list=Lampa.PlayerPlaylist;list.active();return list.position()>=0&&list.selectAt(list.position()+(name==='player_previous'?-1:1));}
  if(name==='player_speed'){var rate=Number(value);if(![.5,.75,1,1.25,1.5,1.75,2].includes(rate))return false;Lampa.PlayerVideo.speed(rate);return true;}
  if(name==='player_fit'){if(!['default','cover','fill','s115','s130'].includes(value))return false;Lampa.PlayerVideo.size(value);return true;}
  if(name==='player_volume'){var volume=Number(value);if(!Number.isFinite(volume)||volume<0||volume>1)return false;Lampa.PlayerVideo.volume(volume);return true;}
  if(name==='player_auto'){var old=Lampa.Storage.field('playlist_next');Lampa.Storage.set('playlist_next',!(old===true||old==='true'));return true;}
  if(name==='player_retry')return Lampa.Player.cinemaRetry()===true;
  if(name==='seek'){var pos=Number(value);if(!Number.isFinite(pos)||!Number.isFinite(v.duration)||pos<0||pos>v.duration)return false;try{v.currentTime=pos;return true;}catch(e){return false;}}
  if(name==='playeroptions'){var button=q(node(Lampa.PlayerPanel.render()),'.player-panel__settings');if(!button)return false;Lampa.Utils.trigger(button,'hover:enter');return true;}
 }
 if(name==='plugins'&&window.capsule_builtin_only===true)return false;
 var primaryNavigation=['home','search','menu','settings','collection','plugins','genre'];
 if(primaryNavigation.includes(name)&&extensionControllers.includes(c.ctl)){
  if(name==='plugins')return true;
  Lampa.Controller.back();c=state();
  if(extensionControllers.includes(c.ctl))return false;
 }
 if(name==='search'&&inSearch(c))return true;
 if(inSearch(c)&&primaryNavigation.includes(name)){Lampa.Search.close();c=state();}
 if((c.ctl==='settings'||c.ctl==='settings_component')&&primaryNavigation.includes(name)){
  if(c.ctl==='settings_component'){Lampa.Controller.back();c=state();}
  if(name==='settings'&&c.ctl==='settings')return true;
  if(name==='plugins'&&c.ctl==='settings'){
   var folder=q(document,'.settings__body .settings-folder[data-component="plugins"]');
   if(!folder||!folder.isConnected)return false;
   Lampa.Utils.trigger(folder,'hover:enter');return true;
  }
  if(c.ctl==='settings'){Lampa.Controller.back();c=state();}
 }
 if(normal.indexOf(c.ctl)<0)return false;
 if(name==='nextpage'){
  if(!c.a||!c.root)return false;
  var comp=paging(c);if(!comp)return false;
  if(value){if(c.a.component!=='main'||!/^[1-9][0-9]{0,2}$/.test(value)||Number(value)>400)return false;return !!comp.cinemaPage(true,Number(value));}
  return !!comp.cinemaPage(true);
 }
 if(name==='refresh'){if(c.a&&c.a.activity&&typeof c.a.activity.refresh==='function'){c.a.activity.refresh();return true;}return false;}
 if(name==='menu'){Lampa.Menu.toggle();return true;}
 if(name==='collection'||name==='genre'){
  var target=name==='collection'?(value||'favorite'):value;
  if(name==='collection'&&target==='downloads'){var download=downloadsEntry();if(!download)return false;Lampa.Utils.trigger(download,'hover:enter');return true;}
  var allowed=name==='collection'?['favorite','history','subscribes','mytorrents']:['movie','tv','cartoon','anime','catalog','relise'];
  if(!allowed.includes(target))return false;
  var entry=q(node(Lampa.Menu.render()),'.menu__item[data-action="'+target+'"]');
  if(!entry||!entry.isConnected)return false;
  Lampa.Utils.trigger(entry,'hover:enter');return true;
 }
 if(name==='plugins'){
  var settingsEntry=q(document,'.head .open--settings');
  if(!settingsEntry)return false;
  Lampa.Utils.trigger(settingsEntry,'hover:enter');
  if(state().ctl!=='settings')return true;
  var pluginEntry=q(document,'.settings__body .settings-folder[data-component="plugins"]');
  if(pluginEntry)Lampa.Utils.trigger(pluginEntry,'hover:enter');
  return true;
 }
 if(name==='home'){
  if(c.a&&c.a.component==='main'){
   if(c.a.source&&c.a.source!=='tmdb'&&c.a.source!=='cub'&&c.a.activity&&typeof c.a.activity.refresh==='function')c.a.activity.refresh();
   return true;
  }
  Lampa.Activity.push({url:'',title:Lampa.Lang.translate('title_main')+' - '+Lampa.Storage.field('source').toUpperCase(),component:'main',source:Lampa.Storage.field('source')});return true;
 }
 if(name==='search'){Lampa.Search.open();return true;}
 if(name==='settings'){
  var el=q(document,'.head .open--settings');
  if(el){Lampa.Utils.trigger(el,'hover:enter');return true;}
 }
 return false;
}
function readFrame(force){
 var now=Date.now(),c=state();if(advanceCardPlay(c))c=state();var p=paging(c),pg=p&&p.cinemaPage();
 var signature=pg?[pg.revision,pg.more,pg.loading,pg.error].join(':'):'';
 if(!observer&&typeof MutationObserver==='function'&&document.body){
  observer=new MutationObserver(function(records){
   if(records.some(function(record){
    if(record.type!=='attributes'||record.attributeName!=='class')return true;
    var el=record.target;
    // Focus/hover and artwork animation are presentation-only. Important
    // controller and row changes still refresh, and periodic scans cover all.
    return !(el&&el.matches&&el.matches('.card,.card__view,.card__img,.items-line__title'));
   }))dirty=true;
  });
  observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['class','src','hidden','aria-hidden','aria-label','title','data-cinema-loading','data-cinema-notice']});
 }
 // A periodic full scan also covers plugin state changes without DOM mutations.
 var same=lastContext&&lastContext.a===c.a&&lastContext.root===c.root&&lastContext.ctl===c.ctl&&lastContext.title===(c.a&&c.a.title);
 if(!force&&observer&&!dirty&&same&&lastPage===signature&&now-lastRead<3000&&normal.indexOf(c.ctl)>=0&&c.a&&catalog.indexOf(c.a.component)>=0)return null;
 var result=snapshot();var value=JSON.stringify(result);lastRead=now;lastPage=signature;lastContext={a:c.a,root:c.root,ctl:c.ctl,title:c.a&&c.a.title};dirty=false;
 if(observer)observer.takeRecords();
 if(!force&&value===lastSnapshot)return null;lastSnapshot=value;return result;
}
window.CinemaNative=Object.freeze({version:1,onlineVersion:1,offlineVersion:1,matchesScope:matchesScope,snapshot:snapshot,readFrame:readFrame,activate:activate,command:command,requestHtml:requestHtml,chrome:chrome,artStart:artStart,artRead:artRead});
})();
