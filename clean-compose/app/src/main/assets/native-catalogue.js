/* SPDX-License-Identifier: GPL-2.0-only
 * Direct catalogue adapter. No HTML selectors, events, credentials or arbitrary URLs.
 * The existing core retains its provider configuration and offline cache.
 */
(function (root) {
  "use strict";
  function create(core, schedule, cancel) {
    let version=0, active=null, timer=null, next=null;
    let state={version:0,status:"idle",source:"tmdb",screen:"home",rows:[],more:false,error:""};
    const validSource=s=>s==="tmdb"||s==="cub";
    const clean=(v,max=240)=>typeof v==="string"?v.trim().slice(0,max):"";
    function permit(){
      const p=core.Account && core.Account.Permit;
      return !!p && !p.child;
    }
    function card(raw,source){
      if(!raw||typeof raw!=="object"||raw.adult||raw.softcore||raw.blocked||raw.lgbt)return null;
      const id=String(raw.id||"");
      if(!/^[1-9][0-9]{0,14}$/.test(id)||raw.media_type==="person")return null;
      const kind=raw.media_type==="tv"||raw.name||raw.first_air_date?"tv":"movie";
      if(!core.Utils||typeof core.Utils.dcma!=="function"||core.Utils.dcma(kind,id))return null;
      const title=clean(raw.title||raw.name);
      if(!title)return null;
      const poster=typeof raw.poster_path==="string"&&/^\/[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)$/i.test(raw.poster_path)?raw.poster_path:"";
      let image="";
      if(poster){
        try{
          const u=new URL(core.Api.img(poster,"w500"));
          if(u.protocol==="https:"&&u.hostname==="image.tmdb.org"&&!u.port&&!u.username&&!u.password&&!u.search&&!u.hash)image=u.href;
        }catch(_){}
        if(!image)image="https://image.tmdb.org/t/p/w500"+poster;
      }
      return {id,kind,source:validSource(raw.source)?raw.source:source,title,
        date:clean(raw.release_date||raw.first_air_date,10),image,
        overview:clean(raw.overview,1600),rating:Number.isFinite(raw.vote_average)?Math.max(0,Math.min(10,raw.vote_average)):0};
    }
    function rows(input,source){
      if(!permit()||!Array.isArray(input))return [];
      return input.slice(0,24).map(r=>{
        if(!r||!Array.isArray(r.results)||r.type==="person")return null;
        const seen=new Set();
        const cards=r.results.slice(0,40).map(c=>card(c,source)).filter(c=>{
          if(!c)return false;
          const key=c.source+":"+c.kind+":"+c.id;
          if(seen.has(key))return false;
          seen.add(key);return true;
        });
        return cards.length?{title:clean(r.title)||"Каталог",cards}:null;
      }).filter(Boolean);
    }
    function finish(token,patch){
      if(active!==token)return;
      if(timer!==null)cancel(timer);
      timer=null;active=null;
      state={...state,...patch,version:++version};
    }
    function begin(screen,source,append=false){
      if(timer!==null)cancel(timer);
      const token={};
      active=token;
      state={version:++version,status:append?"paging":"loading",source,screen,rows:append?state.rows:[],more:false,error:""};
      timer=schedule(()=>finish(token,{status:"error",error:"timeout",more:false}),25000);
      return token;
    }
    function home(source){
      if(!validSource(source))return false;
      next=null;
      const token=begin("home",source);
      if(!permit()){finish(token,{status:"error",error:"profile"});return true;}
      try{
        const more=core.Api.main({source,url:"",page:1},data=>{
          const result=rows(data,source);
          finish(token,{status:result.length?"ready":"empty",rows:result,more:typeof next==="function"});
        },()=>finish(token,{status:"error",error:"provider"}));
        if(typeof more==="function"&&(active===token||state.source===source&&state.screen==="home"&&state.status==="ready")){
          next=more;
          if(active===null&&state.status==="ready")state={...state,more:true,version:++version};
        }
      }catch(_){finish(token,{status:"error",error:"provider"});}
      return true;
    }
    function loadMore(){
      if(active||state.screen!=="home"||!state.more||typeof next!=="function"||!permit())return false;
      const source=state.source,previous=state.rows,load=next,token=begin("home",source,true);
      try{
        load(data=>{
          const incoming=rows(data,source);
          const combined=previous.concat(incoming).slice(0,48);
          finish(token,{status:"ready",rows:combined,more:incoming.length>0&&combined.length<48});
        },()=>finish(token,{status:"ready",rows:previous,more:false}));
      }catch(_){finish(token,{status:"error",rows:previous,error:"provider"});}
      return true;
    }
    function search(query){
      query=clean(query,100);
      if(!query)return false;
      next=null;
      const token=begin("search","tmdb");
      if(!permit()){finish(token,{status:"error",error:"profile"});return true;}
      try{
        core.Api.search({query},data=>{
          const result=rows([data&&data.movie,data&&data.tv],"tmdb");
          finish(token,{status:result.length?"ready":"empty",rows:result});
        });
      }catch(_){finish(token,{status:"error",error:"provider"});}
      return true;
    }
    function library(){
      next=null;
      const token=begin("library",state.source);
      if(!permit()){finish(token,{status:"error",error:"profile"});return true;}
      try{
        const result=rows([
          {title:"Закладки",results:core.Favorite.get({type:"book"})},
          {title:"История",results:core.Favorite.get({type:"history"})}
        ],state.source);
        finish(token,{status:result.length?"ready":"empty",rows:result});
      }catch(_){finish(token,{status:"error",error:"provider"});}
      return true;
    }
    function read(){
      if(!permit()&&state.rows.length){
        next=null;active=null;if(timer!==null)cancel(timer);timer=null;
        state={...state,rows:[],more:false,status:"error",error:"profile",version:++version};
      }
      return JSON.stringify(state);
    }
    return Object.freeze({home,loadMore,search,library,read});
  }
  if(typeof module==="object"&&module.exports){module.exports=create;return;}
  if(root.__nativeCatalogue||!root.Lampa||!root.appready||!root.show_app)return;
  root.__nativeCatalogue=create(root.Lampa,root.setTimeout.bind(root),root.clearTimeout.bind(root));
})(typeof window==="object"?window:globalThis);
