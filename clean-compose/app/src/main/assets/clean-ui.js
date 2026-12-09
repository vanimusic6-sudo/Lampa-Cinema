/* SPDX-License-Identifier: GPL-2.0-only — Clean UI adapter, 2026-12-09.
 * Read presentation state and delegate to the original Lampa event handlers.
 * No network, storage, plugin installation or native privileged actions. */
(function(){
"use strict";
if (window.__lampaCleanUI) return;
let navVersion=0, lastNav=null;
let serial=0, last=null;
let screenSerial=0;const screenIds=new WeakMap();
function screenId(root){if(!screenIds.has(root))screenIds.set(root,++screenSerial);return screenIds.get(root);}
function artwork(node){const raw=node&&(node.currentSrc||node.src);if(!raw)return '';try{const u=new URL(raw);return u.protocol==='https:'&&u.hostname==='image.tmdb.org'&&!u.port&&!u.username&&!u.password&&!u.search&&!u.hash&&/^\/t\/p\/(?:w[0-9]{2,4}|original)\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)$/i.test(u.pathname)?u.href:'';}catch(e){return '';}}
function nativeContent(l,controller){
  if(!window.show_app||!['content','items_line','items_category'].includes(controller.name)||document.body.matches('.settings--open,.selectbox--open,.search--open,.menu--open,.modal--open,.player--open')||document.querySelector('.player.animate,.modal.animate,.selectbox.animate,.settings.animate'))return null;
  const activity=l.Activity.active();const root=document.querySelector('.activity--active');
  if(!activity||!root||!visible(root)||root.classList.contains('activity--load'))return null;
  const kind=activity.component;const rows=[],nodes=[];
  const add=(node,row)=>{nodes.push(node);rows.push(row);};
  const heading=text(document.querySelector('.head__title'))||text({textContent:activity.title})||'Lampa';
  if(kind==='main'||kind==='category'){
    const lines=Array.from(root.querySelectorAll('.items-line')).filter(visible);
    if(!lines.length||lines.length>40)return null;
    for(const line of lines){
      const cards=Array.from(line.querySelectorAll('.card.selector')).filter(visible);
      if(!cards.length)continue;
      const title=text(line.querySelector('.items-line__title'));
      if(!title)continue;
      const more=line.querySelector('.items-line__more.selector');
      add(visible(more)?more:line,{title,section:true,style:visible(more)?'rail-more':'rail'});
      for(const card of cards){
        const label=text(card.querySelector('.card__title'));
        if(!label||card.querySelector('.selector'))continue;
        if(rows.length>=154)break;
        add(card,{title:label,detail:text(card.querySelector('.card__age')),style:'poster',image:artwork(card.querySelector('.card__img'))});
      }
      if(rows.length>=154)break;
    }
    if(rows.filter(r=>r.style==='poster').length<3)return null;
    if(rows.length<154&&kind==='main'&&activity.activity&&activity.activity.component&&activity.activity.component.scroll){add(root,{title:translate('more','More'),style:'load-more'});}
    return {kind:'browse',root,nodes,model:{kind:'browse',title:heading,rows,screen:screenId(root)}};
  }
  if(kind!=='full'||!activity.card||activity.card.adult||activity.card.blocked||activity.card.lgbt)return null;
  const top=root.querySelector('.full-start-new');
  if(!visible(top))return null;
  const title=text(top.querySelector('.full-start-new__title'));
  const buttons=Array.from(top.querySelectorAll('.full-start-new__buttons .selector')).filter(visible);
  if(!title||!buttons.length||buttons.length>30)return null;
  add(top,{title,detail:text(top.querySelector('.full-start-new__details'),400),value:text(top.querySelector('.full-start-new__rate-line'),160),image:artwork(top.querySelector('.full-start-new__img')),style:'hero'});
  for(const b of buttons){
    if(b.querySelector('.selector,input,textarea,button,a,iframe'))return null;
    let label=text(b.querySelector('span')||b);
    if(!label&&b.classList.contains('button--options'))label=translate('title_options','⋯');
    if(!label)return null;
    add(b,{title:label,style:b.matches('.button--play,.button--priority')?'primary':'action'});
  }
  const desc=root.querySelector('.full-descr__text');
  if(visible(desc))add(desc,{title:text(desc,2400),style:'description'});
  return {kind:'detail',root,nodes,model:{kind:'detail',title,rows,screen:screenId(root)}};
}
const text=(node,limit=240)=>node ? (node.textContent||"").replace(/\s+/g," ").trim().slice(0,limit) : "";
const visible=n=>!!n && n.isConnected && !!n.getClientRects().length && getComputedStyle(n).visibility!=="hidden" && !n.closest(".hide,[hidden],[aria-hidden=true]");
const onScreen=n=>{if(!visible(n))return false;const r=n.getBoundingClientRect();return r.width>0&&r.height>0&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth&&Number(getComputedStyle(n).opacity)>0;};
const translate=(key,fallback)=>{try{return window.Lampa.Lang.translate(key)||fallback;}catch(e){return fallback;}};
function project(){
  const l=window.Lampa;
  if(!window.appready || !l || !l.Controller) return null;
  const controller=l.Controller.enabled();
  if(!controller) return null;
  let kind, root, title;
  if(controller.name==="select" && document.body.classList.contains("selectbox--open")){
    kind="select"; root=document.querySelector(".selectbox");
    title=text(root&&root.querySelector(".selectbox__title"));
  }else if(controller.name==="settings" || controller.name==="settings_component"){
    kind=controller.name; root=document.querySelector(".settings__body");
    title=text(document.querySelector(".settings__title"));
  }else if(controller.name==="menu" || (controller.name==="modal" && document.querySelector(".menu-modal .menu"))){
    kind="menu"; root=document.querySelector(".menu-modal .menu")||document.querySelector(".menu");
    title=translate("title_menu","Lampa");
  }else return nativeContent(l,controller);
  if(!visible(root)) return null;
  const nodes=Array.from(root.querySelectorAll(".selector,.settings-param-title")).filter(visible);
  if(!nodes.length || nodes.length>160) return null;
  const rows=[];
  for(const n of nodes){
    if(n.classList.contains("settings-param-title")&&!n.classList.contains("selector")){
      rows.push({title:text(n),section:true}); continue;
    }
    if(n.querySelector(".selector,input,textarea,select,button,iframe,video,a,[contenteditable=true]"))return null;
    if(n.matches("[data-type=input],.settings-param--button") || n.querySelector(".settings-param__value input"))return null;
    let label="",detail="",value="",style="row",checked=false;
    if(kind==="menu"){
      if(!n.classList.contains("menu__item"))return null;
      label=text(n.querySelector(".menu__text")); style="link";
    }else if(kind==="settings"){
      if(!n.classList.contains("settings-folder"))return null;
      label=text(n.querySelector(".settings-folder__name")); style="link";
    }else if(kind==="settings_component"){
      if(!n.classList.contains("settings-param"))return null;
      label=text(n.querySelector(".settings-param__name"));
      detail=text(n.querySelector(".settings-param__descr"));
      const type=n.getAttribute("data-type")||"";
      if(type==="select"||type==="toggle") value=text(n.querySelector(".settings-param__value"),100);
      style=type==="select"||type==="input"?"link":"row";
      if(type==="toggle"){
        // A Lampa toggle can have more than two values; preserve its actual label.
        style="value";
      }
    }else{
      if(!n.classList.contains("selectbox-item")||n.querySelector("img,svg"))return null;
      label=text(n.querySelector(".selectbox-item__title"));
      detail=text(n.querySelector(".selectbox-item__subtitle"));
      if(n.classList.contains("selectbox-item--checkbox")){
        style="check";checked=n.classList.contains("selectbox-item--checked");
      }else if(n.classList.contains("selected")||n.classList.contains("picked")){style="selected";checked=true;}
    }
    if(!label)return null;
    rows.push({title:label,detail,value,style,checked});
  }
  return {kind,root,nodes,model:{kind,title:title||"Lampa",rows,screen:screenId(root)}};
}
function refresh(){
  let p;
  try{p=project();}catch(e){p=null;}
  if(!p){last=null;return null;}
  const signature=JSON.stringify(p.model);
  if(!last||last.root!==p.root||last.signature!==signature||last.nodes.length!==p.nodes.length||p.nodes.some((n,i)=>n!==last.nodes[i])){
    last={root:p.root,nodes:p.nodes,signature,version:++serial,model:p.model};
  }
  return last;
}
function nav(){
  const l=window.Lampa;
  if(!window.appready||!window.show_app||!l||!l.Controller)return null;
  const c=l.Controller.enabled();
  if(!c||!["content","head"].includes(c.name))return null;
  if(document.body.matches(".settings--open,.selectbox--open,.search--open,.menu--open,.modal--open,.player--open")||
     document.querySelector(".player.animate,.modal.animate,.selectbox.animate,.settings.animate"))return null;
  const root=document.querySelector(".navigation-bar");
  if(!onScreen(root))return null;
  const r=root.getBoundingClientRect();
  if(r.height<25||r.height>140||Math.abs(r.bottom-innerHeight)>12||r.width<innerWidth*.8)return null;
  const nodes=Array.from(root.querySelectorAll(".navigation-bar__item")).filter(onScreen);
  if(nodes.length!==4||nodes.map(n=>n.getAttribute("data-action")).join(",")!=="back,main,search,settings")return null;
  const rows=nodes.map(n=>({title:text(n.querySelector(".navigation-bar__label"),64),action:n.getAttribute("data-action")}));
  if(rows.some(r=>!r.title))return null;
  const data={rows,height:r.height,viewportWidth:innerWidth};
  const key=JSON.stringify(data);
  if(!lastNav||lastNav.root!==root||lastNav.key!==key||nodes.some((n,i)=>lastNav.nodes[i]!==n))lastNav={root,nodes,key,version:++navVersion,data};
  return lastNav;
}
function read(){
  const p=refresh(), n=nav();
  if(!n)lastNav=null;
  return JSON.stringify({menu:p?{...p.model,version:p.version}:null,nav:n?{...n.data,version:n.version}:null});
}
function navAction(version,index){
  const n=nav();
  if(!n||n.version!==version||!Number.isInteger(index)||index<0||index>=n.nodes.length)return false;
  n.nodes[index].click();return true;
}
function action(version,index,operation){
  const p=refresh();
  if(!p||p.version!==version)return false;
  if(operation==="back"){window.Lampa.Controller.back();return true;}
  if(p.model.kind==='browse'&&(operation==='menu'||operation==='search')){if(operation==='menu')window.Lampa.Menu.open();else window.Lampa.Search.open();return true;}
  if(!Number.isInteger(index)||index<0||index>=p.nodes.length)return false;
  const row=p.model.rows[index];
  if(row.section&&row.style!=='rail-more')return false;
  if(row.style==='load-more'&&operation==='enter'){
    const active=window.Lampa.Activity.active();const comp=active&&active.activity&&active.activity.component;
    if(!comp||!comp.scroll||comp.destroyed)return false;
    if(comp.loaded&&comp.loaded.length&&typeof comp.scroll.onAnimateEnd==='function')comp.scroll.onAnimateEnd();
    else if(typeof comp.scroll.onEnd==='function')comp.scroll.onEnd();
    return true;
  }
  if(row.style==='hero')return false;
  const n=p.nodes[index];
  if(!visible(n))return false;
  if(operation==="enter"||operation==="long"){
    const e=document.createEvent("Event");
    e.initEvent(operation==="long"?"hover:long":"hover:enter",false,true);
    n.dispatchEvent(e);
    return true;
  }
  return false;
}
window.__lampaCleanUI=Object.freeze({read,action,navAction});
})();