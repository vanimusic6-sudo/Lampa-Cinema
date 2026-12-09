/* SPDX-License-Identifier: GPL-2.0-only — Clean UI adapter, 2026-12-09.
 * Read presentation state and delegate to the original Lampa event handlers.
 * No network, storage, plugin installation or native privileged actions. */
(function(){
"use strict";
if (window.__lampaCleanUI) return;
let navVersion=0, lastNav=null;
let serial=0, last=null;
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
  }else return null;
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
  return {kind,root,nodes,model:{kind,title:title||"Lampa",rows}};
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
  if(!Number.isInteger(index)||index<0||index>=p.nodes.length||p.model.rows[index].section)return false;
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