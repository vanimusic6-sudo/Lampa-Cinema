/* Capsule Online 0.30.82 — unified Skaz films and curated series, energy-conscious UI.
 * Source credit: Skaz online/Lampac; community mirror used for reference:
 * https://github.com/voipoddsns/voipoddsns.github.io/blob/main/plugins/lampa_plugins/o.js
 * Third-party upstream licensing has not been established.
 */
/* CAPSULE EMBEDDED ONLINE CORE START */
(function() {
if(window.capsule_amedia_core_plugin){
  // Lampa cannot hot-swap an already registered video component. Without
  // this warning a cached old plugin silently continues to run.
  try{
    if(window.__capsuleOnlineVersion!=='0.30.82' &&
       Lampa.Noty&&typeof Lampa.Noty.show==='function')
      Lampa.Noty.show('Capsule Online: для обновления полностью перезапустите Lampa');
  }catch(ignore){}
  return;
}
window.__capsuleOnlineVersion='0.30.82';
var dd = Lampa.Storage.get('skazonline_servers') == true ? 'cf' : '';
var vybor = [3,4,5,7].map(function(number){
  return 'https://online' + dd + number + '.skaz.tv/';
});
var skazBridgeOrigin = vybor[0].slice(0,-1);
var randomIndex = Math.floor(Math.random() * vybor.length);
var randomUrl = vybor[randomIndex];

  var Defined = {
    api: 'lampac',
    localhost: randomUrl,
    apn: ''
  };

  
  // Native Cinema owns device approval. Never overwrite the separate CUB account.
  // This module keeps Skaz credentials only in memory; the Android Keystore
  // protects the persisted approval. No credential is exported in snapshots.
  var skazApproval={email:'',key:'',uid:''};
  var skazApprovalRevision=0;
  Object.defineProperty(window,'__capsuleSetSkazApproval',{
    configurable:false,writable:false,value:function(value){
      if(!value||typeof value!=='object'||typeof value.uid!=='string'||!/^[a-f0-9]{8}$/.test(value.uid))return false;
      var email=value.email,key=value.key;
      if(typeof email!=='string'||typeof key!=='string'||email.length>254||key.length>2048||/[\s\u0000-\u001f\u007f]/.test(email+key)||email&& !/^[^@]+@[^@]+$/.test(email)||!email&&key)return false;
      if(email===skazApproval.email&&key===skazApproval.key&&value.uid===skazApproval.uid)return true;
      skazApproval={email:email,key:key,uid:value.uid};
      skazApprovalRevision++;
      responseMemory=Object.create(null);responseMemoryOrder=[];
      return true;
    }
  });
  
  // Personal-use embedded profile. No downloaded executable code and no
  // server-directed native request relay. Direct authorized provider flows
  // remain the original Capsule Online implementation.
  function ensureRchBridge(challenge, callback){
    callback(false);
  }
  function readRchChallenge(payload){
    if(payload&&typeof payload==='object')
      return payload.rch===true?payload:null;
    if(typeof payload!=='string'||payload.length>16000||
        !/^\s*\{/.test(payload))return null;
    try{
      var object=JSON.parse(payload);
      return object&&object.rch===true?object:null;
    }catch(ignore){return null;}
  }

  // Protect account data from third-party URLs advertised by providers.
  function skazCredentialTarget(url){
    if(typeof url!=='string'||url.length>8192)return false;
    try{
      var parsed=new URL(skazHttpsUrl(url));
      return parsed.protocol==='https:'&&!parsed.username&&!parsed.password&&
        (!parsed.port||parsed.port==='443')&&
        /^(?:skaz\.tv|www\.skaz\.tv|online(?:cf)?[3457]\.skaz\.tv)$/i.test(parsed.hostname);
    }catch(error){return false;}
  }
  function skazAuthHeaders(url){
    var target=skazHttpsUrl(url);
    if(!/^https:\/\//i.test(target)||!skazCredentialTarget(target))return {};
    // The official activation returns a separate skaz_account_key. It is NOT
    // an AES-GCM transport key. Do not send it in X-Kit-AesGcm.
    var transportKey=Lampa.Storage.get('aesgcmkey','');
    return typeof transportKey==='string'&&transportKey&&transportKey.length<=2048&&!/[\r\n]/.test(transportKey)?{'X-Kit-AesGcm':transportKey}:{};
  }
  function account(url) {
    url=skazHttpsUrl(url);
    if(!/^https:\/\//i.test(url)||!skazCredentialTarget(url))return url;
    if (url.indexOf('account_email=') == -1) {
      var email = skazApproval.email;
      if (email) url = Lampa.Utils.addUrlComponent(url, 'account_email=' + encodeURIComponent(email));
    }
    if (url.indexOf('uid=') == -1) {
      var uid = skazApproval.uid;
      if (uid) url = Lampa.Utils.addUrlComponent(url, 'uid=' + encodeURIComponent(uid));
    }
    if (url.indexOf('token=') == -1) {
      var token = '';
      if (token != '') url = Lampa.Utils.addUrlComponent(url, 'token=');
    }
    // A closed local profile does not reuse old remote-bridge connection IDs.
    return url;
  }
  
  var Network = Lampa.Reguest;
  // Provider markup is untrusted. Parse it outside the active application.
  function skazSafeMenuRoot(html){
    var isolated=null;
    try{
      if(typeof document!=='undefined'&&document.implementation&&
          document.implementation.createHTMLDocument)
        isolated=document.implementation.createHTMLDocument('Capsule provider');
      else if(typeof DOMParser!=='undefined')
        isolated=new DOMParser().parseFromString('','text/html');
    }catch(ignore){}
    if(!isolated)return $('<div></div>');
    var node=isolated.createElement('div');
    try{
      if($.parseHTML){
        ($.parseHTML(html,isolated,false)||[]).forEach(function(child){
          node.appendChild(child);
        });
      }else node.innerHTML=html;
      var denied=node.querySelectorAll(
        'script,iframe,frame,object,embed,link,base,meta,form,template');
      for(var i=denied.length-1;i>=0;i--)
        denied[i].parentNode.removeChild(denied[i]);
      var elements=node.querySelectorAll('*');
      for(var j=0;j<elements.length;j++){
        for(var k=elements[j].attributes.length-1;k>=0;k--){
          var attr=elements[j].attributes[k],
              value=String(attr.value||'').trim();
          if(/^on/i.test(attr.name)||/^(?:srcdoc|formaction)$/i.test(attr.name)||
              /^(?:href|src|action)$/i.test(attr.name)&&
              /^(?:javascript|data):/i.test(value))
            elements[j].removeAttribute(attr.name);
        }
      }
    }catch(ignore){return $('<div></div>');}
    return $(node);
  }

  // Short-lived, bounded RAM-only catalog/menu cache. Never persist URLs or
  // cache signed streams; all entries die when Lampa restarts.
  var responseMemory=Object.create(null),responseMemoryOrder=[];
  function responseCacheKey(kind,url){return kind+'|'+String(url||'');}
  function responseRead(kind,url){
    var key=responseCacheKey(kind,url),entry=responseMemory[key];
    if(!entry)return null;
    if(entry.until<Date.now()){delete responseMemory[key];return null;}
    return entry.payload;
  }
  function responseRemember(kind,url,payload,ttl){
    var address=String(url||''),key=responseCacheKey(kind,address);
    if(!address||/(?:[?&](?:sig|signature|token|hash|hmac|expires|exp|auth)=)/i.test(address))
      return;
    if(!payload||typeof payload!=='object'&&typeof payload!=='string')return;
    if(payload.accsdb||payload.rch||typeof payload==='string'&&
        (payload.length<30||payload.length>700000))return;
    // Never remember a cold-start failure page as a playable provider menu.
    if((kind==='series_html'||kind==='film_text')&&
        (typeof payload!=='string'||!/data-json\s*=/i.test(payload)))
      return;
    if(!responseMemory[key])responseMemoryOrder.push(key);
    responseMemory[key]={payload:payload,until:Date.now()+ttl};
    while(responseMemoryOrder.length>28)
      delete responseMemory[responseMemoryOrder.shift()];
  }


  // Read both legacy JSON-string and current object preferences for every
  // entry point: series component and full-card button share this helper.
  function readClarificationStore(){
      var stored=Lampa.Storage.get('clarification_search',{});
      if(typeof stored==='string'){
        try{stored=JSON.parse(stored);}catch(e){stored={};}
      }
      return stored&&typeof stored==='object'&&!Array.isArray(stored)?stored:{};
    }
    
  // Shared by the full-card launch button and the online screen.
    function isEpisodeMedia(movie){
      if(!movie)return false;
      // Direct evidence from source catalog overrides mislabeled Lampa tags.
      if(movie.__csoForceSeries===true)return true;
      if(movie.__csoForceMovie===true)return false;
      // Explicit Lampa media type wins over mixed or recycled metadata.
      if(movie.media_type==='movie'||movie.type==='movie')return false;
      if(movie.media_type==='tv'||movie.type==='tv')return true;
      if(Number(movie.number_of_seasons)>0)return true;
      return !!(movie.name&&!movie.title&&!movie.release_date);
    }

    function balanserName(row) {
      var id=String(row&&row.balanser||'').toLowerCase().trim();
      var name=String(row&&row.name||'').toLowerCase().trim();
      if(/^(?:мир\s*кино|mir\s*kino|mirkino)\s*[-.]?\s*z\b/.test(name)||
          /^(?:mirkino|mirkinoz|mir-kino(?:-z)?|mir_kino(?:_z)?|mirkino-z)$/.test(id))
        return 'mirkinoz';
      // A Skaz alias can identify the HDRezka provider as "rezka" while
      // its human-readable name correctly says HDRezka. Prefer that
      // unambiguous identity before checking the technical balancer key.
      if(/^hd\s*[-.]?\s*rezka\b/.test(name))return 'hdrezka';
      if(id)return id;
      if(/^(?:мир\s*кино|mir\s*kino|mirkino)\s*[-.]?\s*z\b/i.test(name))
        return 'mirkinoz';
      if(/^(?:кпу|kpu|кинопаб)$/i.test(name)||id==='kpu')return 'kinopub';
      if(/^skaz\s+tv\b/.test(name))return 'skaztv';
      return name.split(/[\s.:/-]+/)[0];
    }
    window.__capsuleSerialKey=balanserName;

    function automaticSelectionEnabled(){
      var value=Lampa.Storage.get('capsule_skaz_online_auto',true);
      return value!==false&&value!=='false'&&value!==0&&value!=='0';
    }
    function forbiddenVoice(value){
      var label=String(value||'').toLowerCase().replace(/ё/g,'е');
      return /dragon\s*[-_.]?\s*money(?:\s*studio)?|драгон\s*мани|драгонмани|(?:1x(?:bet|slots)|1win|joycasino|melbet|mostbet|vavada|pin[ -]?up|betboom|parimatch|leonbet|stake\s*casino|казино\s*онлайн)|(?:рекламн(?:ая|ый|ое)|промокод|промо\s*код|sponsored\s*(?:voice|dub|studio)|букмекерск(?:ая|ий))/i.test(label);
    }
    window.__capsuleNoAdVoice=forbiddenVoice;
    window.__capsuleLang={
      current:playbackLanguage,detect:sourceLanguage,
      accepted:languageAccepted
    };
    // Source order is a deterministic tie-break, NEVER a substitute for
    // the language, actual stream resolution, or requested voice.
    // 'КПУ' is the KinoPub source family (Skaz may call it "kpu").
    function filmSourceFamily(row){
      var id=balanserName(row),name=String(row&&row.name||'').toLowerCase();
      if(isMirKinoZ(row)||
          /^(?:mirkino|mirkinotv|mir[-_]?kino(?:[-_]?(?:z|4k|tv))?)$/i.test(id)||
          /^(?:мир\s*кино|mir\s*kino|mirkino)(?:\s*[-.]?\s*(?:z|4k))?(?:\s|$)/i.test(name))
        return 'mirkinoz';
      if(/^(?:hdrezka|hdrezkatv|hd-rezka|hdrezka-tv|rezkaprem|rezkapremium|rhsprem-rezka)$/.test(id)||
          /^hd\s*[-.]?\s*rezka/.test(name))
        return 'hdrezka';
      if(/^(?:rezka|rezkatv)$/.test(id))return 'rezka';
      if(/^(?:alloha|allohatv)$/.test(id))return 'alloha';
      if(/^(?:rc\/)?(?:filmix|filmixtv|fxapi)$/.test(id))return 'filmix';
      if(/^(?:kinopub|kinopubtv|kpu|kpu-tv|kpu_tv|kp|kinopubpro)$/.test(id)||
          /^(?:кинопаб|кино\s*паб|kpub|kinopub|кпу)(?:\b|\s|$)/i.test(name))
        return 'kinopub';
      if(/^(?:collaps|collaps-dash|collapsdash)$/.test(id))return 'collaps';
      if(/^(?:kodik|kodiktv)$/.test(id))return 'kodik';
      if(/^(?:redheadsound|redheadsoundtv|rhsprem|rc\/rhs|rhs|rhs-premium|rhspro)$/.test(id)||
          /^(?:r\.?h\.?s\.?|red\s*[-.]?\s*head\s*[-.]?\s*sound|ред\s*хед\s*саунд|рхс)(?:\b|\s|$)/i.test(name))
        return 'redheadsound';
      if(/^(?:vibix|vibixtv)$/.test(id))return 'vibix';
      return /^skaz/.test(id)?'skaztv':id;
    }
    // Automatic film search has one deterministic mode.
    function filmKidsMode(){
      var enabled=Lampa.Storage.get('capsule_skaz_online_kids',false);
      return enabled===true||enabled==='true'||enabled===1||enabled==='1';
    }
    function filmKidsVoiceBlocked(value){
      if(!filmKidsMode())return false;
      var label=String(value||'').toLowerCase().replace(/ё/g,'е');
      // Use explicit labels, never assume every cartoon dub is safe.
      return /кубик\s*(?:в\s*)?кубе|kubik\s*v\s*kube|rezka\s*18\s*\+|(?:hd\s*)?резка\s*18\s*\+|(?:18\s*\+|21\s*\+|18\s*плюс|adult|uncensored|без\s*цензуры|без\s*купюр|uncut|ненормативн|нецензурн|с\s*матом|матерн|эротик|xxx|r-rated|nc-17|пародийн\w*\s*перевод)/i.test(label);
    }
    function filmSettingAllowed(key){
      var value=Lampa.Storage.get('capsule_skaz_online_'+key,true);
      if(value===false||value===0)return false;
      return !/^(?:false|0|off|no|disabled|disable|выключено|отключено|запрещено)$/i.test(
        String(value===null||value===undefined?'true':value).trim());
    }
    function filmVoiceCategory(label){
      var text=String(label||'').toLowerCase().replace(/ё/g,'е').trim();
      if(!text)return '';
      // Quality, season and episode folders do not describe a translation.
      if(/^(?:сезон|season|серия|episode|episodes?|качество|quality|серии)(?:\s|[:№#.-]|$)/i.test(text)||
          /^\d{1,3}\s*(?:серия|season|episode|эпизод|сезон)/i.test(text)||
          /^(?:[\d\s.,+/-]*|(?:4k|uhd|2k|fhd|full\s*hd|hd|sd|hdr|dolby\s*vision|\d{3,4}\s*[pр])(?:\s*(?:hdr\d*\+?|dolby\s*vision|hevc|x265|av1|dv))*)$/i.test(text))
        return '';
      if(/red[\s._-]*head[\s._-]*sound|\brhs\b|ред[\s._-]*хед[\s._-]*саунд|рхс/.test(text))return 'rhs';
      if(/(?:rezka|резка|hdrezka|hd[\s.-]*резка)[^\n]{0,20}18\s*\+/.test(text))return 'rezka18';
      if(/дубл(?:ир(?:ован|ов)|я[жг]|еж|\.)|дублирован|пифагор|невафильм|официальн.*дубл|кинотеатральн/.test(text))return 'dub';
      if(/lost[\s._-]*film|лост[\s._-]*фильм/.test(text))return 'lostfilm';
      if(/tv[\s._-]*shows?|тв[\s._-]*шоу|твшоу/.test(text))return 'tvshows';
      if(/кубик\s*(?:в\s*)?кубе|kubik\s*v\s*kube/.test(text))return 'kubik';
      if(/\bgoblin\b|гоблин|(?:дмитри[йя]\s*)?пучков|\b(?:dmitry|dmitriy|dmitri)\s*puchkov\b|божья\s*искра/.test(text))return 'goblin';
      if(/(?:rezka|резка|hdrezka|hd[\s.-]*резка)/.test(text))return 'rezka';
      if(/оригинал(?:ьн[а-я]*)?\s*(?:дорожк|звук)|\boriginal\b|без\s*перевода|английск|\benglish\b/.test(text))return 'original';
      if(/любительск|одноголос|нейросет|авторск|пародийн/.test(text))return 'amateur';
      return 'other';
    }
    function filmVoiceBlocked(value){
      if(forbiddenVoice(value)||filmKidsVoiceBlocked(value))return true;
      var text=String(value||'').toLowerCase().replace(/ё/g,'е');
      // A mixed title like "Гоблин / Дублированный" must respect BOTH
      // exclusions, not only the first category in the ranking regex.
      if(!filmSettingAllowed('voice_goblin')&&
          /\bgoblin\b|гоблин|(?:дмитри[йя]\s*)?пучков|\b(?:dmitry|dmitriy|dmitri)\s*puchkov\b|божья\s*искра/.test(text))
        return true;
      var category=filmVoiceCategory(value);
      return !!category&&!filmSettingAllowed('voice_'+category);
    }
    function filmVoiceRestrictionsActive(){
      return ['rhs','dub','lostfilm','rezka','tvshows','kubik','rezka18',
        'goblin','original','amateur','other'].some(function(category){
        return !filmSettingAllowed('voice_'+category);
      });
    }
    function filmVoiceIdentityKnown(label){
      var text=String(label||'').trim();
      if(!text||/^(?:неизвестно|неизвестная|unknown|без названия|no voice|n\/a|по умолчанию|default|авто|auto)$/i.test(text))
        return false;
      return !!filmVoiceCategory(text);
    }
    function filmPlaybackVoiceKnown(file,voice,stream){
      if(filmVoiceIdentityKnown(voice))return true;
      var props=['voice_name','translate_voice','voice','voice_title','voiceName',
        'voiceLabel','voice_label','translation','translate','translator',
        'studio','dub','dubbing','audio_name','audio_title','track_name'];
      return [file,stream].some(function(row){
        if(!row||typeof row!=='object')return false;
        return props.some(function(prop){
          var v=row[prop];
          return typeof v==='string'&&filmVoiceIdentityKnown(v)||
            !!(v&&typeof v==='object'&&
              typeof v.name==='string'&&filmVoiceIdentityKnown(v.name));
        });
      });
    }
    function filmVoiceTitleBlocked(value){
      // A generic film title is not evidence of an 'Other' translation.
      // The actual voice metadata is checked independently.
      if(forbiddenVoice(value)||filmKidsVoiceBlocked(value))return true;
      var category=filmVoiceCategory(value);
      return !!category&&category!=='other'&&!filmSettingAllowed('voice_'+category);
    }
    function filmAdMarked(item){
      if(!item||typeof item!=='object')return false;
      function present(value){
        return value===true||value===1||value==='true'||
          !!(value&&typeof value==='object'&&
            (value.url||value.vast||value.tag||value.src));
      }
      return present(item.vast)||present(item.preroll)||
        present(item.pre_roll)||present(item.advertisement)||
        present(item.ads)||present(item.has_ads);
    }
    function filmSourceEnabled(row){
      var family=automaticProviderFamily(typeof row==='string'?
        {balanser:row}:row);
      return !family||filmSettingAllowed('source_'+family);
    }
    // Studios may be identified only on a folder or the signed stream.
    function filmVoiceFieldsBlocked(item){
      if(!item)return false;
      if(typeof item==='string')return filmVoiceBlocked(item);
      if(typeof item!=='object')return false;
      var fields=['voice_name','translate_voice','voice','voice_title',
        'voiceName','voiceLabel','voice_label','translation','translate',
        'translator','studio','dub','dubbing','audio_name','audio_title',
        'audio_track','track_name','sound_name'];
      return fields.some(function(field){
        var v=item[field];
        if(typeof v==='string')return filmVoiceBlocked(v);
        if(Array.isArray(v))return v.some(function(x){
          return typeof x==='string'&&filmVoiceBlocked(x);
        });
        return v&&typeof v==='object'&&typeof v.name==='string'&&
          filmVoiceBlocked(v.name);
      })||filmVoiceTitleBlocked(item.text||'');
    }
    function filmPlaybackAllowed(provider,file,voice,stream,finalCheck,manual){
      if((!manual&&!filmSourceEnabled(provider))||filmVoiceBlocked(voice)||
         filmVoiceFieldsBlocked(file)||filmVoiceFieldsBlocked(stream)||
         filmAdMarked(file)||filmAdMarked(stream))return false;
      // Most serial episode cards omit the translation field. Turning off
      // Goblin must not make every otherwise-available episode disappear.
      // Explicitly banned studios are still rejected from every populated
      // metadata field, inherited voice and signed stream response.
      // 'Другие / неизвестные' is the dedicated strict unknown-voice switch.
      if(finalCheck&&!filmSettingAllowed('voice_other')&&
          !filmPlaybackVoiceKnown(file,voice,stream))return false;
      return true;
    }
    function filmFolderAllowed(provider,row,voice){
      // A folder advertises a provider's capabilities; a generic ads/VAST
      // field here is not evidence that every child stream has preroll.
      // Final playable rows still pass the stricter filmPlaybackAllowed check.
      if(!filmSourceEnabled(provider)||filmVoiceBlocked(voice)||
         filmVoiceFieldsBlocked(row))return false;
      return true;
    }
    function filmMinimumQuality(){
      var value=String(Lampa.Storage.get('capsule_skaz_online_min_quality','any'));
      return /^(?:480|720|1080|2160)$/.test(value)?Number(value):0;
    }
    // The third movie source is a replacement, never a fourth request.
    // Three permanent series sources; movie third-source selector is separate.
    var SERIES_PRIMARY=['alloha','hdrezka','filmix'];
    var SERIES_FAMILIES=SERIES_PRIMARY.slice();
    var SERIES_CHECK_ORDER=SERIES_PRIMARY.slice();
    function filmThirdSource(){
      return String(Lampa.Storage.get(
        'capsule_skaz_online_film_third_source','filmix'))==='mirkinoz'?
        'mirkinoz':'filmix';
    }
    // Session-local health: never store URLs, credentials or account details.
    var csoAdaptive={movie:{failures:[],until:0,promoted:'',promotionUntil:0,quality:Object.create(null),failed:Object.create(null)},
      series:{failures:[],until:0,promoted:'',promotionUntil:0,quality:Object.create(null),failed:Object.create(null)}};
    var csoAdaptiveTrial='';
    function csoAdaptiveBlocked(mode,now){
      return csoAdaptive[mode].until>(now===undefined?Date.now():now);
    }
    function csoAdaptiveNote(mode,family,key,ok,height,now){
      var state=csoAdaptive[mode],time=now===undefined?Date.now():now;
      if(!family||!key)return;
      if(ok){
        if(height>0)state.quality[family]=Math.max(0,Math.min(4320,Number(height)||0));
        delete state.failed[family];return;
      }
      state.failed[family]=time+3*60*1000;
      if(family!=='alloha')return;
      state.failures=state.failures.filter(function(row){return time-row.time<10*60*1000&&row.key!==key;});
      state.failures.push({key:key,time:time});
      if(state.failures.length>32)state.failures.shift();
      if(state.failures.length>=2)state.until=time+20*60*1000;
    }
    function csoAdaptivePromote(mode,family,height,now){
      var state=csoAdaptive[mode],time=now===undefined?Date.now():now;
      if(!csoAdaptiveBlocked(mode,time)||!family||family==='alloha'||
          height<Math.max(720,filmMinimumQuality())||height>filmQualityCeiling())return false;
      var base=mode==='series'?SERIES_PRIMARY:['alloha','hdrezka',filmThirdSource()];
      if(base.indexOf(family)>=0)return false;
      state.promoted=family;state.promotionUntil=time+15*60*1000;return true;
    }
    function csoAdaptiveOrder(mode){
      var base=mode==='series'?SERIES_PRIMARY.slice():['alloha','hdrezka',filmThirdSource()],
          state=csoAdaptive[mode];
      if(!csoAdaptiveBlocked(mode))return base;
      base=base.filter(function(key){return key!=='alloha';});
      if(state.promoted&&state.promotionUntil>Date.now()&&filmSourceEnabled(state.promoted)&&
          !(state.failed[state.promoted]>Date.now()))base.push(state.promoted);
      return base;
    }
    function csoReserveRank(row,mode){
      var key=automaticProviderFamily(row),state=csoAdaptive[mode],
          quality=filmDeclaredQuality(row).height,
          order=['filmix','mirkinoz','kinopub','collaps','vibix','redheadsound','videoseed','hdvb','kodik'];
      var pos=order.indexOf(key);
      return Math.max(quality,state.quality[key]||0)*100+(pos<0?0:order.length-pos);
    }
    function csoReserveRows(rows,mode,excluded){
      return (rows||[]).filter(function(row){
        var family=automaticProviderFamily(row),state=csoAdaptive[mode];
        return !!(family&&/^[a-z0-9_-]{1,40}$/.test(family)&&
          !excluded[family]&&family!=='alloha'&&
          !(state.failed[family]>Date.now())&&filmSourceEnabled(row)&&
          !forbiddenVoice(row.name||'')&&row.show!==false&&row.show!=='false'&&
          skazCredentialTarget(filmSkazUrl(row.url))&&csoSafeAutoTarget(row.url));
      }).sort(function(a,b){return csoReserveRank(b,mode)-csoReserveRank(a,mode);});
    }
    function filmSourceOrder(){return csoAdaptiveOrder('movie');}
    // A trial may provide episodes but cannot take ownership of the series index.
    function seriesCatalogOrder(){
      var order=SERIES_PRIMARY.filter(function(key){return key!=='alloha'||!csoAdaptiveBlocked('series');});
      if(csoAdaptiveBlocked('series'))order.push('alloha');
      return order;
    }
    function seriesAutoOrder(){
      var order=csoAdaptiveOrder('series');
      if(csoAdaptiveBlocked('series')&&order.length<3&&csoAdaptiveTrial&&
          filmSourceEnabled(csoAdaptiveTrial)&&!(csoAdaptive.series.failed[csoAdaptiveTrial]>Date.now()))order.push(csoAdaptiveTrial);
      return order;
    }
    // Skaz publishes its source list in stages. The first lite/events response
    // is NOT a completed catalogue, and lifeevents may have multiple updates.
    // Finish discovery only after all advertised, enabled families have URLs or
    // after a bounded series of live checks. Never cache partial status lists.
    // Lampac's actual /lite/rezka adapter reports balanser:"rezka".
    // Normalize this alias ONLY in automatic discovery; direct manual
    // source URLs and the original underlying provider remain unchanged.
    function automaticProviderFamily(row){
      var family=filmSourceFamily(row);
      return family==='rezka'?'hdrezka':family;
    }
    function providerCoverage(rows,serial){
      var expected=(serial?csoAdaptiveOrder('series'):filmSourceOrder()).filter(function(key){
        return filmSourceEnabled({balanser:key});
      }),found=Object.create(null);
      (Array.isArray(rows)?rows:[]).forEach(function(row){
        if(!row||!filmValidUrl(row.url,true))return;
        var family=automaticProviderFamily(row);
        if(expected.indexOf(family)>=0)found[family]=true;
      });
      return {complete:expected.every(function(key){return !!found[key];}),
        found:expected.filter(function(key){return !!found[key];}),
        missing:expected.filter(function(key){return !found[key];})};
    }
    // Lampac Online: lite/events?life=true starts parallel checks and yields
    // memkey; lifeevents?memkey=...&seen=N long-polls cumulative results.
    // Only ready:true (or all requested families settled) means completion.
    function discoverProviderUpdates(initial,memkey,makeUrl,serial,callback){
      var merged=(Array.isArray(initial)?initial:[]).slice(),
          id=String(memkey||''),start=Date.now(),seen=0,attempts=0,
          stopped=false,request=null,watchdog=null,delay=null,deadline=null,
          ready=false,pending=[],tasks=0,hasReady=false,emptyTasks=0,
          // Auto mode only waits for the explicitly selected provider set.
          MAX_WAIT=9500,pendingKnown=false;
      function append(rows){
        if(!Array.isArray(rows))return;
        rows.forEach(function(row){
          if(!row||typeof row!=='object')return;
          var key=filmSourceFamily(row)+'|'+String(row.url||''),
              i=merged.findIndex(function(old){
                return old&&filmSourceFamily(old)+'|'+String(old.url||'')===key;
              });
          if(i<0)merged.push(row);else merged[i]=row;
        });
      }
      function finish(reason){
        if(stopped)return;
        stopped=true;
        clearTimeout(watchdog);clearTimeout(delay);clearTimeout(deadline);
        if(request)try{request.clear();}catch(ignore){}
        var coverage=providerCoverage(merged,serial),
            info={reason:reason,ready:ready,hasReady:hasReady,
              pending:pending.slice(),tasks:tasks,seen:seen,
              attempts:attempts,elapsed:Date.now()-start,
              found:coverage.found,missing:coverage.missing,
              complete:coverage.complete};
        var desired=serial?csoAdaptiveOrder('series'):filmSourceOrder();
        var positive=desired.filter(function(key){
          return merged.some(function(row){
            return row&&automaticProviderFamily(row)===key&&
              row.show!==false&&row.show!=='false'&&
              filmValidUrl(row.url,true);
          });
        });
        var negative=coverage.found.filter(function(key){
          return positive.indexOf(key)<0;
        });
        window.__capsuleCatalogLastScan={
          media:serial?'series':'movie',reason:reason,ready:ready,
          pendingCount:pending.length,tasks:tasks,seen:seen,
          attempts:attempts,elapsed:info.elapsed,
          found:coverage.found,missing:coverage.missing,
          serverConfirmed:positive,serverUnconfirmed:negative,
          complete:coverage.complete
        };
        callback(merged,info);
      }
      function poll(){
        if(stopped)return;
        if(!id)return finish('no_memkey');
        if(Date.now()-start>=MAX_WAIT)return finish('deadline');
        attempts++;
        var req=new Network(),settled=false,path=makeUrl(id),
            url=path+(path.indexOf('?')>=0?'&':'?')+'seen='+seen;
        request=req;
        watchdog=setTimeout(function(){
          try{req.clear();}catch(ignore){}
          receive(null);
        },4650);
        function receive(data){
          if(settled||stopped)return;
          settled=true;clearTimeout(watchdog);watchdog=null;
          if(request===req)request=null;
          try{req.clear();}catch(ignore){}
          var previous=seen;
          if(data&&typeof data==='object'){
            if(data.accsdb)return finish('access_denied');
            if(Array.isArray(data.online)){
              append(data.online);
              seen=Math.max(seen,data.online.length);
            }
            if(typeof data.ready==='boolean'){
              hasReady=true;ready=data.ready;
            }
            if(typeof data.tasks==='number')tasks=data.tasks;
            if(Array.isArray(data.pending)){
              pending=data.pending.slice();pendingKnown=true;
            }
            if(data.memkey)id=String(data.memkey);
            if(data.ready===true)return finish('ready');
            // Lampac returns a finalized row for EACH provider (even
            // show:false) as soon as its check completes. There is no
            // "pending" array in the official lifeevents JSON. Stop
            // waiting for irrelevant providers once ours have settled.
            var mode=serial?'series':'movie',desiredNow=csoAdaptiveOrder(mode),
                excluded=Object.create(null);
            (serial?SERIES_PRIMARY:['alloha','hdrezka',filmThirdSource()]).forEach(function(k){excluded[k]=true;});
            var needReserve=csoAdaptiveBlocked(mode)&&desiredNow.length<3&&
              !csoReserveRows(merged,mode,excluded).length;
            if(data.ready===false&&!needReserve&&providerCoverage(merged,serial).complete)
              return finish('target_settled');
            // The unrelated Skaz plugins may remain pending in the backend.
            // Return once none of OUR three providers is pending.
            if(hasReady&&pendingKnown&&data.ready===false&&
                (Array.isArray(data.online)&&data.online.length||tasks>0)){
              var desired=serial?csoAdaptiveOrder('series'):filmSourceOrder();
              if(!needReserve&&!pending.some(function(key){
                var family=automaticProviderFamily({balanser:key});
                return desired.indexOf(family)>=0;
              }))return finish('target_ready');
            }
            if(data.ready===false&&data.tasks===0&&
                (!data.online||!data.online.length)){
              if(++emptyTasks>=2)return finish('stale_memkey');
            }else emptyTasks=0;
            // The authoritative server ready flag is the only modern
            // completion signal. A full URL list can still contain pending
            // aliases, cold providers and unverified translations.
            if(!hasReady&&!needReserve&&providerCoverage(merged,serial).complete)
              return finish('legacy_complete');
          }
          var elapsed=Date.now()-start;
          if(elapsed>=MAX_WAIT)return finish('deadline');
          // Long-poll itself waits up to 1.5s; extra throttling respects
          // the server's shared per-IP request limit.
          delay=setTimeout(poll,Math.min(seen>previous?280:520,MAX_WAIT-elapsed));
        }
        try{
          if(req.timeout)req.timeout(4300);
          req.silent(account(url),receive,function(){receive(null);},false,{
            headers:skazAuthHeaders(url)
          });
        }catch(error){receive(null);}
      }
      deadline=setTimeout(function(){finish('deadline');},MAX_WAIT);
      poll();
      return function cancel(){
        if(stopped)return;
        stopped=true;
        clearTimeout(watchdog);clearTimeout(delay);clearTimeout(deadline);
        if(request)try{request.clear();}catch(ignore){}
      };
    }
    function seriesSourceEnabled(row){
      var family=automaticProviderFamily(typeof row==='string'?{balanser:row}:row);
      return (SERIES_FAMILIES.indexOf(family)>=0||seriesAutoOrder().indexOf(family)>=0||!!family&&(family===csoAdaptiveTrial||family===csoAdaptive.series.promoted))&&filmSourceEnabled({balanser:family});
    }
    function movieSourceEnabled(row){
      var family=automaticProviderFamily(typeof row==='string'?{balanser:row}:row);
      return filmSourceOrder().indexOf(family)>=0&&
        filmSourceEnabled({balanser:family});
    }
    function filmSourcePriority(row){
      var order=filmSourceOrder(),
          index=order.indexOf(automaticProviderFamily(row));
      return index<0?0:order.length-index;
    }
    function filmSourceScore(row){
      return filmSourcePriority(row)*20;
    }
    window.__capsuleFilmPriorities={
      mode:function(){return 'normal';},kids:filmKidsMode,
      sources:filmSourceOrder,filmThirdSource:filmThirdSource,
      seriesSources:seriesAutoOrder,
      source:filmSourceFamily,
      enabled:filmSourceEnabled,minimum:filmMinimumQuality,
      voiceCategory:filmVoiceCategory,kidsBlocked:filmKidsVoiceBlocked,
      allowed:filmPlaybackAllowed,voiceMetadataBlocked:filmVoiceFieldsBlocked
    };
    function sameFilmTitle(a,b){
      function norm(value){
        return String(value||'').toLowerCase().replace(/ё/g,'е')
            .replace(/[^a-zа-я0-9]+/g,' ').trim().replace(/\s+/g,' ');
      }
      var x=norm(a),y=norm(b);
      if(!x||!y)return false;
      if(x===y)return true;
      // A prefix is NOT a film match: Toy Story != Toy Story 2.
      // A provider may append the release year, but not another title.
      return x.replace(/\s+(?:19|20)\d{2}$/,'')===y||
          y.replace(/\s+(?:19|20)\d{2}$/,'')===x;
    }
    function playbackLanguage(){
      var value=String(Lampa.Storage.get('capsule_skaz_online_language','auto')||'auto').toLowerCase();
      return /^(?:auto|ru|uk|en|original)$/.test(value)?value:'auto';
    }
    // Selection Policy v3: an original movie language is not an audio track.
    function voiceLanguage(name,explicit){
      function codeFor(v){
        var t=String(v||'').trim().toLowerCase().replace(/ё/g,'е');
        if(/^(?:ru(?:-ru)?|rus|russian|русск(?:ий|ая|ое)|рус)$/.test(t))return 'ru';
        if(/^(?:uk|ua|ukr|ukrainian|украинск(?:ий|ая|ое)|українська)$/.test(t))return 'uk';
        if(/^(?:en(?:-us|-gb)?|eng|english|английск(?:ий|ая|ое))$/.test(t))return 'en';
        if(/^(?:original|orig|оригинал|оригинальная|оригинальный)$/.test(t))return 'original';
        return '';
      }
      var explicitCode=codeFor(explicit);
      if(explicitCode)return explicitCode;
      var t=String(name||'').toLowerCase().replace(/ё/g,'е');
      if(/укра[їи]н|укр\.?\s*(?:озвуч|дубляж|мова)|\b(?:ukr|ukrainian|ua\s*dub)\b/.test(t))return 'uk';
      if(/английск|англійськ|\b(?:english|eng\s*dub)\b/.test(t))return 'en';
      if(/оригинал(?:ьн[а-я]*)?\s*(?:дорожка|звук)|\b(?:original\s*(?:audio|track|language)|in\s*original)\b|без\s*перевода/.test(t))return 'original';
      // "Оригинальный дубляж" means a dub, NOT the original-language audio.
      if(/дубл(?:ир(?:ован|ов)|я[жг]|еж|\.)|дублирован|русск|(?:^|[\s(\[{])рус(?=$|[\s)\]}.,])|російськ|\b(?:rus|russian|ru\s*dub)\b|\brhs\b|рхс|red.?head.?sound|lost.?film|лост.?фильм|newstudio|jaskier|профессиональн|многоголос|пифагор|невафильм|кинотеатральн|\b(?:goblin|kubik)\b|гоблин|кубик\s*(?:в\s*)?кубе|\b(?:rezka|hdrezka|tvshows?|tvshow)\b|резка|тв\s*шоу|твшоу|(?:^|[^a-zа-я0-9])2\s*[xх×]\s*2(?=$|[^a-zа-я0-9])/.test(t))return 'ru';
      if(/\b(?:original|orig)\b|оригинал(?:ьн[а-я]*)?/.test(t))return 'original';
      return '';
    }
    function explicitAudioLanguage(row){
      row=row||{};
      var keys=['audio_language','voice_language','audio_lang','voice_lang',
        'translation_language','dub_language'];
      for(var i=0;i<keys.length;i++){
        var lang=voiceLanguage('',row[keys[i]]);
        if(lang)return lang;
      }
      return '';
    }
    function sourceLanguage(row,voice){
      row=row||{};
      var attached=row.voice_name||row.translate_voice||row.voice||row.text||'';
      var label=attached||voice||'';
      var inferred=voiceLanguage(attached)||voiceLanguage(voice);
      // The actual item's stated voice overrides a stale parent/header voice.
      return inferred||explicitAudioLanguage(row)||
        (!label?voiceLanguage('',row.language||row.lang):'');
    }
    function trackLanguage(file,voice,stream){
      file=file||{};stream=stream||{};
      var label=file.voice_name||file.translate_voice||file.voice||voice||file.text||'';
      var named=voiceLanguage(label)||voiceLanguage(voice);
      // A dubbed label denotes Russian on Skaz unless it explicitly names
      // Ukrainian/English/original. Generic 'audio_language' can refer to
      // the film's original language and must not outrank a named dub.
      var samePlayUrl=!!(file.method==='play'&&stream&&
        file.url&&stream.url&&String(file.url)===String(stream.url));
      var signed=stream&&stream!==file&&!samePlayUrl?stream:null;
      var strong=signed?voiceLanguage(signed.voice_name||
        signed.translate_voice||signed.voice||'')||
        voiceLanguage('',signed.voice_language||signed.voice_lang||
          signed.translation_language||signed.dub_language):'';
      var weak=(signed?explicitAudioLanguage(signed):'')||
        (!label?explicitAudioLanguage(file):'');
      var stated=strong||named||weak||sourceLanguage(file,voice);
      var conflict=!!(strong&&named&&strong!==named);
      return {lang:conflict?'':stated,conflict:conflict,
        stated:strong||weak,named:named};
    }
    function playbackLanguageTier(file,voice,stream){
      var ev=trackLanguage(file,voice,stream),lang=ev.lang,wanted=playbackLanguage();
      if(wanted==='auto'){
        if(lang==='uk')return -1;
        if(ev.conflict)return 1;
        // Unlabelled but permitted Skaz 2160p must not lose to a 1080p
        // merely for having no explicit "Rus" marker. This is *only*
        // an auto-ranking policy, NOT a claim of verified Russian audio.
        // Explicit English/original remain less preferred, Ukrainian
        // and contradictory track metadata still follow earlier guards.
        return lang==='ru'||!lang?4:1;
      }
      if(ev.conflict)return -1;
      if(wanted==='original')return lang==='original'?4:lang==='en'?3:-1;
      return lang===wanted?4:-1;
    }
    function languageAccepted(row,voice){
      return playbackLanguageTier(row,voice,null)>=0;
    }
    function filmMinutes(value,unit){
      if(value===undefined||value===null||value==='')return 0;
      if(typeof value==='string'){
        var input=value.trim().toLowerCase();
        var clock=input.match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?$/);
        if(clock){
          var first=Number(clock[1]),second=Number(clock[2]);
          if(clock[3])return first*60+second+Number(clock[3])/60;
          // Skaz prints full-length movies as HH:MM ("01:45" = 105
          // minutes). The old code interpreted it as MM:SS (1.75 min),
          // which caused the matching Alloha movie to be rejected.
          // Large first fields (>4) are probably minute:second clips.
          if(first<=4)return first*60+second;
          return first+second/60;
        }
        var m=input.match(/(\d{1,4})\s*(?:мин|minutes?|mins?|min\b)/);
        if(m)return Number(m[1]);
        value=Number(input);
      }
      var n=Number(value);
      if(!isFinite(n)||n<=0)return 0;
      if(unit==='seconds')return n/60;
      if(unit==='milliseconds')return n/60000;
      if(n>100000)return n/60000;
      if(n>420)return n/60;
      return n;
    }
    function filmKnownMinutes(row){
      if(!row||typeof row!=='object')return 0;
      return filmMinutes(row.duration_seconds||row.duration_sec||row.length_seconds,'seconds')||
        filmMinutes(row.duration_ms,'milliseconds')||
        filmMinutes(row.runtime||row.duration||row.length||row.time||row.playtime);
    }
    // One timeline identity for auto-play, the visible film row and native
    // Lampa history. Never hash undefined when a CUB card has no original_title.
    function csoTimelineHash(movie,season,episode){
      movie=movie||{};
      var serial=Number(season)>0&&Number(episode)>0;
      var title=serial?
        (movie.original_name||movie.original_title||movie.name||movie.title):
        (movie.original_title||movie.original_name||movie.title||movie.name);
      return Lampa.Utils.hash(serial?
        [Number(season),Number(season)>10?':':'',Number(episode),
          String(title||movie.id||'')].join(''):
        String(title||movie.id||''));
    }
    function csoTimelineFor(movie,season,episode){
      var hash=csoTimelineHash(movie,season,episode),
          link=Lampa.Timeline.link?
            Lampa.Timeline.link(movie,season,episode):undefined;
      return Lampa.Timeline.view(hash,link);
    }
    function csoFilmDurationLabel(row,movie){
      // Lampa/CUB cards sometimes lack runtime, but the video row contains
      // a server-provided duration in minutes, seconds, or HH:MM notation.
      var minutes=filmMinutes(movie&&movie.runtime)||filmKnownMinutes(row);
      return minutes>0?Lampa.Utils.secondsToTime(
        Math.round(minutes*60),true):'';
    }
    function filmRuntimeMatches(reference,actual){
      if(!reference||!actual)return true;
      return Math.abs(reference-actual)<=Math.max(13,reference*.14);
    }
    function chooseVerifiedRuntime(rows,reference){
      var match=Array.isArray(rows)?rows.slice():[];
      var ref=filmMinutes(reference);
      if(ref){
        var eligible=match.filter(function(row){
          return filmRuntimeMatches(ref,filmKnownMinutes(row.stream)||
              filmKnownMinutes(row.file));
        });
        eligible.sort(function(a,b){
          var da=filmKnownMinutes(a.stream)||filmKnownMinutes(a.file);
          var db=filmKnownMinutes(b.stream)||filmKnownMinutes(b.file);
          return (db?1:0)-(da?1:0);
        });
        return eligible;
      }
      var measured=match.map(function(row){
        return {row:row,runtime:filmKnownMinutes(row.stream)||
            filmKnownMinutes(row.file)};
      }).filter(function(v){return v.runtime>0;});
      if(measured.length<2)return match;
      var best=[], ambiguous=false;
      measured.forEach(function(candidate){
        var cluster=measured.filter(function(entry){
          return filmRuntimeMatches(candidate.runtime,entry.runtime);
        });
        if(cluster.length>best.length){best=cluster;ambiguous=false;}
        else if(cluster.length===best.length&&
            best.length&&Math.abs(best[0].runtime-candidate.runtime)>17)
          ambiguous=true;
      });
      if(best.length<2||ambiguous)return [];
      return match.filter(function(entry){
        var runtime=filmKnownMinutes(entry.stream)||filmKnownMinutes(entry.file);
        return runtime&&filmRuntimeMatches(best[0].runtime,runtime);
      });
    }
    function filmItemAllowed(movie,row){
      if(!row||typeof row!=='object')return false;
      // Reject explicit episodes even when the provider answers a movie query.
      if(Number(row.season)>0||Number(row.episode)>0||
          Number(row.season_number)>0||Number(row.episode_number)>0)return false;
      if(row.serial===true||row.serial===1||row.serial==='true'||row.serial==='1'||
          row.is_series===true||row.is_series===1)return false;
      var kind=String(row.media_type||row.type||'').toLowerCase();
      if(/^(?:tv|serial|series|tvshow|anime-serial)$/.test(kind))return false;
      if(row.method==='link'&&/^(?:сезон|season)\s*[№#:.-]?\s*\d+/i.test(String(row.text||'')))
        return false;
      var idKeys=['imdb_id','kinopoisk_id','tmdb_id'],idMatched=false;
      for(var i=0;i<idKeys.length;i++){
        var id=idKeys[i];
        if(movie[id]&&row[id]){
          if(String(movie[id])!==String(row[id]))return false;
          idMatched=true;
        }
      }
      var expectedYear=parseInt(String(movie.release_date||'').slice(0,4),10);
      var foundYear=parseInt(String(row.year||row.release_year||row.release_date||'').slice(0,4),10);
      if(expectedYear>1900&&foundYear>1900&&Math.abs(expectedYear-foundYear)>1)return false;
      var stated=String(row.movie_title||row.film_title||row.content_title||
          row.original_title||'').trim();
      if(row.similar)stated=String(row.title||row.text||stated).trim();
      var runtimeExpected=filmMinutes(movie.runtime);
      var runtimeFound=filmKnownMinutes(row);
      if(!filmRuntimeMatches(runtimeExpected,runtimeFound))return false;
      if(stated&&!sameFilmTitle(stated,movie.title||movie.name)&&
          !sameFilmTitle(stated,movie.original_title||movie.original_name)){
        // Alloha can call Coco "Праздник всей жизни" (an alternate
        // localization) on a verified 2160p file. The old title-only veto
        // rejected it THREE times (HTML, candidate, signed response).
        // Explicit mismatching IDs/year/runtime still take precedence.
        // No title override for "similar" recommendation cards.
        var yearMatched=expectedYear>1900&&foundYear>1900&&
          expectedYear===foundYear;
        // Some Alloha playable rows expose only an HH:MM duration; the
        // release year is supplied separately by Lampa's TMDB card.
        var runtimeMatched=runtimeExpected>=40&&runtimeFound>=40&&
          filmRuntimeMatches(runtimeExpected,runtimeFound);
        if(row.similar||!(idMatched||yearMatched||runtimeMatched))
          return false;
      }
      return true;
    }

    // Keep every safe server-advertised source. An allow-list of only six
    // brands silently removed usable alternatives from the source menu.
    // Explicitly disabled or advertising-labelled streams remain excluded.
    // Only the curated three families may be probed for SERIES. Keep film
    // discovery and 4K-specific providers independent and unchanged.
    function seriesFamily(row){
      // VIBIX and Filmix remain distinct; the original rezka adapter
      // is surfaced under the user-facing HDRezka auto source family.
      return automaticProviderFamily(row);
    }
    function seriesProviderAllowed(row){
      var obj=typeof row==='string'?{balanser:row}:row||{};
      return seriesSourceEnabled(obj)&&!forbiddenVoice(obj.name||'');
    }
    function allowedSeriesProvider(row){
      var obj=typeof row==='string'?{balanser:row}:row||{};
      return movieSourceEnabled(obj)&&!forbiddenVoice(obj.name||'');
    }
    window.__capsuleSerialAllowed=seriesProviderAllowed;
    window.__capsuleSerialFamily=seriesFamily;
    function sourceExplanation(row){
      var key=balanserName(row);
      if(isMirKinoZ(row))
        return 'Мир кино Z · фильмы, 4K/HDR при наличии настоящей версии. Нужна быстрая стабильная сеть; для сериалов не используется. Автоматика проверяет поток.';
      if(key==='alloha'||key==='allohatv')
        return 'Alloha · широкий каталог сезонов и переводов. Рекомендуется для сериалов, если подтверждено покрытие. Выбор озвучки не должен скрывать сезоны.';
      if(key==='rezka'||key==='hdrezka'||key==='rezkatv'||key==='hdrezkatv')
        return 'Rezka / HDRezka · качественные переводы и стабильные версии, но охват сезонов может различаться.';
      if(/^(?:rc\/)?(?:filmix|filmixtv|fxapi)$/.test(key))
        return 'Filmix · постоянный третий источник сериалов и резерв фильмов. Доступные сезоны, переводы и качество проверяются для каждой карточки.';
      if(key==='kinopub'||key==='kpu'||key==='kpu-tv')
        return 'KinoPub · альтернативные версии хорошего качества. Для отдельных ссылок могут требоваться авторизация или подписка.';
      if(/^(?:collaps|collaps-dash|collapsdash)$/.test(key))
        return 'Collaps · дополнительный источник, только при доступном видеопотоке без рекламной метки.';
      if(/^(?:kodik|kodiktv)$/.test(key))
        return 'Kodik · дополнительный источник, особенно для аниме и сериалов; проверяется язык и реальное качество.';
      if(/^(?:rhsprem|redheadsound|rc\/rhs|rhs)$/.test(key))
        return 'RedHeadSound · переводы RHS, при наличии в каталоге Skaz.';
      if(/^(?:vibix|vibixtv)$/.test(key))
        return 'Vibix · дополнительный источник, доступен только при рабочем ответе и разрешённой озвучке.';
      if(/^skaz/.test(key))
        return 'Skaz TV · источник из основного каталога Skaz. Реальное качество и набор серий проверяются по ответу сервера.';
      return 'Источник Skaz · качество и доступность зависят от ответа сервера.';
    }
    window.__capsuleSourceInfo=sourceExplanation;
    function isMirKinoZ(row){
      var key=balanserName(row);
      return /^(?:mirkino|mirkinoz|mir-kino(?:-z)?|mir_kino(?:_z)?|mirkino-z|mirkinotv-z)$/.test(key)||
        /^(?:мир\s*кино|mir\s*kino|mirkino)\s*[-.]?\s*z(?:\b|\s|$)/i.test(
          String(row&&row.name||''));
    }

  // Headless film-only route. No Activity.push(), DOM screen or Amedia catalog.
  // Uses exactly the Skaz endpoint, auth/account and RCH bridge of the series
  // component. Bound all scanning, signing and retries for low-power TVs.
  var capsuleFilmJob=null, capsuleFilmSeq=0, lastFilmKey='', lastFilmTap=0;
  function filmRequestParams(base,movie) {
    var query=[
      'id='+encodeURIComponent(movie.id||''),
      'title='+encodeURIComponent(movie.title||movie.name||''),
      'original_title='+encodeURIComponent(movie.original_title||movie.original_name||''),
      'serial=0',
      'source='+encodeURIComponent(movie.source||'tmdb'),
      'year='+encodeURIComponent(String(movie.release_date||'').slice(0,4)),
      'original_language='+encodeURIComponent(movie.original_language||''),
      'clarification=0','similar=false'
    ];
    ['imdb_id','kinopoisk_id','tmdb_id'].forEach(function(k){
      if(movie[k])query.push(k+'='+encodeURIComponent(movie[k]));
    });
    query.push('rchtype=');
    var email=skazApproval.email;
    if(email)query.push('cub_id='+Lampa.Utils.hash(email));
    return base+(base.indexOf('?')>=0?'&':'?')+query.join('&');
  }

  // Source-first type reconciliation. Only authoritative episodic structure
  // (seasons/episode rows) can override a card mislabeled as a "movie".
  // A single advertising row is verified against that provider's own menu;
  // unsupported sources and an empty catalog never change the card's type.
  function detectSourceSeries(movie,callback){
    var key=[movie.source||'tmdb',movie.id||'',movie.imdb_id||'',
      movie.title||movie.name||''].join('|');
    var cached=responseRead('media_kind',key);
    if(cached)return callback(!!cached.isSeries);
    var done=false,probe=null,catalogReq=new Network(),
        timeout=setTimeout(function(){finish(false);},2900);
    function finish(series){
      if(done)return;done=true;clearTimeout(timeout);
      try{catalogReq.clear();}catch(ignore){}
      if(probe)try{probe.clear();}catch(ignore){}
      responseRemember('media_kind',key,{isSeries:!!series},series?90000:8000);
      callback(!!series);
    }
    var url=filmRequestParams(Defined.localhost+'lite/events?life=true',movie)
      .replace(/([?&])serial=0(?=&|$)/,'$1serial=1');
    var catalog=responseRead('media_series_catalog',url);
    function verify(json){
      var rows=json&&Array.isArray(json.online)?json.online:[],
          candidates=[],confirmed=Object.create(null);
      rows.forEach(function(row){
        if(!row||!seriesProviderAllowed(row)||
           !filmValidUrl(row.url,true))return;
        var family=filmSourceFamily(row);
        var seasons=row.seasons,number=Math.max(
          Number(row.season_count)||0,Number(row.seasons_count)||0,
          Number(row.number_of_seasons)||0,
          Array.isArray(seasons)?seasons.length:0);
        candidates.push({row:row,family:family,seasons:number});
        if(number>0)confirmed[family]=true;
      });
      var votes=Object.keys(confirmed).length;
      if(votes>=2)return finish(true); // independent providers agree
      var chosen=candidates.filter(function(c){return c.seasons>0;})[0]||
        candidates.find(function(c){return c.family==='alloha';})||
        candidates[0];
      if(!chosen)return finish(false);
      // One source alone is not a majority: verify season/episode markers
      // in actual HTML, instead of blindly trusting a 'serial' flag.
      var root=filmSkazUrl(chosen.row.url),
          target=filmRequestParams(root,movie)
            .replace(/([?&])serial=0(?=&|$)/,'$1serial=1');
      probe=new Network();
      if(probe.timeout)probe.timeout(1700);
      try{
        probe.native(account(target),function(html){
          var text=typeof html==='string'?html:'';
          if(text.length>900000)text=text.slice(0,900000);
          var episodes=(text.match(/(?:episode_number|data-episode|\be=['"][1-9]\d*['"])/gi)||[]).length,
              seasons=(text.match(/(?:season_number|data-season|\bs=['"][1-9]\d*['"])/gi)||[]).length,
              labels=/(?:сезон|season)\s*[:№#.-]?\s*\d{1,2}/i.test(text);
          finish(episodes>=2||seasons>=2||seasons>=1&&labels);
        },function(){finish(false);},false,{dataType:'text',
          headers:skazAuthHeaders(target)});
      }catch(error){finish(false);}
    }
    if(catalog)return verify(catalog);
    try{
      if(catalogReq.timeout)catalogReq.timeout(2300);
      catalogReq.silent(account(url),function(json){
        if(json&&Array.isArray(json.online))
          responseRemember('media_series_catalog',url,json,60000);
        verify(json);
      },function(){finish(false);},false,{
        headers:skazAuthHeaders(url)});
    }catch(error){finish(false);}
  }
  function filmValidUrl(url,allowRelative){
    var value=String(url||'').trim();
    return /^(?:https?:\/\/)/i.test(value)||
      !!(allowRelative&&/^\/(?!\/)/.test(value));
  }
  function skazHttpsUrl(url){
    // Legacy catalog responses may contain HTTP links to these TLS mirrors.
    return String(url||'').replace(
      /^http:\/\/(online(?:cf)?[3457]\.skaz\.tv)(?::80)?(?=[/?#]|$)/i,
      'https://$1');
  }
  // Catalog links are untrusted; never let an automatic menu request
  // reach loopback, LAN, link-local or other special-use IP ranges.
  function csoSafeAutoTarget(raw){
    var url=filmSkazUrl(raw);
    if(!filmValidUrl(url,false)||url.length>4096)return false;
    var m=/^https?:\/\/([^/?#]+)/i.exec(url);
    if(!m||m[1].indexOf('@')>=0)return false;
    var host=m[1].toLowerCase().replace(/:\d+$/,'');
    if(!host||/[\[\]]/.test(host)||/^\d+$/.test(host)||
       /^0x[0-9a-f]+$/.test(host)||
       /(?:^|\.)(?:localhost|local|internal|lan|home)$/.test(host))
      return false;
    if(/^\d+(?:\.\d+){3}$/.test(host)){
      var a=host.split('.').map(Number),x=a[0],y=a[1];
      if(a.some(function(n){return n<0||n>255;}))return false;
      if(x===0||x===10||x===127||x>=224||
        x===169&&y===254||x===172&&y>=16&&y<=31||
        x===192&&y===168||x===100&&y>=64&&y<=127||
        x===192&&y===0||x===198&&y===18||
        x===198&&y===19)return false;
    }
    return true;
  }
  function filmSkazUrl(url){
    var value=String(url||'').trim();
    if(/^\/(?!\/)/.test(value))
      return Defined.localhost.replace(/\/+$/,'/')+value.replace(/^\/+/, '');
    return skazHttpsUrl(value);
  }
  function filmParseHtml(html,movie) {
    var result={videos:[],voices:[],links:[]};
    if(typeof html!=='string'||!html||html.length>4*1024*1024)return result;
    try {
      var body=skazSafeMenuRoot(html);
      function read(selector,destination) {
        body.find(selector).each(function(){
          try {
            var elem=$(this),raw=elem.attr('data-json');
            if(!raw||raw.length>65536)return;
            var item=JSON.parse(raw);
            if(!item||typeof item!=='object'||Array.isArray(item))return;
            if(!item.runtime&&elem.attr('data-runtime'))
              item.runtime=elem.attr('data-runtime');
            var season=Number(elem.attr('s')),episode=Number(elem.attr('e'));
            if(season>0)item.season=season;
            if(episode>0)item.episode=episode;
            // Voice and quality folders are navigation, not video metadata.
            // Alloha may reuse a source-level serial/type/title flag in these
            // menu rows; never reject an entire branch as the wrong movie.
            var folder=destination==='voices'||item.method==='link';
            if(!folder&&!filmItemAllowed(movie,item))return;
            if(!filmValidUrl(item.url,true))return;
            item.text=String(item.text||elem.text()||'').trim();
            // A 4K/720p row may not contain a voice label. The selected
            // translation belongs to the parent voice URL and must be carried
            // into the candidate before enforcing the language setting.
            if(filmVoiceBlocked(item.voice_name||item.translate_voice||'')||
                (destination==='voices'?filmVoiceBlocked(item.text):
                  filmVoiceTitleBlocked(item.text)))return;
            if(destination==='voices')result.voices.push(item);
            else if(item.method==='play'||item.method==='call')
              result.videos.push(item);
            else if(item.method==='link')result.links.push(item);
          }catch(ignored){}
        });
      }
      read('.videos__item','videos');
      read('.videos__button','voices');
    }catch(ignored){}
    return result;
  }
  // Source reports may expose a direct URL, or a separate quality map
  // containing 720, 1080 and 4K. We must never rank the initial 720 link
  // while discarding a confirmed 2160p alternate in the SAME translation.
  function filmQualityHeight(name){
    var label=String(name||'').toLowerCase(),height=0;
    var matches=label.match(/(?:4320|2160|1440|1080|720|576|480|360)\s*[pр]?\b/g)||[];
    matches.forEach(function(item){
      height=Math.max(height,parseInt(item,10)||0);
    });
    if(/\b\d{3,4}\s*[x×]\s*2160\b/.test(label))height=Math.max(height,2160);
    if(/(?:^|[^a-zа-я0-9])4[kк](?=$|[^a-zа-я0-9])/i.test(label)||
        /\b(?:uhd|ultra\s*hd)\b/.test(label))height=Math.max(height,2160);
    if(/\b(?:2k|qhd)\b/.test(label))height=Math.max(height,1440);
    if(/\b(?:fhd|full\s*hd)\b/.test(label))height=Math.max(height,1080);
    if(/\bhd\b/.test(label)&&!height)height=720;
    return height;
  }
  function filmQualityOptions(input){
    var map=input&&typeof input==='object'&&!Array.isArray(input)?input:null;
    if(!map)return [];
    var options=[];
    Object.keys(map).forEach(function(label){
      var item=map[label],url=item;
      if(item&&typeof item==='object')url=item.url||item.src||item.file;
      if(typeof url!=='string')return;
      url=url.split(' or ')[0].trim();
      var height=filmQualityHeight(label);
      if(height&&filmValidUrl(url,false))
        options.push({height:height,url:url,label:label,
          hdr:/\b(?:hdr10?\+?|dolby\s*vision|dv|hdr)\b/i.test(
            label+' '+String(item&&item.hdr||''))});
    });
    return options.sort(function(a,b){
      return b.height-a.height||Number(b.hdr)-Number(a.hdr);
    });
  }
  // Download quality is independent from playback settings.
  function csoDownloadQualityOptions(data){
    var options=filmQualityOptions(data.quality).filter(function(q){return csoSafeAutoTarget(q.url);});
    if(!options.length){
      var height=filmQualityHeight(data.quality_label||data.__capsuleQuality);
      var direct=String(data.url||'').split(' or ')[0].trim();
      if(height&&filmValidUrl(direct,false)&&csoSafeAutoTarget(direct))
        options.push({height:height,url:direct,label:height+'p'});
    }
    return options.filter(function(q,i){return options.findIndex(function(x){return x.height===q.height;})===i;});
  }
  // An explicit package resolution must exist on every prepared episode.
  function csoCommonDownloadHeights(entries){
    if(!entries.length)return [];
    var common=csoDownloadQualityOptions(entries[0].data).map(function(q){return q.height;});
    for(var i=1;i<entries.length&&common.length;i++){
      var heights=csoDownloadQualityOptions(entries[i].data).map(function(q){return q.height;});
      common=common.filter(function(h){return heights.indexOf(h)>=0;});
    }
    return common;
  }
  function csoApplyDownloadQuality(data,height){
    var options=csoDownloadQualityOptions(data),selected=height?
      options.find(function(q){return q.height===height;}):options[0];
    if(height&&!selected)return false;
    if(selected){
      data.url=selected.url;data.quality_label=selected.height+'p';
      data.__capsuleQuality=data.quality_label;
    }else{
      data.url=String(data.url||'').split(' or ')[0].trim();
      data.quality_label='';data.__capsuleQuality='';
    }
    data.downloadHeight=height||0;
    delete data.url_reserve;
    return !!data.url&&csoSafeAutoTarget(data.url);
  }
  function csoChooseFilmDownload(data){
    var options=csoDownloadQualityOptions(data);
    var items=[{title:'Авто',subtitle:'Лучшее доступное качество',height:0}].concat(
      options.map(function(q){return {title:q.height+'p',height:q.height};}));
    items.push({title:'Отмена',cancel:true});
    var settled=false;
    Lampa.Select.show({title:'Качество загрузки',items:items,
      onBack:function(){settled=true;Lampa.Controller.toggle('content');},
      onSelect:function(item){
        if(settled)return;settled=true;Lampa.Controller.toggle('content');
        if(!item||item.cancel)return;
        if(csoApplyDownloadQuality(data,item.height))csoDownloads.enqueue(data);
        else Lampa.Noty.show('Выбранное качество недоступно');
      }});
  }
  function filmQualityCeiling(){
    var value=String(Lampa.Storage.get('capsule_skaz_online_quality','auto'));
    if(value==='max')return 4320;
    if(value==='2160')return 2160;
    if(value==='1080')return 1080;
    if(value==='720')return 720;
    return 2160;
  }
  function filmQualityChoice(map){
    var options=filmQualityOptions(map),limit=filmQualityCeiling(),
        minimum=filmMinimumQuality();
    if(!options.length)return null;
    var allowed=options.filter(function(q){return q.height>=minimum&&q.height<=limit;});
    // A configured minimum cannot silently fall back to a lower resolution.
    return allowed[0]||(minimum?null:options[options.length-1]);
  }
  function filmOrderedQuality(map){
    if(!map||typeof map!=='object'||Array.isArray(map))return {};
    var ordered={};
    Object.keys(map).sort(function(a,b){
      return filmQualityHeight(b)-filmQualityHeight(a);
    }).forEach(function(key){
      if(!filmMinimumQuality()||filmQualityHeight(key)>=filmMinimumQuality())
        ordered[key]=map[key];
    });
    return ordered;
  }
  function filmNormalizeStream(response,file){
    var stream=response;
    if(typeof stream==='string')stream={url:stream};
    if(!stream||typeof stream!=='object'||Array.isArray(stream))
      return null;
    // Several Skaz backends report a stream under file / video.
    if(!filmValidUrl(stream.url,false)){
      var alternate=stream.file||stream.video||stream.stream;
      if(typeof alternate==='string'&&filmValidUrl(alternate,false))
        stream=Object.assign({},stream,{url:alternate});
      else if(alternate&&typeof alternate==='object'&&
          filmValidUrl(alternate.url,false))
        stream=Object.assign({},stream,alternate);
    }
    if(!filmValidUrl(stream.url,false)){
      var variant=filmQualityChoice(filmStreamQuality(null,stream));
      if(variant)stream=Object.assign({},stream,{url:variant.url});
    }
    return filmValidUrl(stream.url,false)?stream:null;
  }
  function filmStreamQuality(file,stream){
    var merged={},valid=false;
    [file&&file.quality,file&&file.qualitys,
      stream&&stream.quality,stream&&stream.qualitys].forEach(function(map){
      if(!map||typeof map!=='object')return;
      // Some Skaz mirrors return [{height:1080,url:...}] instead of
      // {"1080p":url}. Never silently discard an available Full HD stream.
      var items=Array.isArray(map)?map.slice(0,16):Object.keys(map).slice(0,16);
      items.forEach(function(key){
        var entry=Array.isArray(map)?key:map[key],
            label=Array.isArray(map)?String(entry&&(
              entry.quality||entry.label||entry.resolution||
              entry.height||entry.name)||''):String(key),
            url=entry;
        if(entry&&typeof entry==='object')
          url=entry.url||entry.src||entry.file;
        if(typeof url!=='string'||!filmQualityHeight(label))return;
        url=url.split(' or ')[0].trim();
        if(filmValidUrl(url,false)){
          merged[label]=entry;
          valid=true;
        }
      });
    });
    return valid?merged:null;
  }
  function csoResolvedStreamQuality(file,stream,details){
    // Signed stream quality maps are authoritative. Server responses
    // alternately name the field quality or qualitys; older preview maps
    // must not hide a 1080p option under either name.
    var signed=filmStreamQuality(stream,details);
    return signed||(file&&file.method==='play'&&!(details&&details.__csoComparedStream)?filmStreamQuality(file,null):null);
  }
  // A HEAD check can disprove a link, not prove that video decodes.
  // No body download, no credentials, no redirect following. CORS,
  // unsupported HEAD and transport timeouts are deliberately inconclusive.
  function csoCheckMediaUrl(url,headers,callback){
    var done=false,timer=null,controller=null,target;
    function finish(result,status){
      if(done)return;done=true;clearTimeout(timer);
      if(controller)try{controller.abort();}catch(ignore){}
      callback(result,status||0);
    }
    try{
      if(typeof fetch!=='function'||typeof AbortController!=='function'||
          !csoSafeAutoTarget(url)||typeof URL!=='function')return finish('unknown');
      target=new URL(String(url).split(' or ')[0].trim());
      if(target.username||target.password||!/^https?:$/.test(target.protocol)||
          !/^(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]*$/i.test(target.hostname)||
          (headers&&Object.keys(headers).length))return finish('unknown');
      controller=new AbortController();
      timer=setTimeout(function(){finish('unknown');},1200);
      fetch(target.href,{method:'HEAD',credentials:'omit',redirect:'error',
        cache:'no-store',referrerPolicy:'no-referrer',signal:controller.signal}).then(function(response){
        if(response.status===404||response.status===410||response.status===451)
          return finish('broken',response.status);
        if(response.status>=200&&response.status<300)return finish('reachable',response.status);
        finish('unknown',response.status);
      },function(){finish('unknown');});
    }catch(ignore){finish('unknown');}
  }
  function filmDeclaredQuality(row){
    // Some providers expose 2160p in info / description rather than
    // quality_label. Never stop checking at "Дублированный" (row.text).
    if(!row||typeof row!=='object')return {height:0,label:''};
    var values=[row.quality_label,row.quality_name,row.video_quality,
      row.resolution,row.quality,row.qualitys,row.height,row.video_height,
      row.info,row.description,row.text],best={height:0,label:''};
    values.forEach(function(value){
      if(typeof value!=='string'&&typeof value!=='number')return;
      var label=String(value);
      if(label.length>600)return;
      var height=filmQualityHeight(label);
      if(height>best.height)best={height:height,label:label};
    });
    return best;
  }
  function filmEffectiveQuality(file,stream){
    var quality=filmQualityChoice(filmStreamQuality(file,stream));
    if(quality)return quality;
    var resolved=filmDeclaredQuality(stream),preview=filmDeclaredQuality(file);
    var info=resolved.height?resolved:preview;
    return {height:info.height,
      hdr:/\b(?:hdr|dolby\s*vision|dv)\b/i.test(info.label),
      url:String(stream&&stream.url||file&&file.url||''),label:info.label};
  }
  function filmQualityMeetsMinimum(file,stream,finalCheck){
    var minimum=filmMinimumQuality();
    if(!minimum)return true;
    // An unsigned preview is not authoritative: its 720p map may hide 4K
    // when the signed 'call' response arrives.
    if(!finalCheck&&file&&file.method==='call')return true;
    var map=filmStreamQuality(file,stream);
    if(map)return !!filmQualityChoice(map);
    var height=filmEffectiveQuality(file,stream).height;
    return height>=minimum&&height<=filmQualityCeiling();
  }
  // One shared lexicographic policy. No additive provider coefficients:
  // language -> actual resolution -> studio/dub -> HDR -> provider.
  function filmVoiceRank(label){
    var t=String(label||'').toLowerCase().replace(/ё/g,'е');
    if(filmVoiceBlocked(t))return -10000;
    // Prefer a clearly labelled uncensored cut only outside Kids mode.
    // Check explicit censorship FIRST: "18+ · Цензура" is still censored.
    // Never classify "без цензуры" by a broad /цензур/ substring.
    if(/(?:^|[^a-zа-я])(?:с\s*цензурой|цензура|цензурирован[а-я]*|цензурн[а-я]*|censored|с\s*купюрами|запикан[а-я]*)(?=$|[^a-zа-я])/.test(t))return 0;
    // Named RHS takes priority over Rezka's generic dub and 18+ label.
    // Kids restrictions were checked above and explicit censorship stays 0.
    if(/red[\s._-]*head[\s._-]*sound|\brhs\b|ред[\s._-]*хед[\s._-]*саунд|рхс/.test(t))return 10;
    if(/без\s*цензуры|без\s*купюр|нецензурн[а-я]*|uncensored|un[- ]?cut|(?:^|[^0-9])(?:18|21)\s*\+|18\s*плюс/.test(t))return 9;
    if(/дубл(?:ир(?:ован|ов)|я[жг]|еж|\.)|дублирован|пифагор|невафильм|официальн.*дубл|кинотеатральн/.test(t))return 7;
    if(/lost[\s._-]*film|лост[\s._-]*фильм/.test(t))return 6;
    if(/(?:rezka|резка|hdrezka|hd[\s.-]*резка)/.test(t))return /18\s*\+/.test(t)?2:5;
    if(/tv[\s._-]*shows?|тв[\s._-]*шоу|твшоу/.test(t))return 4;
    if(/кубик\s*(?:в\s*)?кубе|kubik\s*v\s*kube/.test(t))return 3;
    if(/\bgoblin\b|гоблин|пародийн|авторск|одноголос|любительск|нейросеть/.test(t))return 2;
    if(/оригинал|\boriginal\b|английск|\benglish\b/.test(t))return 0;
    return 1;
  }
  function csoCensoredVoice(label){
    var t=String(label||'').toLowerCase().replace(/ё/g,'е');
    if(/без\s*цензуры|uncensored|без\s*купюр|uncut/.test(t))return false;
    return /(?:^|[^a-zа-я])(?:цензура|цензурирован[а-я]*|цензурн[а-я]*|censored|с\s*цензурой|с\s*купюрами|запикан[а-я]*)(?=$|[^a-zа-я])/.test(t);
  }
  // The text "Дублированная" in Rezka's menu is just a label, not
  // evidence that the PLAYABLE file contains a dubbed soundtrack.
  function csoGenericDubLabel(label){
    return /^(?:дубляж|дублирован(?:ный|ная|ное|ные)(?:\s+(?:перевод|озвучка))?|dubbed(?:\s+(?:audio|translation))?)$/i
      .test(String(label||'').trim().replace(/\s+/g,' '));
  }
  function csoRezkaGenericDub(source,label){
    var family=typeof source==='string'?source:filmSourceFamily(source);
    return (family==='rezka'||family==='hdrezka')&&
      csoGenericDubLabel(label);
  }
  // Rezka uses numeric "t" for the selected translator. Its /serial
  // response also provides a per-episode "voice" path. Lampac's ajax=false
  // mode needs that direct path, so dropping it changes the chosen stream.
  function csoRezkaTranslationId(url){
    if(!skazCredentialTarget(String(url||'')))return '';
    try{
      var matches=new URL(String(url)).searchParams.getAll('t');
      // Lampac accepts numeric IDs as well as named translators. Preserve
      // the provider's decoded ID and verify it across every series route.
      return matches.length===1&&csoRezkaValidTranslationId(matches[0])?
        matches[0]:'';
    }catch(error){return '';}
  }
  function csoRezkaValidTranslationId(value){
    var id=String(value||'');
    if(!id||id.length>96||/[\x00-\x1f\x7f]/.test(id))return false;
    if(/^[0-9]+$/.test(id))return /^[1-9][0-9]{0,9}$/.test(id);
    // Strictly bounded letters and punctuation, never path separators.
    return /^[a-z0-9\u00c0-\u024f\u0400-\u052f][a-z0-9\u00c0-\u024f\u0400-\u052f _.,()+\-]*$/i.test(id)&&
      /[a-z\u00c0-\u024f\u0400-\u052f]/i.test(id);
  }
  function csoRezkaMovieCallUrl(url,expectedId,expectedSeason,expectedEpisode){
    var raw=String(url||''),id=String(expectedId||''),
        season=String(expectedSeason||''),episode=String(expectedEpisode||'');
    if(!skazCredentialTarget(raw)||!csoRezkaValidTranslationId(id)||
       !/^https?:\/\/[^/?#]+\/lite\/(?:rezka|hdrezka)\/movie(?:\.m3u8)?[?#]/i.test(raw)||
       /[?&](?:sig|signature|hash|hmac|expires|exp|auth)=/i.test(raw))
      return '';
    try{
      var parsed=new URL(raw),querySeason=parsed.searchParams.get('s')||'',
          queryEpisode=parsed.searchParams.get('e')||'';
      // Numeric labels such as 01 and 1 are equivalent, but the signed
      // provider URL itself must remain byte-for-byte unchanged.
      if(parsed.searchParams.get('t')!==id||
         !/^[1-9][0-9]{0,12}$/.test(parsed.searchParams.get('id')||'')||
         !/^[1-9][0-9]{0,2}$/.test(season)||
         !/^[1-9][0-9]{0,3}$/.test(episode)||
         !/^0*[1-9][0-9]{0,2}$/.test(querySeason)||querySeason.length>4||
         !/^0*[1-9][0-9]{0,3}$/.test(queryEpisode)||queryEpisode.length>5||
         Number(querySeason)!==Number(season)||
         Number(queryEpisode)!==Number(episode))
        return '';
      // Validate, but NEVER reconstruct, the provider-supplied episode URL.
      // In manual mode Lampac receives the original URI byte-for-byte.
      // Serializing via URLSearchParams changes that URI in automatic mode,
      // including nested voice paths which may be interpreted differently.
      // Repeated identity parameters are also unsafe: server frameworks may
      // disagree with URLSearchParams about which repeated value wins.
      if(parsed.searchParams.has('play')||
          ['id','t','s','e'].some(function(key){
            return parsed.searchParams.getAll(key).length!==1;
          })||parsed.searchParams.getAll('voice').length>1)
        return '';
      // The direct voice is generated by the chosen /serial folder.
      // Never accept external paths or parent traversal from its query.
      var direct=parsed.searchParams.get('voice');
      if(direct!==null&&(!direct||direct.length>1200||
          /^(?:[a-z][a-z0-9+.-]*:|\/|\\)/i.test(direct)||
          /[\\\x00-\x1f\x7f#]/.test(direct)||
          /(?:^|\/)\.{1,2}(?:\/|$)/.test(direct)||
          /\/\//.test(direct)))return '';
      return raw;
    }catch(error){return '';}
  }
  function csoSeriesEpisodeRouteMatches(row,selected){
    if(!row||!selected)return false;
    var season=Number(selected.number)||0,
        given=Number(row.season||row.season_number||0),
        url=String(row.url||'');
    if(!season||(given&&given!==season))return false;
    // On Rezka the episode signer is indexed by translator, season AND
    // episode. A mismatched S1 query must be rejected BEFORE its label is
    // applied to the visible list.
    if(selected.source==='rezka'||selected.source==='hdrezka'){
      if(row.method!=='call'||!csoRezkaMovieCallUrl(url,
          selected.voiceId,season,row.episode||row.episode_number))
        return false;
    }
    return true;
  }
  // Prioritize the provider's declared dubbing equally across providers.
  // Trusting its title for RANKING does not bypass the separate t/s/e route
  // and episode/stream studio checks before a video can be played.
  function filmVoiceRankAtSource(source,label){
    return filmVoiceRank(label);
  }
  // Playback must follow the selected dubbing, not merely display its name.
  // Only read explicit studio fields; episode titles are not track metadata.
  function csoSeriesTrackLabel(row){
    if(!row||typeof row!=='object')return '';
    // A specific studio overrides a generic badge. Rezka may expose
    // voice_name:"Дубляж" and studio:"Сыендук" in the same response.
    var fields=['studio','dubbing','audio_name','audio_title','track_name',
      'voice_name','translate_voice','voice','translation'],generic='';
    for(var i=0;i<fields.length;i++){
      var value=row[fields[i]];
      if(typeof value!=='string')continue;
      value=value.trim();
      if(!value||value.length>120||!filmVoiceIdentityKnown(value)||
         /^(?:русский|русская|рус|ru|russian|английский|english|eng)$/i.test(value))
        continue;
      if(csoGenericDubLabel(value)){
        if(!generic)generic=value;
      }else return value;
    }
    return generic;
  }
  function csoSeriesVoiceCompatible(expected,declared){
    if(!expected||!declared)return true;
    function normal(value){
      return String(value||'').toLowerCase().replace(/ё/g,'е')
        .replace(/[×х]/g,'x').replace(/[^a-zа-я0-9]+/g,' ').trim();
    }
    var want=normal(expected),got=normal(declared);
    if(want===got)return true;
    return csoGenericDubLabel(want)&&csoGenericDubLabel(got);
  }
  function csoSeriesDisplayVoice(source,label,verified){
    var value=String(label||'').trim(),family=
      typeof source==='string'?source:filmSourceFamily(source);
    // Preserve a provider's "Дубляж" label. Mark it as provider-declared
    // until our automatic route has verified the translator/season identity.
    // A conflicting episode/stream studio is still rejected at playback.
    if(csoRezkaGenericDub(family,value)&&!verified)
      return value+' · по данным источника';
    return value||'Озвучка не подтверждена';
  }
  function filmCandidateVoice(file,voice,stream){
    // A provider may put "Дублированный" in the card's text/info while
    // leaving the nominal voice_name blank or generic.
    var values=[],layers=[stream,file];
    layers.forEach(function(row){
      if(!row||typeof row!=='object')return;
      ['voice_name','translate_voice','voice','voice_title','studio',
        'audio_title','audio_track','track_name','translation'].forEach(
        function(name){if(typeof row[name]==='string')values.push(row[name]);});
    });
    values.push(voice);
    if(file&&typeof file.text==='string')values.push(file.text);
    if(file&&typeof file.info==='string'&&file.info.length<=180)
      values.push(file.info);
    for(var i=0;i<values.length;i++){
      var label=String(values[i]||'').trim();
      if(label&&(filmVoiceRank(label)>=2||voiceLanguage(label)))return label;
    }
    return String(voice||file&&file.voice_name||file&&file.translate_voice||
      file&&file.text||'');
  }
  function filmVoiceGrade(label){return filmVoiceRank(label);}
  window.__capsuleFilmVoiceRank=filmVoiceRank;
  window.__capsuleVoiceBlocked=filmVoiceBlocked;
  function filmLanguagePriority(file,voice,stream){
    return playbackLanguageTier(file,voice,stream);
  }
  function filmSelectionProfile(item){
    if(!item||!item.file)return {blocked:true,vector:[]};
    var file=item.file,voice=filmCandidateVoice(file,item.voice,item.stream);
    if(!filmPlaybackAllowed(item.provider,file,voice,item.stream))
      return {blocked:true,vector:[]};
    if(/\b(?:camrip|telesync|cam|ts|trailer|teaser|sample)\b|экранка|трейлер/i.test(voice))
      return {blocked:true,vector:[]};
    var tier=filmLanguagePriority(file,voice,item.stream);
    if(tier<0)return {blocked:true,vector:[]};
    if(!filmQualityMeetsMinimum(file,item.stream,
        !!item.stream||file.method==='play'))return {blocked:true,vector:[]};
    var quality=filmEffectiveQuality(file,item.stream),height=quality.height;
    var resolution=height>=4320?7:height>=2160?6:height>=1440?5:
      height>=1080?4:height>=720?3:height>=480?2:height>0?1:0;
    var voiceRank=filmVoiceRankAtSource(item.provider,voice);
    if(voiceRank<0)return {blocked:true,vector:[]};
    return {blocked:false,language:trackLanguage(file,voice,item.stream),
      quality:quality,voice:voice,source:filmSourceFamily(item.provider),
      vector:[tier,resolution,voiceRank,quality.hdr?1:0,
        filmSourcePriority(item.provider)]};
  }
  function filmCandidateScore(item){
    var p=filmSelectionProfile(item);
    if(p.blocked)return -100000;
    var v=p.vector;
    return v[0]*1000000000+v[1]*1000000+v[2]*10000+v[3]*1000+v[4];
  }
  function filmCompareCandidates(a,b){
    var x=filmSelectionProfile(a),y=filmSelectionProfile(b);
    if(x.blocked!==y.blocked)return x.blocked?1:-1;
    for(var i=0;i<5;i++){
      var d=(y.vector[i]||0)-(x.vector[i]||0);
      if(d)return d;
    }
    var key=function(item){return [filmSourceFamily(item.provider),
      String(item.voice||''),String(item.file&&item.file.text||''),
      String(item.file&&item.file.url||'')].join('\u0001');};
    var aa=key(a),bb=key(b);
    return aa<bb?-1:aa>bb?1:0;
  }
  window.__capsuleSelectionV3={
    language:trackLanguage,languageTier:playbackLanguageTier,
    voiceRank:filmVoiceRank,profile:filmSelectionProfile,
    score:filmCandidateScore,compare:filmCompareCandidates,
    choose:function(list){return (list||[]).slice().sort(filmCompareCandidates)[0]||null;}
  };
  // Transient IDs only: never cache provider responses or signed streams.
  var idMemory=Object.create(null),idMemoryOrder=[];
  function idMemoryKey(movie){
    if(!movie||movie.id===undefined||movie.id===null)return '';
    var year=String(movie.release_date||movie.first_air_date||'').slice(0,4);
    return (isEpisodeMedia(movie)?'tv:':'film:')+
      String(movie.source||'tmdb')+':'+String(movie.id)+':'+year;
  }
  function reuseExternalIds(movie){
    var key=idMemoryKey(movie),entry=key&&idMemory[key];
    if(!entry||entry.until<Date.now())return false;
    ['imdb_id','kinopoisk_id','tmdb_id'].forEach(function(name){
      if(!movie[name]&&entry[name])movie[name]=entry[name];
    });
    return true;
  }
  function rememberExternalIds(movie){
    var key=idMemoryKey(movie);
    if(!key||!(movie.imdb_id||movie.kinopoisk_id))return;
    if(!idMemory[key])idMemoryOrder.push(key);
    idMemory[key]={imdb_id:movie.imdb_id||'',
      kinopoisk_id:movie.kinopoisk_id||'',tmdb_id:movie.tmdb_id||'',
      until:Date.now()+15*60*1000};
    while(idMemoryOrder.length>32)delete idMemory[idMemoryOrder.shift()];
  }
  // Original progressive-file downloader. No provider credentials, DRM,
  // manifest assembly, proxying or third-party code/dependencies.
  var csoDownloads=(function(w,L,$){
    var KEY='capsule_downloads_v1',MAX=32*1024*1024*1024,rows=[],links=Object.create(null),
        active=null,dir=null,idb=null,loaded=false,lastPaint=0,offlineRegistered=false,styleInstalled=false,dashboardRegistered=false,libraryRegistered=false,cardObserver=null,badgeTimer=0,failNotice='',dashboardRefresh=null,libraryRefresh=null,catalogSetup=null,lastRequestAt=0;
    var IDB_MAX=2*1024*1024*1024,CHUNK=4*1024*1024,SEG_MAX=32*1024*1024;
    var icon='<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>';
    function note(s){try{L.Noty.show(s);}catch(e){}}
    function opfs(){return !!(w.isSecureContext&&w.navigator&&w.navigator.storage&&
      typeof w.navigator.storage.getDirectory==='function'&&w.FileSystemFileHandle&&
      typeof w.FileSystemFileHandle.prototype.createWritable==='function');}
    function indexed(){return !!(w.indexedDB&&w.IDBKeyRange&&w.Blob);}
    function supported(){return !!((opfs()||indexed())&&w.AbortController&&
      w.crypto&&w.crypto.getRandomValues&&w.fetch&&w.URL&&w.URL.createObjectURL);}
    function backend(){return opfs()?'opfs':'idb';}
    function clean(s){return String(s||'').replace(/[\x00-\x1f\x7f]/g,' ').slice(0,180);}
    function esc(s){return clean(s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
    function url(s){try{
      s=String(s||'');if(!/^https?:\/\//i.test(s)||/\s/.test(s)||s.length>4096)return '';
      var u=new w.URL(s);
      if(u.username||u.password||u.hash||!u.hostname||!csoSafeAutoTarget(u.href)||
        !csoSafeAutoTarget(u.protocol+'//'+u.hostname.replace(/\.$/,'')+'/')||
        u.hostname.indexOf('.')<0||
        (u.protocol==='http:'&&(!w.location||w.location.protocol!=='http:'))||
        /\.(mpd|ism)(?:\/|$)/i.test(u.pathname))return '';
      return u.href;
    }catch(e){return '';}}
    function mime(s){s=String(s||'').split(';')[0].trim().toLowerCase();return /^(video\/mp4|video\/webm|video\/x-matroska)$/.test(s)?s:'';}
    function signature(t,b){return b.length>=12&&(t==='video/mp4'?
      b[4]===102&&b[5]===116&&b[6]===121&&b[7]===112:
      b[0]===26&&b[1]===69&&b[2]===223&&b[3]===163);}
    function size(n){n=Math.max(0,Number(n)||0);return n>=1073741824?(n/1073741824).toFixed(2)+' ГБ':n>=1048576?(n/1048576).toFixed(1)+' МБ':Math.round(n/1024)+' КБ';}
    function save(){
      try{w.localStorage.setItem(KEY,JSON.stringify(rows.map(function(r){
        return {id:r.id,key:r.key,title:r.title,state:r.state,bytes:r.bytes,total:r.total,type:r.type,reason:r.reason,backend:r.backend,hls:r.state==='done'?r.hls:undefined,hlsBreaks:r.state==='done'?r.hlsBreaks:undefined,hlsMaps:r.state==='done'?r.hlsMaps:undefined,mediaId:r.mediaId,season:r.season,episode:r.episode,voice:r.voice,series:r.series,mediaTitle:r.mediaTitle,episodeTitle:r.episodeTitle,qualityLabel:r.qualityLabel,artPath:r.artPath,posterPath:r.posterPath};
      })));return true;}catch(e){return false;}
    }
    function init(){if(loaded)return;loaded=true;
      try{var a=JSON.parse(w.localStorage.getItem(KEY)||'[]');
        if(!Array.isArray(a))return;
        rows=a.filter(function(r){return r&&/^[a-f0-9]{32}$/.test(r.id)&&typeof r.title==='string';}).slice(0,100).map(function(r){
          return {id:r.id,key:clean(r.key),title:clean(r.title),state:/^(done|cancelled|error)$/.test(r.state)?r.state:'interrupted',
            bytes:Math.max(0,Number(r.bytes)||0),total:Math.max(0,Number(r.total)||0),type:r.type==='application/vnd.apple.mpegurl'?r.type:mime(r.type),reason:clean(r.reason),backend:r.backend==='idb'?'idb':'opfs',hls:Array.isArray(r.hls)&&r.hls.length<=10000?r.hls:null,hlsBreaks:r.hlsBreaks,hlsMaps:r.hlsMaps,mediaId:/^\d{1,15}$/.test(String(r.mediaId||''))?String(r.mediaId):'',season:Number(r.season)||0,episode:Number(r.episode)||0,series:r.series===true,voice:clean(r.voice),mediaTitle:clean(r.mediaTitle),episodeTitle:clean(r.episodeTitle),qualityLabel:clean(r.qualityLabel),artPath:localArtPath(r.artPath),posterPath:localArtPath(r.posterPath)};
        });
        rows.forEach(function(r){
          var p=r.key.split('|'),legacy=p.length>=5&&/^\d+$/.test(p[0])&&/^\d+$/.test(p[1])&&/^\d+$/.test(p[2]);
          if(!r.mediaId&&legacy){r.mediaId=p[0];r.season=Number(p[1]);r.episode=Number(p[2]);r.series=r.season>0;r.voice=p.slice(3,-1).join('|');}
        });
        save();
        rows.filter(function(r){return /^(cancelled|error|interrupted)$/.test(r.state);}).forEach(function(r){
          remove(r).then(function(){rows=rows.filter(function(x){return x!==r;});save();paint(true);}).catch(function(){});
        });
      }catch(e){}
    }
    function directory(){if(!dir)dir=w.navigator.storage.getDirectory().then(function(d){
      return d.getDirectoryHandle('capsule-downloads-v1',{create:true});
    }).catch(function(e){dir=null;throw e;});return dir;}
    // IndexedDB works on ordinary HTTP WebViews; the browser stores bounded
    // blobs on disk. One completed transaction per 4 MiB, with backpressure.
    function openDb(){
      if(!idb)idb=new Promise(function(resolve,reject){
        if(!indexed())return reject(new Error('IndexedDB unavailable'));
        var req=w.indexedDB.open('capsule-download-chunks-v1',1),settled=false;
        req.onupgradeneeded=function(){var db=req.result;if(!db.objectStoreNames.contains('chunks'))db.createObjectStore('chunks');};
        req.onerror=req.onblocked=function(){settled=true;reject(req.error||new Error('IndexedDB unavailable'));};
        req.onsuccess=function(){var db=req.result;if(settled){db.close();return;}
          db.onversionchange=function(){db.close();idb=null;};db.onclose=function(){idb=null;};resolve(db);};
      }).catch(function(e){idb=null;throw e;});
      return idb;
    }
    function tx(mode,work){return openDb().then(function(db){return new Promise(function(resolve,reject){
      var t,value;try{t=db.transaction('chunks',mode);}catch(e){if(e&&e.name==='InvalidStateError')idb=null;reject(e);return;}
      t.oncomplete=function(){resolve(value);};
      t.onabort=t.onerror=function(){reject(t.error||new Error('IndexedDB transaction failed'));};
      try{value=work(t.objectStore('chunks'));}catch(e){try{t.abort();}catch(ignore){}reject(e);}
    });});}
    function range(id){return w.IDBKeyRange.bound([id,0],[id,2147483647]);}
    function idbRemove(id){return tx('readwrite',function(store){store.delete(range(id));});}
    function idbWriter(r){
      var parts=[],length=0,index=0,closed=false;
      function flush(){
        if(!length)return Promise.resolve();
        var blob=new w.Blob(parts),key=[r.id,index++];parts=[];length=0;
        return tx('readwrite',function(store){store.put(blob,key);});
      }
      function write(bytes){
        if(closed)return Promise.reject(new Error('Writer closed'));
        var pos=0;
        function add(){
          if(pos===bytes.byteLength)return Promise.resolve();
          var n=Math.min(CHUNK-length,bytes.byteLength-pos);
          // Copy only the bounded piece; never retain the entire network buffer.
          parts.push(bytes.slice(pos,pos+n));pos+=n;length+=n;
          if(length===CHUNK)return flush().then(add);
          return add();
        }
        return add();
      }
      return {write:write,close:function(){closed=true;return flush();},
        abort:function(){closed=true;parts=[];length=0;return idbRemove(r.id);}};
    }
    function idbFile(r){
      return openDb().then(function(db){return new Promise(function(resolve,reject){
        var t=db.transaction('chunks','readonly'),parts=[],total=0,index=0,valid=true,
          req=t.objectStore('chunks').openCursor(range(r.id));
        t.onerror=t.onabort=function(){reject(t.error||new Error('File unavailable'));};
        req.onsuccess=function(){
          var c=req.result;if(!c)return;
          if(c.key[1]!==index++||!(c.value instanceof w.Blob)||c.value.size>CHUNK||
            !c.value.size||total+c.value.size>r.bytes||total+c.value.size>IDB_MAX){valid=false;try{t.abort();}catch(ignore){}return;}
          total+=c.value.size;parts.push(c.value);c.continue();
        };
        t.oncomplete=function(){
          if(!valid||total!==r.bytes||!total)return reject(new Error('Incomplete file'));
          try{resolve(new w.Blob(parts,{type:r.type}));}catch(e){reject(e);}
        };
      });});
    }
    function writerFor(r){
      if(r.backend==='idb')return openDb().then(function(){return idbWriter(r);});
      return directory().then(function(d){return d.getFileHandle(r.id,{create:true});})
        .then(function(h){return h.createWritable({keepExistingData:false});});
    }
    function fileFor(r){
      return r.backend==='idb'?idbFile(r):directory().then(function(d){return d.getFileHandle(r.id);}).then(function(h){return h.getFile();});
    }
    function remove(r){return (r.backend==='idb'?idbRemove(r.id):directory().then(function(d){return d.removeEntry(r.id);}))
      .catch(function(e){if(e&&e.name==='NotFoundError')return;throw e;});}
    // Offline HLS VOD: clear MPEG-TS only, no keys, DRM, alternate
    // audio, live playlists, byte ranges or remote URLs in saved metadata.
    function isHls(res,link){
      return /(?:mpegurl|vnd\.apple\.mpegurl)/i.test(res.headers.get('Content-Type')||'')||
        /\.m3u8?(?:[?#]|$)/i.test(link);
    }
    function hlsFail(message){var e=new Error(message);e.safe=true;throw e;}
    function hlsUrl(value,base){
      var resolved;try{resolved=url(new w.URL(value,base).href);}catch(e){}
      if(!resolved||(/^https:/i.test(base)&&!/^https:/i.test(resolved)))
        hlsFail('Небезопасная ссылка HLS');
      return resolved;
    }
    function tagged(error,stage){
      if(error&&error.safe)return error;
      var e=new Error(stage==='network'?'Сетевой сбой':'Сбой хранилища');
      e.name=String(error&&error.name||'Error');e.stage=stage;return e;
    }
    function retryable(e,stage){
      return !!(e&&!e.safe&&(stage==='network'?/^(TypeError|NetworkError|AbortError|TimeoutError|TemporaryHttpError)$/:/^(AbortError|InvalidStateError|UnknownError|NotReadableError|TimeoutError|TransactionInactiveError)$/).test(e.name));
    }
    function background(){return !!(w.document&&w.document.visibilityState==='hidden');}
    function waitRetry(signal,delay){
      return new Promise(function(resolve,reject){
        var timer=null,done=false,doc=w.document;
        function finish(error){if(done)return;done=true;if(timer!==null)clearTimeout(timer);signal.removeEventListener('abort',abort);if(doc)doc.removeEventListener('visibilitychange',change);if(w.removeEventListener)w.removeEventListener('online',change);if(error)reject(error);else resolve();}
        function abort(){var e=new Error('Отменено');e.name='AbortError';finish(e);}
        function change(){if(done)return;if(timer!==null){clearTimeout(timer);timer=null;}if(signal.aborted)return abort();
          if(background()||w.navigator&&w.navigator.onLine===false)return;
          timer=setTimeout(function(){timer=null;if(!background()&&(!w.navigator||w.navigator.onLine!==false))finish();},delay);}
        signal.addEventListener('abort',abort);if(doc)doc.addEventListener('visibilitychange',change);if(w.addEventListener)w.addEventListener('online',change);change();
      });
    }
    function retryWork(r,ctrl,work,stage,max){
      var attempt=0;
      function run(){return Promise.resolve().then(function(){
        if(ctrl.signal.aborted){var e=new Error('Отменено');e.name='AbortError';throw e;}return work();
      }).catch(function(e){
        if(ctrl.signal.aborted||!retryable(e,stage)||attempt>=max)throw tagged(e,stage);
        attempt++;r.waiting=true;r.reason=background()?'Ожидает открытия приложения':'Восстановление '+(stage==='network'?'соединения':'хранилища')+' · '+attempt+'/'+max;r.speed=0;paint(true);
        return waitRetry(ctrl.signal,Math.min(6000,700*Math.pow(2,attempt-1))).then(function(){r.waiting=false;r.reason='';paint(true);return run();});
      });}
      return run();
    }
    function requestMedia(link,ctrl,range){
      var opts={mode:'cors',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store',signal:ctrl.signal};
      if(range)opts.headers={Range:'bytes='+range.start+'-'+(range.start+range.length-1)};
      return w.fetch(link,opts).then(function(res){
      if(!res.ok||res.status!==(range?206:200)){try{if(res.body)res.body.cancel().catch(function(){});}catch(e){}
        if(res.status===408||res.status===429||res.status>=500){var e=new Error('Temporary HTTP');e.name='TemporaryHttpError';throw e;}
        hlsFail('Источник отклонил запрос · HTTP '+res.status);}
      if(range){
        var cr=res.headers.get('Content-Range'),expected='bytes '+range.start+'-'+(range.start+range.length-1)+'/';
        // If CORS hides Content-Range, a 206 with the exact requested
        // length is still not sufficient to verify the offset. Fail closed.
        if(!cr||cr.indexOf(expected)!==0||!/^(?:\d+|\*)$/.test(cr.slice(expected.length))){
          try{if(res.body)res.body.cancel().catch(function(){});}catch(e){}
          hlsFail('HLS: сервер не подтвердил диапазон байтов');
        }
      }
      return res;
    });}
    function bounded(res,max,guard,range){
      if(!res.ok||res.status!==(range?206:200)||!res.body||!res.body.getReader)hlsFail('Поток недоступен');
      var n=Number(res.headers.get('Content-Length')||0);
      if(!isFinite(n)||n<0||n>max)hlsFail('Часть потока слишком большая');
      var reader=res.body.getReader(),parts=[],total=0;
      function step(){guard();return reader.read().then(function(p){
        guard();if(p.done){
          if((n&&n!==total)||(range&&range.length!==total))hlsFail('Неполная часть потока');
          return new w.Blob(parts);
        }
        if(!p.value||!p.value.byteLength)return step();
        total+=p.value.byteLength;if(total>max)hlsFail('Часть потока слишком большая');
        parts.push(p.value);return step();
      });}
      return Promise.resolve().then(step).catch(function(e){
        try{reader.cancel().catch(function(){});}catch(ignore){}throw e;
      });
    }
    function hlsRange(value,previous,target){
      var m=/^(\d+)(?:@(\d+))?$/.exec(value);
      if(!m)hlsFail('Некорректный диапазон HLS');
      var len=Number(m[1]),start=m[2]!==undefined?Number(m[2]):
        previous&&previous.url===target?previous.start+previous.length:NaN;
      if(!Number.isSafeInteger(start)||start<0||!Number.isSafeInteger(len)||len<=0||len>SEG_MAX||!Number.isSafeInteger(start+len))
        hlsFail('Некорректный диапазон HLS');
      return {start:start,length:len,url:target};
    }
    function parseMap(value,base){
      // Parse quoted attributes strictly, including commas within a URI.
      var rest=value,attrs=Object.create(null);
      while(rest){
        var m=/^([A-Z0-9-]+)="([^"\r\n]*)"(,|$)/.exec(rest);
        if(!m||attrs[m[1]]!==undefined||! /^(URI|BYTERANGE)$/.test(m[1]))hlsFail('Некорректный EXT-X-MAP');
        attrs[m[1]]=m[2];rest=rest.slice(m[0].length);
        if(m[3]&&!rest)hlsFail('Некорректный EXT-X-MAP');
      }
      if(!attrs.URI)hlsFail('EXT-X-MAP без URI');
      var target=hlsUrl(attrs.URI,base);
      return {url:target,range:attrs.BYTERANGE===undefined?null:hlsRange(attrs.BYTERANGE,null,target)};
    }
    function parseHls(raw,base,height){
      var lines=String(raw).replace(/^\uFEFF/,'').split(/\r?\n/).map(function(x){return x.trim();});
      if(lines[0]!=='#EXTM3U')hlsFail('Ответ не является HLS');
      var variants=[],segments=[],variant=null,duration=null,end=false,master=false,discontinuity=false,map=null,rangeText=null,previousRange=null;
      // These tags provide metadata only. Do not fetch their URIs or change
      // the segment sequence, even when they contain ad/cue metadata.
      var metadata=new Set(['EXT-X-VERSION','EXT-X-TARGETDURATION','EXT-X-MEDIA-SEQUENCE',
        'EXT-X-PLAYLIST-TYPE','EXT-X-INDEPENDENT-SEGMENTS','EXT-X-PROGRAM-DATE-TIME',
        'EXT-X-DISCONTINUITY-SEQUENCE','EXT-X-START','EXT-X-ALLOW-CACHE',
        'EXT-X-DATERANGE','EXT-X-SESSION-DATA','EXT-X-I-FRAME-STREAM-INF',
        'EXT-X-CUE-OUT','EXT-X-CUE-IN','EXT-X-CUE-OUT-CONT','EXT-OATCLS-SCTE35',
        'EXT-X-SCTE35','EXT-X-ASSET','EXT-X-BITRATE']);
      var unsupported=new Set(['EXT-X-SESSION-KEY',
        'EXT-X-I-FRAMES-ONLY','EXT-X-GAP','EXT-X-PART','EXT-X-SKIP','EXT-X-DEFINE',
        'EXT-X-CONTENT-STEERING','EXT-X-PRELOAD-HINT','EXT-X-RENDITION-REPORT']);
      function unsupportedTag(tag){hlsFail('Неподдерживаемая инструкция HLS: '+tag);}
      lines.slice(1).forEach(function(line){
        if(!line)return;
        if(line.charAt(0)==='#'){
          var colon=line.indexOf(':'),tag=(colon<0?line.slice(1):line.slice(1,colon)).toUpperCase(),
            value=colon<0?'':line.slice(colon+1);
          if(!/^EXT/.test(tag))return;
          if(!/^[A-Z0-9-]{1,64}$/.test(tag))hlsFail('Некорректная инструкция HLS');
          if(unsupported.has(tag))unsupportedTag(tag);
          if(tag==='EXT-X-KEY'){
            if(!/^METHOD=NONE$/i.test(value))hlsFail('Зашифрованный HLS не поддерживается');
            return;
          }
          if(tag==='EXT-X-MEDIA'){
            // Only in-band captions and in-band audio are safe to ignore.
            // An external rendition requires its own offline media track.
            if(/(?:^|,)URI\s*=/i.test(value)||!/(?:^|,)TYPE=(?:CLOSED-CAPTIONS|AUDIO)(?:,|$)/i.test(value))
              unsupportedTag(tag);
            return;
          }
          if(tag==='EXT-X-MAP'){
            if(master||end)hlsFail('Некорректный EXT-X-MAP');
            map=parseMap(value,base);return;
          }
          if(tag==='EXT-X-BYTERANGE'){
            if(master||end||rangeText!==null)hlsFail('Некорректный диапазон HLS');
            rangeText=value;return;
          }
          if(tag==='EXT-X-STREAM-INF'){
            if(variant!==null||segments.length||duration!==null||end||discontinuity||map||rangeText!==null)hlsFail('Некорректный плейлист');
            master=true;
            var b=/(?:^|[:,])BANDWIDTH=(\d+)/i.exec(value),r=/(?:^|,)RESOLUTION=\d+x(\d+)/i.exec(value);
            variant={bandwidth:b?Number(b[1]):0,height:r?Number(r[1]):0};return;
          }
          if(tag==='EXTINF'){
            if(master||duration!==null||end)hlsFail('Некорректный плейлист');
            duration=Number(value.split(',')[0]);
            if(!isFinite(duration)||duration<=0||duration>3600)hlsFail('Некорректная длительность');
            return;
          }
          if(tag==='EXT-X-DISCONTINUITY'){
            if(colon>=0||master||end||discontinuity)hlsFail('Некорректный разрыв HLS');
            discontinuity=true;return;
          }
          if(tag==='EXT-X-ENDLIST'){
            if(colon>=0||master||duration!==null||discontinuity||rangeText!==null)hlsFail('Некорректный конец HLS');
            end=true;return;
          }
          if(metadata.has(tag))return;
          unsupportedTag(tag);
        }
        if(master&&variant){variant.url=hlsUrl(line,base);variants.push(variant);variant=null;}
        else if(!master&&duration!==null&&!end){
          var target=hlsUrl(line,base),range=rangeText===null?null:hlsRange(rangeText,previousRange,target);
          segments.push({url:target,duration:duration,discontinuity:discontinuity,map:map,range:range});
          previousRange=range;rangeText=null;duration=null;discontinuity=false;
        }else hlsFail('Некорректный плейлист');
        if(segments.length>10000||variants.length>64)hlsFail('Слишком большой плейлист');
      });
      if(master){
        if(!variants.length||variant)hlsFail('Нет вариантов HLS');
        variants.sort(function(a,b){return b.height-a.height||b.bandwidth-a.bandwidth;});
        var chosen=height?variants.find(function(v){return v.height===height;}):variants[0];
        if(!chosen)hlsFail('В HLS нет выбранного качества '+height+'p');
        return {variant:chosen.url,height:chosen.height};
      }
      if(!end||!segments.length||duration!==null||discontinuity)hlsFail('Поддерживаются только завершённые HLS-записи');
      if(segments.some(function(x){return !!x.map;})&&!segments.every(function(x){return !!x.map;}))
        hlsFail('Смешанный HLS TS/fMP4 не поддерживается');
      return {segments:segments};
    }
    function sameMap(a,b){return !!(a&&b&&a.url===b.url&&(!a.range&&!b.range||a.range&&b.range&&a.range.start===b.range.start&&a.range.length===b.range.length));}
    function validMp4(buf,init){
      if(!buf||buf.byteLength<16||buf.byteLength>SEG_MAX)return false;
      var d=new DataView(buf),at=0,types=new Set(),count=0;
      while(at<d.byteLength){
        if(d.byteLength-at<8||++count>10000)return false;
        var n=d.getUint32(at),header=8,t=String.fromCharCode(d.getUint8(at+4),d.getUint8(at+5),d.getUint8(at+6),d.getUint8(at+7));
        if(n===1){if(d.byteLength-at<16)return false;n=d.getUint32(at+8)*4294967296+d.getUint32(at+12);header=16;}
        else if(n===0)n=d.byteLength-at;
        if(!Number.isSafeInteger(n)||n<header||n>d.byteLength-at)return false;
        types.add(t);at+=n;
      }
      return init?types.has('ftyp')&&types.has('moov')&&!types.has('moof')&&!types.has('mdat'):
        types.has('moof')&&types.has('mdat')&&!types.has('moov');
    }
    function validTs(buf){
      var b=new Uint8Array(buf);
      return b.length>=188&&b.length%188===0&&b[0]===71&&b[188]=== (b.length>188?71:undefined)&&b[376]===(b.length>376?71:undefined);
    }
    function downloadHls(r,res,link,ctrl,guard,start){
      if(!indexed())hlsFail('Для HLS нужен IndexedDB');
      r.backend='idb';r.type='application/vnd.apple.mpegurl';r.total=0;
      function resolve(response,base,depth){
        var first=response;
        return retryWork(r,ctrl,function(){var p=first?Promise.resolve(first):requestMedia(base,ctrl);first=null;return p.then(function(reply){return bounded(reply,2*1024*1024,guard);});},'network',3).then(function(blob){return blob.text();}).then(function(raw){
          var p=parseHls(raw,base,r.downloadHeight||0);
          if(p.height)r.qualityLabel=p.height+'p';
          if(!p.variant)return p.segments;
          if(depth>=2)hlsFail('Слишком много вложенных плейлистов');
          return resolve(null,p.variant,depth+1);
        });
      }
      return resolve(res,link,0).then(function(segments){
        r.segmentTotal=segments.length;r.segmentDone=0;r.hls=[];r.hlsBreaks=[];r.hlsMaps=segments[0].map?[]:undefined;
        var lastMap=null;
        function storePart(item,key,kind){
          guard();var remaining=MAX-r.bytes,cap=Math.min(SEG_MAX,remaining,item.range?item.range.length:SEG_MAX);
          if(cap<=0||item.range&&item.range.length>cap)hlsFail('Превышен лимит '+size(MAX));
          return retryWork(r,ctrl,function(){return requestMedia(item.url,ctrl,item.range).then(function(response){return bounded(response,cap,guard,item.range);});},'network',4).then(function(blob){
            return (kind==='ts'?blob.slice(0,Math.min(blob.size,377)).arrayBuffer():blob.arrayBuffer()).then(function(buf){
              if(kind==='ts'){var b=new Uint8Array(buf);if(blob.size<188||blob.size%188||b[0]!==71||(b.length>188&&b[188]!==71)||(b.length>376&&b[376]!==71))hlsFail('Сегмент не является MPEG-TS');}
              else if(!validMp4(buf,kind==='init'))hlsFail(kind==='init'?'Некорректный инициализационный MP4':'Некорректный фрагмент MP4');
              guard();return retryWork(r,ctrl,function(){guard();return tx('readwrite',function(store){store.put(blob,[r.id,key]);});},'storage',3);
            }).then(function(){r.bytes+=blob.size;});
          });
        }
        function next(){
          guard();var i=r.segmentDone;if(i===segments.length)return;
          var item=segments[i],remaining=MAX-r.bytes;
          if(remaining<=0)hlsFail('Превышен лимит '+size(MAX));
          var storage=w.navigator&&w.navigator.storage;
          var check=(i%16===0&&storage&&typeof storage.estimate==='function')?
            storage.estimate().then(function(e){
              if(e.quota>0&&e.quota-(e.usage||0)<Math.min(SEG_MAX,remaining))hlsFail('Недостаточно свободного места');
            }):Promise.resolve();
          return check.catch(function(e){if(e&&e.safe)throw e;}).then(function(){
            if(item.map&&!sameMap(item.map,lastMap)){
              return storePart(item.map,10000+i,'init').then(function(){r.hlsMaps.push(i);lastMap=item.map;});
            }
          }).then(function(){return storePart(item,i,item.map?'mp4':'ts');}).then(function(){
            r.hls.push(item.duration);if(item.discontinuity)r.hlsBreaks.push(i);r.segmentDone++;
            r.speed=r.bytes/Math.max(1,(Date.now()-start)/1000);paint(false);return next();
          });
        }
        return next();
      });
    }
    // The offline player owns its Hls instance. No global Hls patch, blob
    // playlists, provider URLs, external players or fallback network loader.
    function validBreaks(r){
      if(r.hlsBreaks===undefined)return true; // legacy downloads
      if(!Array.isArray(r.hlsBreaks)||r.hlsBreaks.length>r.hls.length)return false;
      var previous=-1;
      return r.hlsBreaks.every(function(i){
        if(!Number.isInteger(i)||i<=previous||i>=r.hls.length)return false;
        previous=i;return true;
      });
    }
    function validMaps(r){if(r.hlsMaps===undefined)return true;if(!Array.isArray(r.hlsMaps)||!r.hlsMaps.length||r.hlsMaps[0]!==0||r.hlsMaps.length>r.hls.length)return false;var prev=-1;return r.hlsMaps.every(function(i){if(!Number.isInteger(i)||i<=prev||i>=r.hls.length)return false;prev=i;return true;});}
    function validHls(r){
      return r&&r.state==='done'&&r.type==='application/vnd.apple.mpegurl'&&
        r.backend==='idb'&&Array.isArray(r.hls)&&r.hls.length>0&&r.hls.length<=10000&&
        Number.isSafeInteger(r.bytes)&&r.bytes>0&&r.bytes<=MAX&&
        r.hls.every(function(d){return typeof d==='number'&&isFinite(d)&&d>0&&d<=3600;})&&validBreaks(r)&&validMaps(r);
    }
    function localManifest(r,base){
      if(!validHls(r))throw Error('Invalid offline manifest');
      var lines=['#EXTM3U',(r.hlsMaps?'#EXT-X-VERSION:7':'#EXT-X-VERSION:3'),'#EXT-X-PLAYLIST-TYPE:VOD',
        '#EXT-X-TARGETDURATION:'+Math.ceil(Math.max.apply(null,r.hls)),'#EXT-X-MEDIA-SEQUENCE:0'];
      var breaks=new Set(r.hlsBreaks||[]);
      var maps=new Set(r.hlsMaps||[]);
      r.hls.forEach(function(d,i){if(breaks.has(i))lines.push('#EXT-X-DISCONTINUITY');if(maps.has(i))lines.push('#EXT-X-MAP:URI="'+base+'init/'+i+'.mp4"');lines.push('#EXTINF:'+d+',',base+'seg/'+i+(r.hlsMaps?'.m4s':'.ts'));});
      lines.push('#EXT-X-ENDLIST');return lines.join('\n')+'\n';
    }
    function segmentAt(r,i){
      var init=i>=10000;
      if(!validHls(r)||!Number.isInteger(i)||i<0||(init?!(r.hlsMaps||[]).includes(i-10000):i>=r.hls.length))return Promise.reject(Error('Invalid segment'));
      return openDb().then(function(db){return new Promise(function(resolve,reject){
        var t=db.transaction('chunks','readonly'),req=t.objectStore('chunks').get([r.id,i]),blob;
        req.onsuccess=function(){blob=req.result;};
        t.onerror=t.onabort=function(){reject(Error('Read failed'));};
        t.oncomplete=function(){
          if(!(blob instanceof w.Blob)||blob.size>(SEG_MAX)||blob.size<(r.hlsMaps?16:188)||(!r.hlsMaps&&blob.size%188!==0))
            return reject(Error('Missing segment'));
          resolve(blob);
        };
      });}).then(function(blob){return blob.arrayBuffer();}).then(function(buf){
        if(r.hlsMaps){if(!validMp4(buf,init))throw Error('Invalid MP4');}
        else if(!validTs(buf))throw Error('Invalid TS');
        return buf;
      });
    }
    function localLoader(r,read){
      var base='https://capsule-offline.invalid/'+r.id+'/',manifest=base+'index.m3u8',text=localManifest(r,base);
      function now(){return w.performance&&w.performance.now?w.performance.now():Date.now();}
      function newStats(start,retry){return {aborted:false,loaded:0,total:0,retry:retry||0,chunkCount:0,bwEstimate:0,
        loading:{start:start,first:0,end:0},parsing:{start:0,end:0},
        buffering:{start:0,first:0,end:0},trequest:start,tfirst:0,tload:0};}
      // Hls FragmentLoader assigns frag.stats = loader.stats BEFORE load().
      // Preserve that object identity throughout the request.
      function Loader(){this.context=null;this.stats=newStats(0,0);this.generation=0;this.timer=null;this.callbacks=null;}
      Loader.prototype.reset=function(notify){
        var cb=this.callbacks,ctx=this.context,stats=this.stats;
        this.callbacks=null;this.generation++;if(this.timer!==null){clearTimeout(this.timer);this.timer=null;}
        stats.aborted=true;
        if(notify&&cb&&cb.onAbort)cb.onAbort(stats,ctx,null);
      };
      Loader.prototype.abort=function(){this.reset(true);};
      Loader.prototype.destroy=function(){this.reset(false);this.context=null;};
      Loader.prototype.getCacheAge=function(){return null;};
      Loader.prototype.getResponseHeader=function(){return null;};
      Loader.prototype.load=function(context,config,cb){
        this.reset(false);
        var self=this,generation=this.generation,u=String(context.url||''),start=now(),
          stats=this.stats;
        Object.assign(stats,newStats(start,stats.retry));
        this.context=context;this.callbacks=cb;
        function live(){return generation===self.generation&&!stats.aborted;}
        function clear(){self.callbacks=null;if(self.timer!==null){clearTimeout(self.timer);self.timer=null;}}
        function reject(){if(!live())return;clear();cb.onError({code:404,text:'Local media unavailable'},context,null,stats);}
        self.timer=setTimeout(function(){if(!live())return;self.reset(false);cb.onTimeout(stats,context,null);},15000);
        Promise.resolve().then(function(){
          if(!live())throw Error('Aborted');
          if(u===manifest&&!context.rangeEnd&&context.responseType!=='arraybuffer')return text;
          if(u.indexOf(base)!==0||context.rangeEnd||context.rangeStart||context.responseType!=='arraybuffer')throw Error('Blocked request');
          var suffix=u.slice(base.length),m=/^seg\/(0|[1-9]\d{0,4})\.(ts|m4s)$/.exec(suffix);
          if(m&&Number(m[1])<r.hls.length&&m[2]===(r.hlsMaps?'m4s':'ts'))return read(r,Number(m[1]));
          m=/^init\/(0|[1-9]\d{0,4})\.mp4$/.exec(suffix);
          if(m&&r.hlsMaps&&r.hlsMaps.includes(Number(m[1])))return read(r,10000+Number(m[1]));
          throw Error('Blocked request');
        }).then(function(data){
          if(!live())return;clear();
          stats.loading.first=stats.loading.end=now();stats.tfirst=stats.tload=stats.loading.end;
          stats.loaded=stats.total=typeof data==='string'?data.length:data.byteLength;
          stats.chunkCount=1;
          stats.bwEstimate=stats.total*8000/Math.max(1,stats.loading.end-start);
          if(cb.onProgress&&typeof data!=='string')cb.onProgress(stats,context,data,null);
          if(live())cb.onSuccess({url:u,data:data,code:200},stats,context,null);
        },reject);
      };
      return {Loader:Loader,manifest:manifest};
    }
    // Standard file export: no private Android paths, no synthetic content
    // URI, no remote service, no base64 of a complete movie.
    function exportSpec(r){
      if(!r||!allowedLocal(r)||!Number.isSafeInteger(r.bytes)||r.bytes<=0||r.bytes>MAX)return null;
      var type=r.hls?(validHls(r)&&!r.hlsMaps&&!(r.hlsBreaks&&r.hlsBreaks.length)?'video/mp2t':''):mime(r.type);
      var ext={'video/mp2t':'.ts','video/mp4':'.mp4','video/webm':'.webm','video/x-matroska':'.mkv'}[type];
      if(!ext)return null;
      var name=clean(r.title).replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').replace(/^[.\s]+|[.\s]+$/g,'').slice(0,100)||'Capsule';
      return {type:type,ext:ext,name:name+ext};
    }
    function exportSupported(){return typeof w.showSaveFilePicker==='function';}
    function exportTo(r,writer,readSegment,readFile,report,guard){
      var spec=exportSpec(r),written=0,i=0;
      if(!spec)return Promise.reject(Error('Invalid file'));
      function write(value){
        guard();
        var size=value.byteLength===undefined?value.size:value.byteLength;
        if(!Number.isSafeInteger(size)||size<=0||size>r.bytes-written)throw Error('Invalid size');
        return Promise.resolve(writer.write(value)).then(function(){written+=size;report(written,r.bytes);});
      }
      function next(){
        guard();if(i===r.hls.length)return;
        return readSegment(r,i++).then(write).then(next);
      }
      function regular(){
        return readFile(r).then(function(file){
          if(!file||file.size!==r.bytes)throw Error('Incomplete file');
          var offset=0;
          function chunk(){
            guard();if(offset===file.size)return;
            var end=Math.min(file.size,offset+CHUNK),part=file.slice(offset,end);
            offset=end;return write(part).then(chunk);
          }
          return chunk();
        });
      }
      return Promise.resolve().then(function(){return r.hls?next():regular();}).then(function(){
        guard();if(written!==r.bytes)throw Error('Incomplete file');
        return writer.close();
      });
    }
    function exportVideo(r,report){
      var spec=exportSpec(r);
      if(!spec||!exportSupported())return Promise.reject(Error('Export unavailable'));
      var writer=null,accepted=false;
      // The picker must be invoked synchronously from the user's gesture.
      var types={};types[spec.type]=[spec.ext];
      var pick;
      try{pick=w.showSaveFilePicker({suggestedName:spec.name,types:[{description:'Видео',accept:types}]});}
      catch(e){return Promise.reject(e);}
      return Promise.resolve(pick).then(function(handle){
        if(!handle||typeof handle.createWritable!=='function')throw Error('No file writer');
        return handle.createWritable({keepExistingData:false});
      }).then(function(out){
        writer=out;
        return exportTo(r,writer,segmentAt,fileFor,report||function(){},function(){
          if(rows.indexOf(r)<0||!allowedLocal(r))throw Error('Download removed');
        });
      }).then(function(){accepted=true;return true;}).catch(function(e){
        if(!writer||accepted)throw e;
        return Promise.resolve().then(function(){return writer.abort();}).catch(function(){}).then(function(){throw e;});
      });
    }
    function installDownloadStyle(){
      if(styleInstalled)return;
      var css=[
        '.cso-saved-card,.cso-saved-episode{position:absolute;right:.38em;bottom:.38em;z-index:8;display:flex;align-items:center;justify-content:center;gap:.24em;min-width:1.7em;height:1.7em;box-sizing:border-box;padding:.22em .38em;border-radius:.42em;background:rgba(16,16,18,.91);color:#fff;box-shadow:0 1px 5px #0005;font-size:.83em;font-weight:600;line-height:1;pointer-events:none}',
        '.cso-saved-card svg,.cso-saved-episode svg{width:1.12em;height:1.12em;flex:none}.cso-saved-episode.hide{display:none!important}.cso-dl-has{color:inherit!important}.cso-dl-has svg{opacity:1}',
        '.cso-download-dashboard,.cso-library,.cso-dl-screen{box-sizing:border-box;max-width:52em;margin:0 auto;padding:1.15em 1.5em;color:inherit}',
        '.cso-dash-hero,.cso-library-head,.cso-dl-intro{padding:.2em 0 1.15em;margin-bottom:1em;border-bottom:1px solid #ffffff16;background:none;border-radius:0}.cso-dash-title,.cso-library-title,.cso-dl-intro-title{font-size:1.65em;font-weight:650;line-height:1.2;letter-spacing:-.025em;overflow-wrap:anywhere}.cso-library-eyebrow{font-size:.72em;font-weight:600;letter-spacing:.09em;opacity:.5;margin-bottom:.5em}.cso-dash-summary,.cso-library-sub,.cso-dl-intro-sub{font-size:.85em;opacity:.66;margin-top:.4em;line-height:1.45}',
        '.cso-dash-list,.cso-library-list{max-height:55vh;overflow:auto;min-height:0}.cso-dash-task{padding:1em 0;border-bottom:1px solid #ffffff12}.cso-dl-name,.cso-library-name{font-weight:600;overflow-wrap:anywhere;line-height:1.3}.cso-dl-meta,.cso-library-meta{font-size:.78em;opacity:.65;margin-top:.35em;line-height:1.4;overflow-wrap:anywhere}.cso-dl-track{height:.24em;background:#ffffff1d;border-radius:1em;overflow:hidden;margin-top:.75em}.cso-dl-fill{height:100%;width:0;background:#e8e8ea;border-radius:1em;transition:width .2s linear}.cso-dash-empty,.cso-dash-hint,.cso-library-hint{font-size:.85em;opacity:.6;line-height:1.5;margin:.9em 0}',
        '.cso-library-tools,.cso-dl-controls{display:flex;align-items:center;flex-wrap:wrap;gap:.48em}.cso-dash-back,.cso-library-action,.cso-dl-action{box-sizing:border-box;min-height:2.5em;display:inline-flex;align-items:center;justify-content:center;padding:.58em .85em;border-radius:.65em;background:#ffffff0e;border:1px solid #ffffff15;font-size:.87em;font-weight:600;line-height:1.25}.cso-dash-back{margin-top:1em}.cso-library-primary,.cso-dl-action-primary{background:#ededee;color:#151517;border-color:transparent}.cso-library-danger{color:#f5b2b2;background:#ffffff0e}.cso-dash-back.focus,.cso-library-action.focus,.cso-dl-action.focus{background:#fff;color:#161616;border-color:#fff;box-shadow:0 0 0 2px #ffffff32}',
        '.cso-library-season,.cso-dl-section-label{font-weight:600;font-size:.82em;opacity:.67;margin:1.1em 0 .55em}.cso-library-item{display:flex;align-items:center;gap:.8em;min-height:3.5em;padding:.55em .7em;border-radius:.65em;border:1px solid transparent;border-bottom-color:#ffffff0e;margin-bottom:.2em;box-sizing:border-box}.cso-library-item.focus{border-color:#fff;background:#ffffff15}.cso-library-item.cso-library-chosen{background:#ffffff14}.cso-library-number{min-width:1.65em;font-size:1.15em;font-weight:650;opacity:.85}.cso-library-info{flex:1;min-width:0}.cso-library-check{width:1.32em;height:1.32em;border:1px solid #ffffff60;border-radius:.32em;display:flex;align-items:center;justify-content:center;flex:none;font-size:.85em}.cso-library-chosen .cso-library-check{background:#f0f0f0;color:#151517;border-color:transparent}',
        '.cso-op{position:fixed;inset:0;z-index:100000;background:#000;color:#fff;overflow:hidden;box-sizing:border-box;font-family:inherit}.cso-op-video{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#000}.cso-op-crop .cso-op-video{object-fit:cover}.cso-op-top,.cso-op-bottom{position:absolute;left:0;right:0;z-index:2;box-sizing:border-box;transition:opacity .2s,transform .2s}.cso-op-top{top:0;display:flex;align-items:flex-start;gap:.8em;padding:1.25em 2em 2.5em;background:linear-gradient(#000c,transparent)}.cso-op-heading{min-width:0;flex:1;padding-top:.2em}.cso-op-title{font-size:1.55em;font-weight:550;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.cso-op-sub{font-size:.86em;opacity:.65;margin-top:.35em}.cso-op-badge{font-size:.7em;opacity:.75;letter-spacing:.07em;padding:.6em 0}.cso-op-bottom{bottom:0;padding:3.1em 2.1em 1.4em;background:linear-gradient(transparent,#000d 60%,#000e)}',
        '.cso-op-times{display:flex;justify-content:space-between;align-items:center;font-size:.9em;font-variant-numeric:tabular-nums;opacity:.92}.cso-op-timeline{padding:.65em 0;margin:.12em 0 .75em;border-radius:.3em}.cso-op-timeline.focus{outline:2px solid #fff;outline-offset:.18em}.cso-op-timeline input{display:block;width:100%;height:.25em;margin:0;appearance:none;-webkit-appearance:none;border-radius:1em;background:linear-gradient(to right,#fff 0%,#fff var(--cso-pos,0%),#ffffff66 var(--cso-pos,0%),#ffffff66 var(--cso-buf,0%),#ffffff26 var(--cso-buf,0%));outline:none}.cso-op-timeline input::-webkit-slider-thumb{-webkit-appearance:none;width:.78em;height:.78em;border-radius:50%;background:#fff}.cso-op-actions{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:.7em}.cso-op-group{display:flex;align-items:center;gap:.42em}.cso-op-left{justify-content:flex-start}.cso-op-center{justify-content:center}.cso-op-right{justify-content:flex-end}',
        '.cso-op-btn{display:flex;position:relative;align-items:center;justify-content:center;min-width:2.65em;height:2.65em;box-sizing:border-box;padding:.55em;border-radius:.35em;border:1px solid transparent;background:transparent;color:white}.cso-op-btn svg{width:1.5em;height:1.5em;flex:none}.cso-op-btn span{display:none;position:absolute;bottom:100%;left:50%;transform:translateX(-50%);white-space:nowrap;background:#242426;color:#fff;font-size:.68em;border-radius:.35em;padding:.45em .65em;margin-bottom:.4em;pointer-events:none}.cso-op-btn.focus{background:#fff;color:#111;border-color:#fff}.cso-op-btn.focus span{display:block}.cso-op-main{height:3.3em;min-width:3.3em;border-radius:.45em}.cso-op-main svg{width:1.9em;height:1.9em}.cso-op-top .cso-op-btn.focus span,.cso-op-queue-head .cso-op-btn.focus span{display:none}.cso-op-disabled{opacity:.28;pointer-events:none}.cso-op-hidden .cso-op-top{opacity:0;transform:translateY(-.5em);pointer-events:none}.cso-op-hidden .cso-op-bottom{opacity:0;transform:translateY(.5em);pointer-events:none}',
        '.cso-op-message{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:1;max-width:80%;text-align:center;background:#0009;border-radius:.5em;padding:.8em 1.2em;opacity:0;pointer-events:none}.cso-op-message.cso-op-visible{opacity:1}.cso-op-queue{display:none;position:absolute;z-index:3;right:0;top:0;bottom:0;width:min(25em,92%);background:#1a1a1cf5;padding:1.1em;box-sizing:border-box;flex-direction:column;gap:.65em;box-shadow:-1em 0 3em #0007}.cso-op-queue-open .cso-op-queue,.cso-op-settings-open .cso-op-queue{display:flex}.cso-op-queue-open .cso-op-top,.cso-op-queue-open .cso-op-bottom,.cso-op-settings-open .cso-op-top,.cso-op-settings-open .cso-op-bottom{opacity:.3;pointer-events:none}.cso-op-queue-head{display:flex;align-items:center;gap:.6em;font-weight:600}.cso-op-queue-list{overflow:auto;min-height:0;flex:1}.cso-op-queue-item{display:flex;align-items:center;gap:.8em;padding:.7em .8em;margin-bottom:.3em;border:1px solid transparent;border-radius:.5em;background:#ffffff08}.cso-op-queue-item.focus{border-color:#fff;background:#ffffff1a}.cso-op-current{background:#ffffff13}.cso-op-queue-number{font-size:1.2em;font-weight:600;min-width:1.7em}.cso-op-queue-name{font-weight:550}.cso-op-queue-meta{font-size:.76em;opacity:.65;margin-top:.25em}',
        '@media(max-width:600px){.cso-download-dashboard,.cso-library,.cso-dl-screen{padding:.65em .8em}.cso-dash-title,.cso-library-title,.cso-dl-intro-title{font-size:1.3em}.cso-library-list{max-height:46vh}.cso-op-top{padding:.65em .7em 1.8em;gap:.4em}.cso-op-title{font-size:1.15em}.cso-op-bottom{padding:1.9em .75em .65em}.cso-op-actions{gap:.2em}.cso-op-group{gap:.1em}.cso-op-btn{min-width:2.1em;height:2.1em;padding:.3em}.cso-op-btn svg{width:1.25em;height:1.25em}.cso-op-main{min-width:2.65em;height:2.65em}.cso-op-main svg{width:1.65em;height:1.65em}.cso-op-btn.focus span{display:none}.cso-op-timeline{padding:.65em 0}}@media(prefers-reduced-motion:reduce){.cso-op-top,.cso-op-bottom,.cso-dl-fill{transition:none}}'
      ].join('');
      css+='.cso-op .cso-op-native-panel{position:absolute;left:0;right:0;bottom:0;z-index:2;transition:opacity .2s,transform .2s}.cso-op-hidden .cso-op-native-panel{opacity:0;transform:translateY(.5em);pointer-events:none}.cso-op-queue-open .cso-op-native-panel,.cso-op-settings-open .cso-op-native-panel{opacity:.3;pointer-events:none}.cso-op .cso-op-native-panel .player-panel__timeline{position:relative}.cso-op .cso-op-native-seek{position:absolute;inset:-.5em 0;width:100%;height:calc(100% + 1em);margin:0;opacity:0;cursor:pointer;z-index:2}.cso-op-native-prev svg{width:1.5em;height:1.5em}.cso-op .cso-op-native-panel .cso-op-disabled{opacity:.25;pointer-events:none}.cso-dl-intro{padding-bottom:.75em;margin-bottom:.65em}.cso-dl-controls{margin-left:auto}.cso-dl-screen .cso-dl-section-label{margin-top:.85em}@media(max-width:600px){.cso-dl-controls{margin-left:0}}';
      css+='.cso-offline-host-select{z-index:100010!important}.cso-op-native-menu .cso-op-top,.cso-op-native-menu .cso-op-bottom,.cso-op-native-menu .cso-op-native-panel{opacity:.3;pointer-events:none}.cso-native-episode-progress{height:.2em;margin-top:.5em;background:#ffffff25;border-radius:1em;overflow:hidden}.cso-native-episode-progress>div{height:100%;background:currentColor;border-radius:inherit}.cso-library-item{background:rgba(255,255,255,.055);border:0;margin-bottom:.45em;padding:.85em;border-radius:.8em}.cso-library-item.focus{box-shadow:inset 0 0 0 2px #fff}.cso-library-number{display:flex;align-items:center;justify-content:center;min-width:2.5em;height:2.1em;background:#ffffff0c;border-radius:.45em}.cso-library-head,.cso-dash-hero{padding-bottom:1em}.cso-dash-task{background:rgba(255,255,255,.055);border:0;border-radius:.8em;margin-bottom:.5em;padding:.85em 1em}.cso-dash-title,.cso-library-title{letter-spacing:0}.cso-library-list{padding:.2em .25em .6em}@media(max-width:600px){}';
      css+='.cso-root .cso-simple-head .cso-dl-controls{display:flex;align-items:center;flex-wrap:wrap;margin:0;gap:.5em}.cso-root .cso-simple-head .cso-dl-toolbar-button{min-height:2.55em;margin:0;flex:0 0 auto;border:1px solid rgba(255,255,255,.17);border-radius:.75em;padding:.32em .85em;background:rgba(255,255,255,.065);display:inline-flex;align-items:center;gap:.45em;box-sizing:border-box;box-shadow:inset 0 1px 0 rgba(255,255,255,.055);transition:border-color .16s ease,background-color .16s ease}.cso-root .cso-simple-head .cso-dl-toolbar-button.focus{border-color:rgba(255,255,255,.88);background:rgba(255,255,255,.13);box-shadow:inset 0 0 0 1px rgba(255,255,255,.65)}.cso-dl-toolbar-button>div:empty{display:none}.cso-dl-toolbar-button>div{opacity:.8}.cso-dl-unavailable{opacity:.45}.cso-root .capsule-season-button.cso-dl-season-selected{border-color:#fff;box-shadow:inset 0 0 0 1px #fff;background:#ffffff24}.cso-root .capsule-season-button.cso-dl-season-selected span:after{content:" ✓";margin-left:.15em}.cso-root .online-prestige.cso-dl-selectable.cso-dl-picked{background:rgba(255,255,255,.12);box-shadow:none}.cso-root .online-prestige.cso-dl-selectable.cso-dl-picked::after{content:""!important;display:block!important;position:absolute!important;inset:0!important;box-sizing:border-box!important;border:0!important;border-radius:inherit!important;box-shadow:inset 0 0 0 2px rgba(255,255,255,.92)!important;pointer-events:none!important;z-index:10!important}.cso-root .online-prestige.cso-dl-selectable.cso-dl-picked.focus::after{box-shadow:inset 0 0 0 2px #fff!important}.cso-dl-selectable .cso-dl-choose{position:absolute;top:.55em;right:.55em;z-index:9;width:1.5em;height:1.5em;display:flex;align-items:center;justify-content:center;border:1px solid #ffffff90;border-radius:50%;background:#111b;color:#fff;box-sizing:border-box;pointer-events:none}.cso-dl-selectable .cso-dl-choose.hide{display:none!important}.cso-dl-choose svg{width:1em;height:1em;display:none}.cso-dl-choose.cso-dl-checked{background:#fff;color:#111;border-color:#fff}.cso-dl-choose.cso-dl-checked svg{display:block}.cso-dl-choose.cso-dl-pending:after{content:"";width:.55em;height:.55em;border:1px solid #fff;border-top-color:transparent;border-radius:50%}.selectbox-item.cso-dl-season-choice{box-shadow:inset 0 0 0 2px #ffffff75;border-radius:.5em}.cso-dl-season-mark{margin-left:auto;padding:0 .6em;font-weight:700;flex:none}.cso-dl-season-mark.hide{display:none!important}@media(max-width:600px){.cso-root .cso-simple-head{flex-wrap:wrap}.cso-root .cso-simple-head .cso-dl-toolbar-button,.cso-root .cso-simple-head .capsule-season-button{padding:.32em .55em;min-height:2.55em}.cso-root .cso-simple-head .cso-dl-controls{gap:.35em}}';
      css+='.cso-saved-episode{position:static;flex:none;margin-left:.65em;background:transparent;color:inherit;box-shadow:none;padding:0;min-width:1.35em;width:1.35em;height:1.35em;opacity:.85}.cso-saved-episode svg{width:1.35em;height:1.35em}.cso-local-catalog{padding:.15em .65em;box-sizing:border-box;width:100%;height:100%;display:flex;flex-direction:column;min-height:0}.cso-local-toolbar{flex:none;flex-wrap:wrap}.cso-local-summary{opacity:.7;font-size:.84em;padding:.4em 0 .8em;flex:none}.cso-local-list{overflow:auto;min-height:0;flex:1;padding:0 .1em .8em;max-height:72vh}.cso-local-season{font-size:.9em;opacity:.75;padding:.65em .1em .45em;font-weight:600}.cso-root .cso-local-card{margin-bottom:.6em}.cso-local-card .cso-dl-meta{white-space:normal;overflow-wrap:anywhere;display:block}.cso-local-card .online-prestige__info{flex:1;min-width:0}.cso-local-card .cso-dl-track{margin-top:0}.cso-local-card .online-prestige__quality:empty{display:none}@media(max-width:600px){.cso-local-catalog{padding:.1em .35em}.cso-local-list{max-height:62vh}}';
      css+='.cso-root .cso-simple-head .cso-dl-toolbar-button,.cso-root .cso-simple-head .capsule-season-button{font-size:inherit;font-weight:550;min-height:2.55em;border-radius:.75em;box-shadow:none}.cso-root .cso-simple-head .cso-dl-toolbar-button.focus,.cso-root .cso-simple-head .capsule-season-button.focus{background:rgba(255,255,255,.13);border-color:rgba(255,255,255,.88);box-shadow:none}.cso-root .cso-simple-head .cso-dl-toolbar-button>div{font-size:.84em;opacity:.65}.cso-root .cso-dl-selectable .cso-dl-choose{top:.42em;right:.42em;width:1.4em;height:1.4em;background:rgba(18,18,20,.72);border-color:rgba(255,255,255,.5);transition:background-color .15s ease,border-color .15s ease}.cso-root .cso-dl-selectable .cso-dl-choose.cso-dl-checked{background:#f2f2f2;color:#181818;border-color:#f2f2f2}.cso-root .online-prestige.cso-dl-selectable.cso-dl-picked::after{box-shadow:inset 0 0 0 1px rgba(255,255,255,.72)!important}.cso-root .online-prestige.cso-dl-selectable.cso-dl-picked.focus::after{box-shadow:inset 0 0 0 2px #fff!important}.cso-root .capsule-season-button.cso-dl-season-selected{box-shadow:none;border-color:rgba(255,255,255,.8)}.cso-local-catalog{padding:.15em .65em}.cso-local-summary{font-size:.85em;opacity:.65;padding:.55em 0 .8em}.cso-local-list{padding:.1em .1em .8em}.cso-local-card .cso-dl-track,.cso-dash-task .cso-dl-track{height:.2em;background:#ffffff25}.cso-local-card .cso-dl-fill,.cso-dash-task .cso-dl-fill{background:currentColor}.cso-download-dashboard{max-width:none;padding:.2em .65em}.cso-dash-hero{padding:.15em 0 .7em;margin-bottom:.65em;border:0}.cso-dash-title{font-size:1.25em;font-weight:600}.cso-dash-task{border-radius:.75em;background:rgba(255,255,255,.055);padding:.8em 1em}.cso-dash-back{min-height:2.55em;border-radius:.75em;background:rgba(255,255,255,.065);border-color:rgba(255,255,255,.17);font-weight:550}.cso-dash-back.focus{background:rgba(255,255,255,.13);color:inherit;border-color:rgba(255,255,255,.88);box-shadow:none}@media(prefers-reduced-motion:reduce){.cso-root .cso-dl-choose{transition:none}}';
      css+='.cso-root.cso-local-catalog{padding:.4em .65em;max-width:none;margin:0;gap:0}.cso-root .cso-local-heading{font-weight:650;font-size:1.45em;line-height:1.25;margin:.1em 0 .65em;overflow-wrap:anywhere}.cso-root .cso-local-toolbar{gap:.45em;min-height:2.55em;padding:0 0 .25em}.cso-root .cso-local-toolbar .cso-local-button{display:inline-flex;align-items:center;gap:.45em;min-height:2.55em;max-width:100%;padding:.4em .75em;line-height:1.2;border-radius:.75em}.cso-local-button>svg,.cso-local-row-icon>svg{width:1.15em;height:1.15em;flex:none;display:block}.cso-local-button>span{white-space:nowrap}.cso-root .cso-local-toolbar .cso-local-button.cso-local-active{background:rgba(255,255,255,.16);border-color:rgba(255,255,255,.34)}.cso-root .cso-local-toolbar .cso-local-button.focus{border-color:rgba(255,255,255,.95);background:rgba(255,255,255,.19)}.cso-root .cso-local-summary{padding:.4em 0 .75em;line-height:1.35}.cso-root .cso-local-list{max-height:72vh;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;min-height:0;padding:.12em .16em .9em}.cso-root .cso-local-list .online-prestige{margin:0 0 .55em;min-height:5.9em}.cso-root .cso-local-card .online-prestige__body{display:flex;flex-direction:column;justify-content:center;gap:.45em;padding:.8em 1em;min-width:0}.cso-root .cso-local-card .online-prestige__head{align-items:center;gap:.6em}.cso-root .cso-local-card .online-prestige__title{font-size:1.15em;line-height:1.3;min-width:0}.cso-root .cso-local-card .online-prestige__time:empty,.cso-root .cso-local-card .online-prestige__timeline:empty,.cso-root .cso-local-card .online-prestige__quality:empty{display:none}.cso-root .cso-local-card .online-prestige__timeline{margin:0}.cso-root .cso-local-card .online-prestige__footer{gap:.55em;align-items:center}.cso-root .cso-local-card .online-prestige__quality{font-size:.87em;flex:none;padding:0}.cso-root .cso-local-card .online-prestige__info{min-width:0;flex:1;font-size:.86em;white-space:normal;overflow-wrap:anywhere}.cso-root .cso-local-card .cso-saved-episode,.cso-root .cso-local-row-icon{display:flex;align-items:center;justify-content:center;flex:none;width:1.35em;height:1.35em;margin:0;opacity:.85}.cso-root .cso-local-placeholder{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#ffffff55;z-index:1;pointer-events:none}.cso-root .cso-local-placeholder svg{width:2em;height:2em}.cso-root .cso-poster-ready .cso-local-placeholder,.cso-root .cso-local-card .online-prestige__img.cso-local-numbered .cso-local-placeholder{display:none}.cso-root .cso-local-card .online-prestige__img>img{z-index:1}.cso-root .cso-local-empty{min-height:8em;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:.7em;text-align:center;opacity:.65;font-size:.95em;padding:1em}.cso-local-empty svg{width:2.4em;height:2.4em}.cso-root .cso-local-season{padding:.6em 0 .45em;margin:0;opacity:.75}.cso-root .cso-local-card .cso-dl-choose{z-index:5}.cso-root .cso-local-card .cso-dl-track{margin:0}.cso-download-button svg{width:1.65em;height:1.65em;flex:none}.cso-download-menu .menu__ico svg{width:100%;height:100%;display:block}.cso-op .cso-op-btn,.cso-op .cso-op-queue-item{border-radius:.65em}.cso-op .cso-op-queue-item.focus{box-shadow:inset 0 0 0 1px #fff}.cso-op .cso-op-queue-head{min-height:2.65em}.cso-op .cso-op-queue-meta{line-height:1.35}.cso-op .cso-op-btn svg{display:block}@media(max-width:660px){.cso-root.cso-local-catalog{padding:.3em .35em}.cso-root .cso-local-heading{font-size:1.25em}.cso-root .cso-local-toolbar{gap:.32em}.cso-root .cso-local-toolbar .cso-local-button{padding:.38em .5em;gap:.3em;font-size:.86em}.cso-root .cso-local-list{max-height:64vh}.cso-root .cso-local-card .online-prestige__body{padding:.65em .72em;gap:.4em}.cso-root .cso-local-card .online-prestige__title{font-size:1.02em}.cso-root .cso-local-card .online-prestige__info{font-size:.8em}}';
      $('<style id="cso-download-style"></style>').text(css).appendTo('head');styleInstalled=true;
    }
    function orderedLocal(row,all){
      if(!row||!allowedLocal(row))return [];
      if(!row.series||!row.mediaId)return [row];
      var seen=Object.create(null);
      return all.filter(function(r){return r.series&&r.mediaId===row.mediaId&&allowedLocal(r)&&
        Number.isInteger(r.season)&&r.season>0&&Number.isInteger(r.episode)&&r.episode>0;})
        .sort(function(a,b){return a.season-b.season||a.episode-b.episode||
          Number(b.id===row.id)-Number(a.id===row.id);})
        .filter(function(r){var k=r.season+':'+r.episode;if(seen[k])return false;seen[k]=true;return true;});
    }
    function savedEpisodeTitle(r){
      if(!r.series)return r.mediaTitle||r.title;
      var label=clean(r.episodeTitle),base='Серия '+r.episode;
      if(!label||label===r.mediaTitle||/^(?:серия|эпизод|episode)\s*\d+$/i.test(label)||/^\d+$/.test(label))return base;
      return base+' · '+label;
    }
    function savedDuration(r){
      if(!Array.isArray(r.hls)||!r.hls.length)return 0;
      return r.hls.reduce(function(sum,d){return sum+(typeof d==='number'&&isFinite(d)&&d>0?d:0);},0);
    }
    function savedDetails(r){
      var parts=[],d=savedDuration(r);
      if(r.qualityLabel)parts.push(r.qualityLabel);
      if(d)parts.push(offlineTime(d));
      parts.push(size(r.bytes));
      return parts.join(' · ');
    }
    function offlineTime(sec){
      sec=Math.max(0,Math.floor(Number(sec)||0));if(!isFinite(sec))sec=0;
      var h=Math.floor(sec/3600),m=Math.floor(sec/60)%60,z=sec%60;
      return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(z).padStart(2,'0');
    }
    function resumeRead(id){
      try{var p=JSON.parse(w.localStorage.getItem('capsule_offline_resume_v1')||'{}');
        return Math.max(0,Math.min(86400,Number(p[id])||0));}catch(e){return 0;}
    }
    function resumeWrite(id,time){
      if(!/^[a-f0-9]{32}$/.test(id)||!isFinite(time)||time<0)return;
      try{
        var p=JSON.parse(w.localStorage.getItem('capsule_offline_resume_v1')||'{}'),out={};
        if(p&&typeof p==='object')Object.keys(p).filter(function(k){return /^[a-f0-9]{32}$/.test(k)&&k!==id;}).slice(-149).forEach(function(k){out[k]=Math.max(0,Math.min(86400,Number(p[k])||0));});
        if(time>0)out[id]=Math.floor(Math.min(time,86400));w.localStorage.setItem('capsule_offline_resume_v1',JSON.stringify(out));
      }catch(e){}
    }
    function OfflineComponent(object){
      init();installDownloadStyle();
      var row=rows.find(function(r){return r.id===object.download_id&&r.state==='done';}),
        anchor=$('<div></div>'),root=$('<div class="cso-op"></div>'),
        video=$('<video class="cso-op-video" playsinline preload="metadata"></video>')[0],
        top=$('<div class="cso-op-top"></div>'),bottom=$('<div class="cso-op-bottom"></div>'),
        title=$('<div class="cso-op-title"></div>'),sub=$('<div class="cso-op-sub"></div>'),
        message=$('<div class="cso-op-message"></div>'),actions=$('<div class="cso-op-actions"></div>'),
        timeline=$('<div class="selector cso-op-timeline"></div>'),
        range=$('<input type="range" min="0" max="1000" value="0" step="1" aria-label="Позиция воспроизведения">'),
        time=$('<div class="cso-op-times"><span></span><span></span></div>'),queuePane=$('<div class="cso-op-queue"></div>'),
        queueList=$('<div class="cso-op-queue-list"></div>'),
        hls=null,blobUrl='',generation=0,started=false,dead=false,activeScreen=false,queueOpen=false,
        hidden=false,hideTimer=0,lastSave=0,buttonPlay,prev,next,queueButton,seekDragging=false,
        resumePending=0,failure=false,queue=[],index=-1,settingsOpen=false,autoNext=String(L.Storage.field('playlist_next'))!=='false',
        nativePanel=false,nativePosition=null,nativeBuffered=null,nativeNow=null,nativeEnd=null,nativeMenuOpen=false,nativeMenuNode=null;
      var cinemaOffline=!!(w.CinemaNative&&w.CinemaNative.offlineVersion===1),offlineOwner=this;
      if(cinemaOffline)root.attr('data-cinema-offline','1');
      var glyph={
        back:'<path d="m15 5-7 7 7 7"/>',play:'<path d="m9 5 12 7-12 7Z" fill="currentColor" stroke="none"/>',
        pause:'<path d="M9 5v14m6-14v14" stroke-width="3.5"/>',
        prev:'<path d="M5 5v14m15-14-11 7 11 7Z"/>',next:'<path d="M19 5v14M4 5l11 7-11 7Z"/>',
        list:'<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
        replay:'<path d="M3 10a9 9 0 1 1 3 8M3 3v7h7"/>',
        fit:'<path d="M8 4H4v4m12-4h4v4M4 16v4h4m12-4v4h-4"/>',settings:'<circle cx="12" cy="12" r="3"/><path d="M10 3h4l.7 2.7 2 .9 2.4-1.4 2 3.5-1.9 1.9v2.3l1.9 1.9-2 3.5-2.4-1.4-2 .9L14 21h-4l-.7-2.7-2-.9-2.4 1.4-2-3.5 1.9-1.9v-2.3L2.9 8.7l2-3.5 2.4 1.4 2-.9Z"/>'
      };
      function svg(k){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">'+glyph[k]+'</svg>';}
      function button(k,label,fn){
        var b=$('<div class="selector cso-op-btn" role="button"></div>').attr('aria-label',label);
        b.append($(svg(k)),$('<span></span>').text(label));
        b.on('hover:enter',function(){wake(false);fn();});return b;
      }
      var back=button('back','Назад',function(){L.Activity.backward();});
      var titleBox=$('<div class="cso-op-heading"></div>').append(title,sub);
      top.append(back,titleBox,$('<span class="cso-op-badge">ОФЛАЙН</span>'));
      timeline.append(range);bottom.append(time,timeline,actions);
      prev=button('prev','Предыдущая',function(){step(-1);});
      buttonPlay=button('play','Воспроизвести',function(){
        if(failure){release();prepare();return;}
        if(video.paused)tryPlay();else video.pause();
      }).addClass('cso-op-main');
      next=button('next','Следующая',function(){step(1);});
      queueButton=button('list','Эпизоды',openQueue);
      var fit=button('fit','Масштаб',function(){
        var crop=root.hasClass('cso-op-crop');root.toggleClass('cso-op-crop',!crop);tell(crop?'Вписать в экран':'Заполнить экран',true);
      });
      var settings=button('settings','Настройки',openSettings);
      actions.append($('<div class="cso-op-group cso-op-left"></div>').append(queueButton,prev,next),$('<div class="cso-op-group cso-op-center"></div>').append(buttonPlay),$('<div class="cso-op-group cso-op-right"></div>').append(settings,fit));
      var queueBack=button('back','Закрыть очередь',closeQueue);
      var paneTitle=$('<div></div>').text('Плейлист');
      queuePane.append($('<div class="cso-op-queue-head"></div>').append(queueBack,paneTitle),queueList);
      // Reuse the installed Lampa's own visual template at runtime. No
      // upstream template source is redistributed, and no original Player
      // events or globals are modified. Older Lampa builds keep our fallback.
      try{
        var panel=L.Template.get('player_panel',{}),pTimeline=panel.find('.player-panel__timeline').first(),
          pPlay=panel.find('.player-panel__playpause').first(),pNext=panel.find('.player-panel__next').first(),
          pList=panel.find('.player-panel__playlist').first(),pGroup=panel.find('.player-panel__playlist-buttons').first(),
          pSettings=panel.find('.player-panel__settings,.player-panel__mobile-more'),
          pFit=panel.find('.player-panel__fullscreen'),pPosition=panel.find('.player-panel__position').first(),
          pBuffered=panel.find('.player-panel__peding').first(),pNow=panel.find('.player-panel__timenow').first(),
          pEnd=panel.find('.player-panel__timeend').first();
        if(panel.length!==1||!pTimeline.length||!pPlay.length||!pNext.length||!pList.length||
          !pGroup.length||!pSettings.length||!pFit.length||!pPosition.length||!pBuffered.length||!pNow.length||!pEnd.length)
          throw Error('Incomplete player panel');
        panel.addClass('cso-op-native-panel panel--visible panel--paused');
        panel.find('.player-panel__iptv,.player-panel__quality,.player-panel__flow,.player-panel__subs,.player-panel__tracks,.player-panel__playinfo,.player-panel__pip,.player-panel__volume,.player-panel__tstart,.player-panel__tend,.player-panel__rprev,.player-panel__rnext,.player-panel__time-touch-zone').remove();
        panel.find('.player-panel__box-buttons').each(function(){if(!this.children.length)$(this).remove();});
        pGroup.removeClass('hide');
        var pPrev=panel.find('.player-panel__prev').first();
        if(!pPrev.length){pPrev=$('<div class="button selector cso-op-native-prev"></div>').append($(svg('prev')),$('<div class="tooltip"></div>').text('Предыдущая серия'));pNext.before(pPrev);}
        function nativeAction(node,label,fn){node.attr('aria-label',label).removeClass('hide').on('hover:enter',function(){wake(false);fn();});}
        nativeAction(pPlay,'Воспроизвести',function(){if(failure){release();prepare();return;}if(video.paused)tryPlay();else video.pause();});
        nativeAction(pNext,'Следующая серия',function(){step(1);});
        nativeAction(pPrev,'Предыдущая серия',function(){step(-1);});
        nativeAction(pList,'Плейлист',openQueue);
        nativeAction(pSettings,'Настройки',openSettings);
        nativeAction(pFit,'Масштаб',function(){var crop=root.hasClass('cso-op-crop');root.toggleClass('cso-op-crop',!crop);tell(crop?'Вписать в экран':'Заполнить экран',true);});
        pTimeline.append(range.detach().addClass('cso-op-native-seek'));
        bottom=panel;timeline=pTimeline;buttonPlay=pPlay;prev=pPrev;next=pNext;queueButton=pList;settings=pSettings;fit=pFit;
        nativePosition=pPosition;nativeBuffered=pBuffered;nativeNow=pNow;nativeEnd=pEnd;nativePanel=true;
      }catch(e){nativePanel=false;range.removeClass('cso-op-native-seek');if(!timeline[0].contains(range[0]))timeline.append(range);}
      root.append(video,top,message,bottom,queuePane);
      function tell(value,brief){
        if(dead)return;message.text(value||'').toggleClass('cso-op-visible',!!value);
        if(brief){var g=generation;setTimeout(function(){if(!dead&&g===generation&&message.text()===value)tell('');},1700);}
      }
      function liveRow(){return row&&rows.indexOf(row)>=0&&allowedLocal(row);}
      function rebuildQueue(){
        queue=orderedLocal(row,rows);index=queue.findIndex(function(r){return r.id===row.id;});
        prev.toggleClass('cso-op-disabled',index<=0);next.toggleClass('cso-op-disabled',index<0||index>=queue.length-1);
        queueButton.toggleClass('cso-op-disabled',queue.length<2);
        title.text(row?(row.mediaTitle||row.title):'Файл недоступен');
        sub.text(row&&row.series?'Сезон '+row.season+' · '+savedEpisodeTitle(row)+' · '+(index+1)+' из '+queue.length:
          row?size(row.bytes):'');
      }
      function bindFocus(target){
        if(!activeScreen||hidden||nativeMenuOpen)return;
        var container=queueOpen?queuePane:root;
        // Hidden panel controls are excluded; do not leave Lampa focus behind the video.
        if(!queueOpen)queuePane.find('.selector').addClass('cso-op-inactive').removeClass('selector');
        else queuePane.find('.cso-op-inactive').addClass('selector').removeClass('cso-op-inactive');
        root.find('.cso-op-disabled').removeClass('selector').addClass('cso-op-disabled-selector');
        root.find('.cso-op-disabled-selector').not('.cso-op-disabled').addClass('selector').removeClass('cso-op-disabled-selector');
        L.Controller.collectionSet(container,false,true);
        if(target&&(!target.isConnected||target.offsetParent===null||!$(target).hasClass('selector')))target=null;
        L.Controller.collectionFocus(target|| (queueOpen?queueBack[0]:buttonPlay[0]),container,true);
      }
      function wake(focus){
        if(dead||!activeScreen)return;
        var was=hidden;hidden=false;root.removeClass('cso-op-hidden');clearTimeout(hideTimer);
        if(focus&&was)bindFocus();
        if(!video.paused&&!queueOpen&&!failure)hideTimer=setTimeout(function(){
          if(dead||video.paused||queueOpen||failure)return;
          hidden=true;root.addClass('cso-op-hidden');
        },4500);
      }
      function fallbackQueue(){
        rebuildQueue();if(queue.length<2)return;
        queueOpen=true;settingsOpen=false;paneTitle.text('Плейлист');root.removeClass('cso-op-settings-open').addClass('cso-op-queue-open');queueList.empty();clearTimeout(hideTimer);
        queue.forEach(function(r){
          var cell=$('<div class="selector cso-op-queue-item"></div>').toggleClass('cso-op-current',r.id===row.id);
          cell.append($('<div class="cso-op-queue-number"></div>').text(String(r.episode).padStart(2,'0')),
            $('<div></div>').append($('<div class="cso-op-queue-name"></div>').text('Сезон '+r.season+' · серия '+r.episode),
              $('<div class="cso-op-queue-meta"></div>').text(r.id===row.id?'Сейчас играет':size(r.bytes)+' · Загружено')));
          cell.on('hover:enter',function(){closeQueue();switchTo(r);}).on('hover:focus',function(){try{this.scrollIntoView({block:'nearest'});}catch(e){}});
          queueList.append(cell);
        });
        bindFocus(queueList.find('.cso-op-current')[0]||queueBack[0]);
      }
      function closeQueue(){var wasSettings=settingsOpen;queueOpen=false;settingsOpen=false;root.removeClass('cso-op-queue-open cso-op-settings-open');wake(false);bindFocus(wasSettings?(settings.filter(':visible')[0]||settings[0]):queueButton[0]);}
      function fallbackSettings(){
        settingsOpen=true;queueOpen=true;paneTitle.text('Настройки');root.removeClass('cso-op-queue-open').addClass('cso-op-settings-open');queueList.empty();clearTimeout(hideTimer);
        function setting(label,value,fn){var cell=$('<div class="selector cso-op-queue-item"></div>'),name=$('<div class="cso-op-queue-name"></div>').text(label),val=$('<div class="cso-op-queue-meta"></div>').text(value);cell.append($('<div></div>').append(name,val));cell.on('hover:enter',function(){val.text(fn());});queueList.append(cell);}
        setting('Масштаб',root.hasClass('cso-op-crop')?'Заполнить':'Вписать',function(){root.toggleClass('cso-op-crop');return root.hasClass('cso-op-crop')?'Заполнить':'Вписать';});
        setting('Автопереход',autoNext?'Включён':'Выключен',function(){autoNext=!autoNext;return autoNext?'Включён':'Выключен';});
        setting('Скорость',video.playbackRate+'×',function(){var speeds=[.75,1,1.25,1.5,2],i=speeds.indexOf(video.playbackRate);video.playbackRate=speeds[(i+1)%speeds.length];return video.playbackRate+'×';});
        bindFocus(queueList.find('.selector')[0]);
      }
      // Use the host Select controller and templates, not the online Player
      // state. No remote thumbnails or stream links are passed to it.
      function dismissNativeMenu(){
        nativeMenuOpen=false;queueOpen=false;
        if(nativeMenuNode)nativeMenuNode.removeClass('cso-offline-host-select');
        nativeMenuNode=null;root.removeClass('cso-op-native-menu');
      }
      function restoreNativeFocus(target){
        if(dead||!activeScreen)return;
        L.Controller.toggle('content');wake(false);bindFocus(target);
      }
      function nativeMenu(titleText,items,onSelect,onBack){
        if(!L.Select||typeof L.Select.show!=='function'||typeof L.Select.render!=='function')return false;
        if(dead||!activeScreen||nativeMenuOpen)return false;
        try{
          var node=$(L.Select.render());
          if(!node.length||(typeof L.Select.opened==='function'&&L.Select.opened()))return false;
          nativeMenuNode=node;nativeMenuOpen=true;queueOpen=true;clearTimeout(hideTimer);
          node.addClass('cso-offline-host-select');root.addClass('cso-op-native-menu');
          L.Select.show({title:titleText,items:items,onSelect:function(item){
            dismissNativeMenu();if(!dead&&activeScreen)onSelect(item);
          },onBack:function(){
            dismissNativeMenu();if(!dead&&activeScreen)onBack();
          }});
          return true;
        }catch(e){
          dismissNativeMenu();return false;
        }
      }
      function openQueue(){
        rebuildQueue();if(queue.length<2)return;
        var items=queue.map(function(r){
          var d=savedDuration(r),pos=resumeRead(r.id),current=r.id===row.id;
          return {title:esc('Сезон '+r.season+' · '+savedEpisodeTitle(r)),subtitle:esc((current?'Сейчас играет · ':pos>2?'Продолжить с '+offlineTime(pos)+' · ':'')+savedDetails(r)),
            selected:current,entry:r,onDraw:function(node){
              if(d&&pos>2){
                var track=$('<div class="cso-native-episode-progress"><div></div></div>');
                track.children().css('width',Math.min(100,pos*100/d)+'%');node.append(track);
              }
            }};
        });
        if(!nativeMenu('Плейлист',items,function(item){restoreNativeFocus(queueButton[0]);if(item.entry)switchTo(item.entry);},
          function(){restoreNativeFocus(queueButton[0]);}))fallbackQueue();
      }
      function openSettings(){
        var target=settings.filter(':visible')[0]||settings[0];
        var items=[{title:'Размер видео',subtitle:root.hasClass('cso-op-crop')?'Заполнить экран':'По размеру экрана',kind:'size'},
          {title:'Скорость видео',subtitle:video.playbackRate===1?'Обычная':video.playbackRate+'×',kind:'speed'},
          {title:'Следующая серия',subtitle:autoNext?'Автоматически':'Вручную',kind:'next'}];
        function back(){restoreNativeFocus(target);}
        function options(titleText,values,apply){
          if(!nativeMenu(titleText,values,function(item){apply(item.value);openSettings();},openSettings))back();
        }
        if(!nativeMenu('Настройки',items,function(item){
          if(item.kind==='size')options('Размер видео',[
            {title:'По размеру экрана',subtitle:'Сохранить пропорции',value:false,selected:!root.hasClass('cso-op-crop')},
            {title:'Заполнить экран',subtitle:'Обрезать края изображения',value:true,selected:root.hasClass('cso-op-crop')}
          ],function(v){root.toggleClass('cso-op-crop',v);});
          else if(item.kind==='speed')options('Скорость видео',[.5,.75,1,1.25,1.5,1.75,2].map(function(v){
            return {title:v===1?'Обычная':v+'×',value:v,selected:video.playbackRate===v};
          }),function(v){video.playbackRate=v;});
          else if(item.kind==='next')options('Следующая серия',[
            {title:'Автоматически',value:true,selected:autoNext},{title:'Вручную',value:false,selected:!autoNext}
          ],function(v){autoNext=v;});
          else back();
        },back))fallbackSettings();
      }
      function updateTime(){
        var d=video.duration,t=video.currentTime||0;
        if(!isFinite(d)||d<=0)d=row&&row.hls?row.hls.reduce(function(a,b){return a+b;},0):0;
        var pct=d?Math.max(0,Math.min(100,t*100/d)):0;
        if(!seekDragging){range.val(Math.round(pct*10));range[0].style.setProperty('--cso-pos',pct+'%');}
        if(nativePanel){nativeNow.text(offlineTime(t));nativeEnd.text(offlineTime(d));if(!seekDragging)nativePosition.css('width',pct+'%');}
        else{time.children().eq(0).text(offlineTime(t));time.children().eq(1).text(offlineTime(d));}
        var buffered=t;try{for(var i=0;i<video.buffered.length;i++){if(video.buffered.start(i)<=t&&video.buffered.end(i)>=t){buffered=video.buffered.end(i);break;}}}catch(e){}
        var buf=d?Math.max(pct,Math.min(100,buffered*100/d)):0;
        range[0].style.setProperty('--cso-buf',buf+'%');if(nativePanel)nativeBuffered.css('width',buf+'%');
      }
      function savePosition(complete){
        if(!row||!started)return;
        if(complete){resumeWrite(row.id,0);return;}
        var t=video.currentTime,d=video.duration;
        if(isFinite(t)&&t>2)resumeWrite(row.id,isFinite(d)&&d-t<5?0:t);
      }
      function seek(delta){if(isFinite(video.duration)&&video.duration>0){video.currentTime=Math.max(0,Math.min(video.duration-.1,video.currentTime+delta));updateTime();}}
      function tryPlay(){
        if(dead||!activeScreen)return;
        try{var p=video.play();if(p&&p.catch){var g=generation;p.catch(function(){if(!dead&&g===generation&&video.paused)tell('Нажмите ▶ для запуска');});}}
        catch(e){tell('Нажмите ▶ для запуска');}
      }
      function updatePlay(){
        if(nativePanel)bottom.toggleClass('panel--paused',video.paused);
        else{buttonPlay.find('svg').replaceWith($(svg(video.paused?'play':'pause')));buttonPlay.find('span').text(video.paused?'Воспроизвести':'Пауза');}
        buttonPlay.attr('aria-label',video.paused?'Воспроизвести':'Пауза');wake(false);
      }
      function release(){
        generation++;started=false;clearTimeout(hideTimer);seekDragging=false;
        if(hls){try{hls.destroy();}catch(e){}hls=null;}
        try{video.pause();video.removeAttribute('src');video.load();}catch(e){}
        if(blobUrl){w.URL.revokeObjectURL(blobUrl);blobUrl='';}
      }
      function fail(stage,code){
        failure=true;w.__capsuleOfflineLastError={stage:stage,code:code};release();
        tell('Не удалось воспроизвести · '+code);wake(false);
      }
      function prepare(){
        if(started||dead||!activeScreen)return;
        if(!liveRow()){failure=true;tell('Локальный файл недоступен');return;}
        failure=false;started=true;var g=++generation;resumePending=resumeRead(row.id);lastSave=0;rebuildQueue();updateTime();tell('Подготавливаем видео…');
        if(row.hls){
          if(!validHls(row)||!w.Hls||!w.Hls.isSupported()){fail('init','HLS недоступен');return;}
          try{
            var local=localLoader(row,segmentAt);
            hls=new w.Hls({loader:local.Loader,pLoader:local.Loader,fLoader:local.Loader,enableWorker:false,progressive:false,
              maxBufferLength:25,maxMaxBufferLength:50,maxBufferSize:32*1024*1024,backBufferLength:15,autoStartLoad:true});
            hls.on(w.Hls.Events.MEDIA_ATTACHED,function(){if(!dead&&g===generation)hls.loadSource(local.manifest);});
            hls.on(w.Hls.Events.MANIFEST_PARSED,function(){if(!dead&&g===generation)tryPlay();});
            hls.on(w.Hls.Events.ERROR,function(e,data){if(!dead&&g===generation&&data&&data.fatal){
              fail('hls',String(data.details||data.type||'unknown').replace(/[^a-zA-Z0-9_-]/g,'').slice(0,60));
            }});
            hls.attachMedia(video);
          }catch(e){fail('init',String(e&&e.name||'Error').slice(0,40));}
        }else fileFor(row).then(function(f){
          if(dead||g!==generation)return;
          if(!f.size||f.size!==row.bytes||!mime(row.type))throw Error('Missing');
          blobUrl=w.URL.createObjectURL(f.slice(0,f.size,row.type));video.src=blobUrl;tryPlay();
        }).catch(function(){if(!dead&&g===generation)fail('file','Файл недоступен');});
      }
      function switchTo(r){
        if(!r||r===row||rows.indexOf(r)<0||!allowedLocal(r))return;
        savePosition(false);release();row=r;rebuildQueue();wake(false);prepare();bindFocus(buttonPlay[0]);
      }
      function step(direction){
        rebuildQueue();var target=queue[index+direction];
        if(index<0||!target)return false;switchTo(target);return true;
      }
      $(video).on('loadedmetadata',function(){
        if(resumePending>0&&isFinite(video.duration)&&resumePending<video.duration-5){try{video.currentTime=resumePending;}catch(e){}}
        resumePending=0;updateTime();
      }).on('timeupdate',function(){if(!started)return;updateTime();if(Date.now()-lastSave>=10000){lastSave=Date.now();savePosition(false);}})
        .on('play pause',updatePlay).on('playing',function(){tell('');wake(false);})
        .on('waiting',function(){if(started&&!failure)tell('Подготовка…');})
        .on('ended',function(){if(!started)return;savePosition(true);if(!autoNext||!step(1)){tell('Просмотр завершён');wake(true);}})
        .on('error',function(){if(started&&video.error)fail('video','MEDIA_'+video.error.code);})
        .on('click',function(){wake(true);});
      range.on('input',function(){seekDragging=true;wake(false);var p=Number(range.val())/10;range[0].style.setProperty('--cso-pos',p+'%');if(nativePanel)nativePosition.css('width',p+'%');})
        .on('change',function(){if(isFinite(video.duration)&&video.duration>0)video.currentTime=Math.max(0,Math.min(video.duration-.1,video.duration*Number(range.val())/1000));seekDragging=false;updateTime();});
      timeline.on('hover:enter',function(){wake(false);});
      root.on('mousemove touchstart',function(){if(hidden)wake(true);});
      function direction(dir){
        if(hidden){wake(true);return;}
        wake(false);
        if(!queueOpen&&timeline.hasClass('focus')&&(dir==='left'||dir==='right'))return seek(dir==='left'?-10:10);
        if(!queueOpen&&dir==='up'&&!timeline.hasClass('focus')){bindFocus(timeline[0]);return;}
        if(!queueOpen&&dir==='down'&&timeline.hasClass('focus')){bindFocus(buttonPlay[0]);return;}
        if(typeof Navigator!=='undefined'&&typeof Navigator.move==='function')Navigator.move(dir);
      }
      // Only this live activity may control its local video; the model contains no file paths or blob URLs.
      if(cinemaOffline){
        this.cinemaOfflineSnapshot=function(){
          if(dead||!activeScreen)return null;
          var d=Number(video.duration),t=Number(video.currentTime),entries=orderedLocal(row,rows),idx=entries.findIndex(function(r){return row&&r.id===row.id;});
          if(!isFinite(d)||d<0)d=row?savedDuration(row):0;
          return {version:1,revision:generation,title:row?String(row.mediaTitle||row.title||'Видео'):'Файл недоступен',meta:row&&row.series?'Сезон '+row.season+' · '+savedEpisodeTitle(row):row?savedDetails(row):'',position:isFinite(t)&&t>=0?t:0,duration:isFinite(d)&&d>=0?d:0,paused:!!video.paused,loading:!failure&&started&&!video.ended&&video.readyState<3,error:failure?String(message.text()||'Не удалось воспроизвести'):!row?'Локальный файл недоступен':'',notice:!failure&&video.paused&&video.readyState>=3?String(message.text()||''):'',previous:idx>0,next:idx>=0&&idx<entries.length-1,settings:[{key:'fit',title:'Масштаб',value:root.hasClass('cso-op-crop')?'Заполнить экран':'Вписать в экран',kind:'display'},{key:'speed',title:'Скорость',value:video.playbackRate+'×',kind:'speed'},{key:'auto',title:'Автопереход',value:autoNext?'Включён':'Выключен',kind:'switch',selected:autoNext}],episodes:entries.slice(0,500).map(function(r){return {key:'episode:'+r.id,title:r.series?'Сезон '+r.season+' · '+savedEpisodeTitle(r):String(r.mediaTitle||r.title),value:savedDetails(r),selected:row&&r.id===row.id,kind:'episode'};})};
        };
        this.cinemaOfflineCommand=function(name,value,rev){
          if(dead||!activeScreen||rev!==generation||!L.Activity.active()||L.Activity.active().activity.component!==offlineOwner)return false;
          if(name==='back'){L.Activity.backward();return true;}
          if(name==='playpause'){if(failure){release();prepare();}else if(video.paused)tryPlay();else video.pause();return true;}
          if(name==='skipback'||name==='skipforward'){seek(name==='skipback'?-10:10);return true;}
          if(name==='seek'){var t=Number(value);if(!isFinite(t)||!isFinite(video.duration)||video.duration<=0||t<0||t>video.duration)return false;video.currentTime=Math.min(t,Math.max(0,video.duration-.1));updateTime();return true;}
          if(name==='previous'||name==='next')return step(name==='previous'?-1:1);
          if(name==='fit'){root.toggleClass('cso-op-crop');return true;}
          if(name==='speed'){var speed=Number(value);if([.5,.75,1,1.25,1.5,1.75,2].indexOf(speed)<0)return false;video.playbackRate=speed;return true;}
          if(name==='auto'){autoNext=!autoNext;return true;}
          if(name==='episode'&&/^[a-f0-9]{32}$/.test(value)){var target=orderedLocal(row,rows).find(function(r){return r.id===value;});if(!target)return false;switchTo(target);return true;}
          return false;
        };
      }
      function leave(){activeScreen=false;if(nativeMenuOpen){dismissNativeMenu();try{if(L.Select.opened()&&typeof L.Select.close==='function')L.Select.close();}catch(e){}}savePosition(false);release();root.detach();}
      this.create=function(){return anchor;};this.render=function(js){return js?anchor[0]:anchor;};
      this.start=function(){
        activeScreen=true;root.appendTo(w.document.body);rebuildQueue();
        if(cinemaOffline){L.Controller.add('content',{toggle:function(){},back:function(){L.Activity.backward();}});L.Controller.toggle('content');prepare();return;}
        L.Controller.add('content',{toggle:function(){wake(false);bindFocus();},left:function(){direction('left');},
          right:function(){direction('right');},up:function(){direction('up');},down:function(){direction('down');},
          enter:function(){if(hidden){wake(true);return;}var focus=root.find('.selector.focus').first();if(focus.length)focus.trigger('hover:enter');else buttonPlay.trigger('hover:enter');},
          back:function(){if(queueOpen){closeQueue();return;}L.Activity.backward();}});
        L.Controller.toggle('content');prepare();
      };
      this.pause=leave;this.stop=leave;
      this.destroy=function(){dead=true;leave();$(video).off();range.off();root.off().remove();anchor.remove();};
      this.back=function(){L.Activity.backward();};
    }
    function progress(r){
      if(r.state==='done')return 100;
      if(r.segmentTotal)return Math.max(0,Math.min(99,Math.floor(r.segmentDone*100/r.segmentTotal)));
      return r.total?Math.max(0,Math.min(99,Math.floor(r.bytes*100/r.total))):0;
    }
    function status(r){
      var s=r.waiting?'Приостановлено':({queued:'В очереди',active:'Скачивается',cancelling:'Отмена…',done:'Готово',cancelled:'Отменено',error:'Ошибка',interrupted:'Прервано'})[r.state]||'Неизвестно';
      if(r.state==='active'||r.state==='cancelling'){
        s+=' · '+(r.total?Math.min(99,Math.floor(r.bytes*100/r.total))+'% · ':r.segmentTotal?Math.min(99,Math.floor(r.segmentDone*100/r.segmentTotal))+'% · ':'')+size(r.bytes)+(r.total?' / '+size(r.total):'')+(r.segmentTotal?' · '+r.segmentDone+'/'+r.segmentTotal+' сегм.':'');
        if(r.speed>0)s+=' · '+size(r.speed)+'/с'+(r.total>r.bytes?' · ~'+Math.ceil((r.total-r.bytes)/r.speed/60)+' мин':'');
      }else if(r.state==='done')s+=' · '+size(r.bytes);
      return s+(r.reason?' · '+r.reason:'');
    }
    function paint(force){var now=Date.now();if(!force&&now-lastPaint<700)return;lastPaint=now;
      try{var n=rows.filter(function(r){return /^(queued|active|cancelling)$/.test(r.state);}).length;
        $('.cso-download-count').text(n?' ('+n+')':'');
        if(force){refreshBadges();if(dashboardRefresh)dashboardRefresh();if(libraryRefresh)libraryRefresh();}
        rows.forEach(function(r){
          var node=$('[data-cso-download-id="'+r.id+'"]');
          node.find('.cso-dl-meta').text(r.state==='done'?savedDetails(r):status(r));
          node.find('.cso-dl-fill').css('width',progress(r)+'%');
        });
      }catch(e){}
    }
    function pump(){
      if(active)return;
      var r=rows.filter(function(x){return x.state==='queued'&&links[x.id];})[0];if(!r)return;
      active=r;r.state='active';r.bytes=0;r.reason='';r.speed=0;r.waiting=false;
      var ctrl=new w.AbortController(),reader=null,writer=null,closed=false,cancel=false,start=Date.now(),
          prefix=new Uint8Array(12),n=0,link=links[r.id],hlsMode=false,limit=r.backend==='idb'?IDB_MAX:MAX;delete links[r.id];
      r.abort=function(){cancel=true;r.waiting=false;r.state='cancelling';ctrl.abort();paint(true);};
      function fail(s){var e=new Error(s);e.safe=true;throw e;}
      function guard(){if(cancel)fail('Отменено');}
      save();paint(true);
      r.task=Promise.resolve().then(function(){guard();return retryWork(r,ctrl,function(){return requestMedia(link,ctrl);},'network',3);})
      .then(function(res){
        guard();if(!res.ok||res.status!==200||!res.body||!res.body.getReader)fail('Источник не отдаёт поток');
        if(isHls(res,link)){hlsMode=true;return downloadHls(r,res,link,ctrl,guard,start);}
        r.type=mime(res.headers.get('Content-Type'));if(!r.type)fail('Нужен прямой MP4, WebM или MKV');
        r.total=Number(res.headers.get('Content-Length')||0);
        if(!isFinite(r.total)||r.total<0||r.total>limit)fail('Превышен лимит '+size(limit));
        reader=res.body.getReader();
        var st=w.navigator&&w.navigator.storage;
        return (st&&typeof st.estimate==='function'?st.estimate().catch(function(){return {};}):Promise.resolve({})).then(function(e){
          if(r.total&&e.quota>0&&r.total>e.quota-(e.usage||0))fail('Недостаточно места');
          guard();return retryWork(r,ctrl,function(){return writerFor(r);},'storage',3);
        });
      })
      .then(function(out){if(hlsMode)return;writer=out;
        function next(){guard();return reader.read().catch(function(e){throw tagged(e,'network');}).then(function(p){
          guard();
          if(p.done){
            if(!signature(r.type,prefix.subarray(0,n))||!r.bytes||(r.total&&r.total!==r.bytes))fail('Неполный или повреждённый файл');
            return writer.close().catch(function(e){throw tagged(e,'storage');}).then(function(){closed=true;});
          }
          var b=p.value;if(!b||!b.byteLength)return next();
          if(r.bytes+b.byteLength>limit||(r.total&&r.bytes+b.byteLength>r.total))fail('Размер файла не соответствует ответу');
          if(n<12){var count=Math.min(12-n,b.byteLength);prefix.set(b.subarray(0,count),n);n+=count;
            if(n===12&&!signature(r.type,prefix))fail('Ответ не является видеофайлом');}
          return writer.write(b).catch(function(e){throw tagged(e,'storage');}).then(function(){r.bytes+=b.byteLength;r.speed=r.bytes/Math.max(1,(Date.now()-start)/1000);paint(false);return next();});
        });}
        return next();
      }).then(function(){guard();r.state='done';r.total=r.bytes;r.speed=0;
        r.waiting=false;r.reason='';if(!save())fail('Не удалось сохранить запись');note('Capsule: загрузка завершена');
      }).catch(function(e){
        ctrl.abort();
        return Promise.resolve().then(function(){if(reader)return reader.cancel();}).catch(function(){})
          .then(function(){if(writer&&!closed)return writer.abort();}).catch(function(){})
          .then(function(){return remove(r);}).then(function(){r.cleanupFailed=false;},function(){r.cleanupFailed=true;}).then(function(){
            r.state=cancel?'cancelled':'error';r.waiting=false;r.bytes=0;r.speed=0;r.hls=null;r.hlsBreaks=undefined;r.hlsMaps=undefined;r.segmentTotal=0;r.segmentDone=0;
            r.reason=cancel?'':e&&e.safe?e.message:e&&e.name==='QuotaExceededError'?'Недостаточно места':e&&e.stage==='network'?'Соединение прервано или запрос отклонён':e&&e.stage==='storage'?'Ошибка записи в хранилище':'Ошибка обработки потока';
            if(r.cleanupFailed)r.reason+=(r.reason?' · ':'')+'Очистка при следующем запуске';
            if(!cancel&&!hlsMode&&!r.cleanupFailed&&e&&e.stage&&retryable(e,e.stage)&&!r.restarted){
              r.restarted=true;r.state='queued';r.reason='Ожидает повторного запуска';r.waiting=true;links[r.id]=link;
              var restartCtrl=new w.AbortController();r.abort=function(){restartCtrl.abort();};paint(true);save();
              return waitRetry(restartCtrl.signal,1000).then(function(){r.waiting=false;r.reason='';},function(){delete links[r.id];r.state='cancelled';r.waiting=false;});
            }
            save();if(!cancel)failNotice=r.title+' · '+r.reason;note(cancel?'Capsule: отменено':'Capsule: '+r.reason);
          });
      }).then(function(){r.abort=null;active=null;if(/^(cancelled|error)$/.test(r.state)&&!r.cleanupFailed){rows=rows.filter(function(x){return x!==r;});save();}paint(true);pump();});
    }
    function mediaIdentity(c){
      var id=String(c&&c.id||'');return /^\d{1,15}$/.test(id)?id:'';
    }
    function mediaSeries(c){
      if(!c)return false;
      if(c.__csoForceSeries===true)return true;
      if(c.__csoForceMovie===true)return false;
      if(c.media_type==='movie'||c.type==='movie')return false;
      if(c.media_type==='tv'||c.type==='tv')return true;
      // Card builds normalize title/release_date for TV items.
      return !!(c.original_name||c.first_air_date||isEpisodeMedia(c));
    }
    function localGroupKey(r){
      return r.mediaId?(r.series?'t:':'m:')+r.mediaId:'r:'+r.id;
    }
    function localGroups(items){
      var map=Object.create(null);
      items.forEach(function(r){
        var key=localGroupKey(r);
        if(!map[key])map[key]={key:key,series:r.series,title:r.mediaTitle||r.title,rows:[],bytes:0,art:'',poster:''};
        var g=map[key];g.rows.push(r);g.bytes+=Math.max(0,Number(r.bytes)||0);
        if(!g.art)g.art=localArtPath(r.artPath);
        if(!g.poster)g.poster=localArtPath(r.posterPath);
      });
      return Object.keys(map).map(function(k){return map[k];}).reverse();
    }
    function localGroupMovie(g){
      var r=g.rows[0];
      return {id:r.mediaId||'',title:g.title,name:g.title,media_type:g.series?'tv':'movie',
        poster_path:g.poster||g.art,backdrop_path:g.art,__csoLocalRow:r.mediaId?'':r.id};
    }
    function forMovie(c){
      init();var id=mediaIdentity(c),series=mediaSeries(c);
      if(id)return rows.filter(function(r){return r.mediaId===id&&r.series===series;});
      var key=String(c&&c.__csoLocalRow||'');
      return /^[a-f0-9]{32}$/.test(key)?rows.filter(function(r){return !r.mediaId&&r.id===key&&r.series===series;}):[];
    }
    function allowedLocal(r){
      try{return r.state==='done'&&!filmVoiceBlocked(r.voice)&&
        (filmSettingAllowed('voice_other')||filmVoiceIdentityKnown(r.voice));}
      catch(e){return false;}
    }
    function findLocal(c,season,episode){
      return forMovie(c).slice().reverse().find(function(r){
        return Number(r.season)===Number(season||0)&&Number(r.episode)===Number(episode||0)&&allowedLocal(r);
      });
    }
    function present(c,season,episode){
      return forMovie(c).some(function(r){return r.season===Number(season||0)&&r.episode===Number(episode||0)&&/^(done|active|queued|cancelling)$/.test(r.state);});
    }
    function playLocal(c,season,episode){
      var r=findLocal(c,season,episode);if(!r)return false;play(r);return true;
    }
    function markCard(node){
      if(!node||!node.card_data)return;
      var c=node.card_data,view=node.querySelector('.card__view');
      if(!view)return;
      var saved=forMovie(c).filter(allowedLocal),badge=view.querySelector('.cso-saved-card');
      if(!saved.length){if(badge)badge.remove();return;}
      if(!badge){badge=w.document.createElement('span');badge.className='cso-saved-card';view.appendChild(badge);}
      var count=new Set(saved.map(function(r){return r.season+':'+r.episode;})).size;
      var label=mediaSeries(c)?'Загружено серий: '+count:'Загружено';
      if(badge.getAttribute('aria-label')!==label){badge.setAttribute('aria-label',label);badge.setAttribute('title',label);badge.textContent='';$(badge).append($(icon));if(mediaSeries(c))badge.appendChild(w.document.createTextNode(String(count)));}
    }
    function refreshBadges(){
      if(badgeTimer)return;
      badgeTimer=setTimeout(function(){badgeTimer=0;
        try{
          w.document.querySelectorAll('.card').forEach(markCard);
          $('.cso-dl-episode').each(function(){
            var node=$(this),id=node.attr('data-dl-media'),se=Number(node.attr('data-dl-season')),ep=Number(node.attr('data-dl-episode'));
            var has=rows.some(function(r){return r.mediaId===id&&r.series&&r.season===se&&r.episode===ep&&allowedLocal(r);});
            node.find('.cso-saved-episode').toggleClass('hide',!has);
          });
          $('.cso-download-button').each(function(){
            var el=$(this),id=el.attr('data-dl-media'),serial=el.attr('data-dl-series')==='1';
            el.toggleClass('cso-dl-has',rows.some(function(r){return r.mediaId===id&&r.series===serial&&r.state==='done';}));
          });
        }catch(e){}
      },100);
    }
    function observeCards(){
      if(cardObserver||!w.MutationObserver||!w.document.body)return;
      cardObserver=new w.MutationObserver(function(records){
        // No polling or rescans on player progress/text mutations.
        records.some(function(record){return Array.prototype.some.call(record.addedNodes,function(n){
          if(n.nodeType!==1)return false;
          if((n.matches&&n.matches('.card'))||(n.querySelector&&n.querySelector('.card'))){refreshBadges();return true;}return false;
        });});
      });
      cardObserver.observe(w.document.body,{childList:true,subtree:true});refreshBadges();
    }
    function markEpisode(html,c,season,episode){
      var id=mediaIdentity(c);if(!id||!season||!episode)return;
      html.addClass('cso-dl-episode').attr({'data-dl-media':id,'data-dl-season':Number(season),'data-dl-episode':Number(episode)});
      if(!html.find('.cso-saved-episode').length)
        html.find('.online-prestige__footer').append($('<span class="cso-saved-episode" title="Загружено" aria-label="Загружено"></span>').append($(icon)).toggleClass('hide',!findLocal(c,season,episode)));
    }
    function removable(r){return !!(r&&/^(done|active|queued|cancelling)$/.test(r.state));}
    function removeSelected(list,done){
      var removed=0,cancelled=0,errors=0,files=[],pending=[];
      var targets=Array.from(new Set(list)).filter(function(r){return rows.indexOf(r)>=0&&removable(r);});
      // Remove ALL queued targets from the scheduler synchronously before
      // aborting the active task. Otherwise pump() may start the next target.
      targets.forEach(function(r){
        if(r!==active&&r.state==='queued'){
          delete links[r.id];r.state='cancelled';r.waiting=false;files.push({row:r,wasQueued:true});
        }
      });
      targets.forEach(function(r){
        if(r===active&&r.state!=='done'){
          if(r.abort){r.abort();pending.push(Promise.resolve(r.task).then(function(){if(r.cleanupFailed)errors++;else cancelled++;},function(){errors++;}));}
          else errors++;
        }else if(r.state==='done')files.push({row:r,wasQueued:false});
      });
      save();paint(true);
      var sequence=files.reduce(function(chain,item){return chain.then(function(){
        var r=item.row;
        // Never delete a row that has disappeared or changed ownership.
        if(rows.indexOf(r)<0)return;
        return remove(r).then(function(){
          rows=rows.filter(function(x){return x!==r;});
          if(item.wasQueued)cancelled++;else{removed++;resumeWrite(r.id,0);}
        }).catch(function(){errors++;if(item.wasQueued){r.cleanupFailed=true;r.reason='Очистка при следующем запуске';}});
      });},Promise.resolve());
      return Promise.all([sequence,Promise.all(pending)]).then(function(){
        if(!save())errors++;
        paint(true);note('Удалено: '+removed+' · отменено: '+cancelled+(errors?' · ошибок: '+errors:''));if(done)done();
      });
    }
    // Persist only public TMDB image paths, never signed provider URLs.
    function localArtPath(value){
      var v=String(value||'').trim();
      var m=/^https:\/\/image\.tmdb\.org\/t\/p\/(?:original|w[0-9]+)(\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp))$/i.exec(v);
      if(m)v=m[1];
      return /^\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)$/i.test(v)?v:'';
    }
    function localCardArt(r,movie){
      if(r.artPath)return localArtPath(r.artPath);
      var list=Array.isArray(movie.episodes)?movie.episodes:[];
      if(r.series&&Array.isArray(movie.seasons)){
        var season=movie.seasons.find(function(x){return x&&Number(x.season_number||x.number)===r.season;});
        if(season&&Array.isArray(season.episodes))list=season.episodes;
      }
      var ep=list.find(function(x){return x&&Number(x.episode_number||x.episode)===r.episode&&(!x.season_number||Number(x.season_number)===r.season);});
      return localArtPath(ep&&ep.still_path)||localArtPath(movie.backdrop_path)||localArtPath(movie.poster_path);
    }
    function openCatalog(movie){
      if(w.navigator&&w.navigator.onLine===false){note('Для новых загрузок нужен интернет');return;}
      var title=clean(movie.title||movie.name||'Загрузки');
      if(mediaSeries(movie)){
        if(catalogSetup)catalogSetup();
        if(!isEpisodeMedia(movie))movie=Object.assign({},movie,{__csoForceSeries:true});
        L.Activity.push({url:'',title:'Загрузки · '+title,component:'capsuleamedia',movie:movie,page:1,
          cso_simple_series:true,cso_download_mode:true,search:title,search_one:title,search_two:String(movie.original_title||movie.original_name||title)});
      }else filmAutoLaunch(movie,null,null,true);
    }
    function titleLibrary(movie,mode){
      installDownloadStyle();
      if(!libraryRegistered){L.Component.add('capsuletitledownloads',TitleDownloads);libraryRegistered=true;}
      L.Activity.push({component:'capsuletitledownloads',title:'Загрузки',movie:movie,cso_library_mode:mode||'manage',page:1});
    }
    var localGlyphs={
      back:'<path d="m15 5-7 7 7 7"/>',play:'<path d="m9 5 12 7-12 7Z" fill="currentColor" stroke="none"/>',
      add:'<path d="M12 5v14M5 12h14"/>',trash:'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5m4-5v5"/>',
      all:'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8 12 3 3 5-6"/>',
      movie:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 5v14m10-14v14M3 9h4m-4 6h4m10-6h4m-4 6h4"/>',
      series:'<rect x="5" y="7" width="16" height="13" rx="2"/><path d="M3 16V5a2 2 0 0 1 2-2h12m-6 8 5 3-5 3Z"/>',
      queue:'<path d="M4 5h16M4 11h10M4 17h6m6-3v7m-3-3 3 3 3-3"/>',
      settings:'<path d="M4 6h2m4 0h10M4 12h9m4 0h3M4 18h4m4 0h8"/><circle cx="8" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
      close:'<path d="m6 6 12 12M18 6 6 18"/>',next:'<path d="m9 5 7 7-7 7"/>',check:'<path d="m5 12 4 4 10-10"/>'
    };
    function localGlyph(k){
      return $('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(localGlyphs[k]||localGlyphs.all)+'</svg>');
    }
    function localButton(label,key,glyph,fn){
      var b=$('<div class="simple-button simple-button--filter selector cso-dl-toolbar-button cso-local-button" role="button"><span></span><div></div></div>');
      b.attr({'data-local-action':key,'aria-label':label});b.find('span').text(label);
      if(glyph)b.prepend(localGlyph(glyph));
      b.on('hover:enter',fn);return b;
    }
    function localThumb(image,art,series,number){
      image.addClass('cso-episode-art cso-poster-pending');image.find('.online-prestige__loader').remove();
      var fallback=$('<div class="cso-local-placeholder"></div>').append(localGlyph(series?'series':'movie'));
      image.append(fallback);image.toggleClass('cso-local-numbered',!!number);
      if(number)image.append($('<div class="online-prestige__episode-number"></div>').text(String(number).padStart(2,'0')));
      var img=image.find('img')[0],safe=localArtPath(art);
      if(img&&safe&&(!w.navigator||w.navigator.onLine!==false)){
        img.loading='lazy';img.decoding='async';img.referrerPolicy='no-referrer';
        img.onload=function(){image.removeClass('cso-poster-pending').addClass('cso-poster-ready online-prestige__img--loaded');};
        img.onerror=function(){img.onload=img.onerror=null;img.removeAttribute('src');};
        img.src='https://image.tmdb.org/t/p/w300'+safe;
      }
    }
    function TitleDownloads(object){
      var movie=object.movie||{},mode=object.cso_library_mode==='play'?'play':object.cso_library_mode==='delete'?'delete':'manage',
        selected=Object.create(null),root=$('<div class="cso-root cso-local-catalog"></div>'),
        head=$('<div class="cso-simple-head cso-local-toolbar"></div>'),
        summary=$('<div class="cso-local-summary"></div>'),list=$('<div class="cso-local-list"></div>'),
        busy=false,confirm=false,dead=false,activeScreen=false,last=null,signature='',seasonFilter=0,confirmIds=[];
      if(catalogSetup)catalogSetup();
      var nativeSurface=csoNativeSurface(this,mode==='play'?'library':'manage',String(movie.title||movie.name||'Загрузки'));
      if(!nativeSurface)root.append($('<div class="cso-local-heading"></div>').text(movie.title||movie.name||'Загрузки'),head,summary,list);
      function nativeLibrary(all){
        var controls=[],chosen=selectedRows(all),seasons=Array.from(new Set(all.filter(function(r){return r.series;}).map(function(r){return r.season;}))).sort(function(a,b){return a-b;});
        function control(key,title,run,value,disabled){controls.push({key:'control:'+key,title:title,value:value||'',disabled:!!disabled,run:run});}
        if(confirm){
          control('confirm','Подтвердить удаление',function(){
            if(busy)return;var targets=data().filter(function(r){return confirmIds.indexOf(r.id)>=0;});if(!targets.length){confirm=false;redraw(true);return;}
            busy=true;redraw(false);removeSelected(targets,function(){if(dead)return;busy=false;confirm=false;confirmIds=[];selected=Object.create(null);redraw(true);});
          },confirmIds.length+' файлов',busy);
          control('cancel','Отмена',function(){confirm=false;confirmIds=[];redraw(true);},'',busy);
        }else{
          if(mode==='play'&&all.length)control('manage','Управление',function(){titleLibrary(movie,'manage');});
          if(mode==='manage'&&all.some(allowedLocal))control('play','Смотреть',function(){if(mediaSeries(movie))titleLibrary(movie,'play');else play(all.find(allowedLocal));});
          if(mode==='manage'&&mediaIdentity(movie)&&(!w.navigator||w.navigator.onLine!==false)&&(mediaSeries(movie)||!all.length))control('add',mediaSeries(movie)?'Добавить серии':'Скачать',function(){openCatalog(movie);});
          if(mode!=='play'&&all.length){
            control('selected','Удалить выбранное',function(){confirmIds=chosen.map(function(r){return r.id;});confirm=true;redraw(true);},chosen.length?String(chosen.length):'',!chosen.length);
            control('all','Удалить всё',function(){confirmIds=all.map(function(r){return r.id;});confirm=true;redraw(true);});
          }
        }
        nativeSurface.publish({title:String(movie.title||movie.name||'Загрузки'),poster:localArtPath(movie.poster_path),backdrop:localArtPath(movie.backdrop_path),loading:busy,notice:confirm?'Удалить сохранённые и отменить активные: '+confirmIds.length+'?':'',meta:all.filter(function(r){return r.state==='done';}).length+' сохранено · '+chosen.length+' выбрано',controls:controls,seasons:seasons.length>1?[0].concat(seasons).map(function(n){return {key:'season:'+n,title:n?'Сезон '+n:'Все сезоны',selected:seasonFilter===n,disabled:busy||confirm,run:function(){seasonFilter=n;redraw(true);}};}):[],entries:all.filter(function(r){return !seasonFilter||r.season===seasonFilter;}).map(function(r){return {key:'entry:'+r.id,title:String(r.series?savedEpisodeTitle(r):(r.mediaTitle||r.title)),value:r.state==='done'?savedDetails(r):status(r),art:localCardArt(r,movie),progress:r.state==='done'?100:progress(r),selected:confirm?confirmIds.indexOf(r.id)>=0:!!selected[r.id],disabled:busy||confirm||(mode==='play'&&!allowedLocal(r)),run:function(){if(mode==='play'){play(r);return;}if(selected[r.id])delete selected[r.id];else selected[r.id]=true;redraw(true);}};})});
      }
      function data(){return forMovie(movie).filter(function(r){return mode==='play'?allowedLocal(r):removable(r);})
        .sort(function(a,b){return a.season-b.season||a.episode-b.episode;});}
      function focus(target){
        if(!activeScreen||dead||nativeSurface)return;
        L.Controller.collectionSet(root,false,true);
        L.Controller.collectionFocus(target&&target.isConnected?target:head.find('.selector')[0],root,true);
      }
      function action(label,fn,key,extra){
        var symbols={back:'back',season:'series',play:'play',add:'add',selected:'trash',all:'trash',confirm:'check',cancel:'close',manage:'settings'};
        var b=localButton(label,key||label,symbols[key],function(){if(!busy)fn();});
        if(extra)b.children('div').text(extra);
        b.on('hover:focus',function(){last=this;});head.append(b);return b;
      }
      function selectedRows(all){return all.filter(function(r){return selected[r.id];});}
      function rowKey(r){return r.id+':'+r.state;}
      function updateToolbar(all){
        var focusKey=last&&$(last).attr('data-local-action'),chosen=selectedRows(all);
        head.empty();
        action('Назад',function(){L.Activity.backward();},'back');
        var seasons=Array.from(new Set(all.filter(function(r){return r.series;}).map(function(r){return r.season;})));
        if(seasons.length>1&&!confirm)action('Сезон',function(){
          var items=[{title:'Все сезоны',value:0,selected:!seasonFilter}].concat(seasons.map(function(n){return {title:'Сезон '+n,value:n,selected:seasonFilter===n};}));
          L.Select.show({title:'Сезон',items:items,onSelect:function(i){seasonFilter=i.value;redraw(true);L.Controller.toggle('content');},onBack:function(){L.Controller.toggle('content');}});
        },'season',seasonFilter?String(seasonFilter):'Все');
        if(!confirm&&mode==='play'&&all.length)action('Управление',function(){titleLibrary(movie,'manage');},'manage');
        if(!confirm&&mode==='manage'){
          if(all.some(allowedLocal))action('Смотреть',function(){if(mediaSeries(movie))titleLibrary(movie,'play');else play(all.find(allowedLocal));},'play');
          if(mediaIdentity(movie)&&(!w.navigator||w.navigator.onLine!==false)&&(mediaSeries(movie)||!all.length))action(mediaSeries(movie)?'Добавить серии':'Скачать',function(){openCatalog(movie);},'add');
        }
        if(!confirm&&mode!=='play'&&all.length){
          action('Удалить выбранное',function(){
            if(!chosen.length){note('Отметьте серии или загрузки');return;}
            confirmIds=chosen.map(function(r){return r.id;});confirm=true;redraw(true);
          },'selected',chosen.length?String(chosen.length):'');
          action('Удалить всё',function(){
            confirmIds=all.map(function(r){return r.id;});confirm=true;redraw(true);
          },'all');
        }
        if(confirm){
          action('Подтвердить',function(){
            var targets=data().filter(function(r){return confirmIds.indexOf(r.id)>=0;});
            if(!targets.length){confirm=false;redraw(true);return;}
            busy=true;summary.text('Удаление и отмена…');
            removeSelected(targets,function(){if(dead)return;busy=false;confirm=false;confirmIds=[];selected=Object.create(null);redraw(true);});
          },'confirm');
          action('Отмена',function(){confirm=false;confirmIds=[];redraw(true);},'cancel');
        }
        var saved=all.filter(function(r){return r.state==='done';}),activeCount=all.length-saved.length;
        summary.text(confirm?'Удалить сохранённые и отменить активные: '+confirmIds.length+'?':
          saved.length+' сохранено'+(activeCount?' · '+activeCount+' в загрузках':'')+(chosen.length?' · выбрано '+chosen.length:''));
        if(focusKey){var replacement=head.find('[data-local-action="'+focusKey+'"]')[0];if(replacement)last=replacement;}
      }
      function decorate(cell,r){
        var picked=confirm?confirmIds.indexOf(r.id)>=0:!!selected[r.id];
        cell.toggleClass('cso-dl-picked',picked).attr('aria-pressed',picked?'true':'false');
        cell.find('.cso-dl-choose').toggleClass('cso-dl-checked',picked);
      }
      function makeRow(r){
        var cell=L.Template.get('lampac_prestige_full',{title:'',time:'',info:'',quality:''}),
          image=cell.find('.online-prestige__img'),art=localCardArt(r,movie);
        cell.addClass('cso-dl-selectable cso-local-card').attr({'data-library-id':r.id,'data-cso-download-id':r.id});
        cell.find('.online-prestige__title').text(r.series?savedEpisodeTitle(r):(r.mediaTitle||r.title));
        cell.find('.online-prestige__time').text('');
        cell.find('.online-prestige__info').addClass('cso-dl-meta').text(r.state==='done'?savedDetails(r):status(r));
        cell.find('.online-prestige__quality').text(r.state==='done'?'':r.qualityLabel||'');
        localThumb(image,art,r.series,r.series?r.episode:0);
        if(mode!=='play')image.append($('<span class="cso-dl-choose" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 4 4 10-10"/></svg></span>'));
        if(r.state==='done')cell.find('.online-prestige__footer').append($('<span class="cso-saved-episode" aria-label="Загружено"></span>').append($(icon)));
        else{
          var track=$('<div class="cso-dl-track"><div class="cso-dl-fill"></div></div>');
          track.children().css('width',progress(r)+'%');cell.find('.online-prestige__timeline').append(track);
        }
        cell.on('hover:focus',function(){last=this;try{this.scrollIntoView({block:'nearest'});}catch(e){}})
          .on('hover:enter',function(){
            if(busy||confirm)return;
            if(mode==='play'){play(r);return;}
            if(selected[r.id])delete selected[r.id];else selected[r.id]=true;
            decorate(cell,r);updateToolbar(data());focus(cell[0]);
          });
        decorate(cell,r);return cell;
      }
      function redraw(focusNow){
        if(dead)return;
        var all=data(),focusId=last&&$(last).attr('data-library-id'),offset=list.scrollTop();
        signature=all.map(rowKey).join('|');if(nativeSurface){nativeLibrary(all);return;}updateToolbar(all);list.empty();
        var visible=all.filter(function(r){return !seasonFilter||r.season===seasonFilter;});
        var season=-1;
        visible.forEach(function(r){
          if(r.series&&r.season!==season){season=r.season;list.append($('<div class="cso-local-season"></div>').text('Сезон '+season));}
          list.append(makeRow(r));
        });
        if(!visible.length)list.append($('<div class="online-empty"><div class="online-empty__title"></div></div>').find('.online-empty__title').text('Нет загрузок').end());
        list.scrollTop(offset);
        if(focusId)last=list.find('[data-library-id="'+focusId+'"]')[0]||head.find('.selector')[0];
        if(focusNow)focus(last);
      }
      function refresh(){
        if(!activeScreen||dead||busy||confirm)return;
        if(nativeSurface||signature!==data().map(rowKey).join('|'))redraw(true);
      }
      this.create=function(){return root;};this.render=function(js){return js?root[0]:root;};
      this.start=function(){activeScreen=true;libraryRefresh=refresh;redraw(false);
        L.Controller.add('content',{toggle:function(){focus(last);},left:function(){Navigator.move('left');},right:function(){Navigator.move('right');},
          up:function(){Navigator.move('up');},down:function(){Navigator.move('down');},back:function(){if(busy)return;if(confirm){confirm=false;confirmIds=[];redraw(true);}else L.Activity.backward();}});
        L.Controller.toggle('content');
      };
      this.pause=this.stop=function(){activeScreen=false;if(libraryRefresh===refresh)libraryRefresh=null;};
      this.destroy=function(){this.stop();dead=true;root.remove();};
    }
    function manage(movie){titleLibrary(movie,'delete');}
    function localSeries(movie){
      if(!forMovie(movie).some(allowedLocal))return false;
      titleLibrary(movie,'play');return true;
    }
    function capacity(){init();return Math.max(0,Math.min(100-rows.length,32-rows.filter(function(r){return /^(queued|active|cancelling)$/.test(r.state);}).length));}
    function enqueue(data){
      if(!supported()){note('Загрузки недоступны: WebView не поддерживает потоковую запись или хранилище');return false;}
      init();var link=url(data&&data.url);if(!link){note('Неподдерживаемая или небезопасная ссылка потока');return false;}
      var c=data.card||{},title=clean(c.title||c.name||data.title||'Видео');
      if(data.season&&data.episode)title+=' · S'+Number(data.season)+' E'+Number(data.episode);
      var key=clean(String(c.id||title)+'|'+String(data.season||0)+'|'+String(data.episode||0)+'|'+String(data.voice_name||'')+'|'+String(data.__capsuleQuality||data.quality_label||''));
      if(present(c,data.season,data.episode)||rows.some(function(r){return r.key===key&&/^(queued|active|cancelling|done)$/.test(r.state);})){note('Файл уже в загрузках');return false;}
      if(!capacity()){note('Очередь заполнена');return false;}
      var a=new Uint8Array(16);w.crypto.getRandomValues(a);
      var id=Array.prototype.map.call(a,function(x){return ('0'+x.toString(16)).slice(-2);}).join('');
      var r={id:id,key:key,title:clean(title),state:'queued',bytes:0,total:0,type:'',reason:'',backend:backend()};
      r.mediaId=mediaIdentity(c);r.series=mediaSeries(c)||Number(data.season)>0;
      r.season=Number(data.season)||0;r.episode=Number(data.episode)||0;
      r.voice=clean(data.voice_name);r.mediaTitle=clean(c.title||c.name||data.title);r.episodeTitle=r.series?clean(data.title):'';r.qualityLabel=clean(data.quality_label||data.__capsuleQuality);r.downloadHeight=[360,480,576,720,1080,1440,2160,4320].indexOf(data.downloadHeight)>=0?data.downloadHeight:0;r.artPath=localArtPath(data.thumbnail)||localArtPath(data.poster)||localArtPath(c.backdrop_path)||localArtPath(c.poster_path);r.posterPath=localArtPath(c.poster_path)||localArtPath(c.poster);
      rows.push(r);if(!save()){rows.pop();note('Хранилище недоступно');return false;}
      links[id]=link;note('Capsule: добавлено в загрузки');paint(true);pump();return true;
    }
    function select(title,items,onSelect,onBack,full){L.Select.show({title:title,items:items,onSelect:onSelect,fullsize:!!full,onBack:onBack||function(){L.Controller.toggle('content');}});}
    function play(r){
      if(!r||!allowedLocal(r)){note('Эта озвучка недоступна в текущих настройках');return;}
      installDownloadStyle();
      if(!offlineRegistered){L.Component.add('capsuleoffline',OfflineComponent);offlineRegistered=true;}
      try{L.Activity.push({component:'capsuleoffline',title:'Офлайн-просмотр',download_id:r.id,page:1});}
      catch(e){note('Не удалось открыть офлайн-плеер');}
    }
    function Dashboard(){
      installDownloadStyle();init();if(catalogSetup)catalogSetup();
      var root=$('<div class="cso-root cso-local-catalog cso-download-dashboard"></div>'),
        heading=$('<div class="cso-local-heading"></div>').text('Загрузки'),
        head=$('<div class="cso-simple-head cso-local-toolbar"></div>'),
        summary=$('<div class="cso-local-summary"></div>'),
        list=$('<div class="cso-local-list cso-dash-list"></div>'),
        tab='all',manageMode=false,last=null,activeScreen=false,dead=false;
      var nativeSurface=csoNativeSurface(this,'library','Загрузки');
      if(!nativeSurface)root.append(heading,head,summary,list);
      function focus(target){
        if(!activeScreen||dead||nativeSurface)return;
        L.Controller.collectionSet(root,false,true);
        var first=list.find('.selector')[0]||head.find('.selector')[0];
        L.Controller.collectionFocus(target&&target.isConnected?target:first,root,true);
      }
      function attach(node,key,fn){
        node.attr('data-cso-dash-key',key).on('hover:focus',function(){
          last=this;if(list[0].contains(this))try{this.scrollIntoView({block:'nearest'});}catch(e){}
        });
        if(fn)node.on('hover:enter',fn);
        return node;
      }
      function redraw(){
        if(dead)return;
        var saved=rows.filter(function(r){return r.state==='done';}),
          work=rows.filter(function(r){return /^(active|queued|cancelling)$/.test(r.state);}),
          groups=localGroups(saved),oldKey=last&&$(last).attr('data-cso-dash-key'),offset=list.scrollTop();
        if(nativeSurface){
          var controls=[['all','Все'],['movie','Фильмы'],['series','Сериалы'],['queue','Очередь']].map(function(pair){return {key:'tab:'+pair[0],title:pair[1],selected:tab===pair[0],value:pair[0]==='queue'&&work.length?String(work.length):'',run:function(){tab=pair[0];manageMode=false;redraw();}};});
          if(tab!=='queue'&&groups.length)controls.push({key:'control:manage',title:manageMode?'Готово':'Управление',selected:manageMode,run:function(){manageMode=!manageMode;redraw();}});
          var entries=tab==='queue'?work.map(function(r){return {key:'queue:'+r.id,title:String(r.series?(r.mediaTitle||r.title)+' · '+savedEpisodeTitle(r):(r.mediaTitle||r.title)),value:status(r),art:localArtPath(r.artPath||r.posterPath),progress:progress(r),run:function(){titleLibrary(localGroupMovie(localGroups([r])[0]),'manage');}};}):groups.filter(function(g){return tab==='all'||g.series===(tab==='series');}).map(function(g,index){return {key:'group:'+index+':'+String(g.rows[0].id),title:String(g.title),value:(g.series?'Сериал · '+new Set(g.rows.map(function(r){return r.season;})).size+' сез. · '+g.rows.length+' сер.':'Фильм')+' · '+size(g.bytes),art:g.art||g.poster,progress:100,run:function(){var movie=localGroupMovie(g),playable=g.rows.filter(allowedLocal);if(manageMode||!playable.length)titleLibrary(movie,'manage');else if(g.series)titleLibrary(movie,'play');else play(playable[0]);}};});
          nativeSurface.publish({title:'Загрузки',meta:tab==='queue'?work.length+' в очереди':groups.length+' сохранено',notice:tab==='queue'&&failNotice?String(failNotice):'',controls:controls,entries:entries});return;
        }
        head.empty();list.empty();
        function tabButton(label,key,glyph){
          var b=localButton(label,key,glyph,function(){tab=key;manageMode=false;redraw();});
          b.toggleClass('cso-local-active',tab===key).attr('aria-pressed',tab===key?'true':'false');
          if(key==='queue'&&work.length)b.children('div').text(String(work.length));
          head.append(attach(b,'tab:'+key));
        }
        head.append(attach(localButton('Назад','back','back',function(){L.Activity.backward();}),'back'));
        tabButton('Все','all','all');tabButton('Фильмы','movie','movie');tabButton('Сериалы','series','series');tabButton('Очередь','queue','queue');
        if(tab!=='queue'&&groups.length){
          var m=localButton(manageMode?'Готово':'Управление','manage',manageMode?'check':'settings',function(){manageMode=!manageMode;redraw();});
          m.toggleClass('cso-local-active',manageMode).attr('aria-pressed',manageMode?'true':'false');head.append(attach(m,'manage'));
        }
        summary.text((w.navigator&&w.navigator.onLine===false?'Без интернета · ':'')+
          (tab==='queue'?work.length+' в очереди':groups.length+' сохранено · '+size(saved.reduce(function(a,r){return a+r.bytes;},0)))+
          (manageMode?' · выберите фильм или сериал':''));
        function open(g,forceManage){
          var movie=localGroupMovie(g),playable=g.rows.filter(allowedLocal);
          if(forceManage||!playable.length)titleLibrary(movie,'manage');
          else if(g.series)titleLibrary(movie,'play');
          else play(playable[0]);
        }
        function groupCard(g){
          var cell=L.Template.get('lampac_prestige_full',{title:'',time:'',info:'',quality:''}),
              image=cell.find('.online-prestige__img'),
              count=new Set(g.rows.map(function(r){return r.season+':'+r.episode;})).size,
              seasons=new Set(g.rows.map(function(r){return r.season;})).size,
              heights=Array.from(new Set(g.rows.map(function(r){return r.qualityLabel;}).filter(Boolean)));
          cell.addClass('cso-local-card cso-local-title-card');
          cell.find('.online-prestige__title').text(g.title);
          cell.find('.online-prestige__info').text((g.series?'Сериал · '+seasons+' сез. · '+count+' сер.':'Фильм')+' · '+size(g.bytes));
          cell.find('.online-prestige__quality').text(heights.length===1?heights[0]:'');
          cell.find('.online-prestige__footer').append($('<span class="cso-local-row-icon"></span>').append(localGlyph(manageMode?'settings':g.series?'next':'play')));
          cell.find('.online-prestige__timeline').remove();
          localThumb(image,g.art||g.poster,g.series,0);
          attach(cell,'group:'+g.key,function(){open(g,manageMode);});
          return cell;
        }
        if(tab==='queue'){
          work.forEach(function(r){
            var cell=L.Template.get('lampac_prestige_full',{title:'',time:'',info:'',quality:''});
            cell.addClass('cso-local-card cso-local-title-card').attr('data-cso-download-id',r.id);
            cell.find('.online-prestige__title').text(r.series?(r.mediaTitle||r.title)+' · '+savedEpisodeTitle(r):(r.mediaTitle||r.title));
            cell.find('.online-prestige__info').addClass('cso-dl-meta').text(status(r));
            cell.find('.online-prestige__quality').text(r.qualityLabel||'');
            cell.find('.online-prestige__footer').append($('<span class="cso-local-row-icon"></span>').append(localGlyph('next')));
            cell.find('.online-prestige__timeline').append($('<div class="cso-dl-track"><div class="cso-dl-fill"></div></div>')).find('.cso-dl-fill').css('width',progress(r)+'%');
            localThumb(cell.find('.online-prestige__img'),r.artPath||r.posterPath,r.series,r.series?r.episode:0);
            attach(cell,'queue:'+r.id,function(){titleLibrary(localGroupMovie(localGroups([r])[0]),'manage');});
            list.append(cell);
          });
          if(!work.length)list.append($('<div class="cso-local-empty"></div>').text('Нет активных загрузок'));
          if(failNotice)list.append($('<div class="cso-local-empty"></div>').text('Последняя ошибка: '+failNotice));
        }else{
          var visible=groups.filter(function(g){return tab==='all'||g.series===(tab==='series');});
          visible.forEach(function(g){list.append(groupCard(g));});
          if(!visible.length)list.append($('<div class="cso-local-empty"></div>').append(localGlyph(tab==='series'?'series':tab==='movie'?'movie':'all'),$('<div></div>').text('Пока ничего не скачано')));
        }
        list.scrollTop(offset);
        last=oldKey?root.find('[data-cso-dash-key]').filter(function(){return $(this).attr('data-cso-dash-key')===oldKey;})[0]:null;
        focus(last);
      }
      function move(direction){if(typeof Navigator!=='undefined'&&Navigator.move)Navigator.move(direction);}
      this.create=function(){return root;};this.render=function(js){return js?root[0]:root;};
      this.start=function(){
        activeScreen=true;dashboardRefresh=redraw;
        L.Controller.add('content',{toggle:function(){focus(last);},up:function(){move('up');},down:function(){move('down');},
          left:function(){move('left');},right:function(){move('right');},
          back:function(){if(manageMode){manageMode=false;redraw();}else L.Activity.backward();}});
        redraw();L.Controller.toggle('content');
        w.addEventListener('online',redraw);w.addEventListener('offline',redraw);
      };
      this.pause=this.stop=function(){activeScreen=false;if(dashboardRefresh===redraw)dashboardRefresh=null;w.removeEventListener('online',redraw);w.removeEventListener('offline',redraw);};
      this.destroy=function(){this.stop();dead=true;root.remove();};
    }
    function show(){
      init();installDownloadStyle();
      if(!dashboardRegistered){L.Component.add('capsuledownloads',Dashboard);dashboardRegistered=true;}
      L.Activity.push({component:'capsuledownloads',title:'Загрузки',page:1});
    }
    var offlineOpened=false;
    function offlineStartup(){
      if(offlineOpened||!w.navigator||w.navigator.onLine!==false)return;
      init();if(!rows.some(function(r){return r.state==='done';}))return;
      try{
        var activity=L.Activity.active();
        if(activity&&activity.component==='main'){
          offlineOpened=true;show();
        }
      }catch(e){offlineOpened=false;}
    }
    function menu(){init();installDownloadStyle();observeCards();try{var list=$('.menu .menu__list').first();if(!list.length||$('.cso-download-menu').length)return;
      var el=$('<li class="menu__item selector cso-download-menu"><div class="menu__ico">'+icon+'</div><div class="menu__text">Загрузки<span class="cso-download-count"></span></div></li>');
      el.on('hover:enter',show);list.append(el);paint(true);
    }catch(e){}}
    function request(movie){
      var saved=forMovie(movie).some(removable);
      if(saved){titleLibrary(movie,'manage');return;}
      if(w.navigator&&w.navigator.onLine===false){note('Нет сохранённых файлов');return;}
      if(!supported()){note('Скачивание недоступно: обновите Android System WebView');return;}
      openCatalog(movie);
    }
    function button(btn,movie){
      var el=$('<div class="full-start__button selector cso-download-button">'+icon+'<span>Скачать</span></div>');
      el.attr({'data-dl-media':mediaIdentity(movie),'data-dl-series':mediaSeries(movie)?'1':'0'});
      el.on('hover:enter',function(){
        var now=Date.now();if(now-lastRequestAt<450)return;lastRequestAt=now;
        try{request(movie);}catch(e){w.__capsuleDownloadLastError={stage:'open',code:String(e&&e.name||'Error').slice(0,40)};note('Не удалось открыть загрузки · '+w.__capsuleDownloadLastError.code);}
      }).on('hover:long',function(){
        var now=Date.now();if(now-lastRequestAt<450)return;lastRequestAt=now;
        try{titleLibrary(movie,'manage');}catch(e){note('Не удалось открыть управление загрузками');}
      });btn.after(el);menu();refreshBadges();
    }
    return {enqueue:enqueue,button:button,menu:menu,offlineStartup:offlineStartup,setCatalogSetup:function(fn){catalogSetup=typeof fn==='function'?fn:null;},supported:supported,findLocal:findLocal,playLocal:playLocal,markEpisode:markEpisode,present:present,manage:manage,localSeries:localSeries,capacity:capacity,checks:{url:url,mime:mime,signature:signature,parseHls:parseHls,validMp4:validMp4,hlsRange:hlsRange,isHls:isHls,validHls:validHls,localManifest:localManifest,localLoader:localLoader,progress:progress,exportSpec:exportSpec,exportTo:exportTo,retryable:retryable,retryWork:retryWork,waitRetry:waitRetry,orderedLocal:orderedLocal,offlineTime:offlineTime,savedEpisodeTitle:savedEpisodeTitle,savedDuration:savedDuration,localArtPath:localArtPath,removable:removable}};
  })(window,Lampa,$);

  function filmAutoLaunch(movie,onSeriesFallback,recovery,downloadOnly) {
    if(!movie||isEpisodeMedia(movie))return false;
    var reusedIds=reuseExternalIds(movie);
    recovery=recovery||{failed:Object.create(null),attempts:0};
    var key=String(movie.imdb_id||movie.kinopoisk_id||movie.id||movie.title||'');
    var now=Date.now();
    if(capsuleFilmJob&&!capsuleFilmJob.closed&&key===capsuleFilmJob.key&&capsuleFilmJob.downloadOnly===!!downloadOnly)return true;
    if(key&&lastFilmKey===key&&now-lastFilmTap<750&&capsuleFilmJob&&!capsuleFilmJob.closed&&capsuleFilmJob.downloadOnly===!!downloadOnly)return true;
    lastFilmKey=key;lastFilmTap=now;
    if(capsuleFilmJob&&!capsuleFilmJob.closed)capsuleFilmJob.close();
    var job={id:++capsuleFilmSeq,key:key,downloadOnly:!!downloadOnly,closed:false,phase:'catalog',startedAt:Date.now(),resolveStartedAt:0,
      net:[],timers:[],candidates:[],seen:Object.create(null),resolved:[],
      report:{status:'catalog',mode:'normal',
        catalog:[],probed:[],candidateCount:0,resolvedCount:0,
        qualityBySource:{},languagesBySource:{},
        resolvedBySource:{},comparisonBySource:{},selected:null,
        idsReused:!!reusedIds,httpRequests:0,signedCallsCoalesced:0,
        elapsedMs:0,catalogMs:0,scanMs:0,resolveMs:0}};
    capsuleFilmJob=job;
    // Privacy-safe diagnostics: never store playback URLs, tokens or the
    // film title. Lampa console: window.__capsuleFilmLastScan.
    window.__capsuleFilmLastScan=job.report;
    function debugFilm(message){
      try{
        if(Lampa.Storage.get('capsule_skaz_online_debug',false)&&
            window.console&&window.console.log)
          window.console.log('[Capsule Online]',message);
      }catch(ignored){}
    }
    function alive(){
      if(job.closed||capsuleFilmJob!==job)return false;
      if(nativeFilmActivity&&Lampa.Activity.active()!==nativeFilmActivity){job.close();return false;}
      return true;
    }
    // Progress follows completed work, not a continuously running timer.
    var notice=null,arc=null,percent=0;
    var nativeFilmActivity=window.CinemaNative&&window.CinemaNative.onlineVersion===1&&Lampa.Activity&&Lampa.Activity.active?Lampa.Activity.active():null;
    var nativeFilm=nativeFilmActivity&&nativeFilmActivity.component==='full'?{activity:nativeFilmActivity,progress:0,cancel:function(){job.close();}}:null;
    if(nativeFilm)window.__capsuleCinemaFilmState=nativeFilm;
    function filmProgress(value){
      if(!alive())return;
      value=Math.max(percent,Math.min(100,Math.round(value)));
      if(value===percent&&notice)return;
      percent=value;job.report.progress=value;
      if(nativeFilm){nativeFilm.progress=value;return;}
      try{
        if(!notice){
          if(typeof document==='undefined'||!document.body)return;
          notice=document.createElement('div');
          notice.setAttribute('role','progressbar');
          notice.setAttribute('aria-label','Поиск фильма');
          notice.setAttribute('aria-valuemin','0');
          notice.setAttribute('aria-valuemax','100');
          notice.style.cssText='position:fixed;left:50%;top:50%;'+
            'transform:translate(-50%,-50%);z-index:100000;'+
            'width:4.6em;height:4.6em;pointer-events:none';
          notice.innerHTML='<style>body.cso-film-loading .loading-layer__box{display:none!important}</style>'+
            '<svg width="100%" height="100%" viewBox="0 0 48 48" aria-hidden="true">'+
            '<circle cx="24" cy="24" r="19" fill="none" stroke="rgba(255,255,255,.18)" stroke-width="3.5"/>'+
            '<circle cx="24" cy="24" r="19" fill="none" stroke="#e35a59" stroke-width="3.5" '+
            'stroke-linecap="round" transform="rotate(-90 24 24)" stroke-dasharray="119.381 119.381" stroke-dashoffset="119.381"/>'+
            '</svg>';
          arc=notice.querySelector('circle:nth-child(2)');
          if(!window.matchMedia||!window.matchMedia('(prefers-reduced-motion: reduce)').matches)
            arc.style.transition='stroke-dashoffset .22s ease-out,stroke .18s ease-out';
          document.body.appendChild(notice);
          document.body.classList.add('cso-film-loading');
        }
        notice.setAttribute('aria-valuenow',String(value));
        arc.setAttribute('stroke-dashoffset',String(119.381*(1-value/100)));
        arc.setAttribute('stroke',value<35?'#e35a59':value<75?'#efbe57':'#56c995');
      }catch(ignore){}
    }
    function timer(fn,ms){
      var id=setTimeout(function(){if(alive())fn();},ms);
      job.timers.push(id);return id;
    }
    job.close=function(){
      if(job.closed)return;
      job.closed=true;
      if(typeof clearTimeout==='function')job.timers.forEach(clearTimeout);
      job.net.forEach(function(net){try{net.clear();}catch(ignored){}});
      job.net.length=0;job.timers.length=0;
      if(notice&&notice.parentNode)notice.parentNode.removeChild(notice);
      notice=arc=null;
      if(typeof document!=='undefined'&&document.body)
        document.body.classList.remove('cso-film-loading');
      if(capsuleFilmJob===job)capsuleFilmJob=null;
      if(nativeFilm&&window.__capsuleCinemaFilmState===nativeFilm)window.__capsuleCinemaFilmState=null;
      if(!nativeFilm)try{Lampa.Loading.stop();}catch(ignored){}
    };
    function showError(message){
      if(!alive())return;
      job.report.status='error';
      job.report.error=message;
      job.report.elapsedMs=Date.now()-job.startedAt;
      debugFilm(message);
      job.close();
      if(Lampa.Noty&&Lampa.Noty.show)Lampa.Noty.show(message);
    }
    function request(url,mode,callback,retried,deadlineOverride) {
      if(!alive())return;
      url=filmSkazUrl(url);
      if(!csoSafeAutoTarget(url)){
        callback(null);return;
      }
      // Never reuse lifeevents responses: their contents evolve while the
      // catalog is still being assembled.
      var isLifecycle=/\/lifeevents\?/i.test(url),
          isCatalogRoot=/\/lite\/events\?/i.test(url)&&/[?&]life=false(?:&|$)/.test(url),
          cached=(mode==='catalog'&&isCatalogRoot||mode==='text')?
            responseRead('film_'+mode,url):null;
      if(cached){timer(function(){if(alive())callback(cached);},0);return;}
      job.report.httpRequests++;
      var net=new Network(),settled=false;
      job.net.push(net);
      function releaseNet(){
        var i=job.net.indexOf(net);
        if(i>=0)job.net.splice(i,1);
      }
      // Skaz performs a provider check for up to 10s. Signed folders and
      // first requests need cold-start headroom; this is not the 4s UI path.
      var syncCatalog=mode==='catalog'&&/life=false/.test(url),
          externalLookup=/\/externalids\?/i.test(url),
          deadline=deadlineOverride||(
            externalLookup?2000:retried?10000:syncCatalog?6500:
            mode==='catalog'?6500:mode==='text'?5200:6500);
      var handle=timer(function(){
        if(settled)return;settled=true;
        releaseNet();
        try{net.clear();}catch(e){}
        try{callback(null);}catch(unexpected){showError('Skaz: ошибка источника');}
      },deadline);
      try {
        if(net.timeout)net.timeout(deadline-300);
        var done=function(response){
          if(settled||!alive())return;
          settled=true;clearTimeout(handle);releaseNet();
          // RCH may arrive as a JSON object OR as text in a provider
          // menu request. Do not treat the latter as an empty HTML page.
          var challenge=readRchChallenge(response);
          if(challenge){
            if(retried)return callback(null);
            ensureRchBridge(challenge,function(ready){
              if(!alive())return;
              if(ready)request(url,mode,callback,true);
              else callback(null);
            });
            return;
          }
          if((mode==='catalog'||mode==='json')&&typeof response==='string'){
            try{response=JSON.parse(response);}
            catch(e){if(mode==='catalog')response=null;}
          }
          // Complete initial catalogue or HTML menus only. Never freeze
          // partial lite/events results or a changing lifeevents response.
          if(mode==='text'||mode==='catalog'&&isCatalogRoot&&
              providerCoverage(response&&response.online,false).complete)
            responseRemember('film_'+mode,url,response,
              mode==='catalog'?60000:45000);
          try{callback(response);}
          catch(unexpected){showError('Skaz: ошибка обработки ответа источника');}
        };
        var fail=function(){done(null);};
        var options={headers:skazAuthHeaders(url)};
        if(mode==='text')options.dataType='text';
        // Catalog endpoints return JSON, source endpoints HTML; the film
        // resolution endpoint returns signed JSON and may require RCH.
        var method=mode==='catalog'?'silent':'native';
        // Opaque Skaz voice/quality links may contain a signature bound
        // to the exact query string. Do not append uid/account parameters.
        var signed=/(?:[?&](?:sig|signature|token|hash|hmac|expires|exp|auth)=)/i
          .test(String(url||''));
        net[method](signed?url:account(url),done,fail,false,options);
      }catch(error){
        if(!settled){
          settled=true;clearTimeout(handle);releaseNet();
          try{net.clear();}catch(ignore){}
          try{callback(null);}catch(unexpected){showError('Skaz: ошибка источника');}
        }else if(alive())showError('Skaz: не удалось обработать ответ');
      }
    }
    function orderFilmProviders(rows){
      var groups=Object.create(null),names=[];
      (rows||[]).forEach(function(row){
        var key=automaticProviderFamily(row);
        if(!groups[key]){groups[key]=[];names.push(key);}
        groups[key].push(row);
      });
      names.sort(function(a,b){
        return filmSourceScore(groups[b][0])-filmSourceScore(groups[a][0]);
      });
      var result=[],pending=true;
      // Round-robin by family: Mir Kino and Alloha must be inspected
      // before the 5th Rezka mirror, not crowded out by duplicate entries.
      while(pending){
        pending=false;
        names.forEach(function(name){
          if(groups[name].length){
            result.push(groups[name].shift());
            pending=true;
          }
        });
      }
      return result;
    }
    function extractProviders(response){
      var rows=Array.isArray(response)?response:
        response&&Array.isArray(response.online)?response.online:[];
      var seen=Object.create(null),result=[];
      rows.forEach(function(row){
        // A catalog row describes a provider, not necessarily a movie card.
        // It can carry "serial", media_type or quality capabilities belonging
        // to the source. Applying the playable-video filmItemAllowed() test
        // here mistakenly removed otherwise valid Alloha film providers.
        // Validate the actual movie title/episode on each returned video.
        if(!row||!filmSourceEnabled(row)||forbiddenVoice(row.name||'')||!skazCredentialTarget(filmSkazUrl(row.url))||!csoSafeAutoTarget(row.url))return;
        var id=automaticProviderFamily(row),key=id+'|'+String(row.url).trim();
        if(!id||seen[key])return;
        seen[key]=true;result.push(row);
      });
      return orderFilmProviders(result);
    }
    function addCandidate(provider,file,voice) {
      if(!alive()||!file||!filmPlaybackAllowed(provider,file,voice)||!filmItemAllowed(movie,file)||
          filmLanguagePriority(file,voice||file.voice_name||file.text)<0||
          !filmValidUrl(file.url,true)||!['play','call'].includes(file.method))return;
      var identity=filmSourceFamily(provider)+'|'+String(file.url)+'|'+String(voice||file.voice_name||'');
      if(job.seen[identity])return;
      job.seen[identity]=true;
      job.candidates.push({provider:provider,file:file,
          voice:voice||file.voice_name||file.translate_voice||file.text||'',
          movie:movie});
      job.report.candidateCount++;
      var family=filmSourceFamily(provider),height=filmEffectiveQuality(file).height;
      var language=sourceLanguage(file,voice||file.voice_name||file.text)||'unknown';
      var langs=job.report.languagesBySource[family]||{};
      langs[language]=(langs[language]||0)+1;
      job.report.languagesBySource[family]=langs;
      job.report.qualityBySource[family]=Math.max(
        job.report.qualityBySource[family]||0,height);
    }
    // Probe the three selected providers concurrently; their voice menus
    // remain bounded. Only then compare verified streams in one pass.
    function probeSource(provider,complete){
      if(!alive())return;
      var family=filmSourceFamily(provider),
          stat=job.report.providerStages[family]||
            (job.report.providerStages[family]={
              requests:0,responses:0,voiceFolders:0,linkFolders:0,
              videoRows:0,accepted:0}),
          visited=Object.create(null),
          queue=[{url:provider.url,voice:'',depth:0,score:0}],
          count=0,active=0,finished=false,
          maxRequests=family==='filmix'?11:7,maxParallel=2;
      function finish(){
        if(finished)return;
        finished=true;
        clearTimeout(watchdog);
        complete();
      }
      var watchdog=timer(finish,family==='filmix'?4800:4200);
      function priority(row,voice){
        var label=String(row.text||row.voice_name||''),
            // A quality-only folder still belongs to the parent studio.
            // Filmix RHS -> 4K must beat an unrelated lower-tier branch.
            inherited=filmVoiceCategory(label)===''?String(voice||label):label,
            lang=sourceLanguage(row,inherited)||sourceLanguage({},voice||''),
            rank=filmVoiceRank(inherited),
            quality=filmDeclaredQuality(row).height;
        return (lang==='ru'?100000:lang==='uk'?-100000:0)+
          rank*1000+Math.min(4320,quality)/4;
      }
      function pump(){
        if(!alive()||finished)return;
        while(active<maxParallel&&queue.length&&count<maxRequests){
          queue.sort(function(a,b){return b.score-a.score;});
          var task=queue.shift(),url=filmSkazUrl(task.url);
          if(!filmValidUrl(url,true)||visited[url])continue;
          visited[url]=true;
          count++;active++;stat.requests++;
          (function(task,url){
            var target=task.depth===0?filmRequestParams(url,movie):url;
            request(target,'text',function(html){
              active--;
              if(!alive()||finished)return;
              if(typeof html==='string'&&html.length)stat.responses++;
              var parsed=filmParseHtml(html,movie);
              stat.voiceFolders+=parsed.voices.length;
              stat.linkFolders+=parsed.links.length;
              stat.videoRows+=parsed.videos.length;
              parsed.videos.forEach(function(file){
                var before=job.report.candidateCount;
                addCandidate(provider,file,task.voice);
                if(job.report.candidateCount>before)stat.accepted++;
              });
              if(task.depth<(family==='filmix'?3:2)){
                var choices=parsed.voices.concat(parsed.links).filter(function(row){
                  return row&&filmValidUrl(row.url,true)&&
                    !visited[filmSkazUrl(row.url)]&&
                    filmFolderAllowed(provider,row,
                      filmVoiceCategory(row.text)!=='other'?row.text:'');
                });
                choices.sort(function(a,b){
                  return priority(b,task.voice)-priority(a,task.voice);
                });
                choices.slice(0,task.depth===0?5:(family==='filmix'?2:1)).forEach(function(row){
                  var label=String(row.text||''),
                      category=filmVoiceCategory(label),
                      inherited=category&&category!=='other'?label:task.voice;
                  queue.push({url:row.url,voice:inherited,
                    depth:task.depth+1,score:priority(row,inherited)});
                });
              }
              pump();
            },false,task.depth===0?2200:1550);
          })(task,url);
        }
        if(!active&&(!queue.length||count>=maxRequests))finish();
      }
      pump();
    }
    function playVerified(choice) {
      if(!alive())return;
      var file=choice.file,stream=choice.stream;
      if(!filmPlaybackAllowed(choice.provider,file,choice.voice,stream,true))
        return showError('Skaz: не удалось подтвердить разрешённую озвучку');
      if(!filmQualityMeetsMinimum(file,stream,true))
        return showError('Skaz: нет видео не ниже '+filmMinimumQuality()+'p');
      if(filmLanguagePriority(file,choice.voice||file.voice_name||file.text,stream)<0||
          filmVoiceBlocked(choice.voice||file.voice_name||file.text))
        return showError('Skaz: язык выбранного фильма не соответствует настройке');
      if(!stream||!filmValidUrl(stream.url,false))return showError('Skaz: поток недоступен');
      // The headless movie path must forward artwork as well as a URL.
      var filmArtwork=movie.poster_path||movie.poster||movie.img||
        movie.cover||movie.image||file.poster_path||file.poster||
        file.still_path||file.img||file.image||'';
      if(!filmArtwork){
        try{
          var current=Lampa.Activity&&Lampa.Activity.active&&
            Lampa.Activity.active().card;
          if(current&&String(current.id)===String(movie.id))
            filmArtwork=current.poster_path||current.poster||current.img||'';
        }catch(ignore){}
      }
      var playbackCard=filmArtwork&&!movie.poster_path&&!movie.poster?
        Object.assign({},movie,{
          poster_path:/^https?:\/\//i.test(filmArtwork)?'':filmArtwork,
          poster:filmArtwork,img:filmArtwork}):movie;
      var data={
        title:movie.title||movie.name||file.text||'Фильм',
        card:playbackCard,
        thumbnail:filmArtwork,
        poster:filmArtwork,
        url:stream.url,
        quality:filmOrderedQuality(filmStreamQuality(file,stream)),
        headers:stream.headers||{},
        subtitles:stream.subtitles||file.subtitles,
        segments:stream.segments||file.segments,
        hls_manifest_timeout:stream.hls_manifest_timeout||file.hls_manifest_timeout,
        voice_name:choice.voice||file.voice_name||'',
        isonline:true,iptv:true
      };
      // Film progress uses the same hash as Lampa.Timeline.watched(card).
      // Android Player forwards timeline.time as data.position on launch.
      try{
        if(Lampa.Timeline&&Lampa.Timeline.view&&Lampa.Utils&&
            Lampa.Utils.hash){
          data.timeline=csoTimelineFor(playbackCard);
          if(data.timeline&&Number(data.timeline.percent)>=95)
            data.timeline.time=0;
        }
      }catch(progressError){debugFilm('Таймкод недоступен');}
      if(data.url.indexOf(' or ')>=0){
        var alternates=data.url.split(' or ');
        data.url=alternates[0];data.url_reserve=alternates[1];
      }
      var best=filmQualityChoice(data.quality);
      if(best&&filmValidUrl(best.url,false)){
        data.url=best.url;
        data.__capsuleQuality=best.label;
      }
      var chosenFamily=automaticProviderFamily(choice.provider),retried=false;
       if(automaticSelectionEnabled()&&Lampa.Player.playdata&&typeof Lampa.Player.close==='function'){
         delete data.url_reserve;
         data.error=function(work){
           if(retried||!work||recovery.attempts>=3||!automaticSelectionEnabled()||Lampa.Player.playdata()!==work)return;
           retried=true;
           csoAdaptiveNote('movie',chosenFamily,key,false,0);
           recovery.failed[chosenFamily]=true;recovery.attempts++;
           window.__capsulePlaybackRecovery={media:'movie',source:chosenFamily,stage:'fatal_player_error',attempt:recovery.attempts};
           if(Lampa.Noty&&Lampa.Noty.show)Lampa.Noty.show('Capsule: пробуем другой источник');
           setTimeout(function(){
             if(Lampa.Player.playdata()!==work)return;
             try{Lampa.Player.close();}catch(ignore){return;}
             filmAutoLaunch(movie,onSeriesFallback,recovery);
           },0);
         };
       }
       job.report.status='selected';
       filmProgress(100);
      job.report.elapsedMs=Date.now()-job.startedAt;
      job.report.resolveMs=job.resolveStartedAt?
        Date.now()-job.resolveStartedAt:0;
      job.report.selected={source:filmSourceFamily(choice.provider),
        quality:best?best.height:filmEffectiveQuality(file,stream).height,
        hdr:!!(best&&best.hdr),
        language:sourceLanguage(stream,choice.voice)||'unknown'};
      debugFilm('Фильм: '+job.report.selected.source+
        ' · '+job.report.selected.quality+'p'+
        (job.report.selected.hdr?' HDR':'')+
        ' · проверено вариантов: '+job.report.resolvedCount);
      job.close();
      if(downloadOnly){
        data.quality=filmStreamQuality(file,stream);
        data.url=stream.url;
        var declared=filmDeclaredQuality(stream).height||(file.method==='play'?filmDeclaredQuality(file).height:0);
        data.quality_label=declared?declared+'p':'';
        delete data.__capsuleQuality;
        csoChooseFilmDownload(data);return;
      }
      try {
        Lampa.Player.play(data);
        Lampa.Player.playlist([data]);
        // Search does not read or write cached film preferences.
        if(movie.id&&Lampa.Favorite&&Lampa.Favorite.add)
          Lampa.Favorite.add('history',movie,100);
      }catch(error){
        if(Lampa.Noty&&Lampa.Noty.show)Lampa.Noty.show('Skaz: не удалось запустить видео');
      }
    }
    // Film candidates are resolved once after all three scans finish.
    function resolveCandidates(onFailure,firstOnly){
      if(!alive()||job.phase==='resolve')return;
      job.phase='resolve';
      filmProgress(70);
      var generation=job.resolveGeneration=(job.resolveGeneration||0)+1;
      function unsuccessful(reason){
        if(!alive()||job.resolveGeneration!==generation)return;
        job.report.lastSourceError=reason;
        if(typeof onFailure==='function')onFailure(reason);
        else showError(reason);
      }
      job.resolveStartedAt=Date.now();
      job.report.scanMs=job.resolveStartedAt-(job.scanStartedAt||job.startedAt);
      // The initial 720p link can hide 4K in its resolved quality map.
      // Resolve bounded candidates from all selected providers BEFORE ranking by resolution.
      var valid=job.candidates.filter(function(candidate){
        return !recovery.failed[automaticProviderFamily(candidate.provider)]&&filmCandidateScore(candidate)>-1000&&!job.signedTried[automaticProviderFamily(candidate.provider)+'|'+candidate.file.url];
      });
      if(!valid.length&&!job.resolved.length)return unsuccessful('Skaz: выбранная озвучка или фильм не найдены');
      // Fair signing: 48 Rezka mirrors must not displace Alloha's 4K.
      var groups=Object.create(null),families=[];
      valid.forEach(function(candidate){
        var id=automaticProviderFamily(candidate.provider);
        if(!groups[id]){groups[id]=[];families.push(id);}
        groups[id].push(candidate);
      });
      var sourceOrder=filmSourceOrder();
      families.sort(function(a,b){return sourceOrder.indexOf(a)-sourceOrder.indexOf(b);});
      families.forEach(function(id){
        groups[id].sort(filmCompareCandidates);
      });
      var ranked=[],more=true,rank=0;
      while(more&&ranked.length<12&&(!firstOnly||rank===0)){
        more=false;
        families.forEach(function(id){
          if(rank<groups[id].length&&ranked.length<12){
            ranked.push(groups[id][rank]);more=true;
          }
        });
        rank++;
      }
      // Round-robin across three providers; resolving 90 signed variants
      // was the largest source of minute-long movie starts.
      var position=0,pending=0,finished=0,limit=Math.min(12,ranked.length);
      var signingInFlight=Object.create(null),pumpScheduled=false,
          decided=false;
      function nextBatch(){
        if(pumpScheduled||!alive()||job.resolveGeneration!==generation)return;
        pumpScheduled=true;
        // Yield between completed batches: avoid synchronous recursion
        // through dozens of already-playable links on the UI thread.
        timer(function(){pumpScheduled=false;pump();},0);
      }
      function decide(){
        if(!alive()||decided||job.resolveGeneration!==generation)return;
        decided=true;
        filmProgress(96);
        Object.keys(job.report.resolvedBySource).forEach(function(family){
          var stat=job.report.resolvedBySource[family];
          if(stat.checked&&!stat.passed&&stat.rejected['нет ссылки'])
            csoAdaptiveNote('movie',family,key,false,0);
        });
        var viable=job.resolved.filter(function(entry){
          return filmPlaybackAllowed(entry.provider,entry.file,entry.voice,entry.stream,true)&&
            filmLanguagePriority(entry.file,
              entry.voice||entry.file.voice_name||entry.file.text,entry.stream)>=0;
        });
        function validateSelected(candidates){
          var tested=Object.create(null),index=0;
          function next(){
            if(!alive()||job.resolveGeneration!==generation)return;
            var choice=null,family='';
            while(index<candidates.length){
              var item=candidates[index++],id=automaticProviderFamily(item.provider);
              if(!tested[id]&&!recovery.failed[id]){choice=item;family=id;break;}
            }
            if(!choice)return unsuccessful('Skaz: ссылки источников недоступны');
            tested[family]=true;
            var quality=filmQualityChoice(filmStreamQuality(choice.file,choice.stream)),
                url=quality?quality.url:choice.stream.url;
            csoCheckMediaUrl(url,choice.stream.headers||{},function(result,status){
              if(!alive()||job.resolveGeneration!==generation)return;
              job.report.linkProbe={source:family,result:result,status:status};
              if(result==='broken'){
                recovery.failed[family]=true;
                csoAdaptiveNote('movie',family,key,false,0);
                job.resolved=job.resolved.filter(function(row){
                  return automaticProviderFamily(row.provider)!==family;
                });
                job.candidates=job.candidates.filter(function(row){
                  return automaticProviderFamily(row.provider)!==family;
                });
                return next();
              }
              return playVerified(choice);
            });
          }
          next();
        }
        function selectWithReference(reference){
          if(!alive()||job.resolveGeneration!==generation)return;
          var candidates=chooseVerifiedRuntime(viable,reference);
          job.report.runtimeReference=Number(reference)||0;
          var families=Object.create(null);
          candidates.forEach(function(candidate){
            var id=filmSourceFamily(candidate.provider),
                group=families[id]||(families[id]={count:0,best:null});
            group.count++;
            if(!group.best||filmCompareCandidates(candidate,group.best)<0)
              group.best=candidate;
          });
          var summary=Object.create(null);
          Object.keys(families).forEach(function(id){
            var group=families[id],profile=filmSelectionProfile(group.best);
            if(!profile.blocked)summary[id]={
              count:group.count,
              quality:profile.quality.height,
              languageTier:profile.vector[0],
              languageEvidence:profile.language.lang||'не указан',
              voiceRank:profile.vector[2],
              qualityTier:profile.vector[1]
            };
          });
          job.report.comparisonBySource=summary;
          candidates.sort(filmCompareCandidates);
          if(candidates.length){
             var qualified=null;
             candidates.forEach(function(item){
               var family=automaticProviderFamily(item.provider),height=filmEffectiveQuality(item.file,item.stream).height;
               csoAdaptiveNote('movie',family,key,true,height);
               if(!qualified&&job.reserveFamilies&&job.reserveFamilies[family]&&
                   height>=Math.max(720,filmMinimumQuality())&&height<=filmQualityCeiling())
                 qualified={family:family,height:height};
             });
             if(qualified&&csoAdaptivePromote('movie',qualified.family,qualified.height))
               job.report.adaptiveReplacement=qualified.family;
             job.reserveQualified=!!qualified;
             if(job.onViable&&job.onViable(candidates[0]))return;
             return validateSelected(candidates);
           }
          if(viable.length)return unsuccessful(
            'Skaz: длительности версий расходятся — фильм не запускаем наугад');
          unsuccessful('Skaz: нет подходящего фильма или языка озвучки');
        }
        var reference=filmMinutes(movie.runtime);
        if(reference)return selectWithReference(reference);
        var known=viable.map(function(entry){
          return filmKnownMinutes(entry.stream)||filmKnownMinutes(entry.file);
        }).filter(function(n){return n>0;});
        if(known.length<2||Math.max.apply(null,known)-Math.min.apply(null,known)<18)
          return selectWithReference(0);
        // If providers disagree, use Lampa's own TMDB reference rather
        // than guessing which similarly named release is the actual film.
        var tmdb=Lampa.Api&&Lampa.Api.sources&&Lampa.Api.sources.tmdb;
        var id=Number(movie.tmdb_id||(
          movie.source==='tmdb'||!movie.source?movie.id:0));
        if(!tmdb||!tmdb.get||!id)return selectWithReference(0);
        var delivered=false;
        var stop=timer(function(){
          if(!delivered){delivered=true;selectWithReference(0);}
        },1500);
        try{
          tmdb.get('movie/'+id,{},function(data){
            if(delivered)return;
            delivered=true;clearTimeout(stop);
            selectWithReference(data&&data.runtime);
          },function(){
            if(delivered)return;
            delivered=true;clearTimeout(stop);selectWithReference(0);
          });
        }catch(e){
          if(!delivered){delivered=true;clearTimeout(stop);selectWithReference(0);}
        }
      }
      // Verified results win; do not wait indefinitely for signatures of
      // already slower alternatives once the responsive candidates finish.
      timer(function(){
        if(alive()&&job.phase==='resolve'&&job.resolveGeneration===generation){
          job.report.resolveDeadline=true;
          decide();
        }
      },5600);
      function pump(){
        if(!alive()||job.resolveGeneration!==generation||job.phase!=='resolve')return;
        if(finished>=limit&&pending===0)return decide();
        while(pending<5&&position<limit){
          var item=ranked[position++];
          job.signedTried[automaticProviderFamily(item.provider)+'|'+item.file.url]=true;
          pending++;
          function resolved(item,stream){
            if(!alive()||job.resolveGeneration!==generation||job.phase!=='resolve')return;
            var family=filmSourceFamily(item.provider),
                stat=job.report.resolvedBySource[family];
            if(!stat)stat=job.report.resolvedBySource[family]={
              checked:0,passed:0,maxQuality:0,rejected:{}};
            stat.checked++;
            stream=filmNormalizeStream(stream,item.file);
            var reason='';
            if(!stream||!filmValidUrl(stream.url,false))reason='нет ссылки';
            else if(!filmItemAllowed(movie,stream))reason='не тот фильм';
            else if(!filmQualityMeetsMinimum(item.file.method==='play'?item.file:null,stream,true))
              reason='ограничение качества';
            else if(!filmPlaybackAllowed(item.provider,item.file,item.voice,stream,true))
              reason='запрет озвучки';
            else if(filmLanguagePriority(item.file,
                item.voice||item.file.voice_name||item.file.text,stream)<0)
              reason='язык';
            if(!reason){
              var chosen={provider:item.provider,file:item.file,voice:item.voice,
                stream:stream};
              chosen.file=Object.assign({},item.file,{
                quality:filmStreamQuality(item.file.method==='play'?item.file:null,stream)||{},qualitys:filmStreamQuality(item.file.method==='play'?item.file:null,stream)||{}
              });
              job.resolved.push(chosen);
              job.report.resolvedCount++;
              stat.passed++;
              stat.maxQuality=Math.max(stat.maxQuality,
                filmEffectiveQuality(chosen.file,stream).height);
              job.report.qualityBySource[family]=Math.max(
                job.report.qualityBySource[family]||0,
                filmEffectiveQuality(chosen.file,stream).height);
            }else stat.rejected[reason]=(stat.rejected[reason]||0)+1;
            pending--;finished++;
            if(!decided)filmProgress(70+24*finished/Math.max(1,limit));
            nextBatch();
          }
          (function(candidate){
            var file=candidate.file;
            if(file.method==='play')return resolved(candidate,file);
            // Single-flight for identical signed URLs; independent voice
            // candidates still receive a separate result and score.
            var url=String(file.url||'');
            if(signingInFlight[url]){
              job.report.signedCallsCoalesced++;
              signingInFlight[url].push(function(stream){
                resolved(candidate,stream);
              });
            }else{
              signingInFlight[url]=[function(stream){
                resolved(candidate,stream);
              }];
              request(url,'json',function(stream){
                var waiting=signingInFlight[url]||[];
                delete signingInFlight[url];
                waiting.forEach(function(done){done(stream);});
              },false,3900);
            }
          })(item);
        }
      }
      pump();
    }
    function scanProviders(providers){
      if(!alive())return;
      var byFamily=Object.create(null),order=filmSourceOrder().filter(function(key){
        return filmSourceEnabled(key)&&!recovery.failed[key];
      }),allRows=(providers||[]).slice(),attempted=Object.create(null),reserveCount=0,
          catalogExpanded=false,base=['alloha','hdrezka',filmThirdSource()];
      job.reserveFamilies=Object.create(null);job.signedTried=Object.create(null);
      (providers||[]).forEach(function(row){
        var family=automaticProviderFamily(row);
        if(!family||!skazCredentialTarget(filmSkazUrl(row.url))||!csoSafeAutoTarget(row.url))return;
        var aliases=byFamily[family]||(byFamily[family]=[]),
            url=filmSkazUrl(row.url);
        if(!aliases.some(function(item){
          return filmSkazUrl(item.url)===url;
        }))aliases.push(row);
      });
      job.phase='scan';
      filmProgress(30);
      job.scanStartedAt=Date.now();
      job.report.catalogMs=job.scanStartedAt-job.startedAt;
      job.report.status='scanning';
      job.report.comparedSources=order.slice();
      job.report.providerStages=Object.create(null);
      job.report.probed=[];
      // One shared list of candidates: do not erase a fast provider's
      // results when a slower family begins resolving its own menus.
      job.candidates=[];job.resolved=[];job.seen=Object.create(null);
      function openExtended(){
        if(!alive()||job.kindFallbackPending)return;
        if(downloadOnly)return showError('Capsule: не найден файл для загрузки');
        function manual(){
          if(!alive())return;
          job.report.status='manual_fallback';
          job.report.elapsedMs=Date.now()-job.startedAt;
          job.close();
          if(typeof window.__capsuleOpenSkazChoices==='function')
            window.__capsuleOpenSkazChoices(movie);
          else if(Lampa.Noty&&Lampa.Noty.show)
            Lampa.Noty.show('Автопоиск не нашёл фильм. Откройте список источников.');
        }
        if(typeof onSeriesFallback!=='function')return manual();
        // Only reconcile a film-tagged series if the actual film search failed.
        job.kindFallbackPending=true;
        job.report.status='checking_media_kind';
        filmProgress(97);
        detectSourceSeries(movie,function(foundSeries){
          if(!alive())return;
          job.kindFallbackPending=false;
          if(!foundSeries)return manual();
          job.report.status='series_fallback';
          job.report.elapsedMs=Date.now()-job.startedAt;
          job.close();
          onSeriesFallback();
        });
      }
      job.openManual=openExtended;
      function reserve(){
        var excluded=Object.create(null);
        base.forEach(function(k){excluded[k]=true;});
        Object.keys(attempted).forEach(function(k){excluded[k]=true;});
        Object.keys(recovery.failed).forEach(function(k){excluded[k]=true;});
        return csoReserveRows(allRows,'movie',excluded)[0];
      }
      function probeFamily(family,done){
        attempted[family]=true;job.report.probed.push(family);
        var aliases=(byFamily[family]||[]).slice(0,2),index=0;
        function nextAlias(){
          if(!alive())return;
          if(index>=aliases.length)return done();
          probeSource(aliases[index++],function(){
            if(!alive())return;
            if(job.candidates.some(function(c){return automaticProviderFamily(c.provider)===family;}))return done();
            nextAlias();
          });
        }
        nextAlias();
      }
      function untried(){return job.candidates.some(function(c){
        return !job.signedTried[automaticProviderFamily(c.provider)+'|'+c.file.url];
      });}
      function resolve(firstOnly){
        job.phase='scan';
        resolveCandidates(function(reason){
          if(!alive())return;
          job.report.lastSourceError=reason;
          if(!tryReserve()){
            if(firstOnly&&untried())return resolve(false);
            openExtended();
          }
        },firstOnly);
      }
      function tryReserve(){
        if(!alive()||reserveCount>=3)return false;
        var row=reserve();
        if(!row&&!catalogExpanded){
          catalogExpanded=true;
          request(filmRequestParams(Defined.localhost+'lite/events?life=false',movie),'catalog',function(data){
            if(!alive())return;
            if(data&&data.accsdb)return showError('Skaz: требуется авторизация');
            extractProviders(data).forEach(function(item){
              allRows.push(item);
              var family=automaticProviderFamily(item);
              if(!byFamily[family])byFamily[family]=[item];
            });
            if(!tryReserve()){
              if(job.resolved.length)return resolve(true);
              if(untried())return resolve(false);
              openExtended();
            }
          },false,5500);
          return true;
        }
        if(!row)return false;
        var family=automaticProviderFamily(row);
        reserveCount++;job.reserveFamilies[family]=true;job.report.adaptiveProbes=reserveCount;
        job.phase='scan';probeFamily(family,function(){resolve(true);});
        return true;
      }
      job.onViable=function(){
        return !job.reserveQualified&&csoAdaptiveBlocked('movie')&&tryReserve();
      };
      if(csoAdaptiveBlocked('movie')&&order.length<3){
        var first=reserve();
        if(first){
          var extra=automaticProviderFamily(first);
          order.push(extra);job.reserveFamilies[extra]=true;reserveCount++;
          job.report.adaptiveProbes=reserveCount;
        }
      }
      order.forEach(function(family){if(base.indexOf(family)<0)job.reserveFamilies[family]=true;});
      job.report.comparedSources=order.slice();job.report.adaptiveAllohaPaused=csoAdaptiveBlocked('movie');
      if(!order.length){if(!tryReserve())openExtended();return;}
      var remaining=order.length;
      order.forEach(function(family){
        probeFamily(family,function(){
          if(!alive())return;
          remaining--;
          filmProgress(30+36*(order.length-remaining)/order.length);
          if(!remaining){job.report.status='comparing';resolve(true);}
        });
      });
    }
    function withCatalog(data){
      if(!alive()||job.catalogDone)return;
      if(data&&data.accsdb)
        return showError('Skaz: требуется авторизация');
      var initial=extractProviders(data);
      filmProgress(22);
      function start(rows,route){
        if(!alive()||job.catalogDone)return;
        job.catalogDone=true;
        var valid=extractProviders({online:rows});
        job.report.catalogRoute=route;
        job.report.catalog=valid.map(function(row){
          return filmSourceFamily(row);
        });
        scanProviders(valid);
      }
      function directFallback(rows,reason){
        if(!alive()||job.catalogDone||job.catalogRetried)return;
        job.catalogRetried=true;
        job.report.catalogFallback=reason;
        request(filmRequestParams(Defined.localhost+'lite/events?life=false',movie),
          'catalog',function(next){
            if(!alive())return;
            if(next&&next.accsdb)return showError('Skaz: требуется авторизация');
            start(rows.concat(extractProviders(next)),'legacy_direct');
          },false,5500);
      }
      if(!data||data.life!==true||!data.memkey){
        if(providerCoverage(initial,false).complete)
          return start(initial,'direct_ready');
        // A legacy or failed handshake gets at most one synchronous fallback.
        return directFallback(initial,'life_unavailable');
      }
      var cancel=discoverProviderUpdates(initial,data.memkey,function(memkey){
        return filmRequestParams(Defined.localhost+'lifeevents?memkey='+
          encodeURIComponent(memkey),movie);
      },false,function(rows,info){
        if(!alive()||job.catalogDone)return;
        if(info.reason==='access_denied')
          return showError('Skaz: требуется авторизация');
        var valid=extractProviders({online:rows});
        if(!valid.length&&info.reason!=='ready')
          return directFallback(initial,'life_'+info.reason);
        // All requested families have settled, or the bounded live search
        // has ended. Do not start a second server-wide search for partial results.
        start(valid,'life_'+info.reason);
      });
      if(!alive()){if(cancel)cancel();}
      else if(cancel)job.net.push({clear:cancel});
    }
    if(!nativeFilm)try{Lampa.Loading.start(function(){job.close();});}catch(ignored){}
    filmProgress(8);
    function watchdog(){
      if(!alive())return;
      // Global fail-safe ends in the full original Skaz interface.
      if(typeof job.openManual==='function')job.openManual();
      else {
        job.close();
        if(typeof window.__capsuleOpenSkazChoices==='function')
          window.__capsuleOpenSkazChoices(movie);
      }
    }
    timer(watchdog,42000);
    // Match the normal series pipeline: /externalids precedes /lite/events.
    // Alloha commonly searches by KinoPoisk/IMDb identifiers, whereas Filmix
    // may return a title-only hit. Missing IDs previously made movie-only
    // Alloha look unavailable even though the serial path worked.
    function startCatalog(){
      if(!alive())return;
      filmProgress(16);
      // Match the series async catalogue: wait only for selected families,
      // not every provider on the server. Keep a bounded legacy fallback.
      request(filmRequestParams(Defined.localhost+'lite/events?life=true',movie),
        'catalog',withCatalog,false,3400);
    }
    if(movie.imdb_id||movie.kinopoisk_id)startCatalog();
    else {
      var lookup=['id='+encodeURIComponent(movie.id||''),'serial=0'];
      if(movie.imdb_id)lookup.push('imdb_id='+encodeURIComponent(movie.imdb_id));
      if(movie.kinopoisk_id)lookup.push('kinopoisk_id='+encodeURIComponent(movie.kinopoisk_id));
      job.report.externalIdsRequested=true;
      request(Defined.localhost+'externalids?'+lookup.join('&'),'catalog',
        function(ids){
          if(!alive())return;
          if(ids&&typeof ids==='object'&&!Array.isArray(ids)){
            ['imdb_id','kinopoisk_id','tmdb_id'].forEach(function(key){
              if(ids[key]&&(!movie[key]||movie[key]===''))
                movie[key]=ids[key];
            });
          }
          job.report.externalIdsReady=!!(movie.imdb_id||movie.kinopoisk_id);
          rememberExternalIds(movie);
          startCatalog(); // Failure or timeout must never block Filmix etc.
        },false,950);
    }
    return true;
  }
  window.__capsuleFilmAutoLaunch=filmAutoLaunch;
  window.__capsuleFilmAutoDebug={
    parse:filmParseHtml,requestParams:filmRequestParams,
    score:filmCandidateScore,sourceScore:filmSourceScore
  };

  // Only user-facing text: no source URLs or playback tokens.
  function csoSeriesVoiceNotice(plan,kids){
    if(!plan||!Array.isArray(plan.index)||!plan.index.length)return '';
    var censored=plan.index.filter(function(row){
      return csoCensoredVoice(row.voice);
    }).map(function(row){return Number(row.number)||0;}).filter(Boolean);
    if(kids){
      return 'Озвучки 18+ недоступны в детском режиме. '+
        (censored.length?'Некоторые сезоны доступны с цензурой.':
          'Учитывайте возрастной рейтинг сериала.');
    }
    if(!censored.length)return '';
    return censored.length===plan.index.length?
      'С цензурой · подтверждённой версии без цензуры не найдено.':
      'С цензурой · сезоны '+censored.join(', ')+
      '. Для остальных сезонов подобраны доступные озвучки.';
  }
  window.__capsuleSeriesVoiceNotice=csoSeriesVoiceNotice;
  function csoRebuildVerifiedSeriesPlan(plan,failedSeason,targetSource,failedSource,allowed){
    if(!plan||!Array.isArray(plan.index)||!plan.index.length||
        !plan.routes||typeof allowed!=='function')return null;
    var rebuilt=[],reserves=Object.create(null),changed=0,swappedFailed=false;
    function equal(a,b){
      return !!(a&&b&&a.source===b.source&&a.url===b.url&&
        String(a.voiceId||'')===String(b.voiceId||'')&&
        String(a.voice||'')===String(b.voice||''));
    }
    for(var i=0;i<plan.index.length;i++){
      var before=plan.index[i],number=Number(before&&before.number)||0,
          options=plan.routes[number]||[];
      if(!number||number>80||!before||!options.length)return null;
      options=options.filter(function(route){
        return route&&route.voice&&allowed(route);
      });
      if(!options.length)return null;
      var differs=options.filter(function(route){return !equal(route,before);}),
          targeted=differs.find(function(route){
            return route.source===targetSource;
          }),pick=targeted||null;
      if(number===failedSeason){
        // Never use another source's URL as a verified Filmix backup.
        pick=targeted||null;
        if(!pick)return null;
        swappedFailed=true;
      }else if(!pick)pick=before;
      if(!allowed(pick))return null;
      if(!equal(pick,before))changed++;
      rebuilt.push(Object.assign({},pick,{number:number,isPrimary:false}));
      var backup=options.find(function(route){return !equal(route,pick);});
      if(backup)reserves[number]=Object.assign({},backup);
    }
    if(!swappedFailed||!changed)return null;
    return Object.assign({},plan,{
      source:targetSource,index:rebuilt,seasons:reserves,
      preserveRoot:false,primaryVoice:rebuilt[0].voice||plan.primaryVoice,
      episodes:Object.create(null),recoveryCount:(plan.recoveryCount||0)+1
    });
  }
  // The Cinema host owns rendering. The legacy Lampa implementation remains
  // intact for hosts without this explicitly versioned data capability.
  function csoNativeSurface(owner,mode,title){
    if(!window.CinemaNative||window.CinemaNative.onlineVersion!==1)return null;
    var revision=0,model={version:1,revision:0,mode:mode,title:title,loading:true,controls:[],seasons:[],entries:[]},handlers=Object.create(null),signature='';
    owner.cinemaOnlineSnapshot=function(){return model;};
    owner.cinemaOnlineAction=function(key,rev,longPress){
      if(rev!==revision||!Object.prototype.hasOwnProperty.call(handlers,key))return false;
      var action=handlers[key],fn=longPress?action.long:action.run;
      if(typeof fn!=='function')return false;
      fn();return true;
    };
    return {publish:function(next){
      var map=Object.create(null),shape=[];
      function rows(list){return (list||[]).map(function(row){
        var clean={key:String(row.key),title:String(row.title||''),value:String(row.value||''),description:String(row.description||''),kind:String(row.kind||''),selected:!!row.selected,disabled:!!row.disabled,art:String(row.art||''),progress:typeof row.progress==='number'&&isFinite(row.progress)?row.progress:-1};
        if(!clean.disabled&&typeof row.run==='function')map[clean.key]={run:row.run,long:row.long};
        shape.push([clean.key,clean.title,clean.selected,clean.disabled]);return clean;
      });}
      var controls=rows(next.controls),seasons=rows(next.seasons),entries=rows(next.entries);
      var sig=JSON.stringify([next.mode||mode,shape]);if(sig!==signature){signature=sig;revision++;}
      handlers=map;model={version:1,revision:revision,mode:next.mode||mode,title:String(next.title||title),poster:String(next.poster||''),backdrop:String(next.backdrop||''),meta:String(next.meta||''),notice:String(next.notice||''),loading:!!next.loading,controls:controls,seasons:seasons,entries:entries};
    }};
  }
  function component(object) {
    if(isEpisodeMedia(object.movie)&&!object.cso_manual_screen)csoAdaptiveTrial='';
    var network = new Network();
    // Native Lampa mask fades the last 8% of the visible scroll area.
    // The episode list has no end spacer, so avoid fading its final row.
    var scroll = new Lampa.Scroll({
      mask: !isEpisodeMedia(object.movie),
      over: true
    });
    // Use Lampa's native clamped scroll, but position the focused episode
    // about third from top. On the last episode, the end of the list wins.
    var tvDevice=!!(Lampa.Platform&&(typeof Lampa.Platform.tv==='function'?
          Lampa.Platform.tv():typeof Lampa.Platform.screen==='function'&&
          Lampa.Platform.screen('tv'))),lastEpisodeNode=null;
    this.__csoTvDevice=tvDevice;
    var pendingFocus=null,focusScrollFrame=0,lastFocusAt=0,
        seriesEndSpacer=null,seriesEndInset=-1;
    function csoVisibleSeriesBox(viewport){
      var rect=viewport.getBoundingClientRect(),top=Math.max(0,rect.top),
          bottom=Math.min(rect.bottom,window.innerHeight||rect.bottom),
          ancestor=viewport.parentElement,depth=0;
      while(ancestor&&depth++<12){
        var style=window.getComputedStyle?
          window.getComputedStyle(ancestor):null;
        if(style&&/(hidden|auto|scroll|clip)/.test(
            String(style.overflowY||style.overflow||''))&&
            ancestor.getBoundingClientRect){
          var parent=ancestor.getBoundingClientRect();
          if(parent.bottom>parent.top){
            top=Math.max(top,parent.top);bottom=Math.min(bottom,parent.bottom);
          }
        }
        ancestor=ancestor.parentElement;
      }
      return bottom>top+24?{top:top,bottom:bottom,height:bottom-top}:rect;
    }
    function csoSeriesBottomInset(viewport,box){
      if(!seriesEndSpacer||seriesEndSpacer.isConnected===false)return;
      var raw=viewport.getBoundingClientRect(),
          hidden=Math.max(0,Math.ceil(raw.bottom-box.bottom)),
          next=hidden?Math.min(hidden+8,raw.bottom-raw.top):0;
      if(next===seriesEndInset)return;
      seriesEndInset=next;
      seriesEndSpacer.style.setProperty('--cso-end-inset',next+'px');
    }
    function csoSeriesFocusDelta(row,box,last){
      var height=box.bottom-box.top,step=row.height||row.bottom-row.top;
      if(!(height>0&&step>0))return 0;
      var anchor=box.top+Math.max(8,Math.min(step*1.95,height*.40)),
          delta=row.top-anchor;
      if(Math.abs(delta)<=Math.min(9,step*.08))return 0;
      // Last row is a hard edge, not a springboard into empty space.
      // Lampa.Scroll.wheel will additionally clamp to its native bounds.
      if(delta>0&&last)
        delta=Math.min(delta,Math.max(0,last.bottom-box.bottom));
      return Math.round(delta);
    }
    function cancelFocusScroll(){
      pendingFocus=null;
      if(focusScrollFrame){
        if(window.cancelAnimationFrame)window.cancelAnimationFrame(focusScrollFrame);
        else clearTimeout(focusScrollFrame);
      }
      focusScrollFrame=0;
    }
    function scheduleFocusScroll(node){
      if(!node)return;
      lastFocusAt=Date.now();
      pendingFocus=node;
      if(focusScrollFrame)return;
      var raf=window.requestAnimationFrame||function(cb){return setTimeout(cb,16);};
      focusScrollFrame=raf(function(){
        focusScrollFrame=0;
        var target=pendingFocus;pendingFocus=null;
        if(!target || !scroll.update||target.isConnected===false)return;
        // One layout read per rectangle; defer until the animation frame.
        // Episode rows lead the camera from the upper third, not the bottom.
        var viewport=scroll.render&&scroll.render()[0];
        if(viewport&&target.getBoundingClientRect&&scroll.wheel){
          var row=target.getBoundingClientRect(),
              box=csoVisibleSeriesBox(viewport),delta=0,
              episode=!!(target.getAttribute&&
                target.getAttribute('data-cso-episode'));
          if(episode&&isEpisodeMedia(object.movie)){
            csoSeriesBottomInset(viewport,box);
            var last=lastEpisodeNode&&lastEpisodeNode.isConnected!==false&&
              lastEpisodeNode.getBoundingClientRect?
              lastEpisodeNode.getBoundingClientRect():null;
            delta=csoSeriesFocusDelta(row,box,last);
          }else{
            var margin=Math.min(20,Math.max(7,row.height*.07));
            if(row.bottom>box.bottom-margin)
              delta=row.bottom-(box.bottom-margin);
            else if(row.top<box.top+margin)
              delta=row.top-(box.top+margin);
          }
          if(Math.abs(delta)>1)scroll.wheel(delta);
          csoPrioritizeFocusedThumbnail(target);
          queueLegacyVisibleThumbnails(110);
          csoScheduleLegacyArtFlush(target);
          return;
        }
        if(scroll.update)scroll.update($(target),false);
        csoPrioritizeFocusedThumbnail(target);
        queueLegacyVisibleThumbnails(110);
        csoScheduleLegacyArtFlush(target);
      });
    }
    var nativeOwner=this,nativeSurface=csoNativeSurface(this,object.cso_download_mode?'download':'series',String(object.movie.title||object.movie.name||'Capsule Online')),
        nativeItems=[],nativeMetadata=[],nativeParams={},nativeLoading=true,nativeNotice='',nativeSeason=0;
    function nativeRefresh(){
      if(!nativeSurface||nativeOwner.__csoDead)return;
      var choice=nativeOwner.getChoice(),movie=object.movie||{},seasons=filter_find.season||[],controls=[],entries=[];
      var download=!!object.cso_download_mode;
      if(download){
        var selectedCount=Object.keys(dlSelected).filter(function(k){return dlSelected[k];}).length;
        controls.push({key:'control:download',title:dlBatch?'Остановить':'Скачать',value:dlBatch?'Проверено '+dlBatch.checked:selectedCount?selectedCount+' сер.':'',run:function(){dlStart(nativeOwner);}});
        controls.push({key:'control:manage',title:'Загрузки',disabled:!!dlBatch,run:function(){csoDownloads.manage(movie);}});
      }else if(filter_sources.length>1){
        controls.push({key:'control:source',title:'Источник',value:sources[balanser]&&sources[balanser].name||'',run:function(){filter.show('Источник','sort');}});
      }
      if(!download&&(filter_find.voice||[]).length>1)controls.push({key:'control:voice',title:'Озвучка',value:choice.voice_name||'',run:function(){filter.show('Озвучка','filter');}});
      if(nativeNotice&&!nativeLoading)controls.push({key:'control:retry',title:'Повторить',run:function(){nativeOwner.reset();nativeOwner.prepareSourcesFast().then(function(){if(!nativeOwner.__csoDead)nativeOwner.search();}).catch(function(e){if(!nativeOwner.__csoDead)nativeOwner.noConnectToServer(e);});}});
      var lookup=Object.create(null),known=Object.create(null);
      nativeMetadata.forEach(function(r){if(r&&Number(r.episode_number)>0)lookup[Number(r.episode_number)]=r;});
      nativeItems.forEach(function(item,index){
        var n=Number(item.episode)||index+1,season=Number(item.season)||nativeSeason,m=lookup[n]||{},key='episode:'+season+':'+n+':'+index;
        known[n]=true;
        var saved=!!csoDownloads.findLocal(movie,season,n),pending=!!csoDownloads.present(movie,season,n),picked=!!(dlSeasons[season]||dlSelected[dlKey(item)]);
        var voice=String(item.voice_name||item.translate_voice||choice.voice_name||''),quality=String(typeof item.quality==='string'?item.quality:'');
        var value=[saved?'Загружено':download&&pending?'В очереди':'',quality,voice,m.runtime?m.runtime+' мин':''].filter(Boolean).join(' · ');
        var episodeTitle=String(item.title||item.text||m.name||'Серия '+n).trim();
        if(season&&genericEpisodeName(episodeTitle))episodeTitle='Серия '+n;
        else if(season&&!/^\d+\s*[.·—-]/.test(episodeTitle))episodeTitle=n+'. '+episodeTitle;
        entries.push({key:key,title:episodeTitle,value:value,description:String(m.overview||''),art:posterThumbUrl(item.__csoPlaylistArtwork||m.still_path||item.still_path)||episodePoster(),progress:download?(saved?100:-1):Number(item.timeline&&item.timeline.percent)||0,selected:download?picked:false,disabled:download&&(pending||!!dlBatch),
          run:function(){if(!download&&movie.id)Lampa.Favorite.add('history',movie,100);if(nativeParams.onEnter)nativeParams.onEnter(item,null,{});},
          long:download?null:function(){Lampa.Select.show({title:'Действия',items:[{title:'Отметить просмотренным',key:'mark'},{title:'Снять отметку',key:'unmark'},{title:'Сбросить позицию',key:'timeclear'}],onBack:function(){Lampa.Controller.toggle('content');},onSelect:function(a){if(a&&['mark','unmark','timeclear'].includes(a.key)&&typeof item[a.key]==='function')item[a.key]();Lampa.Controller.toggle('content');nativeRefresh();}});}
        });
      });
      if(nativeSeason){
        var future=Object.create(null),menu=nativeOwner.__csoUpcomingMenu;
        if(menu&&menu.revision===requestRevision&&menu.source===balanser)(menu.rows||[]).slice(0,500).forEach(function(r){var n=balancerEpisodeNumber(r);if(n&&(Number(r.season||r.season_number)||nativeSeason)===nativeSeason)future[n]=r;});
        Object.keys(Object.assign({},lookup,future)).forEach(function(k){
          var n=Number(k),m=lookup[n]||{},provider=future[n],date=String(provider&&(provider.air_date||provider.release_date||provider.date)||m.air_date||'').slice(0,10);
          if(known[n]||n<1||n>500||(!provider&&(!date||date<new Date().toISOString().slice(0,10))))return;
          entries.push({key:'future:'+nativeSeason+':'+n,title:n+'. '+String(m.name||provider&&provider.title||'Серия '+n),value:'Скоро выйдет'+(date?' · '+date:''),art:posterThumbUrl(m.still_path)||episodePoster(),disabled:true});
        });
        entries.sort(function(a,b){return parseInt(a.title,10)-parseInt(b.title,10);});
      }
      nativeSurface.publish({title:String(movie.title||movie.name||'Capsule Online'),poster:episodePoster(),backdrop:posterThumbUrl(movie.backdrop_path),meta:download?'Выбор серий для загрузки':nativeSeason?'Сезон '+nativeSeason:'Выбор видео',notice:nativeNotice,loading:nativeLoading,controls:controls,seasons:seasons.map(function(row,index){
        var number=dlNumber(row)||index+1;return {key:'season:'+index,title:String(row.title||'Сезон '+number),value:download&&dlSeasons[number]?'Выбран':'',selected:Number(choice.season)===index,disabled:!!dlBatch||nativeLoading,run:function(){nativeOwner.csoSwitchSeason(index,false);},long:download?function(){dlToggleSeasonNumber(number);}:null};
      }),entries:entries});
    }
    function nativePrepareEpisodes(items,metadata,params,season){
      nativeItems=items;nativeMetadata=metadata||[];nativeParams=params;nativeSeason=season;
      nativeLoading=false;nativeNotice='';
      var movie=object.movie,choice=nativeOwner.getChoice(),lastPlayable=nativeOwner.getLastEpisode(items),lookup=Object.create(null);
      nativeMetadata.forEach(function(m){if(m&&m.episode_number)lookup[Number(m.episode_number)]=m;});
      items.forEach(function(item,index){
        var n=Number(item.episode)||index+1,m=lookup[n]||{};
        var voice=isEpisodeMedia(movie)?csoSeriesDisplayVoice(item.__csoVerifiedSource||item.__csoSupplementSource||balanser,item.__csoExpectedVoice||item.__csoOriginalVoice||csoSeriesTrackLabel(item)||choice.voice_name||item.voice_name||'Неизвестно',!!item.__csoExpectedVoice):String(item.voice_name||item.translate_voice||item.text||choice.voice_name||'Неизвестно');
        if(item.quality&&typeof item.quality==='object'){item.qualitys=item.quality;item.quality=Lampa.Arrays.getKeys(item.quality)[0]||'';}
        item.voice_name=voice;
        if(item.season){item.translate_episode_end=lastPlayable;item.translate_voice=voice;}
        if(m.name&&(!item.title||genericEpisodeName(String(item.title))))item.title=m.name;
        if(!item.title)item.title=item.text||'Серия '+n;
        item.__csoPlaylistArtwork=posterThumbUrl(item.still_path||item.img||item.image||item.thumb||m.still_path);
        item.timeline=csoTimelineFor(movie,item.season,item.episode);
        var hash=Lampa.Utils.hash(item.season?[item.season,item.season>10?':':'',item.episode,movie.original_title||movie.original_name||'',item.voice_name].join(''):(movie.original_title||movie.title||movie.name||'')+item.voice_name);
        item.mark=function(){var viewed=Lampa.Storage.cache('online_view',5000,[]);if(viewed.indexOf(hash)<0){viewed.push(hash);Lampa.Storage.set('online_view',viewed);}var selected=nativeOwner.getChoice();if(item.season&&selected.episodes_view)selected.episodes_view[item.season]=n;nativeOwner.saveChoice(selected);nativeOwner.watched({episode:item.episode,season:item.season});};
        item.unmark=function(){var viewed=Lampa.Storage.cache('online_view',5000,[]);Lampa.Arrays.remove(viewed,hash);Lampa.Storage.set('online_view',viewed);};
        item.timeclear=function(){item.timeline.percent=0;item.timeline.time=0;item.timeline.duration=0;Lampa.Timeline.update(item.timeline);};
      });
      nativeRefresh();
      Lampa.Controller.enable('content');
      if(object.cso_download_mode&&dlBatch){var batch=dlBatch;setTimeout(function(){if(dlBatch===batch&&!nativeOwner.__csoDead)dlRun(nativeOwner,items);},0);}
      if(!object.cso_download_mode&&object.lampac_continue_episode){var ep=object.lampac_continue_episode;delete object.lampac_continue_episode;var match=items.find(function(i){return i.episode==ep;});if(match&&params.onEnter){var generation=drawGeneration;setTimeout(function(){if(!nativeOwner.__csoDead&&generation===drawGeneration&&Lampa.Activity.active().activity===nativeOwner.activity)params.onEnter(match,null,{});},0);}}
    }
    var files = new Lampa.Explorer(object);
    var filter = new Lampa.Filter(object);
    this.__csoSimpleSeries=!!(object&&object.cso_simple_series&&
      isEpisodeMedia(object.movie));
    this.__csoManualView=!!(object&&object.cso_manual_screen);
    var dlSelected=Object.create(null),dlSeasons=Object.create(null),dlVisible=[],dlBatch=null,
        dlHeader=null,dlSubmit=null,dlDelete=null,dlResolving=false,dlTimer=0,dlSeasonLongAt=0;
    function dlKey(row){return Number(row.season||0)+':'+Number(row.episode||0);}
    function dlNumber(row){
      var n=Number(row&&row.number)||0;
      if(!n){var m=/(?:сезон|season)\s*[:№#-]?\s*(\d+)/i.exec(String(row&&row.title||''));n=m?Number(m[1]):0;}
      return Number.isInteger(n)&&n>0&&n<=80?n:0;
    }
    function dlAvailable(row){return !!(row&&Number(row.season)>0&&Number(row.episode)>0&&
      !csoDownloads.present(object.movie,row.season,row.episode));}
    function dlUpdate(){
      if(nativeSurface){nativeRefresh();return;}
      if(!object.cso_download_mode||!dlHeader)return;
      var seasons=Object.keys(dlSeasons).filter(function(k){return dlSeasons[k];});
      var count=Object.keys(dlSelected).filter(function(k){return dlSelected[k]&&!dlSeasons[k.split(':')[0]];}).length;
      dlSubmit.find('span').text(dlBatch?'Стоп':'Скачать');
      dlSubmit.find('div').text(dlBatch?(dlBatch.phase==='scan'?'Проверка · '+dlBatch.checked:dlBatch.phase==='choose'?'Качество':[dlBatch.height?dlBatch.height+'p':'Авто',String(dlBatch.added)].join(' · ')):[seasons.length?seasons.length+' сез.':'',count?count+' сер.':''].filter(Boolean).join(' · '));
      dlSubmit.toggleClass('cso-dl-ready',!!(count||seasons.length||dlBatch));
      if(dlDelete)dlDelete.toggleClass('cso-dl-unavailable',!!dlBatch).attr('aria-disabled',dlBatch?'true':'false');
      if(seasonButton){
        var current=Number(seasonButton.attr('data-cso-download-season'))||0;
        seasonButton.toggleClass('cso-dl-season-selected',!!dlSeasons[current])
          .attr('aria-pressed',dlSeasons[current]?'true':'false');
      }
      scroll.body().find('.cso-dl-choose').each(function(){
        var cell=$(this),parent=cell.closest('.online-prestige--full'),key=parent.attr('data-cso-episode'),
            parts=String(key||'').split(':'),exists=csoDownloads.present(object.movie,Number(parts[0]),Number(parts[1])),
            picked=!exists&&!!(dlSeasons[parts[0]]||dlSelected[key]);
        parent.toggleClass('cso-dl-existing',exists).toggleClass('cso-dl-picked',picked);
        var saved=!!csoDownloads.findLocal(object.movie,Number(parts[0]),Number(parts[1]));
        cell.toggleClass('hide',saved).toggleClass('cso-dl-checked',picked).toggleClass('cso-dl-pending',exists&&!saved);
        parent.attr('aria-pressed',picked?'true':'false');
        cell.attr('aria-label',saved?'Загружено':exists?'В очереди':picked?'Выбрано':'Не выбрано');
      });

    }
    function dlToggle(row){
      if(dlBatch||!dlAvailable(row))return;
      var key=dlKey(row),season=String(Number(row.season));
      if(dlSeasons[season]){
        // Deselecting one episode turns a whole-season choice into explicit
        // choices for the other currently verified playable episodes.
        delete dlSeasons[season];
        dlVisible.forEach(function(r){if(dlAvailable(r)&&String(Number(r.season))===season&&dlKey(r)!==key)dlSelected[dlKey(r)]=true;});
        delete dlSelected[key];
      }else if(dlSelected[key])delete dlSelected[key];
      else dlSelected[key]=true;
      dlUpdate();
    }
    function dlToggleSeasonNumber(n){
      if(dlBatch||!Number.isInteger(n)||n<=0||n>80)return false;
      if(dlSeasons[n])delete dlSeasons[n];else dlSeasons[n]=true;
      Object.keys(dlSelected).forEach(function(k){if(k.split(':')[0]===String(n))delete dlSelected[k];});
      dlUpdate();return true;
    }
    function dlFinish(message){
      var b=dlBatch;if(!b)return;dlBatch=null;dlResolving=false;clearTimeout(dlTimer);dlTimer=0;
      dlUpdate();
      if(!object.cso_download_mode||!b.owner||b.owner.__csoDead)return;
      Lampa.Noty.show(message||('В очереди: '+b.added+(b.skipped?' · пропущено: '+b.skipped+(b.height?' (нет '+b.height+'p или ссылки)':''):'')));
    }
    function dlOfferQuality(b){
      if(dlBatch!==b||b.owner.__csoDead)return;
      if(b.skipped)return dlFinish('Не удалось проверить все выбранные серии · '+b.skipped+' недоступно. Попробуйте ещё раз или измените выбор');
      if(!b.prepared.length)return dlFinish('Нет доступных серий для загрузки');
      b.phase='choose';dlResolving=false;dlUpdate();
      var common=csoCommonDownloadHeights(b.prepared),
          count=b.prepared.length,limit=Math.min(32,csoDownloads.capacity(),count);
      if(!limit)return dlFinish('Очередь заполнена');
      var scope=limit<count?' · сейчас в очередь: '+limit+' из '+count:' · '+count+' сер.';
      var items=common.map(function(h){return {title:h+'p',height:h,subtitle:'Доступно для всего пакета'+scope};});
      items.push({title:'Авто',height:0,subtitle:(common.length?'Лучшее доступное качество каждой серии':'Нет подтверждённого общего разрешения')+scope});
      items.push({title:'Отмена',cancel:true});
      var settled=false;
      Lampa.Select.show({title:'Качество загрузки пакета',items:items,
        onBack:function(){
          if(settled)return;settled=true;
          if(dlBatch===b){dlBatch=null;dlResolving=false;dlUpdate();}
          Lampa.Controller.toggle('content');
        },
        onSelect:function(item){
          if(settled)return;settled=true;Lampa.Controller.toggle('content');
          if(dlBatch!==b||b.owner.__csoDead)return;
          if(!item||item.cancel){dlBatch=null;dlResolving=false;dlUpdate();return;}
          if(item.height!==0&&common.indexOf(item.height)<0)return dlFinish('Выбранное качество недоступно');
          b.height=item.height;b.phase='queue';dlUpdate();
          var remaining=Object.create(null);
          b.prepared.forEach(function(entry){remaining[entry.season]=(remaining[entry.season]||0)+1;});
          for(var i=0;i<b.prepared.length&&b.added<limit&&csoDownloads.capacity();i++){
            var entry=b.prepared[i];
            if(!csoApplyDownloadQuality(entry.data,b.height)||!csoDownloads.enqueue(entry.data)){b.skipped++;continue;}
            b.added++;delete dlSelected[entry.key];
            remaining[entry.season]--;
          }
          Object.keys(remaining).forEach(function(season){if(!remaining[season])delete dlSeasons[season];});
          dlFinish('В очереди: '+b.added+(b.skipped?' · не добавлено: '+b.skipped:'')+
            (b.added+b.skipped<count?' · остальные серии остаются выбранными':''));
        }});
    }
    function dlAdvance(owner){
      var b=dlBatch;if(!b||b.phase!=='scan'||owner.__csoDead)return;
      var season=b.seasons.shift();
      if(!season)return dlOfferQuality(b);
      b.expected=season;dlResolving=false;
      var current=dlVisible.length?Number(dlVisible[0].season):0;
      if(current===season&&dlVisible.length)return dlRun(owner,dlVisible);
      var index=(filter_find.season||[]).findIndex(function(row){return dlNumber(row)===season;});
      if(index<0)return dlFinish('Выбранный сезон больше недоступен');
      clearTimeout(dlTimer);
      dlTimer=setTimeout(function(){if(dlBatch===b&&!dlResolving)dlFinish('Не удалось проверить сезон '+season);},45000);
      if(!owner.csoSwitchSeason(index,true))dlFinish('Не удалось открыть сезон '+season);
    }
    function dlRun(owner,videos){
      var b=dlBatch;if(!b||b.phase!=='scan'||dlResolving||owner.__csoDead||!videos.length||Number(videos[0].season)!==b.expected)return;
      clearTimeout(dlTimer);dlResolving=true;
      var seen=Object.create(null),targets=videos.filter(function(row){
        var k=dlKey(row);if(seen[k]||!dlAvailable(row)||(!dlSeasons[b.expected]&&!dlSelected[k]))return false;
        seen[k]=true;return true;
      }),i=0;
      // Missing explicit selections must not inflate the common quality list.
      Object.keys(dlSelected).forEach(function(k){
        if(dlSelected[k]&&k.split(':')[0]===String(b.expected)&&!seen[k]){
          var parts=k.split(':');
          if(!csoDownloads.present(object.movie,Number(parts[0]),Number(parts[1])))b.skipped++;
        }
      });
      if(b.checked+targets.length>100)return dlFinish('Для проверки качества выберите не больше 100 серий за раз');
      function next(){
        if(dlBatch!==b||owner.__csoDead)return;
        if(i>=targets.length){dlResolving=false;return dlAdvance(owner);}
        var item=targets[i++],key=dlKey(item),settled=false;
        function finish(data){
          if(settled)return;settled=true;
          if(dlBatch!==b||owner.__csoDead)return;
          clearTimeout(dlTimer);b.checked++;
          if(data)b.prepared.push({key:key,season:Number(item.season),data:data});else b.skipped++;
          dlUpdate();setTimeout(next,0);
        }
        dlTimer=setTimeout(function(){finish(null);},35000);
        try{owner.getFileUrl(item,function(json,details){
          if(settled||dlBatch!==b||owner.__csoDead)return;
          if(!json||!json.url)return finish(null);
          details=details||{};
          var data=owner.toPlayElement(item);
          data.url=json.url;data.voice_name=details.__csoActualVoice||data.voice_name;
          data.quality=csoResolvedStreamQuality(item,json,details);
          data.quality_label=details.__csoActualHeight?String(details.__csoActualHeight)+'p':filmDeclaredQuality(json).label;
          owner.orUrlReserve(data);
          if(!csoSafeAutoTarget(String(data.url||''))&&!csoDownloadQualityOptions(data).length)return finish(null);
          finish(data);
        },false);}catch(e){finish(null);}
      }
      next();
    }
    function dlStart(owner){
      if(dlBatch){dlFinish('Проверка остановлена');return;}
      var seasons=Object.keys(dlSeasons).filter(function(k){return dlSeasons[k];});
      Object.keys(dlSelected).forEach(function(k){if(dlSelected[k])seasons.push(k.split(':')[0]);});
      seasons=Array.from(new Set(seasons.map(Number))).filter(function(n){return n>0;}).sort(function(a,b){return a-b;});
      if(!seasons.length){Lampa.Noty.show('Выберите серии или сезоны');return;}
      if(!csoDownloads.capacity()){Lampa.Noty.show('Очередь заполнена');return;}
      dlBatch={owner:owner,seasons:seasons,phase:'scan',prepared:[],checked:0,height:0,expected:0,added:0,skipped:0};
      dlUpdate();dlAdvance(owner);
    }
    var sources = {};
    var last,lastFocusedEpisode='';
    var lastUpKeyAt=0,lastHelperFocusAt=0,lastFocusZone='episode',
        catalogProgress=null,catalogProgressStep=-1,
        catalogProgressLabel='',catalogProgressClosed=false;
    // A fixed-width stage bar: red while fetching, amber during analysis,
    // green when the list is nearly ready. No fabricated percentages.
    function reportCatalogStep(step,label){
      if(catalogProgressClosed)return;
      if(nativeSurface){nativeLoading=Number(step)!==4;nativeNotice=String(label||'');nativeRefresh();return;}
      step=Math.max(0,Math.min(4,Math.floor(Number(step)||0)));
      label=String(label||'');
      if(step===4){
        if(catalogProgress&&catalogProgress.length)
          catalogProgress.attr('data-step','4').attr('data-state','ready');
        catalogProgress=null;catalogProgressStep=step;return;
      }
      if(!catalogProgress||!catalogProgress.length)return;
      if(step===catalogProgressStep&&label===catalogProgressLabel)return;
      catalogProgressStep=step;catalogProgressLabel=label;
      catalogProgress.attr('data-step',String(step))
        .attr('data-state',step<2?'wait':step===2?'check':'ready');
      catalogProgress.find('.cso-loadbar__label').text(label);
      catalogProgress.find('.cso-loadbar__stage').text(
        step<2?'Ожидание':step===2?'Анализ':'Почти готово');
    }
    function mountCatalogLoading(step,label){
      if(nativeSurface){nativeItems=[];nativeMetadata=[];nativeSeason=0;nativeLoading=true;nativeNotice=String(label||'');nativeRefresh();return;}
      var markup=Lampa.Template.get('lampac_content_loading');
      var bar=$('<div class="cso-loadbar" role="status" aria-live="polite">'+
        '<div class="cso-loadbar__info"><span class="cso-loadbar__label"></span>'+
        '<span class="cso-loadbar__stage"></span></div>'+
        '<div class="cso-loadbar__track"><span class="cso-loadbar__stripe"></span></div></div>');
      // Replace the original oscillating .broadcast__scan, not overlay it.
      markup.find('.broadcast__scan').replaceWith(bar);
      markup.find('.online-empty-template.selector').removeClass('selector');
      scroll.body().append(markup);
      catalogProgress=bar;catalogProgressStep=-1;catalogProgressLabel='';
      reportCatalogStep(step,label);
    }
    var source;
    var balanser;
    var initialized;
    var balanser_timer;
    var posterCandidatesCache=null;
    var images = [],thumbnailObserver=null,legacyThumbQueue=[],
        legacyThumbTimer=0,legacyThumbScrollRoot=null;
    function csoPrioritizeFocusedThumbnail(node){
      if(!tvDevice||typeof IntersectionObserver==='function'||
         !node||!node.querySelector)return;
      var img=node.querySelector('.online-prestige__img>img');
      if(img&&img.__csoDeferredSrc){
        var url=img.__csoDeferredSrc;
        img.__csoDeferredSrc='';
        img.src=url;
      }
    }
    function queueLegacyVisibleThumbnails(delay){
      if(typeof IntersectionObserver==='function'||!legacyThumbQueue.length||
          legacyThumbTimer)return;
      legacyThumbTimer=setTimeout(flushLegacyThumbnails,
        typeof delay==='number'?Math.max(0,delay):90);
    }
    function attachLegacyThumbnailScroll(){
      if(legacyThumbScrollRoot||typeof IntersectionObserver==='function')return;
      var root=scroll.render&&scroll.render()[0];
      if(root&&root.addEventListener){
        legacyThumbScrollRoot=root;
        root.addEventListener('scroll',queueLegacyVisibleThumbnails,{passive:true});
      }
    }
    function flushLegacyThumbnails(){
      legacyThumbTimer=0;
      var viewport=scroll.render&&scroll.render()[0],
          box=viewport&&viewport.getBoundingClientRect?
            viewport.getBoundingClientRect():null,
          sent=0,remaining=Math.min(legacyThumbQueue.length,tvDevice?56:180);
      if(box&&box.bottom<=box.top)box=null;
      while(sent<3&&remaining-- >0&&legacyThumbQueue.length){
        var task=legacyThumbQueue.shift(),img=task&&task.img;
        if(!img||img.__csoDeferredSrc!==task.url)continue;
        if(img.isConnected===false){
          legacyThumbQueue.push(task);continue;
        }
        if(box&&img.getBoundingClientRect){
          var rect=img.getBoundingClientRect();
          if(rect.bottom<box.top-170||rect.top>box.bottom+170){
            legacyThumbQueue.push(task);continue;
          }
        }
        img.__csoDeferredSrc='';
        img.src=task.url;
        sent++;
      }
      // Do not wake repeatedly for images far off-screen. Another scroll
      // or focus event will check them when they become relevant.
      if(sent&&legacyThumbQueue.length)
        queueLegacyVisibleThumbnails(110);
    }
    function scheduleThumbnail(img,url){
      if(!img||!url)return;
      url=String(url);
      if(img.__csoRequestedArtworkUrl===url)return;
      img.__csoRequestedArtworkUrl=url;
      // The previous code assigned src to EVERY episode before the rows
      // were mounted: TV WebView decoded tens of poster images at once.
      if(typeof IntersectionObserver==='function'){
        if(!thumbnailObserver){
          thumbnailObserver=new IntersectionObserver(function(entries,observer){
            entries.forEach(function(entry){
              if(!entry.isIntersecting)return;
              var target=entry.target,src=target.__csoDeferredSrc;
              observer.unobserve(target);
              target.__csoDeferredSrc='';
              if(src&&target.isConnected)target.src=src;
            });
          },{rootMargin:'240px 0px',threshold:0});
        }
        if(img.__csoDeferredSrc!==url){
          thumbnailObserver.unobserve(img);
          img.__csoDeferredSrc=url;
          thumbnailObserver.observe(img);
        }
      }else{
        // Legacy TV WebViews may ignore loading=lazy entirely. Stagger
        // decoding in batches instead of assigning 100 src values at once.
        img.loading='lazy';
        img.__csoDeferredSrc=url;
        legacyThumbQueue.push({img:img,url:url});
        attachLegacyThumbnailScroll();
        queueLegacyVisibleThumbnails(90);
      }
    }
    function posterThumbUrl(value){
      if(value&&typeof value==='object')
        value=value.url||value.src||value.poster_path||value.path||'';
      value=String(value||'').trim();
      if(!value||value==='undefined'||value==='null')return '';
      if(/^https?:\/\//i.test(value))return value;
      if(/^\/\/[^/]+/.test(value))return 'https:'+value;
      if(/^t\/p\//.test(value)){
        try{return Lampa.TMDB.image(value);}catch(ignored){}
      }
      // Skaz may return image paths relative to its own /proxyimg,
      // whereas TMDB paths begin with a bare /poster.jpg. Resolve the
      // former against Skaz, not accidentally against TMDB.
      if(/^\/?(?:proxyimg|images|img|thumbs|covers)\//i.test(value)){
        try{
          var relative=value.replace(/^\//,''),
              root=String(Defined.localhost||'').replace(/\/?$/,'/');
          return account(root+relative);
        }catch(ignored){}
      }
      if(value.charAt(0)!=='/')return '';
      // Lampa.Api.img uses the same poster resolver as card thumbnails;
      // older TMDB-only URLs missed images present elsewhere in Lampa.
      try{
        if(Lampa.Api&&typeof Lampa.Api.img==='function'){
          var result=Lampa.Api.img(value);
          if(typeof result==='string'&&/^https?:\/\//i.test(result))return result;
        }
      }catch(ignored){}
      try{return Lampa.TMDB.image('t/p/w300'+value);}
      catch(ignored){return '';}
    }
    function episodePosterCandidates(){
      if(posterCandidatesCache)return posterCandidatesCache;
      var used=Object.create(null),found=[];
      function add(value){
        var url=posterThumbUrl(value);
        if(!url||used[url])return;
        used[url]=true;found.push(url);
      }
      function fromCard(item){
        if(!item||typeof item!=='object')return;
        // Lampa's resolved img/poster is better than an inferred TMDB URL.
        // Prefer landscape series art over a vertical poster if the
        // episode still itself is missing.
        ['backdrop','background_image','backdrop_path',
          '__csoLampaPoster','img','poster','image','poster_url',
          'posterUrl','cover','poster_path'].forEach(function(key){add(item[key]);});
      }
      // Lampa's own matching card can have artwork absent from the
      // minimal online card. Avoid unrelated active activity data.
      lampaEpisodeCards().forEach(fromCard);
      Object.keys(sourceCatalog).forEach(function(key){
        add(sourceCatalog[key]&&sourceCatalog[key].artwork);
      });
      posterCandidatesCache=found;
      return found;
    }
    function episodePoster(){
      return episodePosterCandidates()[0]||'';
    }
    // Placeholder and poster share a single static layer; no animated blur
    // loop, extra requests, or per-row cloned image elements.
    function csoEpisodeNumberText(value){
      var number=Number(value);
      if(!isFinite(number)||number<1||number>9999)return '—';
      number=Math.floor(number);
      return number<10?'0'+number:String(number);
    }
    function csoArtworkPending(image){
      if(!image||typeof image.addClass!=='function')return;
      // Never crossfade the OLD unblurred bitmap while changing its src.
      // Hide it immediately; only a decoded replacement gets faded in.
      image.addClass('cso-episode-art cso-poster-pending')
        .removeClass('cso-poster-ready online-prestige__img--loaded');
    }
    function csoArtworkSettled(img,image){
      if(!image||typeof image.addClass!=='function')return;
      var real=!!(img&&img.naturalWidth>0&&img.naturalHeight>0&&
        !img.__csoPosterFallback);
      image.removeClass('cso-poster-pending cso-poster-empty');
      if(real){
        image.removeClass('cso-poster-fallback')
          .addClass('cso-poster-ready online-prestige__img--loaded');
      }else if(img&&img.__csoPosterFallback){
        image.removeClass('cso-poster-ready')
          .addClass('cso-poster-fallback online-prestige__img--loaded');
      }
    }
    function csoArtworkMissing(img,image){
      if(img){
        img.onerror=null;
        img.__csoPosterFallback=true;
        if(img.removeAttribute)img.removeAttribute('src');
      }
      if(image&&typeof image.addClass==='function')
        image.removeClass('cso-poster-ready cso-poster-pending online-prestige__img--loaded')
          .addClass('cso-episode-art cso-poster-empty');
    }
    // Keep an already visible blurred poster until a sharper episode still
    // has loaded. An overlay allows a genuine crossfade, without toggling
    // back to the placeholder while external metadata is still arriving.
    var csoArtSwapQueue=[],csoArtSwapActive=0,
        csoArtSwapObserver=null,csoLegacyArtSwapQueue=[],
        csoLegacyArtFlushTimer=0;
    function csoArtNearScreen(entry){
      if(!tvDevice||!entry||!entry.image||!entry.image[0])return true;
      var view=scroll.render&&scroll.render()[0],
          node=entry.image[0];
      if(!view||!view.getBoundingClientRect||!node.getBoundingClientRect)
        return true;
      var box=view.getBoundingClientRect(),
          rect=node.getBoundingClientRect();
      return rect.bottom>=box.top-140&&rect.top<=box.bottom+140;
    }
    function csoDeferArtSwap(entry,url){
      entry.__csoPendingArtworkUrl=url;
      var node=entry.image&&entry.image[0];
      if(!node)return;
      node.__csoSwapEntry=entry;
      if(typeof IntersectionObserver==='function'){
        if(!csoArtSwapObserver)
          csoArtSwapObserver=new IntersectionObserver(function(rows,obs){
            rows.forEach(function(info){
              if(!info.isIntersecting)return;
              obs.unobserve(info.target);
              var item=info.target.__csoSwapEntry;
              if(!item||!item.__csoPendingArtworkUrl)return;
              var url=item.__csoPendingArtworkUrl;
              item.__csoPendingArtworkUrl='';
              csoQueueArtSwap(item,url);
            });
          },{root:scroll.render&&scroll.render()[0]||null,
            rootMargin:'140px 0px',threshold:0});
        csoArtSwapObserver.observe(node);
      }else if(csoLegacyArtSwapQueue.indexOf(entry)<0)
        csoLegacyArtSwapQueue.push(entry);
    }
    function csoScheduleLegacyArtFlush(focused){
      if(!tvDevice||typeof IntersectionObserver==='function'||
         csoLegacyArtFlushTimer||!csoLegacyArtSwapQueue.length)return;
      csoLegacyArtFlushTimer=setTimeout(function(){
        csoLegacyArtFlushTimer=0;
        var node=focused&&focused.querySelector?
          focused.querySelector('.online-prestige__img'):null,
            front=node&&node.__csoSwapEntry;
        if(front&&front.__csoPendingArtworkUrl&&
           csoArtNearScreen(front)){
          var preferred=front.__csoPendingArtworkUrl;
          front.__csoPendingArtworkUrl='';
          csoQueueArtSwap(front,preferred);
        }
        var attempts=Math.min(12,csoLegacyArtSwapQueue.length);
        while(attempts--){
          var entry=csoLegacyArtSwapQueue.shift();
          if(!entry||!entry.__csoPendingArtworkUrl||
             !entry.html||!entry.html[0]||
             !entry.html[0].isConnected)continue;
          if(!csoArtNearScreen(entry)){
            csoLegacyArtSwapQueue.push(entry);continue;
          }
          var url=entry.__csoPendingArtworkUrl;
          entry.__csoPendingArtworkUrl='';
          csoQueueArtSwap(entry,url);
        }
      },135);
    }
    function csoPumpArtSwaps(){
      while(csoArtSwapActive<3&&csoArtSwapQueue.length){
        (function(task){
          var entry=task.entry,old=entry.img;
          if(!old||!entry.html||!entry.html[0]||
             !entry.html[0].isConnected||
             entry.__csoSwapSerial!==task.serial)return;
          csoArtSwapActive++;
          var fresh=new Image(),finished=false;
          var timeout=setTimeout(function(){complete(false);},4900);
          function release(){
            if(finished)return false;
            finished=true;clearTimeout(timeout);
            fresh.onload=null;fresh.onerror=null;
            csoArtSwapActive--;
            setTimeout(csoPumpArtSwaps,0);
            return true;
          }
          function complete(success){
            if(!release())return;
            if(!success||entry.__csoSwapSerial!==task.serial||
               !entry.html[0].isConnected)return;
            try{
              fresh.__csoEpisodeArtKey=old.__csoEpisodeArtKey;
              fresh.__csoRejectedPosterUrls=
                old.__csoRejectedPosterUrls||Object.create(null);
              fresh.__csoPosterFallback=false;
              fresh.__csoRequestedArtworkUrl=task.url;
              fresh.className='cso-art-upgrade';
              fresh.alt='';
              entry.image[0].appendChild(fresh);
              // Apply the transition in a later paint; the old, softly
              // blurred image remains visible underneath until completion.
              var show=function(){
                if(entry.__csoSwapSerial!==task.serial)return;
                entry.image.addClass('cso-art-upgrading');
              };
              if(typeof requestAnimationFrame==='function')
                requestAnimationFrame(show);
              else setTimeout(show,16);
              setTimeout(function(){
                if(entry.__csoSwapSerial!==task.serial||
                   !entry.html[0].isConnected){
                  if(fresh.parentNode)fresh.parentNode.removeChild(fresh);
                  return;
                }
                old.onload=null;old.onerror=null;
                if(old.parentNode)old.parentNode.removeChild(old);
                var oldIdx=images.indexOf(old);
                if(oldIdx>=0)images.splice(oldIdx,1);
                fresh.className='';
                entry.img=fresh;
                entry.element.thumbnail=task.url;
                entry.sourceImage=true;
                entry.image.removeClass('cso-poster-fallback cso-poster-empty cso-poster-pending cso-art-upgrading')
                  .addClass('cso-poster-ready online-prestige__img--loaded');
                images.push(fresh);
              },520);
            }catch(ignore){
              if(fresh.parentNode)fresh.parentNode.removeChild(fresh);
            }
          }
          fresh.onload=function(){
            var ratio=fresh.naturalHeight?
              fresh.naturalWidth/fresh.naturalHeight:0;
            complete(ratio>=1.12);
          };
          fresh.onerror=function(){complete(false);};
          fresh.src=task.url;
        })(csoArtSwapQueue.shift());
      }
    }
    function csoQueueArtSwap(entry,url){
      if(!entry||!entry.img||!entry.image||
         typeof Image!=='function')return false;
      if(entry.__csoSwapUrl===url&&!entry.__csoPendingArtworkUrl)
        return true;
      // On TV, decode only images close to the viewport. Keep the
      // original blurred cover visible until the later frame is ready.
      if(tvDevice&&(!csoArtNearScreen(entry)||csoArtSwapQueue.length>=40)){
        csoDeferArtSwap(entry,url);return true;
      }
      if(csoArtSwapQueue.length>=70)return false;
      entry.__csoPendingArtworkUrl='';
      if(csoArtSwapObserver&&entry.image[0])
        csoArtSwapObserver.unobserve(entry.image[0]);
      entry.__csoSwapUrl=url;
      var serial=entry.__csoSwapSerial=
        (Number(entry.__csoSwapSerial)||0)+1;
      csoArtSwapQueue.push({entry:entry,url:url,serial:serial});
      csoPumpArtSwaps();
      return true;
    }
    function usePosterThumb(img,image,failedUrl){
      if(!img)return false;
      var rejected=img.__csoRejectedPosterUrls||
        (img.__csoRejectedPosterUrls=Object.create(null));
      if(failedUrl)rejected[String(failedUrl)]=true;
      // A second balancer's REAL episode still should win over a generic
      // series cover. Never borrow a frame by its list position.
      var episodeKey=String(img.__csoEpisodeArtKey||''),
          parts=episodeKey.split(':'),
          alternatives=parts.length===2?
            balancerEpisodeArtUrls(parts[0],parts[1]):[];
      for(var k=0;k<alternatives.length;k++){
        var scene=alternatives[k];
        if(rejected[scene])continue;
        rejected[scene]=true;
        img.__csoPosterFallback=false;
        image.removeClass('cso-poster-fallback');
        csoArtworkPending(image);
        img.onerror=function(){
          if(usePosterThumb(img,image,img.currentSrc||img.src))return;
          csoArtworkMissing(img,image);
        };
        scheduleThumbnail(img,scene);
        return true;
      }
      var options=episodePosterCandidates(),url='';
      for(var i=0;i<options.length;i++){
        if(!rejected[options[i]]){url=options[i];break;}
      }
      if(!url)return false;
      rejected[url]=true;
      img.__csoPosterFallback=true;
      image.addClass('cso-poster-fallback');
      csoArtworkPending(image);
      img.onerror=function(){
        if(usePosterThumb(img,image,img.currentSrc||img.src))return;
        csoArtworkMissing(img,image);
      };
      scheduleThumbnail(img,url);
      return true;
    }
    var requestPathCounts=Object.create(null);
    // The renderer and comparator must use the same account-scoped memo.
    function scopedSeriesMenuKey(url){
      var mediaIdentity=[object.movie.source||'',object.movie.id||'',object.movie.imdb_id||'',object.movie.kinopoisk_id||'',object.movie.title||object.movie.name||''].join('|');
      var principal=mediaIdentity+'|'+String(skazApprovalRevision);
      return String(url||'')+'#cso_session_'+String(Lampa.Utils.hash(principal));
    }

    // Episode images only: a separate, bounded catalogue. This must never
    // alter provider playback links, translation IDs or studio selection.
    var balancerEpisodeArt=Object.create(null),
        balancerEpisodeArtOwners=Object.create(null),
        balancerEpisodeArtDuplicates=Object.create(null),
        balancerSeasonArtRoutes=Object.create(null),
        balancerArtRequested=Object.create(null),
        balancerArtStats={menus:0,stillCandidates:0,
          episodeKeys:0,routeRequests:0};
    if(typeof window!=='undefined')
      window.__capsuleBalancerArtworkStats=balancerArtStats;
    function balancerArtSeasonFromUrl(value){
      var url=String(value||''),
          match=url.match(/[?&](?:s|season|season_number)=([1-9]\d?)(?=[&#]|$)/i)||
            url.match(/\/(?:season|sezon)\/([1-9]\d?)(?:[/?#]|$)/i);
      return match?Number(match[1]):0;
    }
    function balancerArtImageUrl(value){
      if(value&&typeof value==='object')
        value=value.original||value.medium||value.url||value.src||
          value.path||value.still_path||value.thumbnail||'';
      if(typeof value!=='string'||value.length>2048)return '';
      var url=posterThumbUrl(value);
      if(!/^https?:\/\//i.test(url)||url.length>2048)return '';
      try{
        var parsed=new URL(url),host=parsed.hostname.toLowerCase(),
            trustedHost='';
        try{trustedHost=new URL(String(Defined.localhost||'')).hostname.toLowerCase();}
        catch(ignore){}
        if(parsed.username||parsed.password||!host||
            /(?:^|\.)(?:localhost|local|internal|test)$/.test(host))
          return '';
        if(host!==trustedHost&&(
            /^\d+\.\d+\.\d+\.\d+$/.test(host)&&
              (function(){
                var p=host.split('.').map(Number);
                return p[0]===0||p[0]===10||p[0]===127||
                  p[0]===169&&p[1]===254||
                  p[0]===172&&p[1]>=16&&p[1]<=31||
                  p[0]===192&&p[1]===168||
                  p[0]===100&&p[1]>=64&&p[1]<=127||
                  p[0]>=224;
              })()||
            /^\[?(?:fc|fd|fe80|::1)/i.test(host)))
          return '';
        // An image field pointing at an HLS playlist or video is not art.
        if(/\.(?:m3u8|mpd|mp4|mkv|ts)(?:[?#]|$)/i.test(parsed.pathname))
          return '';
      }catch(ignore){return '';}
      return url;
    }
    function balancerArtCandidates(row){
      if(!row||typeof row!=='object')return [];
      var out=[],seen=Object.create(null);
      function add(v){
        if(Array.isArray(v)){
          v.slice(0,4).forEach(add);return;
        }
        var url=balancerArtImageUrl(v);
        if(url&&!seen[url]&&out.length<8){seen[url]=true;out.push(url);}
      }
      ['still_path','still','screenshot','screenshot_url','screenshotUrl',
        'episode_image','episodeImage','frame','frame_url','preview',
        'preview_url','previewImage','thumb','thumbnail','image','img',
        'cover','poster','poster_path','__csoProviderImages'].forEach(function(k){
        add(row[k]);
      });
      return out;
    }
    function balancerEpisodeNumber(row){
      var number=Number(row&&(row.episode||row.episode_number||
        row.episodeNumber||row.e||0));
      if(!number){
        var match=String(row&&(row.text||row.title||row.name)||'')
          .match(/(?:серия|эпизод|episode|ep)\s*[:№#.\-\s]*(\d{1,3})/i);
        if(match)number=Number(match[1]);
      }
      return Number.isInteger(number)&&number>0&&number<=500?number:0;
    }
    function rememberBalancerEpisodeArt(rows,menuUrl,sourceKey,seasonHint){
      var count=0,context=balancerArtSeasonFromUrl(menuUrl)||
        (Number(seasonHint)>0?Number(seasonHint):0);
      if(!Array.isArray(rows))return 0;
      rows.slice(0,500).forEach(function(row){
        if(!row||row.method!=='play'&&row.method!=='call')return;
        var episode=balancerEpisodeNumber(row),
            season=Number(row.season||row.season_number||
              row.seasonNumber||0)||context;
        if(!episode||!Number.isInteger(season)||season<1||season>80)return;
        var urls=balancerArtCandidates(row),key=season+':'+episode;
        if(!urls.length)return;
        var group=balancerEpisodeArt[key];
        if(!group){
          if(balancerArtStats.episodeKeys>=900)return;
          group=balancerEpisodeArt[key]=[];
          balancerArtStats.episodeKeys++;
        }
        urls.forEach(function(url){
          if(balancerArtStats.stillCandidates>=1800)return;
          var owner=balancerEpisodeArtOwners[url];
          if(owner&&owner!==key)balancerEpisodeArtDuplicates[url]=true;
          else balancerEpisodeArtOwners[url]=key;
          if(group.length>=8||group.some(function(v){return v.url===url;}))
            return;
          group.push({url:url,source:String(sourceKey||'').slice(0,30)});
          count++;balancerArtStats.stillCandidates++;
        });
      });
      if(count)balancerArtStats.menus++;
      return count;
    }
    function balancerEpisodeArtUrls(season,episode){
      var group=balancerEpisodeArt[Number(season)+':'+Number(episode)]||[],
          used=Object.create(null),poster='';
      try{poster=artworkIdentity(episodePoster());}catch(ignore){}
      return group.map(function(entry){return entry.url;}).filter(function(url){
        var id=artworkIdentity(url);
        if(!url||!id||id===poster||balancerEpisodeArtDuplicates[url]||
            used[id])return false;
        used[id]=true;return true;
      });
    }
    function balancerEpisodeArtRows(season){
      if(!Number.isInteger(Number(season))||Number(season)<1)return [];
      var prefix=String(Number(season))+':',result=[];
      Object.keys(balancerEpisodeArt).forEach(function(key){
        if(key.indexOf(prefix)!==0)return;
        var number=Number(key.slice(prefix.length)),urls=
          balancerEpisodeArtUrls(season,number);
        if(urls.length)result.push({episode_number:number,
          still_path:urls[0],__csoStillSource:'Балансер'});
      });
      return result;
    }
    function rememberBalancerArtRoute(season,sourceKey,url){
      season=Number(season);
      if(!Number.isInteger(season)||season<1||season>80||
          !seriesSourceEnabled(sourceKey)||!csoSafeAutoTarget(url))
        return;
      var items=balancerSeasonArtRoutes[season]||
        (balancerSeasonArtRoutes[season]=[]);
      if(items.length>=12||items.some(function(v){
        return v.source===sourceKey&&filmSkazUrl(v.url)===filmSkazUrl(url);
      }))return;
      items.push({source:sourceKey,url:filmSkazUrl(url)});
    }
    function loadBalancerArtRoutes(season,parser,onRows){
      var usedSource=Object.create(null),
          routes=(balancerSeasonArtRoutes[Number(season)]||[])
        .filter(function(row){
          if(!row||row.source===balanser||usedSource[row.source]||
              !seriesSourceEnabled(row.source)||!csoSafeAutoTarget(row.url)||
              filmSkazUrl(row.url)===filmSkazUrl(activeContentUrl))return false;
          usedSource[row.source]=true;return true;
        }).slice(0,3),requested=0;
      routes.forEach(function(route){
        var key=Number(season)+'|'+route.source+'|'+filmSkazUrl(route.url);
        if(balancerArtRequested[key])return;
        balancerArtRequested[key]=true;
        var cached=responseRead('series_html',scopedSeriesMenuKey(route.url));
        function consume(html){
          if(typeof html!=='string'||html.length>2*1024*1024||
              !/data-json\s*=/i.test(html))return;
          var data=parser(html,route.url);
          if(!data)return;
          var count=rememberBalancerEpisodeArt(data.items,route.url,
            route.source,season);
          if(count&&typeof onRows==='function')
            onRows(balancerEpisodeArtRows(season));
        }
        if(typeof cached==='string'){consume(cached);return;}
        if(requested>=2)return;
        requested++;balancerArtStats.routeRequests++;
        var req=new Network(),closed=false,
            timer=setTimeout(function(){
              if(closed)return;
              closed=true;
              try{req.clear();}catch(ignore){}
            },2050);
        try{
          if(req.timeout)req.timeout(1800);
          // Signed source menus must be used byte-for-byte, as in request().
          var signed=/(?:[?&](?:sig|signature|token|hash|hmac|expires|exp|auth)=)/i
            .test(route.url);
          req.native(signed?route.url:account(route.url),
            function(html){
              if(closed)return;
              closed=true;clearTimeout(timer);
              consume(html);
            },function(){
              if(closed)return;
              closed=true;clearTimeout(timer);
            },false,{dataType:'text',headers:skazAuthHeaders(route.url)});
        }catch(ignore){closed=true;clearTimeout(timer);}
      });
    }
    var filter_sources = [], sourceCatalog = Object.create(null);
    // Catalog aliases are grouped by family; manual and automatic source
    // policies remain independent.
    function ownerManualMode(){return !!(object&&object.cso_manual_screen);}
    function mergeCatalogRows(rows){
      posterCandidatesCache=null;
      var arrived=[],seen=Object.create(null),series=isEpisodeMedia(object.movie),manual=ownerManualMode();
      if(series&&!manual&&csoAdaptiveBlocked('series')&&csoAdaptiveOrder('series').length<3){
        var excluded=Object.create(null);
        SERIES_PRIMARY.forEach(function(key){excluded[key]=true;});
        var choices=csoReserveRows(rows,'series',excluded);
        if(!csoAdaptiveTrial||csoAdaptive.series.failed[csoAdaptiveTrial]>Date.now()||
            !sourceCatalog[csoAdaptiveTrial]&&!choices.some(function(row){return automaticProviderFamily(row)===csoAdaptiveTrial;})){
          var trial=choices[0];
          if(trial)csoAdaptiveTrial=automaticProviderFamily(trial);
        }
      }
      (Array.isArray(rows)?rows:[]).forEach(function(row){
        if(!row||!eligibleProvider(row))return;
        var key=manual?balanserName(row):
          series?seriesFamily(row):automaticProviderFamily(row);
        if(!key)return;
        var sourceFamily=filmSourceFamily(row),
            old=sourceCatalog[key]||{},newUrl=String(row.url||'').trim(),
            live=filmValidUrl(newUrl,true),
            url=String(old.url||''),
            primaryFamily=old.primaryFamily||sourceFamily,
            shown=row.show!==false&&row.show!=='false'&&
              row.show!==0&&row.show!=='0';
        if(!seen[key]){seen[key]=true;arrived.push(key);}
        // Multiple URLs for the same provider are internal aliases;
        // VIBIX always keeps its independent top-level entry.
        var aliases=Array.isArray(old.aliases)?old.aliases.slice():[];
        if(live&&!aliases.some(function(item){return item.url===newUrl;}))
          aliases.push({url:newUrl,name:String(row.name||key)});
        if(live&&(!filmValidUrl(url,true)||(shown&&!old.show))){
          url=newUrl;
          primaryFamily=sourceFamily;
        }
        var count=Number(row.season_count||row.seasons_count||
          row.total_seasons)||0;
        var seasons=row.seasons||row.season_list;
        if(Array.isArray(seasons))count=Math.max(count,seasons.length);
        else if(seasons&&typeof seasons==='object')
          count=Math.max(count,Object.keys(seasons).length);
        else if(Number(seasons)>0)count=Math.max(count,Number(seasons));
        sourceCatalog[key]={
          url:url||newUrl,name:manual?
            String(row.name||old.name||key):series?
            ({alloha:'Alloha',filmix:'Filmix',kinopub:'KinoPub',
              rezka:'Rezka',hdrezka:'HDRezka'}[key]||key):
            String(row.name||old.name||key),
          seasonCount:Math.max(count,Number(old.seasonCount)||0),
          show:!!(live&&shown)||!!(old.show&&filmValidUrl(old.url,true)),
          artwork:posterThumbUrl(row.poster||row.poster_path||row.img||
            row.image||row.cover||row.thumb||row.poster_url||old.artwork),
          aliases:aliases,primaryFamily:primaryFamily
        };
      });
      return arrived;
    }
    var requestRevision=0, activeContentUrl='', seasonButton=null, lastSeasonTap=0;
    var automaticVoiceVisited=Object.create(null);
    var requestedPlayer=''; // one-shot context menu runas override
    // Playback version/voice selection lives only as long as this screen.
    var sessionChoices=Object.create(null);
    var filter_translate = {
      season: Lampa.Lang.translate('torrent_serial_season'),
      voice: Lampa.Lang.translate('torrent_parser_voice'),
      source: Lampa.Lang.translate('settings_rest_source')
    };
    var filter_find = {
      season: [],
      voice: []
    };
	
    // The component reuses the catalog requested on opening.
	
    function eligibleProvider(row){
      if(!row||typeof row!=='object')return false;
      var url=String(row.url||'').trim();
      if(url&&!/^(?:https?:\/\/|\/(?!\/))/i.test(url))return false;
      // Manual expansion sees every source supplied by Skaz, irrespective
      // of auto allowlist and per-family enable flags.
      if(ownerManualMode())return !!url&&!!balanserName(row)&&
          row.show!==false&&row.show!=='false'&&row.show!==0&&
          row.show!=='0'&&
          filmSettingAllowed('source_'+filmSourceFamily(row))&&
          !forbiddenVoice(row.name||'')&&csoSafeAutoTarget(url);
      if(isEpisodeMedia(object.movie))return seriesProviderAllowed(row);
      // Provider catalog rows are not playable movie rows. Validate title
      // and runtime only after entering their movie menu.
      return allowedSeriesProvider(row);
    }
    // Pure helpers also serve the series/film wrapper and tests.
    window.__capsuleFilmHelpers={
      isSeries:isEpisodeMedia,sourceScore:filmSourceScore,
      allow:filmItemAllowed,eligible:eligibleProvider
    };
    // Never invent URLs: extra sources only appear when Skaz returns them.
    // Source rows appear only when returned by Skaz. A missing entry is
    // missing catalogue data, not evidence that the service is unavailable.
	
	function clarificationSearchAdd(value){
		var id = Lampa.Utils.hash(object.movie.number_of_seasons ? object.movie.original_name : object.movie.original_title);
		var all = readClarificationStore();
		
		all[id] = value;
		
		Lampa.Storage.set('clarification_search',all);
	}
	
	function clarificationSearchDelete(){
		var id = Lampa.Utils.hash(object.movie.number_of_seasons ? object.movie.original_name : object.movie.original_title);
		var all = readClarificationStore();
		
		delete all[id];
		
		Lampa.Storage.set('clarification_search',all);
	}
	
    this.initialize = function() {
      var _this = this;
      this.loading(true);
      filter.onSearch = function(value) {
		  
		clarificationSearchAdd(value);
		
        Lampa.Activity.replace({
          search: value,
          clarification: true,
          similar: true
        });
      };
      filter.onBack = function() {
        _this.start();
      };
      filter.render().find('.selector').on('hover:enter', function() {
        clearInterval(balanser_timer);
      });
      filter.render().find('.filter--search').appendTo(filter.render().find('.torrent-filter'));
      filter.onSelect = function(type, a, b) {
        if (type == 'filter') {
          if (a.reset) {
			  clarificationSearchDelete();
			  
            _this.replaceChoice({
              season: 0,
              voice: 0,
              voice_url: '',
              voice_name: ''
            });
            setTimeout(function() {
              Lampa.Select.close();
              Lampa.Activity.replace({
				  clarification: 0,
				  similar: 0
			  });
            }, 10);
          } else {
            var entries=a&&filter_find[a.stype], selectedItem=entries&&b&&entries[b.index];
            if(!selectedItem||!selectedItem.url)return;
            _this.__csoRecoveryEpoch=(Number(_this.__csoRecoveryEpoch)||0)+1;
            var url=selectedItem.url;
            var choice = _this.getChoice();
            if (a.stype == 'voice') {
              // From here onward this is an explicit USER selection, not
              // an automatically pinned native voice route.
              _this.__csoAutoNativeVoice=null;
              choice.voice_name = filter_find.voice[b.index].title;
              choice.voice_url = url;
              choice.voice_manual = true;
            }
            choice[a.stype] = b.index;
            _this.saveChoice(choice);
            _this.reset();
            _this.request(url);
            setTimeout(Lampa.Select.close, 10);
          }
        } else if (type == 'sort') {
          Lampa.Select.close();
          // changeBalanser validates and applies the source without
          // recreating the component or losing the selected item.
          _this.changeBalanser(a.source);
        }
      };
      if (filter.addButtonBack) filter.addButtonBack();
      filter.render().find('.lampac-balanser-loader').remove();
      filter.render().find('.filter--sort span').first().text('Источник');
      // Lampa's hover:long is fired by holding OK/Enter on Android TV.
      function describeSource(key){
        var row=sources[key]||{name:key};
        if(Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show(sourceExplanation({balanser:key,name:row.name}));
      }
      filter.render().find('.filter--sort').on('hover:long contextmenu',function(e){
        if(e&&e.preventDefault)e.preventDefault();
        describeSource(balanser);
      });
      if(typeof document!=='undefined'){
        // Dropdown rows are rendered outside this component by Lampa.Select.
        // Observe ONLY long presses and only when this source screen is active.
        $(document).on('hover:long.csoSources',[
            '.selectbox__item','.selectbox-item','.selectbox .selector',
            '.select__item'].join(','),function(event){
          try{
            if(!Lampa.Activity||Lampa.Activity.active().activity!==_this.activity)
              return;
            var title=String($(this).text()||'').toLowerCase();
            var keys=Object.keys(sources).sort(function(a,b){
              return sources[b].name.length-sources[a].name.length;
            });
            var match=keys.find(function(key){
              return title.indexOf(String(sources[key].name).toLowerCase())===0;
            });
            if(!match)return;
            if(event&&event.stopImmediatePropagation)event.stopImmediatePropagation();
            if(event&&event.preventDefault)event.preventDefault();
            describeSource(match);
          }catch(ignored){}
        });
      }
      filter.render().find('.filter--filter span').first().text('Озвучка');
      scroll.body().addClass('torrent-list');
      if(!nativeSurface)files.appendFiles(scroll.render());
      // Standalone compact episodes header, not a masked extended toolbar.
      seasonButton=$('<div class="simple-button simple-button--filter selector capsule-season-button hide"><span>Сезон</span><div></div></div>');
      if(this.__csoSimpleSeries){
        var compactHead=$('<div class="cso-simple-head"></div>');
        compactHead.append(seasonButton);
        if(object.cso_download_mode){
          dlHeader=$('<div class="cso-dl-controls"></div>');
          function toolbarButton(label,fn){
            var btn=$('<div class="simple-button simple-button--filter selector cso-dl-toolbar-button" role="button"><span></span><div></div></div>');
            btn.find('span').text(label);
            btn.on('hover:enter',fn).on('hover:focus',function(){last=btn[0];lastFocusZone='download';lastFocusedEpisode='';});
            return btn;
          }
          dlSubmit=toolbarButton('Скачать',function(){dlStart(_this);}).addClass('cso-dl-submit');
          dlDelete=toolbarButton('Удалить',function(){if(!dlBatch)csoDownloads.manage(object.movie);}).addClass('cso-dl-delete');
          dlHeader.append(dlSubmit,dlDelete);compactHead.append(dlHeader);
        }
        if(!nativeSurface)files.appendHead(compactHead);
      }else{
        filter.render().find('.filter--filter').first().before(seasonButton);
        if(!nativeSurface)files.appendHead(filter.render());
      }
      function seasonPress(){
        var now=Date.now();
        if(now-lastSeasonTap<550||(object.cso_download_mode&&now-dlSeasonLongAt<650))return;
        lastSeasonTap=now;
        if(!dlBatch)_this.showSeasonPicker();
      }
      seasonButton.on('hover:enter',seasonPress).on('click',seasonPress)
        .on('hover:long',function(){
          if(!object.cso_download_mode||dlBatch)return;
          var now=Date.now();if(now-dlSeasonLongAt<650)return;
          dlSeasonLongAt=now;dlToggleSeasonNumber(Number(seasonButton.attr('data-cso-download-season'))||_this.activeSeriesSeasonNumber());
        })
        .on('hover:focus',function(){
          last=seasonButton[0];lastFocusZone='season';lastFocusedEpisode='';
        });
      scroll.minus(files.render().find('.explorer__files-head'));
      mountCatalogLoading(0,'Подготавливаем поиск');
      Lampa.Controller.enable('content');
      this.loading(false);
	  if(object.balanser){
        if(!this.__csoManualView&&!(isEpisodeMedia(object.movie)?
            seriesProviderAllowed({balanser:object.balanser}):
            allowedSeriesProvider({balanser:object.balanser}))){
          _this.noConnectToServer(new Error('Источник недоступен'));
          return;
        }
		  files.render().find('.filter--search').remove();
		  sources = {};
		  sources[object.balanser] = {name: object.balanser};
		  balanser = object.balanser;
		  filter_sources = [];
		  
		  return network["native"](account(object.url.replace('rjson=','nojson=')), this.parse.bind(this), function(){
			  files.render().find('.torrent-filter').remove();
			  _this.empty();
		  }, false, {
            dataType: 'text',
			headers: skazAuthHeaders(object.url)
		  });
	  } 
      // Identify which startup stage still costs time on a real TV. The
      // diagnostic contains only elapsed times, never titles or URLs.
      var csoStarted=Date.now(),csoIdsReady=0,csoCatalogReady=0;
      this.__csoSearchStartedAt=csoStarted;
      // External IDs and the server catalog can be requested together.
      // Only repeat the source lookup if an ID arrived after a failed lookup.
      reportCatalogStep(1,'Получаем каталог источников');
      this.prepareSourcesFast(function(){csoIdsReady=Date.now();}).then(function(){
        csoCatalogReady=Date.now();
        var report=window.__capsuleSeriesLastScan;
        if(report){
          report.idLookupMs=csoIdsReady-csoStarted;
          report.catalogAndComparisonMs=csoCatalogReady-csoStarted;
          report.serverParallel=true;
          report.readyMs=csoCatalogReady-csoStarted;
        }
        reportCatalogStep(3,'Готовим список серий');
        _this.search();
      })["catch"](function(error){
        _this.noConnectToServer(error);
      });
    };
    this.rch = function(json, noreset) {
      this.noConnectToServer(new Error('Skaz: источник требует неподдерживаемый RCH'));
    };
    this.externalids = function(){
      return new Promise(function(resolve){
        reuseExternalIds(object.movie);
        if(object.movie.imdb_id||object.movie.kinopoisk_id)
          return resolve();
        var query=[
          'id='+encodeURIComponent(object.movie.id),
          'serial='+(isEpisodeMedia(object.movie)?1:0)
        ];
        if(object.movie.imdb_id)query.push(
          'imdb_id='+encodeURIComponent(object.movie.imdb_id));
        if(object.movie.kinopoisk_id)query.push(
          'kinopoisk_id='+encodeURIComponent(object.movie.kinopoisk_id));
        var req=new Network(),finished=false;
        var timer=setTimeout(function(){finish();},950);
        function finish(json){
          if(finished)return;
          finished=true;clearTimeout(timer);
          try{req.clear();}catch(ignore){}
          if(json&&typeof json==='object'){
            ['imdb_id','kinopoisk_id','tmdb_id'].forEach(function(key){
              if(json[key]&&!object.movie[key])object.movie[key]=json[key];
            });
          }
          rememberExternalIds(object.movie);
          resolve();
        }
        try{
          if(req.timeout)req.timeout(850);
          req.silent(account(Defined.localhost+'externalids?'+query.join('&')),
            finish,function(){finish();},false,{
              headers:skazAuthHeaders(Defined.localhost)});
        }catch(error){finish();}
      });
    };
    // Start the server request while optional ID enrichment is still
    // running. Shared by initial entry and user-initiated retry.
    this.prepareSourcesFast = function(onIds){
      var owner=this;
      var ids=this.externalids().then(function(){
        if(typeof onIds==='function')onIds();
      });
      // externalids() synchronously reuses saved IDs before the first
      // server request; only IDs discovered LATER justify a network retry.
      var before=String(object.movie.imdb_id||'')+'|'+
        String(object.movie.kinopoisk_id||'');
      var catalog=this.createSource().catch(function(error){
        return ids.then(function(){
          var after=String(object.movie.imdb_id||'')+'|'+
            String(object.movie.kinopoisk_id||'');
          if(after===before||owner.__csoDead)throw error;
          return owner.createSource();
        });
      });
      return Promise.all([ids,catalog]);
    };
    // One source of truth: swap the selected URL and refresh the existing
    // screen. Activity.replace() destroyed the selected state and fell back
    // to the first balancer before each new playback request.
    this.changeBalanser = function(name) {
      this.__csoRecoveryEpoch=(Number(this.__csoRecoveryEpoch)||0)+1; // invalidate pending scan
      var next=sources[name];
      if(!filmSourceEnabled({balanser:name,name:next&&next.name})){
        if(Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show('Балансер отключён: '+name);
        return false;
      }
      // An explicit user selection may try a source with a previously
      // negative availability flag, provided Skaz gave a usable URL.
      // Only automation is bound to show:true.
      if(!next||!filmValidUrl(next.url,true)){
        if(Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show('Источник сейчас недоступен: '+(next?next.name:name));
        // Filter.show marks the clicked item selected *before* onSelect.
        // Roll back its tentative selection to the actual active source.
        if(balanser&&sources[balanser])
          this.filter({source:filter_sources},this.getChoice());
        return false;
      }
      if(name===balanser){
        this.filter({source:filter_sources},this.getChoice());
        return true;
      }
      // Explicit provider selection disables automatic cross-source filling
      // and must discard any native voice lock from the old source.
      this.__csoManualSource=true;
      this.__csoAutoNativeVoice=null;
      this.__csoActiveVariant='';
      balanser=name;
      source=next.url;
      Lampa.Storage.set('amedia_auto_active_balanser',name);
      // Invalidate in-flight callbacks and redraw only this source screen.
      ++requestRevision;
      requestPathCounts=Object.create(null);
      automaticVoiceVisited=Object.create(null);
      filter_find={season:[],voice:[]};
      this.replaceChoice({voice:0,voice_url:'',voice_name:'',voice_manual:false});
      this.reset();
      this.updateSeasonButton();
      this.search();
      return true;
    };
        this.requestParams = function(url) {
      var query = [];
      var card_source = object.movie.source || 'tmdb'; //Lampa.Storage.field('source')
      query.push('id=' + encodeURIComponent(object.movie.id));
      if (object.movie.imdb_id) query.push('imdb_id=' + (object.movie.imdb_id || ''));
      if (object.movie.kinopoisk_id) query.push('kinopoisk_id=' + (object.movie.kinopoisk_id || ''));
	  if (object.movie.tmdb_id) query.push('tmdb_id=' + (object.movie.tmdb_id || ''));
      query.push('title=' + encodeURIComponent(object.clarification ? object.search : object.movie.title || object.movie.name));
      query.push('original_title=' + encodeURIComponent(object.movie.original_title || object.movie.original_name));
      query.push('serial=' + (isEpisodeMedia(object.movie) ? 1 : 0));
      query.push('original_language=' + (object.movie.original_language || ''));
      query.push('year=' + ((object.movie.release_date || object.movie.first_air_date || '0000') + '').slice(0, 4));
      query.push('source=' + card_source);
      query.push('clarification=' + (object.clarification ? 1 : 0));
      query.push('similar=' + (object.similar ? true : false));
      query.push('rchtype=');
      if (skazApproval.email) query.push('cub_id=' + Lampa.Utils.hash(skazApproval.email));
      return url + (url.indexOf('?') >= 0 ? '&' : '?') + query.join('&');
    };
    // Two-stage series selector: fetch eligible provider roots concurrently,
    // then verify named voice menus through a continuously filled pipeline.
    // Only a proven complete studio can stop this work early. Transport
    // concurrency and a high emergency ceiling protect TV devices; no short
    // global timer discards unresolved studios or their early seasons.
    // Smart Merge verifies season indices, not whole episode streams.
    this.compareSeriesSources = function(ready,callback){
      var owner=this,order=seriesCatalogOrder(),
          all=(ready||[]).filter(function(key){
            return sources[key]&&order.indexOf(key)>=0&&seriesSourceEnabled(key)&&filmValidUrl(sources[key].url,true);
          }).sort(function(a,b){return order.indexOf(a)-order.indexOf(b);}),
          primary=all.slice(),
          scores=Object.create(null),catalog=Object.create(null),
          variants=[],queue=[],seen=Object.create(null),requests=[],
           inFlightMenus=Object.create(null),failedVoiceMenus=[],
           retriedVoiceMenus=Object.create(null),observedLatest=0,
          voiceCursor=Object.create(null),scheduledVoices=Object.create(null),
          rootSettled=Object.create(null),rootPending=Object.create(null),nativeRootSeasons=Object.create(null),
          nativeRootRoutes=Object.create(null),
          gatewayPending=Object.create(null),qualityPending=Object.create(null),
          voiceSettled=Object.create(null),parsedMenus=[],
          active=0,total=0,stage=0,closed=false,launching=false,
          start=Date.now(),limit=512,
          rateStart=Date.now(),rateCount=0,rateTimer=null,
          // Only the actual media card describes its expected season count.
          // A provider's approximate seasonCount can make a complete studio
          // look incomplete and force a slow crawl through every voice.
          expected=Math.min(80,Math.max(0,
            Number(object.movie.number_of_seasons)||0,
            Number(object.movie.seasons&&object.movie.seasons.length)||0));
      owner.__csoBestSeriesVoice=Object.create(null);
      owner.__csoSeriesVoiceCatalog=catalog;
      owner.__csoSeriesSourceScores=scores;
      owner.__csoGapPlan=null;
      owner.__csoNativeFilmixRoutes=Object.create(null);
      owner.__csoNativeSeriesRoutes=Object.create(null);
      owner.__csoNativeSeasonSource='';
      var diag={strategy:'verified-index-0289',compared:primary.slice(),
        requests:0,voicesFound:0,verifiedVariants:0,timeout:false,
        seasonVoiceProbes:0,menuTimings:[],
        analysisMs:0,serverWaitTotalMs:0,
        duplicateMenus:0,voiceMenuMismatch:0,sharedSeasonLinks:0,
        earlyStop:'',verifiedUnion:false,criticalOutstanding:0,
        usedReserve:false,elapsed:0,exhaustive:false,failedMenus:0,
        budgetReached:false,coverageCompleteEarly:false,cacheHits:0,
        voicesAttempted:0,voicesTotal:0,partial:false,
         coalescedMenus:0,peakActive:0,retriedMenus:0,
         filmixQualityFound:0,filmixQualityChecked:0,filmixQualityFailed:0,
         filmixRootsAdvertised:0,filmixRootsChecked:0,filmixRootsParsed:0,
         filmixSeasonStudioProbes:0,filmixNewVoicesInSeason:0,
         nativeSeasonCoverage:Object.create(null),nativeCoverageChosen:'',
         nativeSeasonsMixed:0,verifiedSeasonsRetained:0,
          menuShapes:Object.create(null),badMenuBySource:Object.create(null)};
      window.__capsuleSeriesLastScan=diag;
      all.forEach(function(key){
        diag.menuShapes[key]={opened:0,withSeasons:0,noSeasons:0,
          episodeRows:0,seasonGateways:0,
          singleLinks:0,nestedFollowed:0,flatEpisodeSeasons:0};
        catalog[key]=[];
        var i=order.indexOf(key);
        scores[key]=Math.max(0,100-i*8)+(sources[key].show?10:0);
      });
      if(!primary.length||owner.__csoManualView||
          !automaticSelectionEnabled()||object.lampac_custom_select)
        return callback(null);
      function safeMenu(url){
        var value=filmSkazUrl(url);
        return skazCredentialTarget(value)&&
          value.length<4096;
      }
      function seasonNumber(row){
        var label=String(row&&row.text||'').trim(),
            match=label.match(/(?:сезон|season|сез\.)\s*[:№#.\- ]*(\d{1,2})/i)||
              label.match(/^(\d{1,2})\s*(?:-?й\s*)?(?:сезон|season)/i),
            n=Number(row&&(row.season_number||row.season||row.s)||
              (match&&match[1])||0);
        // Filmix/Alloha season links may be labelled "01"/"02".
        // Only interpret numeric labels as seasons if the actual URL
        // independently declares the SAME season. Never infer from a
        // video/episode button or arbitrary number in the menu.
        if(!n&&row&&row.method==='link'&&
            /^(?:[sс]\s*)?0?\d{1,2}$/i.test(label)){
          var labelSeason=Number(label.replace(/^[sс]\s*/i,'')),
              urlSeason=String(row.url||'')
                .match(/[?&](?:s|season|season_number)=(\d{1,2})(?=[&#]|$)/i);
          if(urlSeason&&Number(urlSeason[1])===labelSeason)n=labelSeason;
        }
        return n>0&&n<=80?n:0;
      }
      function voiceKey(value){
        return String(value||'').toLowerCase().replace(/ё/g,'е')
          .replace(/[×х]/g,'x').replace(/[^a-zа-я0-9]+/g,' ').trim();
      }
      // Filmix can group the studio menus by quality, in either order.
      function csoSeriesQualityFolder(row){
        if(!row||row.method!=='link'||!safeMenu(row.url))return false;
        var name=String(row.text||'').trim();
        return /^(?:(?:качество|quality)\s*[:.-]?\s*)?(?:4[kк]|uhd|ultra\s*hd|2160\s*[pр]?|1080\s*[pр]?|fhd|full\s*hd|720\s*[pр]?|hd)(?:\s*(?:hdr\d*\+?|dolby\s*vision|dv|hevc|h265|x265|av1))*$/i.test(name);
      }
      function csoSeriesGateway(row){
        return !!(row&&row.method==='link'&&safeMenu(row.url)&&
          /^(?:озвучки|озвучка|переводы|перевод|версии|версия|выбор озвучки|качество|quality)$/i
            .test(String(row.text||'').trim()));
      }
      function csoSeriesSeasonGateway(row){
        return !!(row&&row.method==='link'&&safeMenu(row.url)&&
          /^(?:(?:все|выбор|список|каталог)\s+)?(?:сезоны|seasons)(?:\s*\(\d+\))?$|^выбрать\s+сезон$/i
            .test(String(row.text||'').trim()));
      }
      function knownVoice(row){
        var title=String(row&&row.voice_name||row&&row.text||'').trim();
        // Unknown studio names are still translations. Never drop them
        // just because they are absent from the preferred-dub dictionary.
        return !!(title&&title.length<=160&&!seasonNumber(row)&&
          row.method!=='play'&&row.method!=='call'&&
          !csoSeriesSeasonGateway(row)&&
          !csoSeriesQualityFolder(row)&&!csoSeriesGateway(row)&&
          !/^(?:озвучки|озвучка|переводы|перевод|версии|версия|выбор(?: озвучки)?|качество|quality|play|смотреть|видео)$/i.test(title)&&
          !filmVoiceBlocked(title)&&filmLanguagePriority(row,title)>=0);
      }
      function remember(key,row,root,qualityHint){
        if(!row||!safeMenu(row.url)||!knownVoice(row))return;
        var title=String(row.voice_name||row.text).trim(),
            target=filmSkazUrl(row.url),list=catalog[key];
        var previous=list.find(function(v){return v.url===target;});
        if(previous){
          if(qualityHint&&filmQualityHeight(qualityHint)>
              (previous.qualityHint?filmQualityHeight(previous.qualityHint):0))
            previous.qualityHint=qualityHint;
          return;
        }
        // Use a server-provided season-count hint when available; do not
        // claim it is verified until opening the actual voice menu.
        var hint=Math.max(0,Math.min(80,Number(row.season_count||
          row.seasons_count||row.total_seasons)||0));
        list.push({title:title,url:target,key:voiceKey(title),
          root:root,seasonHint:hint,qualityHint:qualityHint||''});
      }
      function roots(keys){
        // Filmix's advertised aliases can contain different dubbing
        // catalogues. A working primary root must not hide RHS/4K variants.
        // Keep this bounded to five trusted URLs and the shared rate limiter.
        keys.forEach(function(key){
          var candidates=[sources[key].url].concat(
            (sources[key].aliases||[]).map(function(v){return v&&v.url;})),
              urls=[],maxRoots=key==='filmix'?5:2;
          candidates.forEach(function(url){
            url=filmSkazUrl(url);
            if(safeMenu(url)&&urls.indexOf(url)<0&&urls.length<maxRoots)
              urls.push(url);
          });
          rootSettled[key]=!urls.length;
          if(key==='filmix'){
            diag.filmixRootsAdvertised=urls.length;
            urls.forEach(function(url){
              enqueue({key:key,url:url,root:url,reserve:'',
                depth:0,voice:'',route:[]});
            });
          }else if(urls.length)
            enqueue({key:key,url:urls[0],root:urls[0],
              reserve:urls[1]||'',depth:0,voice:'',route:[]});
        });
      }
      function enqueue(task){
        var key=task.key+'|'+filmSkazUrl(task.url);
        if(closed||!safeMenu(task.url))return;
        if(total+queue.length>=limit){
          diag.budgetReached=true;diag.partial=true;return;
        }
        if(task.retry){
          if(retriedVoiceMenus[key])return;
          retriedVoiceMenus[key]=true;diag.retriedMenus++;
        }else{
          if(seen[key])return;
          seen[key]=true;
        }
        queue.push(task);
        if(task.depth===0){
          rootPending[task.key]=(rootPending[task.key]||0)+1;
          rootSettled[task.key]=false;
          if(task.key==='filmix')diag.filmixRootsChecked++;
        }
        if(task.depth===1||task.probeSeason||task.seasonGateway||
           task.navWrapper)
          gatewayPending[task.key]=(gatewayPending[task.key]||0)+1;
        if(task.depth===3&&task.qualityLabel)
          qualityPending[task.key]=(qualityPending[task.key]||0)+1;
      }
      function settleRoot(task){
        if(task.depth!==0)return;
        rootPending[task.key]=Math.max(0,(rootPending[task.key]||0)-1);
        rootSettled[task.key]=rootPending[task.key]===0;
      }
      function menuCacheKey(url){return scopedSeriesMenuKey(url);}
      function record(task,html){
        var beforeSeasonVoices=task.probeSeason&&task.key==='filmix'?
          (catalog.filmix||[]).length:0;
        // Repeated identical HTML is extremely common in generic voice
        // menus. Compare exact bodies, not lossy hashes.
        var data=null;
        for(var i=0;i<parsedMenus.length;i++){
          if(parsedMenus[i].html===html&&
             parsedMenus[i].origin===String(task.url).split('/').slice(0,3).join('/')){
            data=parsedMenus[i].data;diag.duplicateMenus++;break;
          }
        }
        if(!data){
          var parseStarted=Date.now();
          data=owner.parseProviderRows(html,task.url);
          diag.analysisMs+=Math.max(0,Date.now()-parseStarted);
          // Avoid retaining several megabytes of provider HTML on TV.
          if(html.length<=750000){
            parsedMenus.push({html:html,data:data,
              origin:String(task.url).split('/').slice(0,3).join('/')});
            if(parsedMenus.length>8)parsedMenus.shift();
          }
        }
        if(!data)return;
        if(task.depth===0&&task.key==='filmix')diag.filmixRootsParsed++;
        if(typeof rememberBalancerEpisodeArt==='function')
          rememberBalancerEpisodeArt(data.items||[],task.url,task.key,0);
        var rows=(data.items||[]).concat(data.buttons||[]),
            seasons=Object.create(null),
            // The original Lampac UI follows a single unresolved link.
            // Filmix/Alloha often put an arbitrary unnamed wrapper between
            // the chosen voice and the real season menu. Never mistake it
            // for a new studio or guess a season without evidence.
            lone=(data.items||[]).length===1?data.items[0]:null,
            studioWrapper=task.depth>=2&&task.voice&&
              (task.key==='filmix'||task.key==='alloha')&&lone&&
              lone.method==='link'&&!lone.similar&&
              !Number(lone.episode||lone.episode_number)&&
              safeMenu(lone.url)&&!seasonNumber(lone)&&
              !csoSeriesQualityFolder(lone)&&!csoSeriesGateway(lone)&&
              (typeof csoSeriesSeasonGateway!=='function'||
               !csoSeriesSeasonGateway(lone))?lone:null;
        rows.forEach(function(row){
          var n=seasonNumber(row);
          if(n&&row.method==='link'&&safeMenu(row.url)){
            // Metadata is a provider claim, NOT verified video resolution.
            var advertised=typeof filmDeclaredQuality==='function'?
                  filmDeclaredQuality(row):null,
                // Signed qualitys arrays must be normalized before a
                // map-only quality parser can read the resolution options.
                normalized=typeof filmStreamQuality==='function'?
                  filmStreamQuality(row,null):null,
                options=typeof filmQualityOptions==='function'?
                  filmQualityOptions(normalized||row.quality||row.qualitys):[],
                explicit=Math.max(Number(advertised&&advertised.height)||0,
                  options.length?Number(options[0].height)||0:0),
                declared=explicit||(task.qualityLabel?
                  filmQualityHeight(task.qualityLabel):0);
            seasons[n]={number:n,url:filmSkazUrl(row.url),
              declaredHeight:declared>0&&declared<=4320?declared:0};
          }
          if(row!==studioWrapper&&((data.buttons||[]).indexOf(row)>=0||
             row.method==='link'&&!n))
            remember(task.key,row,task.root,task.qualityLabel);
        });
        if(task.depth===0){
          // Enter explicit voice and Filmix quality-first menus BEFORE
          // letting a complete 720p studio terminate discovery.
          var gateways=rows.filter(function(row){
            return csoSeriesGateway(row)||
              task.key==='filmix'&&csoSeriesQualityFolder(row);
          }).sort(function(a,b){
            return Number(csoSeriesGateway(b))-Number(csoSeriesGateway(a))||
              filmQualityHeight(b.text)-filmQualityHeight(a.text);
          }).slice(0,task.key==='filmix'?3:1);
          gateways.forEach(function(row){
            var quality=csoSeriesQualityFolder(row);
            if(quality)diag.filmixQualityFound++;
            enqueue({key:task.key,url:row.url,root:task.root,
              depth:1,voice:'',route:[],
              qualityLabel:quality?String(row.text||''):''});
          });
        }
        if(task.key==='filmix'&&task.depth===2&&task.voice){
          // Also support voice-first menus: RHS -> 4K -> seasons.
          // Keep studio provenance and provider-local season URLs intact.
          rows.filter(csoSeriesQualityFolder).sort(function(a,b){
            return filmQualityHeight(b.text)-filmQualityHeight(a.text);
          }).slice(0,2).forEach(function(row){
            diag.filmixQualityFound++;
            enqueue({key:task.key,url:row.url,root:task.root,
              depth:3,voice:task.voice,
              qualityLabel:String(row.text||''),
              route:task.route.concat({url:row.url})});
          });
        }
        if(task.key==='filmix'&&task.qualityLabel&&task.depth>=2)
          diag.filmixQualityChecked++;
        // Some provider menus jump directly to playable episodes. When
        // the episode rows all explicitly identify ONE season, the studio
        // menu itself is the navigable season URL. Never make up 4K, studio
        // names, or a missing second season.
        if(!Object.keys(seasons).length&&task.depth>=2&&task.voice&&
            (task.key==='filmix'||task.key==='alloha')&&
            safeMenu(task.url)){
          var playable=(data.items||[]).filter(function(row){
            return !!row&&(row.method==='play'||row.method==='call');
          });
          var identified=playable.filter(function(row){
            var season=Number(row.season_number||row.season),
                episode=Number(row.episode_number||row.episode);
            return Number.isInteger(season)&&season>=1&&season<=80&&
              Number.isInteger(episode)&&episode>=1;
          });
          if(playable.length&&identified.length===playable.length){
            var uniqueSeasons=Object.create(null);
            identified.forEach(function(row){
              uniqueSeasons[Number(row.season_number||row.season)]=true;
            });
            var numbers=Object.keys(uniqueSeasons);
            if(numbers.length===1){
              var seasonNumberFlat=Number(numbers[0]);
              seasons[seasonNumberFlat]={number:seasonNumberFlat,
                url:filmSkazUrl(task.url),declaredHeight:filmQualityHeight(task.qualityLabel||'')};
              if(diag.menuShapes&&diag.menuShapes[task.key])
                diag.menuShapes[task.key].flatEpisodeSeasons++;
            }
          }
        }
        var nums=Object.keys(seasons).map(Number).sort(function(a,b){return a-b;});
        // Root links to S1..Sn are independent evidence for NATIVE
        // availability, not evidence of any particular dubbing studio.
        if(task.depth===0&&nums.length&&
           typeof nativeRootSeasons==='object'&&nativeRootSeasons){
          var nativeRows=nativeRootSeasons[task.key]||Object.create(null),
              nativeRoutes=nativeRootRoutes[task.key]||Object.create(null);
          nums.forEach(function(n){
            if(safeMenu(seasons[n].url)){
              nativeRows[n]=true;
              nativeRoutes[n]=seasons[n].url;
            }
          });
          nativeRootSeasons[task.key]=nativeRows;
          nativeRootRoutes[task.key]=nativeRoutes;
        }
        if(task.depth>=2&&task.voice&&diag.menuShapes&&diag.menuShapes[task.key]){
          var shape=diag.menuShapes[task.key];
          shape.opened++;
          if(nums.length)shape.withSeasons++;
          else shape.noSeasons++;
          shape.episodeRows+=rows.filter(function(row){
            return !!row&&(row.method==='play'||row.method==='call');
          }).length;
          if(studioWrapper)shape.singleLinks++;
        }
        if(nums.length)observedLatest=Math.max(observedLatest,nums[nums.length-1]);
        // Even an unverified dubbing branch can be an IMAGE source.
        // Remember per-season menus without treating their URLs as
        // playable or attributing any studio to their audio.
        if(typeof rememberBalancerArtRoute==='function')
          nums.forEach(function(n){
            rememberBalancerArtRoute(n,task.key,seasons[n].url);
          });
        if(task.depth===0&&nums.length&&
           (task.key==='filmix'||!catalog[task.key].length)){
          // Some servers expose a bare season list at the provider root
          // and the real studio selector only INSIDE season 1. A root-only
          // scan finds 0 voices and can launch the wrong default stream.
          // Probe one season per provider, then inspect its actual studio
          // buttons; do not crawl all episodes or all seasons.
          var first=seasons[1]||seasons[nums[0]];
          if(first&&safeMenu(first.url)){
            diag.seasonVoiceProbes++;
            if(task.key==='filmix')diag.filmixSeasonStudioProbes++;
            enqueue({key:task.key,url:first.url,root:task.root,
              reserve:'',depth:3,voice:'',route:[],probeSeason:true});
          }
        }
        if(task.probeSeason&&task.key==='filmix')
          diag.filmixNewVoicesInSeason+=Math.max(0,
            (catalog.filmix||[]).length-beforeSeasonVoices);
        if(!nums.length){
          // A bounded one-link transition matches the upstream Lampa UI
          // without following arbitrary multi-link menus or escaping the
          // trusted Skaz host. Two hops are enough for nested adapters.
          if(studioWrapper&&task.depth<5&&(task.wrapperHops||0)<2){
            if(diag.menuShapes&&diag.menuShapes[task.key])
              diag.menuShapes[task.key].nestedFollowed++;
            enqueue({key:task.key,url:studioWrapper.url,root:task.root,
              depth:task.depth+1,voice:task.voice,navWrapper:true,
              wrapperHops:(task.wrapperHops||0)+1,
              qualityLabel:task.qualityLabel||'',
              route:task.route.concat({url:studioWrapper.url})});
          }
          // Some Filmix/Alloha studio menus contain only "Сезоны" links:
          // studio -> seasons folder -> numeric season links. Preserve
          // the verified studio through this bounded extra navigation.
          if(task.depth===2&&task.voice&&
             typeof csoSeriesSeasonGateway==='function'&&
             (task.key==='filmix'||task.key==='alloha')){
            rows.filter(csoSeriesSeasonGateway).slice(0,2).forEach(function(row){
              if(diag.menuShapes&&diag.menuShapes[task.key])
                diag.menuShapes[task.key].seasonGateways++;
              enqueue({key:task.key,url:row.url,root:task.root,depth:3,
                voice:task.voice,route:task.route.concat({url:row.url}),
                qualityLabel:task.qualityLabel||'',seasonGateway:true});
            });
          }
          if(task.depth<=1&&(catalog[task.key]||[]).length)
            voiceTasks([task.key],2);
          return;
        }
        var activeVoice=(data.buttons||[]).filter(function(b){
          return b&&b.active&&knownVoice(b);
        }).map(function(b){return String(b.voice_name||b.text);})[0]||'';
        // A voice menu can silently resolve to the default Rezka branch.
        // An explicit active mismatch is evidence it isn't the chosen dub.
        if(task.depth>=2&&task.voice&&activeVoice&&
           !csoSeriesVoiceCompatible(task.voice,activeVoice)){
          diag.voiceMenuMismatch++;return;
        }
        var voice=task.voice||activeVoice,
            voiceId='';
        if(task.key==='rezka'||task.key==='hdrezka'){
          voiceId=csoRezkaTranslationId(task.url)||
            (task.depth===0?csoRezkaTranslationId(seasons[nums[0]].url):'');
          // Root/season menus can silently switch the selected translator.
          // Never assign verified provenance when the numeric t disagrees.
          if(!voiceId||nums.some(function(n){
            return csoRezkaTranslationId(seasons[n].url)!==voiceId;
          })){
            diag.voiceMenuMismatch++;return;
          }
        }
        variants.push({source:task.key,voice:voice,voiceId:voiceId,
          route:task.route.slice(),
          // Rezka generic dubbing is valid only with an explicit numeric
          // translator bound to EVERY season URL. Never trust a root badge.
          verifiedVoiceRoute:task.depth>=2&&!!task.voice&&
            ((task.key!=='rezka'&&task.key!=='hdrezka')||!!voiceId),
          root:task.root,seasons:seasons,nums:nums});
        // Verify priority voice menus while remaining provider roots resolve.
        // This overlaps network waits without reducing the examined catalog.
        if(task.depth<=1&&(catalog[task.key]||[]).length)
          voiceTasks([task.key],2);
      }
      function plan(){
        var best=null,claims=Object.create(null),collisions=Object.create(null);
        function untrustedGeneric(v){
          return csoRezkaGenericDub(v.source,v.voice)&&!v.voiceId;
        }
        // The SAME season URL for two studios cannot prove which track
        // plays. Exclude those seasons from the verified index.
        variants.forEach(function(v){
          if(!v.voice)return;
          v.nums.forEach(function(n){
            var key=v.source+'|'+n+'|'+v.seasons[n].url,
                voice=voiceKey(v.voice);
            if(claims[key]&&claims[key]!==voice)collisions[key]=true;
            else claims[key]=voice;
          });
        });
        variants.forEach(function(v){
          v.nums=v.nums.filter(function(n){
            var key=v.source+'|'+n+'|'+v.seasons[n].url;
            if(!collisions[key])return true;
            diag.sharedSeasonLinks++;
            delete v.seasons[n];return false;
          });
        });
        // Combine verified SAME-studio season coverage across sources.
        // One studio spanning two providers outranks a different
        // studio with fewer total seasons, while URLs stay provider-local.
        var studioGroups=Object.create(null);
        variants.forEach(function(v){
          if(!v.nums.length||!v.voice||!v.verifiedVoiceRoute||
              untrustedGeneric(v))return;
          var identity=voiceKey(v.voice),group=studioGroups[identity]||
            (studioGroups[identity]=Object.create(null));
          v.nums.forEach(function(n){group[n]=true;});
        });
        variants.forEach(function(v){
          v.score=-Infinity;
          if(!v.nums.length||!v.voice||!v.verifiedVoiceRoute||
              untrustedGeneric(v))return;
          var hasFirst=!!v.seasons[1],
              quality=filmVoiceRankAtSource(v.source,v.voice||''),
              groupCoverage=Object.keys(studioGroups[voiceKey(v.voice)]||{}).length;
          v.score=groupCoverage*1000000+v.nums.length*10000+
            (hasFirst?1200:0)+Math.max(0,quality)*4-
            Math.max(0,order.indexOf(v.source))*2;
          if(!best||v.score>best.score)best=v;
        });
        diag.studioGroups=Object.keys(studioGroups).length;
        diag.uniformCoverage=best?
          Object.keys(studioGroups[voiceKey(best.voice)]||{}).length:0;
        if(best){
          // Store alternative verified season menus as ARTWORK routes only.
          // These never participate in playable file/source selection.
          if(typeof rememberBalancerArtRoute==='function')
            variants.forEach(function(v){
              if(!v.verifiedVoiceRoute||!v.voice)return;
              v.nums.forEach(function(n){
                if(v.seasons[n])rememberBalancerArtRoute(
                  n,v.source,v.seasons[n].url);
              });
            });
          variants.forEach(function(v){
            if(v.score===-Infinity)return;
            var score=v.nums.length*10000+(v.seasons[1]?1200:0)+
              Math.max(0,filmVoiceRankAtSource(v.source,v.voice||''));
            scores[v.source]=Math.max(scores[v.source]||0,score);
            if(v.voice&&(!owner.__csoBestSeriesVoice[v.source]||
                v.score>(owner.__csoBestSeriesVoice[v.source].score||0))){
              owner.__csoBestSeriesVoice[v.source]={
                text:v.voice,rootUrl:v.root,route:v.route.slice(),
                score:v.score,coverageKnown:true,seasons:v.nums.length,
                estimatedSeasons:v.nums.length};
            }
          });
          // Select by verified season, not just the majority studio.
          // e.g. Trigger S1=censored, S2/S3=uncensored.
          var alternatives=Object.create(null),routes=Object.create(null),
              union=Object.create(null),
              validVariants=variants.filter(function(v){
                return v.score!==-Infinity&&v.voice&&v.verifiedVoiceRoute&&
                  !untrustedGeneric(v);
              });
          validVariants.forEach(function(v){
            v.nums.forEach(function(n){
              if(v.seasons[n]&&safeMenu(v.seasons[n].url))union[n]=true;
            });
          });
          var coverage=Object.keys(union).map(Number).sort(function(a,b){return a-b;});
          diag.unionSeasons=coverage.length;
          diag.missingFromBest=coverage.filter(function(n){return !best.seasons[n];});
          diag.bestVoice=best.voice||'не указана';
          diag.bestSource=best.source;
          function routeFor(v,n){
            return {url:filmSkazUrl(v.seasons[n].url),source:v.source,
              declaredHeight:Number(v.seasons[n].declaredHeight)||0,
              voiceId:v.voiceId||'',voiceMenuUrl:
                v.route&&v.route[0]?v.route[0].url:'',
              voice:v.voice,studio:voiceKey(v.voice)};
          }
          function routePriority(v,n){
            var voiceRank=filmVoiceRankAtSource(v.source,v.voice),
                claimed=Number(v.seasons[n]&&v.seasons[n].declaredHeight)||0,
                // Unknown Alloha quality is not equal to 720p. A
                // cautious 900 comparison tier favors it over 720 but
                // is NEVER displayed as a real video resolution.
                comparisonHeight=claimed>0?claimed:0;
            // Filmix and Alloha may report an old 720 preview while
            // the playable episode offers 1080/4K. A comparison-only
            // tier beats 720 but cannot displace confirmed 1080p.
            if((v.source==='alloha'||v.source==='filmix')&&
               (!claimed||claimed===720))comparisonHeight=900;
            return [
              Math.max(0,filmLanguagePriority({voice_name:v.voice},v.voice)),
              // RHS remains ahead of a generic dub. Within the SAME
              // voice tier, video evidence beats old majority-source ties.
              voiceRank>=8?voiceRank:0,
              voiceRank>=7?voiceRank:0,
              comparisonHeight,
              voiceKey(v.voice)===voiceKey(best.voice)?1:0,
              voiceRank,v===best?1:0,v.source==='alloha'?1:0
            ];
          }
          function seasonCompare(a,b,n){
            var x=routePriority(a,n),y=routePriority(b,n);
             if(x[0]!==y[0])return y[0]-x[0];
             var ah=Number(a.seasons[n].declaredHeight)||0,
                 bh=Number(b.seasons[n].declaredHeight)||0,
                 ceiling=filmQualityCeiling();
             if(ah&&bh&&Math.min(ah,ceiling)!==Math.min(bh,ceiling))
               return Math.min(bh,ceiling)-Math.min(ah,ceiling);
            for(var i=0;i<x.length;i++)if(x[i]!==y[i])return y[i]-x[i];
            return order.indexOf(a.source)-order.indexOf(b.source)||
              voiceKey(a.voice).localeCompare(voiceKey(b.voice));
          }
          var verifiedIndex=coverage.map(function(n){
            var options=validVariants.filter(function(v){
              return v.seasons[n]&&safeMenu(v.seasons[n].url)&&
                filmVoiceRankAtSource(v.source,v.voice)>=0;
            }).sort(function(a,b){return seasonCompare(a,b,n);});
            if(!options.length)return null;
            routes[n]=options.map(function(v){return routeFor(v,n);});
            var chosen=options[0],item=routeFor(chosen,n);
            var secondary=options.slice(1).find(function(v){
              return filmSkazUrl(v.seasons[n].url)!==item.url;
            });
            if(secondary)alternatives[n]=routeFor(secondary,n);
            item.number=n;item.isPrimary=chosen===best;
            return item;
          }).filter(Boolean);
          diag.qualityPolicy='declared_or_prior_not_verified';
          diag.unlabelledAllohaSeasons=verifiedIndex.filter(function(entry){
            return entry.source==='alloha'&&!entry.declaredHeight;
          }).map(function(entry){return entry.number;});
          diag.mixedVoiceSeasons=verifiedIndex.filter(function(entry){
            return !entry.isPrimary;
          }).map(function(entry){return entry.number;});
          // Keep planning self-contained for legacy embedded-Lampa callers.
          diag.censoredSeasons=verifiedIndex.filter(function(entry){
            return filmVoiceRankAtSource(entry.source,entry.voice)===0&&
              /цензур|censored|купюрами|запикан/i.test(
                String(entry.voice||''));
          }).map(function(entry){return entry.number;});
          // The selected catalog provider must match this playback plan.
          var maxSourceScore=Math.max.apply(Math,Object.keys(scores).map(
            function(k){return Number(scores[k])||0;}));
          var chosenSeason=verifiedIndex.find(function(row){return row.number===1;})||verifiedIndex[0],
               catalogSource=chosenSeason&&chosenSeason.source||best.source;
           scores[catalogSource]=maxSourceScore+1;
          owner.__csoGapPlan={source:catalogSource,seasons:alternatives,
            routes:routes,index:verifiedIndex,primaryVoice:best.voice,
            episodes:Object.create(null),root:catalogSource===best.source?best.root:sources[catalogSource].url,
            // A complete direct Alloha catalog is stronger evidence than
            // a high-ranked but incomplete voice menu.
            preserveRoot:catalogSource===best.source&&!best.route.length&&!!best.seasons[1]&&
              verifiedIndex.every(function(v){return v.isPrimary;})};
          diag.selected=catalogSource;
          diag.verifiedSeasons=best.nums.length;
          diag.earliestSeason=best.nums[0];
          diag.verifiedVariants=variants.length;
          return best;
        }
        return null;
      }
      function finish(){
        if(closed)return;
        closed=true;clearTimeout(rateTimer);
        requests.forEach(function(net){try{net.clear();}catch(ignore){}});
        plan();
        owner.__csoNativeSeriesRoutes=nativeRootRoutes;
        owner.__csoNativeFilmixRoutes=nativeRootRoutes.filmix||Object.create(null);
         variants.filter(function(v){return v.source==='filmix';}).forEach(function(v){
           v.nums.forEach(function(n){
             if(!owner.__csoNativeFilmixRoutes[n]&&safeMenu(v.seasons[n].url))
               owner.__csoNativeFilmixRoutes[n]=v.seasons[n].url;
           });
         });
        // A single Filmix RHS season cannot truncate a multi-season
        // Alloha root catalogue. Prefer source-native coverage when it
        // independently confirms more consecutive seasons than all
        // verified studio routes. Keep its real voice unknown.
        var indexed=owner.__csoGapPlan&&owner.__csoGapPlan.index?
          owner.__csoGapPlan.index.length:0,
          nativeChoice='',maxNative=indexed;
        primary.forEach(function(key){
          var map=nativeRootSeasons[key]||Object.create(null),count=0;
          while(count<80&&map[count+1])count++;
          diag.nativeSeasonCoverage[key]=count;
          if(count>=2&&count>maxNative&&sources[key]&&
              safeMenu(sources[key].url)){
            nativeChoice=key;maxNative=count;
          }
        });
        if(nativeChoice){
          owner.__csoNativeSeasonSource=nativeChoice;
          diag.nativeCoverageChosen=nativeChoice;
          diag.selected=nativeChoice;
          var mixedPlan=owner.__csoGapPlan,
              rootRoutes=nativeRootRoutes[nativeChoice]||{};
          // Keep a higher-quality, explicitly verified Filmix/Rezka menu for
          // the seasons it genuinely covers. Fill ONLY missing seasons with
          // native Alloha links, with NO attributed dub or resolution.
          // The native links are real navigation routes, not guessed streams.
          if(mixedPlan&&Array.isArray(mixedPlan.index)&&mixedPlan.index.length){
            var indexedNumbers=Object.create(null),nativeAdded=0,
                oldCount=mixedPlan.index.length;
            mixedPlan.index.forEach(function(row){
              if(row&&Number(row.number)>0)indexedNumbers[row.number]=true;
            });
            Object.keys(rootRoutes).forEach(function(key){
              var n=Number(key),url=rootRoutes[key];
              if(indexedNumbers[n]||!Number.isInteger(n)||n<1||n>80||
                  !safeMenu(url))return;
              indexedNumbers[n]=true;
              var route={number:n,url:filmSkazUrl(url),source:nativeChoice,
                voice:'',studio:'',voiceId:'',voiceMenuUrl:'',
                declaredHeight:0,isPrimary:false,nativeUnverified:true};
              mixedPlan.index.push(route);
              if(!mixedPlan.routes)mixedPlan.routes=Object.create(null);
              mixedPlan.routes[n]=[route];
              nativeAdded++;
            });
            mixedPlan.index.sort(function(a,b){return a.number-b.number;});
            mixedPlan.source=nativeChoice;
            mixedPlan.root=sources[nativeChoice].url;
            mixedPlan.preserveRoot=false;
            owner.__csoGapPlan=mixedPlan;
            diag.nativeSeasonsMixed=nativeAdded;
            diag.verifiedSeasonsRetained=oldCount;
            diag.earlyStop='native_catalog_fill_missing_seasons';
          }else{
            // Without a verified studio, let the normal source UI select
            // its own voice: never infer RHS from a native season folder.
            owner.__csoGapPlan=null;
            diag.verifiedSeasons=0;
            diag.earlyStop='native_catalog_more_seasons';
          }
        }
        diag.elapsed=Date.now()-start;
        diag.voicesFound=Object.keys(catalog).reduce(function(count,key){
          return count+catalog[key].length;
        },0);
        diag.timeout=!!diag.budgetReached;
        diag.voicesTotal=primary.reduce(function(n,key){
          return n+(catalog[key]||[]).length;
        },0);
        diag.voicesAttempted=primary.reduce(function(n,key){
          return n+(voiceCursor[key]||0);
        },0);
        diag.bySource=Object.create(null);
        primary.forEach(function(key){
          var found=variants.filter(function(v){return v.source===key;});
          diag.bySource[key]={voices:(catalog[key]||[]).length,
            variants:found.length,
            settled:(catalog[key]||[]).filter(function(v){
              return !!voiceSettled[key+'|'+v.url];
            }).length,
            rhs:found.filter(function(v){
              return filmVoiceRankAtSource(key,v.voice)>=10;
            }).length,
            maxClaimed:found.reduce(function(high,v){
              v.nums.forEach(function(n){
                high=Math.max(high,Number(v.seasons[n].declaredHeight)||0);
              });
              return high;
            },0)};
        });
        if(diag.budgetReached)diag.partial=true;
        callback(scores);
      }
      function voiceTasks(keys,maxPerSource){
        var added=0,common=Object.create(null);
        keys.forEach(function(key){
          (catalog[key]||[]).forEach(function(v){
            (common[v.key]||(common[v.key]=Object.create(null)))[key]=true;
          });
        });
        keys.forEach(function(key){
          var candidates=(catalog[key]||[]).slice().sort(function(a,b){
            function rank(v){
              // Dubbed translations outrank 2x2 when both are offered.
              // Season hints only order the pipeline; they prove nothing.
              return (filmVoiceRankAtSource(key,v.title)>=9?
                  3000000:0)+
                (filmVoiceRankAtSource(key,v.title)>=7?
                  2000000:0)+
                (/2\s*[xх×]\s*2/i.test(v.title)?900000:0)+
                (v.seasonHint||0)*10000+
                (common[v.key]&&Object.keys(common[v.key]).length>1?1000:0)+
                Math.max(0,filmVoiceRankAtSource(key,v.title));
            }
            return rank(b)-rank(a);
          });
          var selected=0;
          candidates.forEach(function(v){
            if(selected>=maxPerSource)return;
            var token=key+'|'+v.url;
            if(scheduledVoices[token])return;
            scheduledVoices[token]=true;selected++;added++;
            var root=v.root||sources[key].url;
            enqueue({key:key,url:v.url,root:root,depth:2,voice:v.title,
              route:[{url:v.url}],qualityLabel:v.qualityHint||''});
          });
          voiceCursor[key]=(voiceCursor[key]||0)+selected;
        });
        return added;
      }
      function fullCoverageFound(){
        // When Lampa leaves season count unset, the previous condition
        // guaranteed a full 11/14-second crawl. Infer a conservative target
        // from source hints and the highest observed season number instead.
        var target=Math.max(expected,observedLatest);
        if(!primary.length)return false;
        primary.forEach(function(key){
          var hinted=Number(sources[key]&&sources[key].seasonCount)||0;
          if(hinted>0&&hinted<=80)target=Math.max(target,hinted);
          (catalog[key]||[]).forEach(function(v){
            if(v.seasonHint>0&&v.seasonHint<=80)target=Math.max(target,v.seasonHint);
          });
        });
        // Outdated Lampa season count cannot hide newer seasons.
        diag.coverageTarget=target;
        diag.inferredSeasonCount=!expected&&target>0;
        diag.highestObservedSeason=observedLatest;
        if(!target||target>80)return false;
        // Ensure the full provider voice catalog is known before stopping.
        // The slow source may still offer a better official dub or 2x2.
        if(!primary.every(function(key){
          return !!rootSettled[key]&&!(gatewayPending[key]||0);
        })||(typeof qualityPending==='object'&&qualityPending&&
          qualityPending.filmix>0))return false;
        var critical=0;
        primary.forEach(function(key){
          // A season-count hint can mark 30+ studios as 'complete'. Checking
          // all of them before first paint was an accidental exhaustive scan.
          // Keep every catalog entry and inspect the top two candidates
          // first. If coverage is not proven, drained() continues scanning.
          var priority=(catalog[key]||[]).slice().sort(function(a,b){
            function rank(v){
              return (filmVoiceRankAtSource(key,v.title)>=9?
                  3000000:0)+
                (filmVoiceRankAtSource(key,v.title)>=7?
                  2000000:0)+
                (/2\s*[xх×]\s*2/i.test(v.title)?900000:0)+
                (v.seasonHint>=target&&v.seasonHint>0?100000:0)+
                Math.max(0,filmVoiceRankAtSource(key,v.title))*1000+
                (v.seasonHint||0);
            }
            return rank(b)-rank(a);
          }).slice(0,2);
          priority.forEach(function(v){
            if(!voiceSettled[key+'|'+v.url])critical++;
          });
        });
        diag.criticalOutstanding=critical;
        if(critical)return false;
        // A complete studio is ideal; verified generic Rezka dubbing may
        // contribute only when its numeric translator ID was checked for
        // every season in the opened voice folder.
        var union=Object.create(null),single=false,
            claims=Object.create(null),collisions=Object.create(null);
        variants.forEach(function(v){
          if(!v.voice)return;
          v.nums.forEach(function(n){
            var key=v.source+'|'+n+'|'+v.seasons[n].url,
                voice=voiceKey(v.voice);
            if(claims[key]&&claims[key]!==voice)collisions[key]=true;
            else claims[key]=voice;
          });
        });
        variants.forEach(function(v){
          if(!v.voice||!v.verifiedVoiceRoute||
              (csoRezkaGenericDub(v.source,v.voice)&&!v.voiceId)||
              !v.nums.length)return;
          v.nums.forEach(function(n){
            var key=v.source+'|'+n+'|'+v.seasons[n].url;
            if(!collisions[key])union[n]=true;
          });
          if(v.voice&&v.nums.length>=target){
            var full=true;
            for(var n=1;n<=target;n++){
              if(!v.seasons[n]||
                 collisions[v.source+'|'+n+'|'+v.seasons[n].url]){
                full=false;break;
              }
            }
            if(full)single=true;
          }
        });
        var complete=true;
        for(var n=1;n<=target;n++)
          if(!union[n]){complete=false;break;}
        // A multi-studio union is a fallback, not a reason to stop.
        // Another studio may cover ALL seasons and must be inspected first.
        var studioCover=Object.create(null);
        variants.forEach(function(v){
          if(!v.voice||!v.verifiedVoiceRoute||
              (csoRezkaGenericDub(v.source,v.voice)&&!v.voiceId))return;
          var group=studioCover[voiceKey(v.voice)]||
            (studioCover[voiceKey(v.voice)]=Object.create(null));
          v.nums.forEach(function(n){
            var route=v.seasons[n]&&v.seasons[n].url,
                key=v.source+'|'+n+'|'+route;
            if(route&&!collisions[key])group[n]=true;
          });
        });
        var uniform=Object.keys(studioCover).some(function(studio){
          var group=studioCover[studio];
          for(var n=1;n<=target;n++)if(!group[n])return false;
          return true;
        });
        diag.verifiedUnion=!single&&complete;
        // A fully populated 2x2 or other non-dub branch must not stop the
        // scan while a claimed quality dub is still waiting its turn.
        // This is a catalog-quality barrier, not a new wall-time delay.
        if((single||uniform)&&primary.some(function(key){
          return (catalog[key]||[]).some(function(v){
            return filmVoiceRankAtSource(key,v.title)>=7&&
              !voiceSettled[key+'|'+v.url];
          });
        })){
          diag.earlyStop='priority_dub_pending';
          return false;
        }
        // An unsuccessful dub request deserves its one bounded retry
        // before a lower-priority complete studio wins by early stopping.
        if((single||uniform)&&failedVoiceMenus.some(function(task){
          return filmVoiceRankAtSource(task.key,task.voice)>=7;
        })){
          diag.earlyStop='priority_dub_retry';
          return false;
        }
        if(single||uniform){
          diag.earlyStop=single?'complete_studio':'complete_studio_across_sources';
          return true;
        }
        if(complete)diag.earlyStop='union_waiting_for_uniform_studio';
        return false;
      }
      function drained(){
        if(closed||launching||active||queue.length)return;
        if(fullCoverageFound()){
          diag.coverageCompleteEarly=true;
          return finish();
        }
        // A previous fast-path stopped after 4 + 5 dubbings per source,
        // silently losing HDRezka's 2x2 when the catalog had 30+ studios.
        // Continue in bounded batches until verified full coverage, genuine
        // exhaustion, or the finite request safety limit.
        var next=total<limit?voiceTasks(primary,2):0;
        if(next&&queue.length){
          pump();return;
        }
        diag.voicesTotal=primary.reduce(function(n,key){
          return n+(catalog[key]||[]).length;
        },0);
        diag.voicesAttempted=primary.reduce(function(n,key){
          return n+(voiceCursor[key]||0);
        },0);
        // Retries run after the full first pass, never before healthy studios.
        if(failedVoiceMenus.length&&total<limit){
          var retryCount=Object.create(null),failed=failedVoiceMenus.splice(0);
          failed.forEach(function(task){
            if((retryCount[task.key]||0)>=4)return;
            retryCount[task.key]=(retryCount[task.key]||0)+1;
            enqueue({key:task.key,url:task.url,root:task.root,
              depth:2,voice:task.voice,route:task.route.slice(),retry:true});
            // A retry is still pending: a full fallback voice must not
            // end scanning until this specific translation settles.
            if(retriedVoiceMenus[task.key+'|'+filmSkazUrl(task.url)])
              voiceSettled[task.key+'|'+filmSkazUrl(task.url)]=false;
          });
          if(queue.length){pump();return;}
        }
        diag.exhaustive=diag.failedMenus===0&&primary.every(function(key){
          return (voiceCursor[key]||0)>=(catalog[key]||[]).length;
        })&&total<limit;
        diag.partial=!diag.exhaustive&&!diag.coverageCompleteEarly;
        finish();
      }
      function retryEmptyRoot(task,html,url){
        if(task.depth!==0||!task.reserve||!safeMenu(task.reserve))return;
        // A successful HTTP reply can still carry an empty HDRezka menu.
        // Mirror rotation is bounded to one known Skaz reserve, as in failure.
        var found=owner.parseProviderRows(html,url);
        if((found.items||[]).length||(found.buttons||[]).length)return;
        diag.usedReserve=true;
        enqueue({key:task.key,url:task.reserve,root:task.reserve,
          reserve:'',depth:0,voice:'',route:[]});
      }
      function pump(){
        if(closed||launching)return;
        launching=true;
        // Fill free network slots continuously; avoid serial scan waves.
        while(!closed&&active<6&&total<limit){
          if(!queue.length)voiceTasks(primary,2);
          if(!queue.length)break;
          var now=Date.now();
          if(now-rateStart>=1000){rateStart=now;rateCount=0;}
          if(rateCount>=9){
            if(!rateTimer){
              rateTimer=setTimeout(function(){
                rateTimer=null;if(!closed)pump();
              },Math.max(20,1000-(now-rateStart)));
            }
            break;
          }
          var task=queue.shift(),url=task.depth===0?
            owner.requestParams(task.url):filmSkazUrl(task.url),
            memo=menuCacheKey(url),
            cached=responseRead('series_html',memo);
          if(typeof cached==='string'){
            diag.cacheHits++;
            total++;
            record(task,cached);
            retryEmptyRoot(task,cached,url);
            settleRoot(task);
            if(task.depth===1||task.probeSeason||task.seasonGateway||
               task.navWrapper)
              gatewayPending[task.key]=Math.max(0,(gatewayPending[task.key]||0)-1);
            if(task.depth===3&&task.qualityLabel)
              qualityPending[task.key]=Math.max(0,(qualityPending[task.key]||0)-1);
            if(task.depth===2)
              voiceSettled[task.key+'|'+filmSkazUrl(task.url)]=true;
            if(!closed&&fullCoverageFound()){
              diag.coverageCompleteEarly=true;finish();return;
            }
            continue;
          }
          if(inFlightMenus[memo]){
            inFlightMenus[memo].push(task);
            diag.coalescedMenus++;total++;
            continue;
          }
          rateCount++;
          var req=new Network(),timeout=task.depth===0?3500:3800;
          requests.push(req);active++;total++;diag.requests++;
          inFlightMenus[memo]=[task];
          diag.peakActive=Math.max(diag.peakActive,active);
          (function(task,url,req,timeout,memo){
            // Every asynchronous request owns its settlement flag and timer.
            // A faster voice must never cancel a slower provider root.
            var settled=false,watchdog=null,requestedAt=Date.now();
            function complete(html){
              if(settled||closed)return;
              diag.serverWaitTotalMs+=Math.max(0,Date.now()-requestedAt);
              settled=true;clearTimeout(watchdog);active--;
              // Release settled transports instead of holding hundreds of
              // finished Network objects until the catalog finally opens.
              var requestAt=requests.indexOf(req);
              if(requestAt>=0)requests.splice(requestAt,1);
              var joined=inFlightMenus[memo]||[task];
              delete inFlightMenus[memo];
              var valid=typeof html==='string'&&html.length<=4*1024*1024&&
                /data-json\s*=/i.test(html);
              if(valid)responseRemember('series_html',memo,html,45000);
              joined.forEach(function(current){
                if(valid){
                  record(current,html);
                  retryEmptyRoot(current,html,url);
                }else{
                  diag.failedMenus++;
                  diag.badMenuBySource[current.key]=(diag.badMenuBySource[current.key]||0)+1;
                  if(current.depth===0&&current.reserve&&safeMenu(current.reserve)){
                    diag.usedReserve=true;
                    enqueue({key:current.key,url:current.reserve,root:current.reserve,
                      reserve:'',depth:0,voice:'',route:[]});
                  }
                  if(current.depth===2&&!current.retry)failedVoiceMenus.push(current);
                }
                settleRoot(current);
                if(current.depth===1||current.probeSeason||current.seasonGateway||
                   current.navWrapper)
                  gatewayPending[current.key]=Math.max(0,(gatewayPending[current.key]||0)-1);
                if(current.depth===3&&current.qualityLabel){
                  qualityPending[current.key]=Math.max(0,(qualityPending[current.key]||0)-1);
                  if(!valid)diag.filmixQualityFailed++;
                }
                if(current.depth===2)
                  voiceSettled[current.key+'|'+filmSkazUrl(current.url)]=true;
              });
              if(!closed&&fullCoverageFound()){
                diag.coverageCompleteEarly=true;finish();return;
              }
              if(!closed){pump();drained();}
            }
            watchdog=setTimeout(function(){
              try{req.clear();}catch(ignore){}
              complete(null);
            },timeout+250);
            try{
              if(req.timeout)req.timeout(timeout);
              req.native(account(url),complete,function(){complete(null);},
                false,{dataType:'text',headers:skazAuthHeaders(url)});
            }catch(err){complete(null);}
          })(task,url,req,timeout,memo);
        }
        launching=false;
        if(total>=limit&&!active){
          diag.budgetReached=true;diag.partial=true;
          diag.exhaustive=false;return finish();
        }
        drained();
      }
      // No global wall-time cutoff that truncates a still-discovering catalog.
        // Each request has its own timeout; the finite queue stays bounded.
        roots(primary);pump();
    };
    function csoSortSeriesAvailability(keys,rows){
      // A URL with show:false is an unconfirmed server candidate, not
      // proof of a working series. Keep it as a last-resort alternative.
      return keys.slice().sort(function(a,b){
        var aa=rows[a]&&rows[a].show===true?1:0,
            bb=rows[b]&&rows[b].show===true?1:0;
        return bb-aa;
      });
    }
    this.currentSourceRows = function(){
      return Object.keys(sourceCatalog).map(function(key){
        var value=sourceCatalog[key]||{};
        return {balanser:key,name:value.name||key,url:value.url||'',
          show:!!value.show,season_count:value.seasonCount||0};
      });
    };
    this.startSource = function(json) {
      var owner=this;
      return new Promise(function(resolve,reject){
        var rows=Array.isArray(json)?json:json&&Array.isArray(json.online)?json.online:[],
            arrival=mergeCatalogRows(rows);
        // lifeevents may return a partial provider list. A missing row
        // MUST NOT hide Alloha (or seasons) discovered in lite/events.
        if(!owner.__csoManualView)
          Object.keys(sourceCatalog).forEach(function(key){
            var row={balanser:key,name:sourceCatalog[key]&&sourceCatalog[key].name};
            if(!(isEpisodeMedia(object.movie)?
                seriesProviderAllowed(row):allowedSeriesProvider(row)))
              delete sourceCatalog[key];
          });
        // Do not fabricate empty URLs for unadvertised sources. The old
        // synthetic entries were mislabeled "unavailable" on every visit.
        sources=sourceCatalog;
        filter_sources=Object.keys(sources);
        // Candidate set MUST be the union of initial lite/events and
        // incremental lifeevents, not merely the most recent event batch.
        var ready=Object.keys(sources).filter(function(key){
          var row=sources[key];
          return !!(row&&filmSourceEnabled({balanser:key,name:row.name})&&
            filmValidUrl(row.url,true)&&csoSafeAutoTarget(row.url));
        });
        ready.sort(function(a,b){
          var x=arrival.indexOf(a),y=arrival.indexOf(b);
          return (x<0?999+x:x)-(y<0?999+y:y);
        });
        if(!owner.__csoManualView&&isEpisodeMedia(object.movie)&&
            automaticSelectionEnabled()){
          // Number of seasons is not language/quality evidence. Inspect the
          // voice and stream menus before selecting in Normal mode.
          var primaryReady=ready.filter(function(key){return SERIES_PRIMARY.indexOf(key)>=0;});
          if(primaryReady.length)ready=primaryReady;
          else ready=ready.filter(function(key){return seriesAutoOrder().indexOf(key)>=0;});
          ready=csoSortSeriesAvailability(ready,sources);
          ready.sort(function(a,b){
            var aa=sources[a]&&sources[a].show===true?1:0,
                bb=sources[b]&&sources[b].show===true?1:0,
                ai=arrival.indexOf(a),bi=arrival.indexOf(b);
            // Earlier lifeevents entries have index -1. That must not
            // accidentally rank them ahead of fresh, working sources.
            return bb-aa||
              (ai<0?9999:ai)-(bi<0?9999:bi)||
              a.localeCompare(b);
          });
        }
        if(!owner.__csoManualView&&!isEpisodeMedia(object.movie)&&
            automaticSelectionEnabled()){
          ready.sort(function(a,b){
            return filmSourceScore(sources[b])-filmSourceScore(sources[a])||
              arrival.indexOf(a)-arrival.indexOf(b);
          });
          filter_sources=ready.slice();
        }
        // Extended mode preserves server arrival order after exclusion.
        if(!ready.length){
          filter.set('sort',[]);
          return reject(new Error(isEpisodeMedia(object.movie) ? 'Нет доступных источников сериала' : 'Нет подходящих источников фильма в Skaz'));
        }
        // Only the current explicit source request can pin a provider.
        var pin=object.lampac_custom_select;
        function choose(preflight){
          if(window.__capsuleSeriesLastScan){
            window.__capsuleSeriesLastScan.finalCandidates=ready.slice();
            window.__capsuleSeriesLastScan.preflightUsed=!!preflight;
            window.__capsuleSeriesLastScan.discovered=Object.keys(sources).length;
            window.__capsuleSeriesLastScan.eligible=ready.length;
          }
          if(preflight&&!pin&&!owner.__csoManualView){
            // Preserve allowed uninspected alternatives; discard providers
            // PROVEN to offer only forbidden translations before choosing.
            ready=ready.filter(function(key){return preflight[key]!==-100000;});
            ready.sort(function(a,b){
              var plan=owner.__csoGapPlan,
                  ap=plan&&plan.source===a?1:0,
                  bp=plan&&plan.source===b?1:0,
                  na=owner.__csoNativeSeasonSource===a?1:0,
                  nb=owner.__csoNativeSeasonSource===b?1:0,
                  aa=Object.prototype.hasOwnProperty.call(preflight,a)?
                    preflight[a]:0,
                  bb=Object.prototype.hasOwnProperty.call(preflight,b)?
                    preflight[b]:0,
                  liveA=sources[a]&&sources[a].show===true?1:0,
                  liveB=sources[b]&&sources[b].show===true?1:0;
              // Verified routes outrank status; without a verified plan,
              // do not launch a server-confirmed unavailable provider first.
              return nb-na||bp-ap||liveB-liveA||bb-aa||
                SERIES_CHECK_ORDER.indexOf(a)-SERIES_CHECK_ORDER.indexOf(b);
            });
          }
          // Keep a deduplicated list: a rejected-only provider must not
          // re-enter the visible source choices through legacy UI filters.
          // The menu must expose every discovered provider, including a
          // temporarily unavailable row with no URL. Only AUTO playback
          // requires a valid URL. Preserve source order and grey entries.
          filter_sources=ready.slice();
          if(!ready.length)return reject(
            new Error('Нет доступных версий с разрешённой озвучкой'));
          var verifiedRoot=owner.__csoNativeSeasonSource||
            (owner.__csoGapPlan&&owner.__csoGapPlan.source);
          balanser=pin&&sources[pin]&&(owner.__csoManualView||
              filmSourceEnabled({balanser:pin,name:sources[pin].name}))&&
              filmValidUrl(sources[pin].url,true)?pin:
                verifiedRoot&&ready.indexOf(verifiedRoot)>=0?
                  verifiedRoot:ready[0];
          source=sources[balanser].url;
          owner.__csoActiveVariant='';
          owner.__csoManualSource=false;
          var preferredRoot=owner.__csoBestSeriesVoice&&
            owner.__csoBestSeriesVoice[balanser];
          if(!pin&&balanser!==owner.__csoNativeSeasonSource&&
             preferredRoot&&filmValidUrl(preferredRoot.rootUrl,true)){
            source=preferredRoot.rootUrl;
            if(balanser==='filmix'&&preferredRoot.variantName==='Vibix'&&
               (!preferredRoot.route||!preferredRoot.route.length))
              owner.__csoActiveVariant='Vibix';
          }
          Lampa.Storage.set('amedia_auto_active_balanser',balanser);
          if(window.__capsuleSeriesLastScan)
            window.__capsuleSeriesLastScan.selected=balanser;
          resolve(rows);
        }
        if(owner.__csoManualView)return choose(null);
        owner.compareSeriesSources(ready,choose);
      });
    };
            // Gated, bounded life-events check: no 15-second polling and no probing
    // every balancer. Accept first advertised available catalog response.
    // Fetch the companion catalog exactly once for each screen.
    // It is complementary, not a fallback restricted to five sources.
    // The UI waits briefly for supplemental catalog data, without throwing away
    // a later answer. Late entries refresh source options, not the tiles.
    this.lifeSource = function(initial){
      var owner=this;
      return new Promise(function(resolve){
        discoverProviderUpdates(initial,owner.memkey,function(memkey){
          return owner.requestParams(Defined.localhost+'lifeevents?memkey='+
            encodeURIComponent(memkey));
        },isEpisodeMedia(object.movie),function(merged,info){
          resolve({rows:merged,info:info});
        });
      });
    };
    this.acceptLateSourceRows = function(rows){
      if(this.__csoDead)return;
      var late=mergeCatalogRows(rows);
      if(!late.length)return;
      sources=sourceCatalog;
      var additions=Object.keys(sources).filter(function(key){
        var row=sources[key];
        return !!(row&&filmSourceEnabled({balanser:key,name:row.name})&&
          filmValidUrl(row.url,true)&&csoSafeAutoTarget(row.url)&&
          (!ownerManualMode()||row.show))&&
          filter_sources.indexOf(key)<0;
      });
      filter_sources=filter_sources.concat(additions);
      if(window.__capsuleSeriesLastScan){
        window.__capsuleSeriesLastScan.discovered=Object.keys(sources).length;
        window.__capsuleSeriesLastScan.lateCatalogAdded=additions.slice();
      }
      // Only update source filter options. Never recreate the episode cards
      // or silently change the chosen balancer after first paint.
      if(!balanser||!filter||typeof filter.set!=='function')return;
      try{
        filter.set('sort',filter_sources.map(function(key){
          var entry=sources[key]||{};
          return {title:String(entry.name||key),source:key,
            selected:key===balanser,recommended:key===balanser};
        }));
      }catch(ignore){}
    };
    // Cold Skaz mirrors may return a valid JSON response with no usable
    // balancers. Do not treat the first empty /lite/events response as proof
    // that Alloha and HDRezka have no episodes. Retry discovery exactly once
    // using Skaz's asynchronous lifeevents protocol.
    this.createSource = function(){
      var owner=this;
      return new Promise(function(resolve,reject){
        var finished=false,initialRows=[],directCancel=null,
            hedgeCancel=null,lifeCancel=null,hedgeTimer=null,
            startAt=Date.now(),lifeStarted=false,mirrorUsed=false,
            recovery={
              stage:'direct',directRows:0,lifeRows:0,usedLife:false,
              hedgeUsed:false,serverFirstResponseMs:0,reason:''
            };
        function stopPending(){
          clearTimeout(hedgeTimer);
          [directCancel,hedgeCancel,lifeCancel].forEach(function(cancel){
            if(typeof cancel==='function')cancel();
          });
        }
        window.__capsuleCatalogRecovery=recovery;
        function finishError(message){
          if(finished)return;
          finished=true;recovery.stage='failed';recovery.reason=message;
          stopPending();
          reject(new Error(message));
        }
        function normalize(data){
          if(typeof data==='string'){
            try{data=JSON.parse(data);}catch(ignore){return null;}
          }
          return data&&typeof data==='object'?data:null;
        }
        function rowsOf(data){
          return Array.isArray(data)?data:
            data&&Array.isArray(data.online)?data.online:[];
        }
        function hasUsableTarget(rows){
          return (rows||[]).some(function(row){
            return eligibleProvider(row)&&filmValidUrl(row.url,true)&&
              (owner.__csoManualView||csoSafeAutoTarget(row.url));
          });
        }
        // One request owns one timeout and transport. Callbacks racing the
        // timeout cannot open two episode screens or duplicate network work.
        function requestCatalog(life,timeout,callback,origin){
          var net=new Network(),settled=false,
              url=owner.requestParams((origin||Defined.localhost)+
                'lite/events?life='+(life?'true':'false')),
              watchdog=setTimeout(function(){done(null,'timeout');},timeout);
          function cancel(){
            if(settled)return;
            settled=true;clearTimeout(watchdog);
            try{net.clear();}catch(ignore){}
          }
          function done(value,error){
            if(settled||finished)return;
            settled=true;clearTimeout(watchdog);
            try{net.clear();}catch(ignore){}
            callback(normalize(value),error||'');
          }
          try{
            if(net.timeout)net.timeout(timeout-250);
            net.silent(account(url),function(value){done(value,'');},
              function(){done(null,'network');},false,{
                headers:skazAuthHeaders(url)
              });
          }catch(error){done(null,'network');}
          return cancel;
        }
        function useRows(rows,phase){
          if(finished)return;
          recovery.stage=phase;
          if(!hasUsableTarget(rows))
            return finishError('Skaz не вернул рабочие адреса Alloha или HDRezka');
          finished=true;
          recovery.serverFirstResponseMs=Math.max(0,Date.now()-startAt);
          window.__capsuleLastServerTiming={
            firstCatalogMs:recovery.serverFirstResponseMs,
            hedged:!!recovery.hedgeUsed,
            route:String(phase||'').slice(0,32),
            catalogRows:rows.length
          };
          stopPending();
          reportCatalogStep(2,'Проверяем сезоны и озвучки');
          Promise.resolve().then(function(){return owner.startSource(rows);})
            .then(resolve,reject);
        }
        function pollLife(data){
          if(finished)return;
          if(data&&data.accsdb)
            return finishError('Skaz требует авторизацию для каталога');
          var listed=rowsOf(data);
          recovery.lifeRows=listed.length;
          if(!data||data.life!==true||!data.memkey)
            return useRows(initialRows.concat(listed),'life_direct');
          owner.memkey=String(data.memkey);
          owner.lifeSource(initialRows.concat(listed)).then(function(answer){
            if(finished)return;
            var info=answer&&answer.info||{};
            if(info.reason==='access_denied')
              return finishError('Skaz требует авторизацию для каталога');
            var rows=answer&&Array.isArray(answer.rows)?answer.rows:[];
            recovery.lifeRows=rows.length;
            useRows(rows,'life_events');
          },function(){
            useRows(initialRows.concat(listed),'life_error');
          });
        }
        // Lampac checkOnlineSearch waits for ALL providers when life=false.
        // life=true starts the checks and returns a memkey immediately.
        // The separate lifeevents endpoint exposes settled providers as
        // they arrive. Never force this UI to wait for server-wide Task.WhenAll.
        var fallbackStarted=false;
        function directFallback(reason){
          if(finished||fallbackStarted)return;
          fallbackStarted=true;
          recovery.stage='legacy_direct';recovery.reason=reason||'';
          directCancel=requestCatalog(false,5500,function(data,error){
            if(finished)return;
            if(data&&data.accsdb)
              return finishError('Skaz требует авторизацию для каталога');
            var rows=rowsOf(data);
            recovery.directRows=rows.length;
            if(hasUsableTarget(rows))return useRows(rows,'legacy_direct');
            finishError(error==='timeout'?
              'Skaz не ответил на запрос каталога':error==='network'?
                'Не удалось подключиться к зеркалу Skaz':
                'Skaz не вернул рабочие источники');
          });
        }
        lifeCancel=requestCatalog(true,3400,function(data,error){
          if(finished)return;
          if(data&&data.accsdb)
            return finishError('Skaz требует авторизацию для каталога');
          initialRows=rowsOf(data);
          recovery.lifeRows=initialRows.length;
          if(data&&data.life===true&&data.memkey){
            // The standard Lampac async protocol is the main path.
            lifeStarted=true;recovery.usedLife=true;
            recovery.stage='life_primary';
            owner.memkey=String(data.memkey);
            return pollLife(data);
          }
          if(hasUsableTarget(initialRows))
            return useRows(initialRows,'legacy_ready');
          // A legacy Skaz build might not implement the async protocol.
          directFallback(error||'life_unsupported');
        });
        // Hedge only a genuinely unresponsive initial handshake. A working
        // async endpoint must not spawn a second server-wide search.
        if(!finished)hedgeTimer=setTimeout(function(){
          if(finished||lifeStarted||mirrorUsed||vybor.length<2)return;
          mirrorUsed=true;recovery.hedgeUsed=true;
          var mirror=vybor[(randomIndex+1)%vybor.length];
          if(mirror===Defined.localhost)return;
          hedgeCancel=requestCatalog(true,2900,function(data){
            if(finished||lifeStarted||!data||data.accsdb)return;
            var rows=rowsOf(data);
            if(data.life===true&&data.memkey){
              // The target mirror won the handshake, so use its own
              // memkey AND host. Never poll its task on another server.
              lifeStarted=true;recovery.usedLife=true;
              recovery.stage='life_hedged';
              try{if(typeof lifeCancel==='function')lifeCancel();}catch(ignore){}
              owner.memkey=String(data.memkey);
              discoverProviderUpdates(rows,data.memkey,function(memkey){
                return owner.requestParams(mirror+'lifeevents?memkey='+
                  encodeURIComponent(memkey));
              },isEpisodeMedia(object.movie),function(merged,info){
                if(finished)return;
                if(info.reason==='access_denied')
                  return finishError('Skaz требует авторизацию для каталога');
                useRows(merged,'life_hedged');
              });
              return;
            }
            if(hasUsableTarget(rows))useRows(rows,'hedged_legacy_ready');
          },mirror);
        },1250);
      });
    };
    this.create = function() {
      return this.render();
    };
    /**
     * Начать поиск
     */
    function sameVerifiedSeasonIdentity(entry,remembered){
      return !!(entry&&remembered&&
        Number(entry.number)===Number(remembered.number)&&
        filmSkazUrl(entry.url)===filmSkazUrl(remembered.url)&&
        entry.source===remembered.source&&
        entry.voice===remembered.voice&&
        (entry.voiceId||'')===(remembered.voiceId||''));
    }
    this.activeSeriesSeasonNumber = function(hint){
      var n=Number(hint)||0;
      if(Number.isInteger(n)&&n>=1&&n<=80)return n;
      var active=this.__csoActiveVerifiedSeason;
      n=Number(active&&active.number)||0;
      if(Number.isInteger(n)&&n>=1&&n<=80)return n;
      var choice=this.getChoice(balanser),
          entry=filter_find.season[Number(choice&&choice.season)||0];
      n=Number(entry&&entry.number)||0;
      if(!n&&entry){
        var match=String(entry.title||'').match(
          /(?:сезон|season|сез\.)\s*[:№#.-]*\s*(\d{1,2})/i);
        if(match)n=Number(match[1]);
      }
      if(!n)n=Number(object.lampac_continue_season)||0;
      if(!n&&this.watched){
        var watched=this.watched();n=Number(watched&&watched.season)||0;
      }
      return Number.isInteger(n)&&n>=1&&n<=80?n:1;
    };
    this.recoverSeriesCatalog = function(nextKey,hint,failedSource){
      if(!isEpisodeMedia(object.movie)||this.__csoManualView||
          !automaticSelectionEnabled()||object.lampac_custom_select||
          !seriesSourceEnabled(nextKey)||!sources[nextKey]||
          !csoSafeAutoTarget(sources[nextKey].url))return false;
      var owner=this,season=this.activeSeriesSeasonNumber(hint),
          epoch=this.__csoRecoveryEpoch=
            (Number(this.__csoRecoveryEpoch)||0)+1;
      function allowed(row){
        return !!(row&&row.source&&seriesSourceEnabled(row.source)&&
          sources[row.source]&&row.voice&&
          !filmVoiceBlocked(row.voice)&&
          csoSafeAutoTarget(row.url));
      }
      function rebuild(plan){
        return csoRebuildVerifiedSeriesPlan(plan,season,nextKey,
          failedSource||balanser,allowed);
      }
      function activate(verified,alreadyCleared){
        if(owner.__csoDead||epoch!==owner.__csoRecoveryEpoch)return;
        if(!sources[nextKey]||!seriesSourceEnabled(nextKey)||
            !csoSafeAutoTarget(sources[nextKey].url))return;
        balanser=nextKey;source=sources[nextKey].url;
        owner.__csoGapPlan=verified||null;
        owner.__csoManualSource=false;
        owner.__csoAutoNativeVoice=null;
        owner.__csoActiveVerifiedSeason=null;
        owner.__csoActiveVariant='';
        automaticVoiceVisited=Object.create(null);
        owner.replaceChoice({season:0,voice:0,voice_name:'',
          voice_url:'',voice_manual:false});
        // Resume by real season number, not a provider-local list index.
        object.lampac_continue_season=season;
        Lampa.Storage.set('amedia_auto_active_balanser',nextKey);
        if(!alreadyCleared)owner.reset();
        owner.search();
      }
      var previousPlan=this.__csoGapPlan,
          previousNative=this.__csoNativeSeasonSource,
          previousVoices=this.__csoBestSeriesVoice,
          previousScores=this.__csoSeriesSourceScores,
          fast=rebuild(this.__csoGapPlan);
      if(fast){activate(fast,false);return true;}
      // Only when cached routes cannot safely replace the failed route,
      // re-check the full provider/voice catalog before native fallback.
      var ready=Object.keys(sources).filter(function(key){
        return seriesSourceEnabled(key)&&sources[key]&&
          csoSafeAutoTarget(sources[key].url);
      });
      if(!ready.length)return false;
      // Preserve old rows during recheck; a partial Filmix result must never
      // destroy a more complete HDRezka season index.
      this.compareSeriesSources(ready,function(){
        if(owner.__csoDead||epoch!==owner.__csoRecoveryEpoch)return;
        var checked=rebuild(owner.__csoGapPlan),
            previous=previousPlan&&previousPlan.index||[],
            found=checked&&checked.index||[],
            preserved=previous.every(function(before){
              return before&&found.some(function(row){
                return Number(row.number)===Number(before.number);
              });
            });
        if(checked&&preserved){activate(checked,false);return;}
        owner.__csoGapPlan=previousPlan;
        owner.__csoNativeSeasonSource=previousNative;
        owner.__csoBestSeriesVoice=previousVoices;
        owner.__csoSeriesSourceScores=previousScores;
        if(owner.__csoSession)owner.__csoSession.status='ready';
        if(Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show('Резервный сезон не подтверждён. Полный список сохранён.');
      });
      return true;
    };
    this.retryVerifiedSeasonOnEmpty = function(){
      if(!isEpisodeMedia(object.movie)||this.__csoManualView||
          this.__csoManualSource||!automaticSelectionEnabled()||
          this.getChoice(balanser).voice_manual)return false;
      var plan=this.__csoGapPlan,
          season=this.activeSeriesSeasonNumber(),
          current=plan&&Array.isArray(plan.index)&&
            plan.index.find(function(row){
              return row&&Number(row.number)===season;
            }),
          options=plan&&plan.routes&&plan.routes[season];
      if(!plan||plan.source!==balanser||!current||
          !Array.isArray(options)||!options.length)return false;
      var failedUrl=filmSkazUrl(activeContentUrl||current.url);
      if(!csoSafeAutoTarget(failedUrl))return false;
      var oldKey='missingSeason|'+season+'|'+filmSkazUrl(current.url);
      automaticVoiceVisited[oldKey]=true;
      var next=options.find(function(row){
        if(!row||!row.voice||filmVoiceBlocked(row.voice)||
            !seriesSourceEnabled(row.source)||!sources[row.source]||
            !csoSafeAutoTarget(row.url)||!languageAccepted(
              {voice_name:row.voice},row.voice))return false;
        var url=filmSkazUrl(row.url),
            key='missingSeason|'+season+'|'+url;
        return url!==failedUrl&&
          url!==filmSkazUrl(current.url)&&
          !automaticVoiceVisited[key];
      });
      if(!next)return false;
      var switched=Object.assign({},next,{
        number:season,isPrimary:false
      }),key='missingSeason|'+season+'|'+filmSkazUrl(next.url);
      automaticVoiceVisited[key]=true;
      plan.index=plan.index.map(function(row){
        return Number(row.number)===season?switched:row;
      });
      if(current.voice&&csoSafeAutoTarget(current.url)&&
          filmSkazUrl(current.url)!==filmSkazUrl(next.url))
        plan.seasons[season]=current;
      this.__csoActiveVerifiedSeason=switched;
      this.__csoAutoNativeVoice=null;
      this.replaceChoice({voice_name:switched.voice,voice_url:'',
        voice_manual:false});
      this.updateSeasonButton();
      var diag=window.__capsuleSeriesLastScan;
      if(diag){
        diag.emptySeasonRecoveries=(diag.emptySeasonRecoveries||0)+1;
        diag.lastEmptySeason=season;
        diag.lastRecoverySource=switched.source;
      }
      this.request(switched.url,true);
      return true;
    };
    this.openVerifiedSeasonIndex = function(){
      var plan=this.__csoGapPlan;
      if(!isEpisodeMedia(object.movie)||this.__csoManualView||
          this.__csoManualSource||!automaticSelectionEnabled()||
          object.lampac_custom_select||!plan||plan.source!==balanser||
          !Array.isArray(plan.index)||!plan.index.length)return false;
      var list=plan.index.filter(function(entry){
        return entry&&Number(entry.number)>0&&
          seriesSourceEnabled(entry.source)&&csoSafeAutoTarget(entry.url)&&
          !filmVoiceBlocked(entry.voice||'');
      }).sort(function(a,b){return a.number-b.number;});
      if(!list.length||!list.some(function(entry){return !!entry.voice;}))
        return false;
      filter_find.season=list.map(function(entry){
        return {title:'Сезон '+entry.number,url:entry.url,
          number:entry.number,voice:entry.voice,source:entry.source,
          voiceId:entry.voiceId||'',voiceMenuUrl:entry.voiceMenuUrl||'',
          nativeUnverified:!!entry.nativeUnverified,
          __csoVerified:true};
      });
      var choice=this.getChoice(balanser),
          resume=Number(object.lampac_continue_season)||0,
          selected=resume?filter_find.season.findIndex(function(row){
            return row.number===resume;
          }):Number(choice.season)||0;
      if(selected<0||selected>=list.length)selected=0;
      var chosen=filter_find.season[selected];
      // Keep the voice identity when the backend exposes a deeper voice menu.
      this.__csoActiveVerifiedSeason=chosen;
      this.replaceChoice({season:selected,voice_name:chosen.voice||'',
        voice_url:'',voice_manual:false});
      delete object.lampac_continue_season;
      this.updateSeasonButton();
      var diag=window.__capsuleSeriesLastScan;
      if(diag){
        diag.renderedFromVerifiedIndex=true;
        diag.renderedSeasons=list.length;
        diag.renderedFirstSeason=list[0].number;
        diag.renderedVoice=chosen.voice||'не указана';
        diag.renderedSource=chosen.source;
      }
      // Preflight is a COVERAGE scanner, never a playable voice selector.
      // When one chosen studio supplies all observed seasons, use the exact
      // same voice-folder -> season -> episodes path as a user's manual tap.
      // This disables the synthetic verified-index episode override.
      var voiceMenu=String(chosen.voiceMenuUrl||''),
          nativeRoute=!!(voiceMenu&&chosen.voice&&
            csoSafeAutoTarget(voiceMenu)&&list.every(function(entry){
              return entry.isPrimary&&entry.source===balanser&&
                entry.voice===chosen.voice&&
                entry.voiceMenuUrl===voiceMenu;
            }));
      if(nativeRoute&&(chosen.source==='rezka'||chosen.source==='hdrezka'))
        nativeRoute=!!chosen.voiceId&&
          csoRezkaTranslationId(voiceMenu)===String(chosen.voiceId);
      if(nativeRoute){
        this.__csoAutoNativeVoice={
          source:chosen.source,voice:chosen.voice,
          voiceMenuUrl:voiceMenu,voiceId:chosen.voiceId||''
        };
        this.__csoActiveVerifiedSeason=null;
        this.replaceChoice({voice_name:chosen.voice,voice_url:voiceMenu,
          voice_manual:true});
        object.lampac_continue_season=chosen.number;
        if(diag){
          diag.firstVoiceActivation='native_voice_menu';
          diag.playbackRoute='native_voice_menu';
        }
        this.request(voiceMenu,true);
        return true;
      }
      this.__csoAutoNativeVoice=null;
      // For mixed-source coverage, keep the indexed fallback until all
      // alternate source routes can be represented without label overrides.
      if((chosen.source==='rezka'||chosen.source==='hdrezka')&&voiceMenu&&
          (!csoSafeAutoTarget(voiceMenu)||
           csoRezkaTranslationId(voiceMenu)!==String(chosen.voiceId||''))){
        if(diag)diag.firstVoiceActivation='rejected_voice_id_mismatch';
        this.doesNotAnswer(new Error(
          'Rezka: меню озвучки не совпадает с ID выбранного перевода'));
        return true;
      }
      if(diag)diag.firstVoiceActivation='direct_verified_season_fresh';
      this.request(chosen.url,true);
      return true;
    };
    this.search = function() {
      this.filter({source:filter_sources},this.getChoice());
      if(this.openVerifiedSeasonIndex())return;
      this.find();
    };
    this.find = function(){
      requestPathCounts=Object.create(null);
      this.request(this.requestParams(source));
    };
    this.request = function(url,forceFresh){
      if(!this.__csoManualView&&!this.__csoManualSource&&!object.balanser&&
          !csoSafeAutoTarget(url)){
        this.doesNotAnswer(new Error('Источник вернул небезопасный адрес каталога'));
        return;
      }
      activeContentUrl=String(url||'');
      clearTimeout(drawCatalogTimer);drawCatalogTimer=0;
      var self=this,revision=++requestRevision,selected=balanser,
          path=String(url||''),requestStarted=Date.now(),
          pathType=/[?&]s=[1-9]/.test(path)?'season':
            /[?&]t=[1-9]/.test(path)?'studio':'root',
          report=window.__capsuleSeriesLastScan,
          timed=false;
      function recordMenuTiming(result,cache){
        if(timed||!report||!Array.isArray(report.menuTimings))return;
        timed=true;
        if(report.menuTimings.length<14)report.menuTimings.push({
          stage:pathType,ms:Math.max(0,Date.now()-requestStarted),
          result:result,cache:!!cache
        });
      }
      requestPathCounts[path]=(requestPathCounts[path]||0)+1;
      if(requestPathCounts[path]>2){
        this.doesNotAnswer(new Error('Источник вернул циклическое меню'));
        return;
      }
      var isRootRequest=path===this.requestParams(source),
          cacheKey=scopedSeriesMenuKey(path),
          cachedRoot=responseRead('series_html',cacheKey);
      if(cachedRoot&&!forceFresh){
        recordMenuTiming('hit',true);
        // Reuse short-lived, unsigned, account-scoped Skaz menus already
        // fetched by source comparison: no second server wait.
        setTimeout(function(){
          if(revision===requestRevision&&selected===balanser)
            self.parse(cachedRoot);
        },0);
        return;
      }
      var elapsed=false,
          limit=isRootRequest?16000:11000;
      // Lampa.Reguest timeout is transport-dependent. A real wall-clock
      // deadline prevents 20s+ spinners when a provider never calls back.
      var watchdog=setTimeout(function(){
        if(elapsed)return;
        elapsed=true;
        if(revision!==requestRevision||selected!==balanser)return;
        try{network.clear();}catch(ignore){}
        recordMenuTiming('timeout',false);
        self.doesNotAnswer(new Error('Истёк срок ожидания каталога серий'));
      },limit);
      if(network.timeout)network.timeout(limit);
      try{
        // Skaz may sign season URLs. Appending account parameters to an
        // already signed query invalidates its signature.
        var signedMenu=/(?:[?&](?:sig|signature|token|hash|hmac|expires|exp|auth)=)/i
          .test(String(url||''));
        network.native(signedMenu?url:account(url),function(html){
          if(elapsed)return;
          elapsed=true;clearTimeout(watchdog);
          if(revision===requestRevision&&selected===balanser){
            recordMenuTiming('response',false);
            responseRemember('series_html',cacheKey,html,25000);
            self.parse(html);
          }
        },function(error){
          if(elapsed)return;
          elapsed=true;clearTimeout(watchdog);
          if(revision===requestRevision&&selected===balanser){
            recordMenuTiming('error',false);
            self.doesNotAnswer(error);
          }
        },false,{dataType:'text',headers:skazAuthHeaders(url)});
      }catch(error){
        if(elapsed)return;
        elapsed=true;clearTimeout(watchdog);
        if(revision===requestRevision&&selected===balanser){
          recordMenuTiming('exception',false);
          self.doesNotAnswer(error);
        }
      }
    };
    // A single malformed data-json record must not hide every other episode.
    // One parse per response. Previous UI parsed and traversed the same HTML
    // twice (episodes and voice buttons), blocking lower-end TV WebViews.
    // Unavailable episodes are display-only, never enter playback candidates.
    function providerEpisodeUnavailable(row,disabled){
      var status=String(row.status||row.state||row.method||'').toLowerCase();
      return !!(disabled||row.upcoming===true||row.available===false||
        row.released===false||row.is_released===false||
        /^(?:soon|upcoming|unreleased|not_released|unavailable|disabled|not_available)$/.test(status)||
        /(?:скоро выйдет|ещ[её] не выш|ожидается|coming soon|not yet released)/i.test(String(row.text||'')));
    }
    this.parseProviderRows = function(str,baseUrl){
      var result={items:[],buttons:[],upcoming:[]};
      if(typeof str!=='string'||!str||str.length>4*1024*1024)return result;
      try{
        var root=skazSafeMenuRoot(str);
        root.find('.videos__button,.videos__item').each(function(){
          try{
            var item=$(this),raw=item.attr('data-json');
            if(raw&&raw.length>32768)return;
            var data=raw?JSON.parse(raw):{};
            if(!data||typeof data!=='object'||Array.isArray(data))return;
            // Skaz mirrors may issue relative links. Resolve against the
            // actual responding host, never a randomly selected global mirror.
            if(typeof data.url==='string'&&/^\/(?!\/)/.test(data.url)){
              var origin=/^https?:\/\/[^/?#]+/i.exec(
                String(baseUrl||activeContentUrl||source||Defined.localhost));
              if(!origin)return;
              data.url=origin[0]+data.url;
            }
            var button=item.is('.videos__button');
            var artwork=item.find('img').first(),
                artworkSrc=artwork.attr('data-src')||artwork.attr('data-original')||
                  artwork.attr('src')||item.attr('data-img')||item.attr('data-poster'),
                attrs=['data-still','data-screenshot','data-screen',
                  'data-thumbnail','data-thumb','data-preview','data-cover'],
                imageHints=[];
            if(artworkSrc)imageHints.push(artworkSrc);
            attrs.forEach(function(attr){
              var v=item.attr(attr)||artwork.attr(attr);
              if(v)imageHints.push(v);
            });
            // Some Skaz skins use CSS background-image for thumbnails
            // rather than an <img>; only extract static image URLs.
            [item.attr('style'),artwork.attr('style')].forEach(function(style){
              var match=String(style||'').slice(0,1024)
                .match(/background(?:-image)?\s*:[^;]*url\(\s*['"]?([^'")]+)['"]?\s*\)/i);
              if(match)imageHints.push(match[1]);
            });
            if(imageHints.length)
              data.__csoProviderImages=imageHints.slice(0,7);
            if(!data.still_path&&!data.img&&!data.image&&artworkSrc)
              data.still_path=posterThumbUrl(artworkSrc);
            var season=item.attr('s'),episode=item.attr('e'),title=item.text();
            if(!button&&(filmVoiceTitleBlocked(title)||
                filmVoiceFieldsBlocked(data)))return;
            if(!isEpisodeMedia(object.movie)&&!button){
              if(/\d+p/i.test(title)){
                if(!data.quality||typeof data.quality!=='object'){
                  data.quality={};data.quality[title]=data.url;
                }
                title=object.movie.title;
              }
              if(title==='По умолчанию')title=object.movie.title;
            }
            if(episode&&isFinite(Number(episode)))
              data.episode=parseInt(episode,10);
            if(season&&isFinite(Number(season)))
              data.season=parseInt(season,10);
            if(title)data.text=title;
            if(!button&&isEpisodeMedia(object.movie)&&balancerEpisodeNumber(data)&&
                providerEpisodeUnavailable(data,item.hasClass('disabled')||
                  item.hasClass('videos__item--disabled')||item.hasClass('unavailable')||
                  item.attr('aria-disabled')==='true'||item.attr('disabled')!=null)){
              result.upcoming.push(data);return;
            }
            if(!raw)return;
            data.active=item.hasClass('active')||item.hasClass('selected')||
              item.hasClass('videos__button--active')||
              item.attr('aria-selected')==='true'||
              item.attr('data-active')==='true'||
              data.active===true||data.active==='true'||data.active===1||
              data.selected===true||data.selected==='true'||data.selected===1;
            (button?result.buttons:result.items).push(data);
          }catch(error){/* reject this row only */}
        });
      }catch(error){/* bad response does not crash the component */}
      return result;
    };
    this.getFileUrl = function(file, call, waiting_rch) {
      var owner=this,revision=requestRevision,source=balanser,
          alternatives=file&&file.__csoEpisodeAlternatives;
      if(!file||!isEpisodeMedia(object.movie)||owner.__csoManualView||
          owner.__csoManualSource||(owner.getChoice(balanser).voice_manual&&!owner.__csoAutoNativeVoice))
        return owner.resolveEpisodeFile(file,call,waiting_rch);
      var candidates=[file].concat((Array.isArray(alternatives)?alternatives:[]).slice().sort(function(a,b){
        return Number(b.__csoVerifiedSource==='filmix')-Number(a.__csoVerifiedSource==='filmix');
      }).slice(0,2)),index=0,best=null,verified=[],failed=Object.create(null),completed=false;
      function stale(){
        return owner.__csoDead||revision!==requestRevision||source!==balanser;
      }
      function finish(){
        if(completed)return;
        if(stale()){completed=true;return call(false,{});}
        verified.sort(function(a,b){return better(a,b)?-1:better(b,a)?1:0;});
        best=verified.find(function(entry){
          var family=entry.candidate.__csoVerifiedSource||entry.candidate.__csoSupplementSource||source;
          return !failed[family];
        });
        if(!best){
          if(index<candidates.length)return attempt();
          completed=true;return call(false,{});
        }
        var family=best.candidate.__csoVerifiedSource||best.candidate.__csoSupplementSource||source,
            selected=filmQualityChoice(best.map),url=selected?selected.url:best.stream.url;
        csoCheckMediaUrl(url,best.details&&best.details.headers||best.stream.headers||{},function(result,status){
          if(completed)return;
          if(stale()){completed=true;return call(false,{});}
          window.__capsulePlaybackRecovery={media:'series',source:family,stage:'link_'+result,status:status};
          if(result==='broken'){
            failed[family]=true;
            csoAdaptiveNote('series',family,String(object.movie.id||object.movie.imdb_id||'')+'|'+file.season+'|'+file.episode,false,0);
            return finish();
          }
          completed=true;
        var details=Object.assign({},best.details||{},{
          __csoComparedStream:true,__csoActualVoice:best.voice,
          __csoActualSource:best.candidate.__csoVerifiedSource||
            best.candidate.__csoSupplementSource||source,
          quality:best.map||{},__csoActualHeight:best.height
        });
        window.__capsuleEpisodeWinner={
          source:details.__csoActualSource,height:best.height,
          candidates:index,season:Number(file.season)||0,episode:Number(file.episode)||0};
        return call(best.stream,details);
        });
      }
      function better(a,b){
        if(!b)return true;
        return a.language>b.language||
          (a.language===b.language&&(a.height>b.height||
            (a.height===b.height&&a.rank>b.rank)));
      }
      function attempt(){
        if(stale())return call(false,{});
        if(index>=candidates.length)return finish();
        var candidate=candidates[index++],settled=false;
        if(failed[candidate.__csoVerifiedSource||candidate.__csoSupplementSource||source])return attempt();
        owner.resolveEpisodeFile(candidate,function(stream,details){
          if(settled)return;settled=true;
          if(stale())return call(false,{});
          stream=filmNormalizeStream(stream,candidate);
          if(stream&&filmValidUrl(String(stream.url||'').split(' or ')[0],false)){
            var map=filmStreamQuality(stream,details),
                actual=filmQualityChoice(map),
                height=actual?actual.height:filmDeclaredQuality(stream).height,
                voice=csoSeriesTrackLabel(stream)||candidate.__csoExpectedVoice||csoSeriesTrackLabel(candidate)||
                  (candidate.__csoSupplementSource?'':owner.getChoice(balanser).voice_name)||'',
                language=filmLanguagePriority(candidate,voice,stream),
                rank=filmVoiceRankAtSource(candidate.__csoVerifiedSource||source,voice);
            if(language>=0&&rank>=0&&(!filmMinimumQuality()||
                 height>=filmMinimumQuality()&&height<=filmQualityCeiling())){
              var found={candidate:candidate,stream:stream,details:details,
                map:map,height:height,language:language,voice:voice,rank:rank};
              verified.push(found);
               if(better(found,best))best=found;
            }
          }
          if(best&&!failed[best.candidate.__csoVerifiedSource||best.candidate.__csoSupplementSource||source]&&best.height>=filmQualityCeiling())return finish();
          if(best&&index>=2)return finish();
          attempt();
        },waiting_rch);
      }
      attempt();
    };
    this.resolveEpisodeFile = function(file, call, waiting_rch) {
	  var _this = this;
      if(!file||!file.url){if(typeof call==='function')call(false,{});return;}
      var actualSource=file.__csoVerifiedSource||file.__csoSupplementSource||balanser,
          gap=this.__csoGapPlan;
      if(!file.__csoSupplementSource&&!file.__csoVerifiedSource&&gap&&gap.seasons){
        Object.keys(gap.seasons).some(function(number){
          var alt=gap.seasons[number];
          if(alt&&filmSkazUrl(alt.url)===filmSkazUrl(activeContentUrl)){
            actualSource=alt.source;return true;
          }
          return false;
        });
      }
      if(!sources[actualSource]||isEpisodeMedia(object.movie)&&
          !seriesSourceEnabled(actualSource)){
        if(typeof call==='function')call(false,{});
        return;
      }
      var selectedProvider={balanser:actualSource,
        name:sources[actualSource]&&sources[actualSource].name};
      var nativeVoice=this.__csoAutoNativeVoice,
          chosenVoice=file.__csoSupplementSource?(file.__csoExpectedVoice||csoSeriesTrackLabel(file)||''):(file.__csoExpectedVoice||
            (nativeVoice&&nativeVoice.source===actualSource?
              nativeVoice.voice:'')||file.voice_name||
            this.getChoice(balanser).voice_name||'');
      // The episode card's visible voice_name is rewritten on paint.
      // Never treat that synthetic label as provider evidence.
      var sourceTrack=Object.prototype.hasOwnProperty.call(file,
        '__csoOriginalVoice')?file.__csoOriginalVoice:csoSeriesTrackLabel(file);
      // This trace is provider metadata, never a claim about the actual
      // soundtrack in an opaque file. Visible without URLs or account data.
      var mediaVoiceTrace=isEpisodeMedia(object.movie)?{
        source:actualSource,
        voice:String(chosenVoice||'').slice(0,64),
        declaredTrack:String(sourceTrack||'').slice(0,64),
        expected:'',observed:'',
        expectedSeason:Number(file.__csoExpectedSeason||0),
        requestedSeason:Number(file.season||0),
        directVoice:/(?:[?&])voice=/i.test(String(file.url||'')),
        result:'metadata_only'
      }:null;
      if(mediaVoiceTrace)window.__capsuleLastDubValidation=mediaVoiceTrace;
      if(nativeVoice&&actualSource===nativeVoice.source&&
          (actualSource==='rezka'||actualSource==='hdrezka')){
        // The native route still needs an exact translator/season/episode
        // match. It must never fall back to a default t after navigation.
        var nativeEpisode=csoRezkaMovieCallUrl(file.url,
          nativeVoice.voiceId,file.season,file.episode);
        if(mediaVoiceTrace){
          mediaVoiceTrace.expected=nativeVoice.voiceId||'';
          mediaVoiceTrace.observed=csoRezkaTranslationId(file.url);
        }
        if(file.method!=='call'||!nativeEpisode){
          if(mediaVoiceTrace)mediaVoiceTrace.result='native_route_mismatch';
          if(Lampa.Noty&&Lampa.Noty.show)
            Lampa.Noty.show('Серия не относится к выбранной озвучке');
          if(typeof call==='function')call(false,{});
          return;
        }
      }
      if(file.__csoExpectedVoice&&sourceTrack&&
         !csoSeriesVoiceCompatible(file.__csoExpectedVoice,sourceTrack)){
        if(mediaVoiceTrace)mediaVoiceTrace.result='declared_mismatch';
        if(Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show('Источник вернул другую озвучку. Выберите другую версию.');
        if(typeof call==='function')call(false,{});
        return;
      }
      var verifiedRezka=isEpisodeMedia(object.movie)&&
        (actualSource==='rezka'||actualSource==='hdrezka')&&
        !!(file.__csoExpectedVoice||file.__csoExpectedVoiceId);
      var safeEpisodeUrl=String(file.url||''),dubCheck=mediaVoiceTrace;
      if(verifiedRezka){
        dubCheck.expected=String(file.__csoExpectedVoiceId||'');
        dubCheck.observed=csoRezkaTranslationId(file.url);
        dubCheck.result='checking';
        // Validate the exact /movie call emitted by the selected studio's
        // season menu. Manual mode works with that raw URL; automatic mode
        // must not silently transform it into a different stream request.
        safeEpisodeUrl=file.method==='call'?
          csoRezkaMovieCallUrl(file.url,file.__csoExpectedVoiceId,
            file.__csoExpectedSeason||file.season,file.episode):'';
        if(!safeEpisodeUrl){
          dubCheck.result='rejected_mismatch';
          if(Lampa.Noty&&Lampa.Noty.show)
            Lampa.Noty.show('Rezka: ссылки серии не соответствуют выбранной озвучке');
          if(typeof call==='function')call(false,{});
          return;
        }
        dubCheck.result='validated_provider_route';
      }
      if(mediaVoiceTrace){
        mediaVoiceTrace.mode=nativeVoice&&nativeVoice.source===actualSource?
          'automatic_native':this.getChoice(balanser).voice_manual?
            'manual':'automatic';
        mediaVoiceTrace.routeUnchanged=safeEpisodeUrl===String(file.url||'');
        // Compare caller routes after an auto start and a manual restart
        // of the SAME episode. Keep no URL, voice path, account token, or
        // soundtrack fingerprint in diagnostic memory.
        var routeKey=Lampa.Utils.hash(String(object.movie.id||
          object.movie.original_name||object.movie.original_title||'')+
          '|'+String(file.season||'')+'|'+String(file.episode||''));
        var compare=window.__capsuleDubRouteComparison;
        if(!compare||compare.key!==routeKey)
          compare={key:routeKey,auto:null,manual:null};
        var routeInfo={source:actualSource,
          hash:Lampa.Utils.hash(String(safeEpisodeUrl||''))};
        compare[mediaVoiceTrace.mode==='manual'?'manual':'auto']=routeInfo;
        compare.compared=!!(compare.auto&&compare.manual);
        compare.same=compare.compared&&
          compare.auto.source===compare.manual.source&&
          compare.auto.hash===compare.manual.hash;
        window.__capsuleDubRouteComparison=compare;
        mediaVoiceTrace.routeCompared=compare.compared;
        mediaVoiceTrace.sameAsManual=compare.same;
      }
      if(!filmPlaybackAllowed(selectedProvider,file,chosenVoice,
          null,false,this.__csoManualView)){
        if(Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show('Источник или озвучка отключены настройками Capsule Online');
        if(typeof call==='function')call(false,{});
        return;
      }
      if(isEpisodeMedia(object.movie)){
        var preferred=this.getChoice(),voice=file.__csoSupplementSource?chosenVoice:String(file.voice_name||
            file.translate_voice||(preferred&&preferred.voice_name)||file.text||'');
        if(!languageAccepted(file,voice)&&!(file.__csoDeferredLanguage&&file.method==='call')){
          if(Lampa.Noty&&Lampa.Noty.show)
            Lampa.Noty.show('Язык выбранного видео не соответствует настройке. Выберите другую озвучку.');
          if(typeof call==='function')call(false,{});
          return;
        }
      }
	  
      if(!verifiedRezka&&Lampa.Storage.field('player') !== 'inner' &&
          file.stream && Lampa.Platform.is('apple')){
		  var newfile = Lampa.Arrays.clone(file);
		  newfile.method = 'play';
		  newfile.url = file.stream;
		  call(newfile, {});
	  }
      else if (file.method == 'play') {
        if(!filmPlaybackAllowed(selectedProvider,file,chosenVoice,file,true,
            this.__csoManualView))
          return call(false,{});
        call(file, {});
      }
      else {
        Lampa.Loading.start(function() {
          Lampa.Loading.stop();
          Lampa.Controller.toggle('content');
          network.clear();
        });
        // Link signing can take longer than the incremental catalog check.
        if(network.timeout)network.timeout(14500);
        if(!csoSafeAutoTarget(safeEpisodeUrl)||!skazCredentialTarget(filmSkazUrl(safeEpisodeUrl))){Lampa.Loading.stop();return call(false,{});}
        var signed=/(?:[?&](?:sig|signature|token|hash|hmac|expires|exp|auth)=)/i
          .test(safeEpisodeUrl);
        network["native"](signed?safeEpisodeUrl:account(safeEpisodeUrl), function(json) {
            if(!json||typeof json!=='object'){
              if(dubCheck)dubCheck.result='bad_server_response';
              if(isEpisodeMedia(object.movie)&&!_this.__csoManualView&&!_this.__csoManualSource)
                csoAdaptiveNote('series',actualSource,String(object.movie.id||object.movie.imdb_id||'')+'|'+file.season+'|'+file.episode,false,0);
              Lampa.Loading.stop();
              return call(false,{});
            }
            if(json.rch){
                window.__capsulePlaybackRecovery={media:isEpisodeMedia(object.movie)?'series':'movie',source:actualSource,stage:'rch_unavailable'};
                Lampa.Loading.stop();
                return call(false,{});
            }
			else{
				Lampa.Loading.stop();
                if(dubCheck)dubCheck.result=json.url?'server_stream':'no_stream';
                if(isEpisodeMedia(object.movie)&&!_this.__csoManualView&&!_this.__csoManualSource&&!filmValidUrl(json.url,false))
                  csoAdaptiveNote('series',actualSource,String(object.movie.id||object.movie.imdb_id||'')+'|'+file.season+'|'+file.episode,false,0);
                if(file.__csoExpectedVoice&&!csoSeriesVoiceCompatible(
                     file.__csoExpectedVoice,csoSeriesTrackLabel(json))){
                  if(Lampa.Noty&&Lampa.Noty.show)
                    Lampa.Noty.show('Поток подтвердил другую озвучку — запуск отменён');
                  return call(false,{});
                }
                if(isEpisodeMedia(object.movie)&&filmLanguagePriority(file,chosenVoice,json)<0){
                  if(dubCheck)dubCheck.result='language_unconfirmed';
                  return call(false,{});
                }
                if(!filmPlaybackAllowed(selectedProvider,file,chosenVoice,json,true,
                    _this.__csoManualView)){
                  if(Lampa.Noty&&Lampa.Noty.show)
                    Lampa.Noty.show('Источник не подтвердил разрешённую озвучку');
                  return call(false,{});
                }
				if(isEpisodeMedia(object.movie)&&!_this.__csoManualView&&!_this.__csoManualSource&&filmValidUrl(json.url,false)){
                  var actualQuality=filmEffectiveQuality(null,json).height;
                  csoAdaptiveNote('series',actualSource,String(object.movie.id||object.movie.imdb_id||'')+'|'+file.season+'|'+file.episode,true,actualQuality);
                  csoAdaptivePromote('series',actualSource,actualQuality);
                }
                call(json, json);
			}
        }, function() {
          if(dubCheck)dubCheck.result='network_error';
          if(isEpisodeMedia(object.movie)&&!_this.__csoManualView&&!_this.__csoManualSource)
            csoAdaptiveNote('series',actualSource,String(object.movie.id||object.movie.imdb_id||'')+'|'+file.season+'|'+file.episode,false,0);
          Lampa.Loading.stop();
          call(false, {});
        }, false, {
			headers: skazAuthHeaders(safeEpisodeUrl)
            });
      }
    };
    this.toPlayElement = function(file) {
      // Android serializes thumbnail URLs. Lazy WebView img.src is not
      // reliable: unvisited episode rows are intentionally not decoded.
      var poster=episodePoster(),thumbnail=posterThumbUrl(
        file.__csoPlaylistArtwork||
        (file.__csoSourceStillInvalid?'':(
          file.still_path||file.img||file.image||file.thumb))||
        (!file.__csoThumbnail?file.thumbnail:'')||'')||poster;
      var playbackCard=object.movie;
      if(poster&&!playbackCard.poster_path&&!playbackCard.poster)
        playbackCard=Object.assign({},playbackCard,{
          // TMDB.image prefixes poster_path; an absolute Skaz URL belongs
          // in img/thumbnail instead, or the native image URL becomes invalid.
          poster_path:/^https?:\/\//i.test(poster)?'':poster,
          poster:poster,img:poster});
      var play = {
        title: file.title,
        card: playbackCard,
        url: file.url,
        quality: file.qualitys,
        timeline: file.timeline,
        subtitles: file.subtitles,
		segments: file.segments,
        callback: file.mark,
		season: file.season,
		episode: file.episode,
		voice_name: file.voice_name,
        thumbnail:thumbnail,
        poster:poster||thumbnail
      };
      return play;
    };
    this.orUrlReserve = function(data) {
      if (data.url && typeof data.url == 'string' && data.url.indexOf(" or ") !== -1) {
        var urls = data.url.split(" or ");
        data.url = urls[0];
        data.url_reserve = urls[1];
      }
    };
    this.setDefaultQuality = function(data) {
      var map=data&&data.quality;
      var minimum=filmMinimumQuality();
      if(!map||typeof map!=='object'||Array.isArray(map)){
        if(isEpisodeMedia(object.movie)&&automaticSelectionEnabled()&&
            !this.__csoManualView)
          window.__capsuleSeriesQualityLastDecision={
            provider:balanser,available:[],selected:0,
            status:'unlabelled',ceiling:filmQualityCeiling()
          };
        return !minimum||filmQualityHeight(data&&(
          data.quality_label||data.__capsuleQuality||data.text||''))>=minimum;
      }
      if(isEpisodeMedia(object.movie)&&automaticSelectionEnabled()&&
          !this.__csoManualView){
        // Do not inherit a stale Lampa "720p" default when the same
        // signed episode provides 1080p or 2160p under the user ceiling.
        var chosen=filmQualityChoice(map);
        window.__capsuleSeriesQualityLastDecision={
          provider:balanser,
          available:filmQualityOptions(map).map(function(q){
            return q.height;
          }).slice(0,12),
          selected:chosen?chosen.height:0,
          status:chosen?'labelled':'unlabelled',
          ceiling:filmQualityCeiling()
        };
        if(chosen){
          data.url=chosen.url;data.__capsuleQuality=chosen.label;
          data.quality=filmOrderedQuality(map);
          this.orUrlReserve(data);
          return true;
        }
        // Unlabelled stream is not proof of sufficient minimum quality.
        return !minimum;
      }
      if(minimum){
        var best=filmQualityChoice(map);
        if(!best)return false;
        data.url=best.url;data.__capsuleQuality=best.label;
        data.quality=filmOrderedQuality(map);
        this.orUrlReserve(data);
        return true;
      }
      var target=Number(Lampa.Storage.field('video_quality_default'))||0;
      Object.keys(map).forEach(function(label){
        var url=map[label];
        if(typeof url!=='string')return;
        if(parseInt(label,10)===target){
          data.url=url;this.orUrlReserve(data);
        }
        if(url.indexOf(' or ')!==-1)map[label]=url.split(' or ')[0];
      },this);
      return true;
    };
    // Android.openPlayer serializes only playlist items with STRING URLs.
    // Alloha often provides method:'call' with no direct stream per episode.
    // Resolve those signed calls before opening a native/external player.
    this.prepareExternalPlaylist = function(playlist,done){
      var owner=this,needs=playlist.filter(function(cell){
        return cell&&cell.__capsuleEpisode&&!filmValidUrl(cell.url,false);
      });
      if(!needs.length)return done(playlist);
      var sourceBefore=balanser,revisionBefore=requestRevision;
      var next=0,active=0,finished=0,closed=false;
      var timer=setTimeout(finish,30000);
      function finish(){
        if(closed)return;
        closed=true;clearTimeout(timer);
        if(sourceBefore!==balanser||revisionBefore!==requestRevision)return;
        var available=playlist.filter(function(cell){
          return cell&&filmValidUrl(cell.url,false);
        });
        if(available.length!==playlist.length&&Lampa.Noty&&Lampa.Noty.show)
          Lampa.Noty.show('Плейлист: '+available.length+' из '+playlist.length+
            ' серий. Не все ссылки доступны.');
        done(available);
      }
      function pump(){
        if(closed)return;
        while(active<5&&next<needs.length){
          (function(cell){
            active++;
            owner.getFileUrl(cell.__capsuleEpisode,function(stream,response){
              active--;finished++;
              if(closed)return;
              if(stream&&filmValidUrl(stream.url,false)){
                response=response||{};
                cell.url=stream.url.split(' or ')[0];
                cell.headers=response.headers||stream.headers;
                cell.quality=csoResolvedStreamQuality(
                  cell.__capsuleEpisode,stream,response);
                cell.subtitles=stream.subtitles||cell.subtitles;
                cell.segments=response.segments||stream.segments;
                owner.orUrlReserve(cell);
                if(owner.setDefaultQuality(cell)===false)cell.url='';
              }else cell.url='';
              if(finished===needs.length)return finish();
              pump();
            },true);
          })(needs[next++]);
        }
        if(finished===needs.length)finish();
      }
      pump();
    };
    this.displayGapFilled = function(videos,onRecovered){
      var owner=this,plan=this.__csoGapPlan,
          original=Array.isArray(videos)?videos:[],
          first=original[0]||{},season=Number(first.season||
            first.season_number||0)||this.activeSeriesSeasonNumber(),
          sourceAtStart=balanser,revision=requestRevision;
      if(this.__csoManualView||
          this.__csoManualSource||(this.getChoice(balanser).voice_manual&&!this.__csoAutoNativeVoice)||
          !automaticSelectionEnabled()||!season)
        return typeof onRecovered==='function'?onRecovered(false):this.display(original);
      var current=filmSkazUrl(activeContentUrl),
          activeVoice=first.__csoExpectedVoice||this.getChoice(balanser).voice_name||'',
          routes=(plan&&plan.routes&&plan.routes[season]||[]).slice(),
          backup=plan&&plan.seasons&&plan.seasons[season],seen=Object.create(null);
      if(backup)routes.push(backup);
      var comparisonOrder=seriesAutoOrder();
      if(typeof onRecovered==='function')comparisonOrder=comparisonOrder.concat(seriesCatalogOrder());
      comparisonOrder.forEach(function(key){
        if(key===sourceAtStart||!sources[key]||!seriesSourceEnabled(key)||
            routes.some(function(r){return r&&r.source===key&&r.url&&filmSkazUrl(r.url)!==current;}))return;
        var native=owner.__csoNativeSeriesRoutes&&owner.__csoNativeSeriesRoutes[key]||
          (key==='filmix'?owner.__csoNativeFilmixRoutes:null),url=native&&native[season];
        routes.push({source:key,url:url||owner.requestParams(sources[key].url),
          voice:'',nativeUnverified:true,fromRoot:!url});
      });
      routes=routes.filter(function(r){
        return r&&r.source!==sourceAtStart&&(r.voice||r.nativeUnverified)&&sources[r.source]&&seriesSourceEnabled(r.source)&&
          skazCredentialTarget(filmSkazUrl(r.url))&&csoSafeAutoTarget(r.url)&&
          !filmVoiceBlocked(r.voice)&&(r.nativeUnverified||languageAccepted({voice_name:r.voice},r.voice))&&
          filmSkazUrl(r.url)!==current;
      }).sort(function(a,b){
        function rank(r){
          return (r.source==='filmix'?100000:0)+
            (activeVoice&&csoSeriesVoiceCompatible(activeVoice,r.voice)?10000:0)+
            (Number(r.declaredHeight)||0);
        }
        return rank(b)-rank(a);
      }).filter(function(r){
        if(seen[r.source])return false;
        seen[r.source]=true;return true;
      }).slice(0,2).map(function(route){return Object.assign({},route);});
      var scan=window.__capsuleSeriesLastScan;
      if(scan)scan.episodeComparison={season:season,requested:routes.map(function(r){return r.source;}),rows:Object.create(null),accepted:Object.create(null),rejected:Object.create(null),menus:Object.create(null)};
      if(!routes.length)return typeof onRecovered==='function'?onRecovered(false):this.display(original);
      var remaining=routes.length,results=new Array(routes.length),future=[];
      function numberOf(row){
        var n=balancerEpisodeNumber(row);
        if(n)return n;
        if(!row||!['call','play'].includes(row.method))return 0;
        var label=String(row.text||row.title||row.name||'').trim(),
            match=label.match(/^0*(\d{1,3})\s*(?:-?\s*(?:я|й)\s*)?(?:серия|эпизод|episode|ep\.?)?\s*$/i)||
              label.match(/^S\d{1,2}E(\d{1,3})$/i),
            urlMatch=String(row.url||'').match(/[?&](?:e|episode|episode_number)=0*(\d{1,3})(?=[&#]|$)/i);
        n=Number((match&&match[1])||(urlMatch&&urlMatch[1])||0);
        return n>0&&n<=500?n:0;
      }
      function qualityOf(row){
        var q=filmQualityChoice(filmStreamQuality(row,null));
        return q?q.height:Math.min(filmQualityCeiling(),filmDeclaredQuality(row).height||row.__csoRouteHeight||0);
      }
      function playable(row){
        return row&&(row.method==='play'||row.method==='call')&&
          filmValidUrl(row.url,row.method==='call')&&
          (row.method!=='call'||(csoSafeAutoTarget(row.url)&&
            skazCredentialTarget(filmSkazUrl(row.url))));
      }
      function finish(){
        if(owner.__csoDead||sourceAtStart!==balanser||revision!==requestRevision){if(typeof onRecovered==='function')onRecovered(false,true);return;}
        var found=Object.create(null),merged=original.slice();
        original.forEach(function(row,i){
          var n=numberOf(row);if(n&&found[n]===undefined)found[n]=i;
        });
        results.forEach(function(rows,idx){
          var route=routes[idx];
          if(scan)scan.episodeComparison.rows[route.source]=(rows||[]).length;
          (rows||[]).forEach(function(row){
            var n=numberOf(row),rowSeason=Number(row.season||row.season_number||row.seasonNumber||row.s||0)||
                balancerArtSeasonFromUrl(row.url),
                label=csoSeriesTrackLabel(row),voiceName=label||route.voice||'',
                voiceId=route.voiceId||'',reason='';
            // Native Rezka rows must prove their original t/s/e identity.
            // Never borrow the selected Alloha studio or rewrite a query.
            if(route.nativeUnverified&&(route.source==='hdrezka'||route.source==='rezka')&&
                row.method==='call')voiceId=csoRezkaTranslationId(row.url)||'';
            var normalized=Object.assign({},row,{episode:n,season:rowSeason||season});
            var evidence=trackLanguage(row,voiceName,null),
                deferred=row.method==='call'&&!evidence.lang&&!evidence.conflict;
            if(!playable(row))reason='не поток';
            else if(!n)reason='нет номера серии';
            else if(rowSeason&&rowSeason!==season||route.fromRoot&&!rowSeason)reason='сезон не подтверждён';
            else if(!route.nativeUnverified&&!csoSeriesVoiceCompatible(route.voice,label))reason='другая озвучка';
            else if(!languageAccepted(row,voiceName)&&!deferred)reason='язык';
            else if(!csoSeriesEpisodeRouteMatches(normalized,{number:season,source:route.source,voiceId:voiceId}))reason='маршрут серии';
            else if(!filmPlaybackAllowed({balanser:route.source},row,voiceName,row,row.method==='play',false))reason='ограничение озвучки или рекламы';
            if(reason){
              if(scan){var rejects=scan.episodeComparison.rejected[route.source]||
                (scan.episodeComparison.rejected[route.source]=Object.create(null));
                rejects[reason]=(rejects[reason]||0)+1;}
              return;
            }
            if(scan)scan.episodeComparison.accepted[route.source]=(scan.episodeComparison.accepted[route.source]||0)+1;
            var candidate=Object.assign({},row,{
              season:season,episode:n,__csoSupplementSource:route.source,
              __csoVerifiedSource:route.source,__csoExpectedVoice:voiceName,
              __csoExpectedVoiceId:voiceId,__csoExpectedSeason:season,
              __csoDeferredLanguage:deferred,__csoUnverifiedVoice:!voiceName,
              __csoRouteHeight:Number(route.declaredHeight)||0,
              voice_name:label||voiceName
            });
            if(found[n]===undefined){
              found[n]=merged.length;merged.push(candidate);return;
            }
            var index=found[n],previous=merged[index],
                voice=previous.__csoExpectedVoice||csoSeriesTrackLabel(previous)||activeVoice;
            if(filmSkazUrl(previous.url)===filmSkazUrl(candidate.url))return;
            var prevLanguage=filmLanguagePriority(previous,voice),nextLanguage=filmLanguagePriority(candidate,voiceName);
            var others=(previous.__csoEpisodeAlternatives||[]).slice(),
                previousCopy=Object.assign({},previous,{__csoVerifiedSource:previous.__csoVerifiedSource||previous.__csoSupplementSource||sourceAtStart});
            delete previousCopy.__csoEpisodeAlternatives;
            if(!playable(previous)||(!deferred&&nextLanguage>=prevLanguage&&qualityOf(candidate)>qualityOf(previous))){
              candidate.__csoEpisodeAlternatives=[previousCopy].concat(others)
                .filter(playable).slice(0,2);
              merged[index]=candidate;
            }else if(!others.some(function(x){
              return filmSkazUrl(x.url)===filmSkazUrl(candidate.url);
            })){
              merged[index]=Object.assign({},previous,{
                __csoEpisodeAlternatives:others.concat(candidate).slice(0,2)
              });
            }
          });
        });
        var menu=owner.__csoUpcomingMenu,
            existing=menu&&menu.revision===revision&&menu.source===sourceAtStart?menu.rows||[]:[];
        owner.__csoUpcomingMenu={revision:revision,source:sourceAtStart,
          rows:existing.concat(future).slice(0,500)};
        merged.sort(function(a,b){return numberOf(a)-numberOf(b);});
        if(typeof onRecovered==='function'){
          if(!merged.length)return onRecovered(false);
          owner.display(merged);return onRecovered(true);
        }
        owner.display(merged);
      }
      routes.forEach(function(route,index){
        var done=false,req=new Network(),timer=setTimeout(function(){settle([]);},3600),
            followed=0,visited=Object.create(null);
        function read(url){
          visited[url]=true;
          var cached=typeof onRecovered==='function'?null:responseRead('series_html',scopedSeriesMenuKey(url));
          if(typeof cached==='string')return parse(cached);
          if(req.timeout)req.timeout(2200);
          var signed=/(?:[?&](?:sig|signature|token|hash|hmac|expires|exp|auth)=)/i.test(url);
          req.native(signed?url:account(url),parse,function(){settle([]);},false,
            {dataType:'text',headers:skazAuthHeaders(url)});
        }
        function parse(html){
          if(done)return;
          if(typeof html!=='string'||html.length>4*1024*1024)return settle([]);
          var parsed=owner.parseProviderRows(html,route.url),
              rows=parsed.items||[],buttons=parsed.buttons||[],
              active=buttons.find(function(b){return b.active&&
                filmVoiceIdentityKnown(b.voice_name||b.text||'');});
          if(scan)scan.episodeComparison.menus[route.source]=(scan.episodeComparison.menus[route.source]||0)+1;
          if(route.nativeUnverified&&active){
            var name=String(active.voice_name||active.text||'').trim();
            if(name&&!filmVoiceBlocked(name)&&languageAccepted(active,name))
              route.voice=name;
          }
          if(!route.fromRoot){
            (parsed.upcoming||[]).forEach(function(row){
              var n=numberOf(row),sid=Number(row.season||row.season_number)||season;
              if(n&&sid===season)future.push(Object.assign({},row,{season:season,episode:n}));
            });
          }
          var matching=rows.filter(function(row){
            return playable(row)&&numberOf(row)&&(!route.fromRoot||
              (Number(row.season||row.season_number||row.s)||balancerArtSeasonFromUrl(row.url))===season);
          });
          if(matching.length||followed>=3)return settle(rows);
          // A direct season menu can advertise rows without explicit season;
          // a root menu cannot. Preserve rejected rows for diagnostics.
          function folderSeason(row){
            var label=String(row.text||''),m=label.match(/(?:сезон|season|сез\.)\s*[:№#. -]*(\d{1,2})/i)||
              label.match(/^(\d{1,2})\s*(?:-?й\s*)?(?:сезон|season)/i);
            return Number(row.season_number||row.season||row.s||(m&&m[1])||0)||balancerArtSeasonFromUrl(row.url);
          }
          var exact=rows.concat(buttons).find(function(row){
            var url=filmSkazUrl(row.url);
            return row.method==='link'&&folderSeason(row)===season&&
              !visited[url]&&skazCredentialTarget(url)&&csoSafeAutoTarget(url);
          });
          if(exact){
            route.fromRoot=false;followed++;route.url=filmSkazUrl(exact.url);
            try{read(route.url);}catch(error){settle([]);}
            return;
          }
          var choices=buttons.concat(rows).filter(function(b){
            var name=String(b.voice_name||b.text||'').trim(),url=filmSkazUrl(b.url);
            return b.method==='link'&&!visited[url]&&!folderSeason(b)&&
              skazCredentialTarget(url)&&csoSafeAutoTarget(url)&&
              !filmVoiceBlocked(name)&&
              (filmQualityHeight(name)>0||filmVoiceIdentityKnown(name)||/^(?:озвучки|переводы|качество|сезоны)$/i.test(name))&&
              languageAccepted(b,name);
          }).sort(function(a,b){
            return filmQualityHeight(b.text)-filmQualityHeight(a.text)||
              filmVoiceRankAtSource('filmix',b.voice_name||b.text)-
              filmVoiceRankAtSource('filmix',a.voice_name||a.text);
          });
          if(!choices.length){
            var lone=rows.filter(function(b){var u=filmSkazUrl(b.url);return b.method==='link'&&!b.similar&&!folderSeason(b)&&!visited[u]&&skazCredentialTarget(u)&&csoSafeAutoTarget(u)&&!filmVoiceBlocked(b.text);});
            if(lone.length===1)choices=lone;
          }
          if(!choices.length)return settle(rows);
          var next=choices[0],name=String(next.voice_name||next.text||'');
          if(filmQualityHeight(name))route.declaredHeight=filmQualityHeight(name);
          else if(filmVoiceIdentityKnown(name)&&! /^(?:озвучки|озвучка|переводы|перевод|качество|сезоны|seasons|выбор озвучки)$/i.test(name))route.voice=name;
          followed++;route.url=filmSkazUrl(next.url);
          try{read(route.url);}catch(error){settle([]);}
        }
        function settle(rows){
          if(done)return;done=true;clearTimeout(timer);
          try{req.clear();}catch(ignore){}
          results[index]=rows;
          if(--remaining===0)finish();
        }
        try{
          read(route.url);
        }catch(error){settle([]);}
      });
    };
    // Recover the selected season directly, without requiring a complete
    // verified index. A missing season menu cannot prove that the title is absent.
    this.tryNativeSeasonRecovery=function(done){
      if(!isEpisodeMedia(object.movie)||this.__csoManualView||this.__csoManualSource||
          object.lampac_custom_select||!automaticSelectionEnabled()||
          (this.getChoice(balanser).voice_manual&&!this.__csoAutoNativeVoice))return false;
      var owner=this,season=this.activeSeriesSeasonNumber(),
          key=String(balanser)+'|'+season;
      var attempted=this.__csoNativeRecoveryTried||(this.__csoNativeRecoveryTried=Object.create(null));
      if(attempted[key]||Object.keys(attempted).length>=6)return false;
      attempted[key]=true;
      // A previous successful comparison may have cached a now-empty menu.
      delete responseMemory[responseCacheKey('series_html',scopedSeriesMenuKey(activeContentUrl))];
      var diag=window.__capsuleSeriesLastScan;
      if(diag)diag.nativeRecovery={source:balanser,season:season,status:'checking'};
      this.displayGapFilled([],function(ok,stale){
        if(stale||owner.__csoDead)return;
        if(diag)diag.nativeRecovery.status=ok?'episodes_found':'no_episodes';
        if(!ok&&typeof done==='function')done();
      });
      return true;
    };
    // Fatal internal-player errors must retry the same episode on a distinct
    // provider, never jump to the next episode or reuse the failed URL.
    this.attachEpisodeRecovery = function(play,file,details){
      var owner=this,initialSource=details&&details.__csoActualSource||
        file.__csoVerifiedSource||file.__csoSupplementSource||balanser;
      if(!isEpisodeMedia(object.movie)||owner.__csoManualView||owner.__csoManualSource||
          (owner.getChoice(balanser).voice_manual&&!owner.__csoAutoNativeVoice)||
          !automaticSelectionEnabled()||!Lampa.Player.playdata||typeof Lampa.Player.close!=='function')return;
      var alternatives=[file].concat(file.__csoEpisodeAlternatives||[]),failed=Object.create(null),busy=false,attempts=0,
          activeSource=initialSource,revision=requestRevision,season=Number(file.season)||0,episode=Number(file.episode)||0;
      function family(row){return row.__csoVerifiedSource||row.__csoSupplementSource||balanser;}
      function current(work){return !owner.__csoDead&&revision===requestRevision&&Lampa.Player.playdata()===work;}
      play.error=function(work){
        if(busy||attempts>=2||!current(work)||!automaticSelectionEnabled())return;
        busy=true;failed[activeSource]=true;
        csoAdaptiveNote('series',activeSource,String(object.movie.id||object.movie.imdb_id||'')+'|'+season+'|'+episode,false,0);
        window.__capsulePlaybackRecovery={media:'series',source:activeSource,stage:'fatal_player_error',season:season,episode:episode};
        function next(){
          if(!current(work)){busy=false;return;}
          var candidate=alternatives.find(function(row){return row&&!failed[family(row)]&&seriesSourceEnabled(family(row));});
          if(!candidate||attempts>=2){busy=false;window.__capsulePlaybackRecovery.stage='no_episode_reserve';return;}
          var source=family(candidate);failed[source]=true;attempts++;
          owner.resolveEpisodeFile(candidate,function(raw,response){
            if(!current(work)){busy=false;return;}
            var stream=filmNormalizeStream(raw,candidate);response=response||{};
            if(!stream||!filmQualityMeetsMinimum(candidate.method==='play'?candidate:null,stream,true))return next();
            var replacement=Object.assign({},work,{url:stream.url,quality:filmStreamQuality(candidate.method==='play'?candidate:null,stream)||{},
              headers:response.headers||stream.headers||{},subtitles:stream.subtitles||[],segments:response.segments||candidate.segments||[],
              subtitles_call:response.subtitles_call||stream.subtitles_call||'',voice_name:candidate.__csoExpectedVoice||candidate.voice_name||'',
              hls_manifest_timeout:response.hls_manifest_timeout||stream.hls_manifest_timeout});
            delete replacement.url_reserve;delete replacement.vast_url;delete replacement.vast_msg;
            owner.orUrlReserve(replacement);
            if(owner.setDefaultQuality(replacement)===false)return next();
            delete replacement.url_reserve;activeSource=source;
            window.__capsulePlaybackRecovery.stage='alternate_selected';window.__capsulePlaybackRecovery.replacement=source;
            if(Lampa.Noty&&Lampa.Noty.show)Lampa.Noty.show('Capsule: резервный источник '+source);
            setTimeout(function(){
              if(!current(work)){busy=false;return;}
              var list=Array.isArray(work.playlist)?work.playlist.slice():[replacement];
              list=list.map(function(cell){return Number(cell.season)===season&&Number(cell.episode)===episode?replacement:cell;});
              if(!list.includes(replacement))list.unshift(replacement);
              delete replacement.playlist;
              try{Lampa.Player.close();busy=false;Lampa.Player.play(replacement);Lampa.Player.playlist(list);}catch(ignore){busy=false;}
            },0);
          },false);
        }
        next();
      };
      // Avoid Lampa's built-in same-source URL reserve before our callback.
      if(alternatives.some(function(row){return family(row)!==activeSource;}))delete play.url_reserve;
    };
    this.display = function(videos) {
      var _this5 = this;
      var chosenVoice=this.getChoice(balanser).voice_name||'';
      videos=(videos||[]).filter(function(file){
        if(!Object.prototype.hasOwnProperty.call(file,'__csoOriginalVoice'))
          file.__csoOriginalVoice=csoSeriesTrackLabel(file);
        var key=file.__csoVerifiedSource||file.__csoSupplementSource||balanser;
        var provider={balanser:key,name:sources[key]&&sources[key].name};
        return (!file.__csoExpectedVoice||
          csoSeriesVoiceCompatible(file.__csoExpectedVoice,
            file.__csoOriginalVoice))&&
          filmPlaybackAllowed(provider,file,
            file.__csoExpectedVoice||file.voice_name||chosenVoice,file,
            file.method==='play',_this5.__csoManualView);
      });
      if(!videos.length){
        this.doesNotAnswer(new Error('Нет видео с разрешённой озвучкой'));
        return;
      }
      if(object.cso_download_mode)dlVisible=videos.slice();
      this.draw(videos, {
        onEnter: function onEnter(item, html) {
          if(object.cso_download_mode){dlToggle(item);return;}
          var chosenPlayer=requestedPlayer;
          requestedPlayer='';
          if(!object.cso_download_mode&&csoDownloads.playLocal(object.movie,item.season,item.episode))return;
          var launchRevision=requestRevision;
          function canLaunch(){return !nativeSurface||(!_this5.__csoDead&&Lampa.Activity.active().activity===_this5.activity&&requestRevision===launchRevision);}
          _this5.getFileUrl(item, function(json, json_call) {
            if(!canLaunch())return;
            if (json && json.url) {
              var playlist = [];
              var mode=String(chosenPlayer||Lampa.Storage.field('player')||'inner');
              var externalPlaylist=mode!=='inner'&&mode!=='lampa';
              var first = _this5.toPlayElement(item);
              first.url = json.url;
              if(json_call.__csoActualVoice)first.voice_name=json_call.__csoActualVoice;
              first.headers = json_call.headers || json.headers;
              first.quality = csoResolvedStreamQuality(item,json,json_call);
              first.quality_label=json_call.__csoActualHeight?String(json_call.__csoActualHeight)+'p':filmDeclaredQuality(json).label;
			  first.segments = json_call.segments || item.segments;
              first.hls_manifest_timeout = json_call.hls_manifest_timeout || json.hls_manifest_timeout;
              first.subtitles = json.subtitles;
			  first.subtitles_call = json_call.subtitles_call || json.subtitles_call;
			  if (json.vast && json.vast.url) {
                first.vast_url = json.vast.url;
                first.vast_msg = json.vast.msg;
                first.vast_region = json.vast.region;
                first.vast_platform = json.vast.platform;
                first.vast_screen = json.vast.screen;
			  }
              _this5.orUrlReserve(first);
              if(_this5.setDefaultQuality(first)===false){
                Lampa.Noty.show('Skaz: нет видео не ниже '+filmMinimumQuality()+'p');
                return;
              }
              if (item.season) {
                if(!externalPlaylist)_this5.attachEpisodeRecovery(first,item,json_call);
                videos.forEach(function(elem) {
                  var cell = _this5.toPlayElement(elem);
                  if (elem == item) {
                    // This episode was just resolved and quality-verified.
                    // Never re-check its stale 720p preview map.
                    cell.url=first.url;
                    cell.quality=first.quality;
                    cell.__capsuleQuality=first.__capsuleQuality;
                    cell.headers=first.headers;
                    cell.voice_name=first.voice_name;
                    cell.error=first.error;
                  } else {
                    if (elem.method == 'call'||(elem.__csoEpisodeAlternatives||[]).length) {
                      if (externalPlaylist) {
                        cell.__capsuleEpisode=elem;
                        // Never send Rezka's unverified direct voice shortcut
                        // to an external player. Resolve by ID+t first.
                        cell.url=elem.__csoExpectedVoiceId||(elem.__csoEpisodeAlternatives||[]).length?'':(
                          filmValidUrl(elem.stream,false)?elem.stream:'');
                        if(!cell.url)delete cell.quality;
                      } else {
                        cell.url = function(call) {
                          _this5.getFileUrl(elem, function(stream, stream_json) {
                            stream_json=stream_json||{};
                            if (stream && stream.url) {
                              cell.url = stream.url;
                              if(stream_json.__csoActualVoice)cell.voice_name=stream_json.__csoActualVoice;
                              cell.headers=stream_json.headers||stream.headers;
                              cell.quality = csoResolvedStreamQuality(
                                elem,stream,stream_json);
							  cell.segments = stream_json.segments || elem.segments;
                              cell.subtitles = stream.subtitles;
                              _this5.orUrlReserve(cell);
                              if(_this5.setDefaultQuality(cell)===false){
                                cell.url='';
                                Lampa.Noty.show('Skaz: серия недоступна от '+filmMinimumQuality()+'p');
                              }else {
                                 _this5.attachEpisodeRecovery(cell,elem,stream_json);
                                 elem.mark();
                               }
                            } else {
                              cell.url = '';
                              Lampa.Noty.show(Lampa.Lang.translate('lampac_nolink'));
                            }
                            call();
                          }, false);
                        };
                      }
                    } else {
                      cell.url = elem.__csoExpectedVoiceId?'':elem.url;
                    }
                  }
                  _this5.orUrlReserve(cell);
                  // A deferred inner-player resolver does not know quality yet.
                  // Keep it callable; its signed response is validated above.
                  if(elem!==item&&typeof cell.url!=='function'&&
                      !(externalPlaylist&&cell.__capsuleEpisode)&&
                      _this5.setDefaultQuality(cell)===false)cell.url='';
                  playlist.push(cell);
                }); //Lampa.Player.playlist(playlist) 
              } else {
                playlist.push(first);
              }
              function launch(ready){
                if(!canLaunch()||!ready||!ready.length)return;
                if(item.season&&externalPlaylist){
                  // Image metadata may arrive while signed streams resolve.
                  // Refresh the Android playlist before serializing it.
                  var artworkRows=Object.create(null);
                  videos.forEach(function(row){
                    if(row&&row.season&&row.episode)
                      artworkRows[Number(row.season)+':'+Number(row.episode)]=row;
                  });
                  ready.forEach(function(cell){
                    var original=artworkRows[
                      Number(cell.season)+':'+Number(cell.episode)];
                    if(original)cell.thumbnail=_this5.toPlayElement(original).thumbnail;
                  });
                  var selected=artworkRows[
                    Number(first.season)+':'+Number(first.episode)];
                  if(selected)first.thumbnail=_this5.toPlayElement(selected).thumbnail;
                }
                ready.forEach(function(cell){delete cell.__capsuleEpisode;});
                if(ready.length>1)first.playlist=ready;
                if(!first.url){
                  Lampa.Noty.show(Lampa.Lang.translate('lampac_nolink'));
                  return;
                }
                first.iptv=true;
                first.isonline=true;
                Lampa.Player.play(first);
                Lampa.Player.playlist(ready);
                if(first.subtitles_call)_this5.loadSubtitles(first.subtitles_call);
                item.mark();
              }
              if(item.season&&externalPlaylist)
                _this5.prepareExternalPlaylist(playlist,launch);
              else launch(playlist);
            } else Lampa.Noty.show(Lampa.Lang.translate('lampac_nolink'));
          }, false);
        },
        onContextMenu: function onContextMenu(item, html, data, call) {
          _this5.getFileUrl(item, function(stream) {
            call({
              file:stream&&stream.url||'',
              quality:item.qualitys||{}
            });
          }, true);
        }
      });
      this.filter({
        season: filter_find.season.map(function(s) {
          return s.title;
        }),
        voice: filter_find.voice.map(function(b) {
          return b.title;
        })
      }, this.getChoice());
    };
	this.loadSubtitles = function(link){
		network.silent(account(link), function(subs){
			Lampa.Player.subtitles(subs)
		}, function() {},false, {
			headers: skazAuthHeaders(link)
		  })
	}
    this.parse = function(str) {
      var json = Lampa.Arrays.decodeJson(str, {});
      if (Lampa.Arrays.isObject(str) && str.rch) json = str;
      if(!json||typeof json!=='object')json={};
      if (json.rch) return this.rch(json);
      try {
        var selectedProvider={balanser:balanser,name:sources[balanser]&&sources[balanser].name};
        if(!this.__csoManualView&&!filmSourceEnabled(selectedProvider)){
          this.doesNotAnswer(new Error('Этот балансер отключён в настройках'));
          return;
        }
        var parsed=this.parseProviderRows(str);
        var items=parsed.items,rawButtons=parsed.buttons,
            nativeVoice=this.__csoAutoNativeVoice;
        // The current menu owns these rows; never reuse another season/voice.
        this.__csoUpcomingMenu={revision:requestRevision,source:balanser,
          rows:parsed.upcoming||[]};
        // A named voice folder may silently open a DIFFERENT active studio.
        // Never label or launch those files as the requested dubbing.
        if(nativeVoice&&nativeVoice.source===balanser){
          var activeStudio=rawButtons.find(function(row){
            return row&&row.active&&filmVoiceIdentityKnown(row.text);
          });
          if(activeStudio&&!csoSeriesVoiceCompatible(
              nativeVoice.voice,activeStudio.text)){
            this.doesNotAnswer(new Error(
              'Источник открыл другую озвучку вместо выбранной'));
            return;
          }
        }
        if(isEpisodeMedia(object.movie)&&!this.__csoManualView&&
            this.__csoSeriesVoiceCatalog&&this.__csoSeriesVoiceCatalog[balanser]){
          // Skaz's full source-level voice list survives a single voice menu
          // with only one or two local navigation buttons.
          filter_find.voice=this.__csoSeriesVoiceCatalog[balanser].map(function(v){
            return {title:v.title,url:v.url};
          });
        }
        var plan=this.__csoGapPlan,
            usePlan=isEpisodeMedia(object.movie)&&plan&&
              !!plan.primaryVoice&&plan.source===balanser&&
              !this.getChoice(balanser).voice_manual&&
              !this.__csoManualSource,
            remembered=this.__csoActiveVerifiedSeason,
            verifiedSeason=usePlan&&Array.isArray(plan.index)?
              (plan.index.find(function(entry){
                return entry&&filmSkazUrl(entry.url)===
                  filmSkazUrl(activeContentUrl);
              })||(remembered&&plan.index.some(function(entry){
                return sameVerifiedSeasonIdentity(entry,remembered);
              })?remembered:null)):null,
            holdCompleteRoot=!!(usePlan&&plan.preserveRoot&&
              filmSkazUrl(activeContentUrl).indexOf(
                filmSkazUrl(plan.root))===0&&
              items.some(function(row){
                return row&&row.method==='link'&&
                  /(?:сезон|season|сез\.)\s*[:№#.\- ]*\d+/i.test(row.text||'');
              }));
        if(isEpisodeMedia(object.movie)&&
            typeof rememberBalancerEpisodeArt==='function')
          rememberBalancerEpisodeArt(items,activeContentUrl,balanser,
            verifiedSeason&&verifiedSeason.number||0);
        if(usePlan&&verifiedSeason&&!this.getChoice(balanser).voice_manual){
          // Exact season provenance outranks provider's default active dub.
          this.replaceChoice({voice_name:verifiedSeason.voice||'',
            voice_url:'',voice_manual:false});
        }
        if(usePlan&&verifiedSeason&&
            (verifiedSeason.source==='rezka'||verifiedSeason.source==='hdrezka')&&
            verifiedSeason.voiceMenuUrl&&
            filmSkazUrl(activeContentUrl)===filmSkazUrl(verifiedSeason.voiceMenuUrl)){
          // This is a voice menu, not an episode list. Ensure the backend
          // exposes exactly the season and translation ID chosen by preflight.
          var exactSeason=items.some(function(row){
            if(!row||row.method!=='link')return false;
            var title=String(row.text||'');
            var match=title.match(/(?:сезон|season|сез\.)\s*[:№#.\- ]*(\d{1,2})/i);
            var number=Number(row.season_number||row.season||
              (match&&match[1])||0);
            return number===Number(verifiedSeason.number)&&
              filmSkazUrl(row.url)===filmSkazUrl(verifiedSeason.url)&&
              csoRezkaTranslationId(row.url)===String(verifiedSeason.voiceId||'');
          });
          if(!exactSeason){
            this.doesNotAnswer(new Error(
              'Rezka не подтвердила сезон и идентификатор выбранной озвучки'));
            return;
          }
          this.request(verifiedSeason.url,true);
          return;
        }
        if(usePlan&&!verifiedSeason){
          // Fill missing seasons using verified alternate translations,
          // without inventing any playable episode links.
          var seasonRows=items.filter(function(row){
            return row&&row.method==='link'&&
              /(?:сезон|season|сез\.)\s*[:№#.-]*\s*\d+/i.test(row.text||'');
          });
          if(seasonRows.length&&!items.some(function(row){
            return row.method==='play'||row.method==='call';
          })){
            var existing=Object.create(null);
            seasonRows.forEach(function(row){
              var m=String(row.text||'').match(
                /(?:сезон|season|сез\.)\s*[:№#.-]*\s*(\d+)/i);
              if(m)existing[Number(m[1])]=true;
            });
            Object.keys(plan.seasons).forEach(function(key){
              var fallback=plan.seasons[key];
              if(!existing[key]&&filmValidUrl(fallback.url,true)){
                items.push({method:'link',text:'Сезон '+key,
                  url:fallback.url,season:Number(key),
                  __csoSupplementSource:fallback.source});
                existing[key]=true;
              }
            });
            items.sort(function(a,b){
              function index(row){
                var m=String(row.text||'').match(
                  /(?:сезон|season|сез\.)\s*[:№#.-]*\s*(\d+)/i);
                return m?Number(m[1]):10000;
              }
              return index(a)-index(b);
            });
          }
        }
        // Source ranking and playback MUST agree. If the best Filmix
        // rendition lives under its VIBIX branch, enter that exact nested
        // route before choosing a translation. A bare voice-name ranking
        // previously chose Filmix but opened its inferior default branch.
        var bestRoute=this.__csoBestSeriesVoice&&
          this.__csoBestSeriesVoice[balanser];
        if(isEpisodeMedia(object.movie)&&automaticSelectionEnabled()&&
           !verifiedSeason&&!holdCompleteRoot&&
           bestRoute&&
           Array.isArray(bestRoute.route)&&bestRoute.route.length&&
           !this.getChoice(balanser).voice_manual){
          var rowOptions=rawButtons.concat(items);
          for(var routeIndex=0;routeIndex<bestRoute.route.length;routeIndex++){
            var step=bestRoute.route[routeIndex],next=rowOptions.find(function(row){
              return row&&filmSkazUrl(row.url)===filmSkazUrl(step.url);
            });
            var path=next&&filmSkazUrl(next.url),visit=balanser+'|variant|'+path;
            if(next&&filmValidUrl(path,true)&&
               path!==filmSkazUrl(activeContentUrl)&&
               !automaticVoiceVisited[visit]){
              automaticVoiceVisited[visit]=true;
              this.__csoActiveVariant=bestRoute.variantName||'';
              this.request(next.url);
              return;
            }
          }
        }
        var bannedActive=rawButtons.some(function(button){
          return button.active&&(filmVoiceBlocked(button.text)||
            filmVoiceFieldsBlocked(button));
        });
        var buttons=rawButtons.filter(function(button){
          return !filmVoiceBlocked(button.text)&&!filmVoiceFieldsBlocked(button);
        });
        items=items.filter(function(item){
          return !filmVoiceFieldsBlocked(item)&&
            (item.method!=='play'||filmQualityMeetsMinimum(item,item,true));
        });
        // A selected language never changes provider or removes seasons.
        var usableButtons=buttons.filter(function(item){
          return languageAccepted(item,item.text);
        });
        if(usableButtons.length)buttons=usableButtons;
        var verifiedVoice=this.__csoBestSeriesVoice&&
          this.__csoBestSeriesVoice[balanser];
        buttons.sort(function(a,b){
          if(verifiedVoice&&isEpisodeMedia(object.movie)&&
              automaticSelectionEnabled()){
            var aaPreferred=a.text===verifiedVoice.text?1:0;
            var bbPreferred=b.text===verifiedVoice.text?1:0;
            if(aaPreferred!==bbPreferred)return bbPreferred-aaPreferred;
          }
          var aa=filmLanguagePriority(a,a.text),bb=filmLanguagePriority(b,b.text);
          return bb-aa||filmVoiceRankAtSource(balanser,b.text)-
            filmVoiceRankAtSource(balanser,a.text)||
            String(a.text||'').localeCompare(String(b.text||''));
        });
        // Active voice is a source-level property: the individual episode
        // card may omit it. Remember it *only* for the current screen.
        var activeAllowed=buttons.find(function(button){
          return button.active&&filmVoiceIdentityKnown(button.text);
        });
        if(activeAllowed&&!verifiedSeason){
          this.replaceChoice({
            voice:buttons.indexOf(activeAllowed),
            voice_name:activeAllowed.text,
            voice_url:activeAllowed.url,
            voice_manual:this.getChoice(balanser).voice_manual
          });
        }
        var savedVoice=this.getChoice(balanser);
        var confirmedSaved=filmVoiceIdentityKnown(savedVoice.voice_name)&&
          !filmVoiceBlocked(savedVoice.voice_name);
        var voiceOptions=buttons.filter(function(button){
          return filmVoiceIdentityKnown(button.text)&&
            filmValidUrl(button.url,true)&&
            filmLanguagePriority(button,button.text)>=0;
        });
        var advertisedVoice=rawButtons.some(function(button){
          return filmVoiceIdentityKnown(button.text);
        });
        if(usePlan&&verifiedSeason&&verifiedSeason.voice&&activeAllowed&&
           !csoSeriesVoiceCompatible(verifiedSeason.voice,activeAllowed.text)){
          // The season menu opened Rezka's default voice instead of the
          // selected studio. Follow its explicitly named dubbing button.
          var expected=verifiedSeason.voice,
              target=voiceOptions.find(function(button){
                return csoSeriesVoiceCompatible(expected,button.text)&&
                  csoSafeAutoTarget(button.url)&&
                  filmSkazUrl(button.url)!==filmSkazUrl(activeContentUrl);
              }),visit=balanser+'|verifiedVoice|'+
                String(target&&target.url||'');
          if(target&&!automaticVoiceVisited[visit]){
            automaticVoiceVisited[visit]=true;
            this.replaceChoice({voice_name:expected,
              voice_url:target.url,voice_manual:false});
            this.request(target.url);
            return;
          }
          // Do not display the wrong episodes as a verified dub.
          this.doesNotAnswer(new Error(
            'Источник не открыл выбранную озвучку'));
          return;
        }
        if(bannedActive||
           (filmVoiceRestrictionsActive()&&advertisedVoice&&
             !activeAllowed&&!confirmedSaved)){
          var replacement=voiceOptions.find(function(button){
            return button.url!==activeContentUrl&&
              !automaticVoiceVisited[balanser+'|'+button.url];
          });
          if(replacement){
            automaticVoiceVisited[balanser+'|'+replacement.url]=true;
            this.replaceChoice({voice:buttons.indexOf(replacement),
              voice_name:replacement.text,voice_url:replacement.url,
              voice_manual:false});
            this.request(replacement.url);
            return;
          }
          if(bannedActive||(!confirmedSaved&&!activeAllowed)){
            // Never play an explicitly banned active voice, even if we
            // previously visited an allowed folder and ran out of retries.
            this.doesNotAnswer(new Error(
              'Источник не предоставил доступную разрешённую озвучку'));
            return;
          }
        }
        if(!isEpisodeMedia(object.movie)){
          items=items.filter(function(item){
            return filmItemAllowed(object.movie,item)&&
                languageAccepted(item,item.voice_name||item.translate_voice||item.text);
          });
          if(!items.length&&!buttons.length){
            this.doesNotAnswer(new Error('Источник вернул сериал или другой фильм'));
            return;
          }
        }
        // Alloha/Filmix can expose the selected voice as a folder only.
        if(!isEpisodeMedia(object.movie)&&!items.length&&buttons.length){
          var previous=this.getChoice(balanser);
          var preferred=buttons.find(function(b){
            return b.url===previous.voice_url||
              previous.voice_name&&b.text===previous.voice_name;
          });
          var selectedVoice=preferred||buttons[0];
          if(!filmValidUrl(selectedVoice.url,true)||
              selectedVoice.url===activeContentUrl){
            this.doesNotAnswer(new Error('Источник не открыл выбранную озвучку'));
            return;
          }
          this.replaceChoice({voice_name:selectedVoice.text,
            voice_url:selectedVoice.url});
          this.request(selectedVoice.url);
          return;
        }
        // One policy for voice selection in both series and films.
        // A manual voice is never overridden.
        if(buttons.length&&!holdCompleteRoot&&!verifiedSeason&&
            automaticSelectionEnabled()&&
            !this.getChoice(balanser).voice_manual){
          var suitable=buttons.filter(function(b){
            return filmLanguagePriority(b,b.text,null)>=0&&filmVoiceRank(b.text)>=0;
          });
          var preferredSeriesVoice=this.__csoBestSeriesVoice&&this.__csoBestSeriesVoice[balanser];
          suitable.sort(function(a,b){
            if(preferredSeriesVoice&&isEpisodeMedia(object.movie)){
              var aa=a.text===preferredSeriesVoice.text?1:0,bb=b.text===preferredSeriesVoice.text?1:0;
              if(aa!==bb)return bb-aa;
            }
            return filmLanguagePriority(b,b.text,null)-filmLanguagePriority(a,a.text,null)||
              filmVoiceRankAtSource(balanser,b.text)-
                filmVoiceRankAtSource(balanser,a.text)||
              String(a.text).localeCompare(String(b.text));
          });
          var voice=suitable[0],key=balanser+'|'+String(voice&&voice.url||'');
          if(voice&&!voice.active&&filmValidUrl(voice.url,true)&&
              voice.url!==activeContentUrl&&!automaticVoiceVisited[key]){
            automaticVoiceVisited[key]=true;
            this.replaceChoice({voice:buttons.indexOf(voice),
              voice_name:voice.text,voice_url:voice.url,voice_manual:false});
            this.request(voice.url);
            return;
          }
        }
        if (items.length == 1 && items[0].method == 'link' && !items[0].similar) {
          if(!verifiedSeason)filter_find.season = items.map(function(s) {
            return {title:s.text,url:s.url};
          });
          if(!verifiedSeason)this.replaceChoice({season:0});
          this.request(items[0].url);
        } else {
          this.activity.loader(false);
          var videos = items.filter(function(v) {
            return v.method == 'play' || v.method == 'call';
          });
          if(usePlan&&videos.length){
            // Cached playable rows from other permitted sources can fill
            // holes in the SAME translation without extra network calls.
            var known=Object.create(null),seasons=Object.create(null);
            function episodeId(row){
              var number=Number(row.episode||row.episode_number||
                row.episodeNumber||0);
              if(!number){
                var m=String(row.text||'').match(
                  /(?:серия|episode|эпизод)\s*[:№#. -]*\s*(\d{1,3})/i);
                if(m)number=Number(m[1]);
              }
              return number>0?number:0;
            }
            videos.forEach(function(row){
              var sid=Number(row.season||row.season_number||0),
                  eid=episodeId(row);
              if(sid>0)seasons[sid]=true;
              if(sid>0&&eid>0)known[sid+'|'+eid]=true;
            });
            Object.keys(plan.episodes).forEach(function(season){
              // Without an explicit season from the provider, don't
              // assign episodes to an arbitrary season.
              if(!seasons[season])return;
              plan.episodes[season].forEach(function(row){
                var num=episodeId(row),key=season+'|'+num;
                if(!num||known[key]||!filmValidUrl(row.url,true))return;
                known[key]=true;
                videos.push(Object.assign({},row,{season:Number(season)}));
              });
            });
            videos.sort(function(a,b){
              return Number(a.season||0)-Number(b.season||0)||
                episodeId(a)-episodeId(b);
            });
          }
          if(verifiedSeason&&usePlan&&verifiedSeason.nativeUnverified){
            // Playback source must match the real navigation URL even
            // when the selected season does not advertise a studio.
            // Never propagate the previous Filmix RHS label to Alloha.
            videos=videos.map(function(row){
              return Object.assign({},row,{
                __csoVerifiedSource:verifiedSeason.source,
                __csoUnverifiedVoice:true
              });
            });
          }
          if(verifiedSeason&&usePlan&&verifiedSeason.voice){
            var expectedVoice=String(verifiedSeason.voice);
            var mismatched=videos.some(function(row){
              return !csoSeriesVoiceCompatible(expectedVoice,
                  csoSeriesTrackLabel(row))||
                !csoSeriesEpisodeRouteMatches(row,verifiedSeason);
            });
            if(mismatched){
              // First seasons occasionally route to a different translator.
              // Recover only to a distinct, explicitly indexed source/voice,
              // rather than pretending the original episode links are dubbed.
              var alternate=plan.seasons[verifiedSeason.number],
                  alternateUrl=alternate&&filmSkazUrl(alternate.url),
                  visit=balanser+'|seasonFailover|'+
                    String(verifiedSeason.number)+'|'+String(alternateUrl||'');
              if(alternate&&alternate.voice&&alternateUrl&&
                 csoSafeAutoTarget(alternateUrl)&&
                 (alternate.source!==verifiedSeason.source||
                   alternate.voice!==verifiedSeason.voice)&&
                 !automaticVoiceVisited[visit]){
                automaticVoiceVisited[visit]=true;
                var recovered={number:Number(verifiedSeason.number),
                  url:alternateUrl,source:alternate.source,voice:alternate.voice,
                  voiceId:alternate.voiceId||'',isPrimary:false};
                plan.index=plan.index.map(function(entry){
                  return Number(entry.number)===recovered.number?recovered:entry;
                });
                this.__csoActiveVerifiedSeason=recovered;
                this.replaceChoice({voice_name:recovered.voice,voice_url:'',
                  voice_manual:false});
                this.request(recovered.url);
                return;
              }
              this.doesNotAnswer(new Error(
                'Источник не подтвердил озвучку и сезон серий'));
              return;
            }
            videos=videos.map(function(row){
              return Object.assign({},row,{
                __csoExpectedVoice:expectedVoice,
                __csoExpectedVoiceId:verifiedSeason.voiceId||'',
                __csoExpectedSeason:Number(verifiedSeason.number)||0,
                __csoVerifiedSource:verifiedSeason.source
              });
            });
          }
          var sameLanguageVideos=videos.filter(function(v){
            return languageAccepted(v,v.__csoExpectedVoice||
              v.voice_name||v.translate_voice||v.text);
          });
          if(sameLanguageVideos.length)videos=sameLanguageVideos;
          var similar = items.filter(function(v) {
            return v.similar;
          });
          if (videos.length) {
            if (buttons.length) {
              var sourceVoiceList=isEpisodeMedia(object.movie)&&
                this.__csoSeriesVoiceCatalog&&this.__csoSeriesVoiceCatalog[balanser];
              var mergedVoices=(sourceVoiceList||[]).map(function(v){
                return {title:v.title,url:v.url};
              });
              buttons.forEach(function(button){
                if(!mergedVoices.some(function(v){return v.url===button.url;}))
                  mergedVoices.push({title:button.text,url:button.url});
              });
              filter_find.voice=mergedVoices;
              var select_voice_url = this.getChoice(balanser).voice_url;
              var select_voice_name = this.getChoice(balanser).voice_name;
              var find_voice_url = buttons.find(function(v) {
                return v.url == select_voice_url;
              });
              var find_voice_name = buttons.find(function(v) {
                return v.text == select_voice_name;
              });
              var find_voice_active = buttons.find(function(v) {
                return v.active;
              }); ////console.log('b',buttons)
              ////console.log('u',find_voice_url)
              ////console.log('n',find_voice_name)
              ////console.log('a',find_voice_active)
              if (find_voice_url && !find_voice_url.active &&
                (!isEpisodeMedia(object.movie)||this.getChoice().voice_manual)) {
                //console.log('Lampac', 'go to voice', find_voice_url);
                this.replaceChoice({
                  voice: buttons.indexOf(find_voice_url),
                  voice_name: find_voice_url.text
                });
                this.request(find_voice_url.url);
              } else if (find_voice_name && !find_voice_name.active &&
                         (!isEpisodeMedia(object.movie)||this.getChoice().voice_manual)) {
                //console.log('Lampac', 'go to voice', find_voice_name);
                this.replaceChoice({
                  voice: buttons.indexOf(find_voice_name),
                  voice_name: find_voice_name.text
                });
                this.request(find_voice_name.url);
              } else {
                if (find_voice_active&&!verifiedSeason) {
                  this.replaceChoice({
                    voice: buttons.indexOf(find_voice_active),
                    voice_name: find_voice_active.text
                  });
                }
                this.displayGapFilled(videos);
              }
            } else {
              // A signed voice submenu can omit the voice buttons entirely.
              // Keep the confirmed translation inherited from the parent
              // folder; clearing it here lost the Goblin exclusion.
              var current=this.getChoice(balanser);
              if(filmVoiceBlocked(current.voice_name||'')){
                this.doesNotAnswer(new Error('Запрещённая озвучка'));
                return;
              }
              if(!filmVoiceIdentityKnown(current.voice_name)){
                var declared=videos.find(function(video){
                  return filmVoiceIdentityKnown(
                    video.voice_name||video.translate_voice||'');
                });
                if(declared){
                  this.replaceChoice({
                    voice_name:declared.voice_name||declared.translate_voice,
                    voice_manual:false
                  });
                }
              }
              this.displayGapFilled(videos);
            }
          } else if (!items.length&&parsed.upcoming&&parsed.upcoming.length){
            var futureSeason=Number(parsed.upcoming[0].season||
              parsed.upcoming[0].season_number)||balancerArtSeasonFromUrl(activeContentUrl)||
              Number(verifiedSeason&&verifiedSeason.number)||0;
            if(!futureSeason){
              var choiceSeason=this.getChoice(balanser).season,
                  seasonFolder=filter_find.season[choiceSeason],
                  seasonMatch=String(seasonFolder&&seasonFolder.title||'')
                    .match(/(?:сезон|season|сез\.)\s*[:№#.-]?\s*(\d{1,2})/i);
              if(seasonMatch)futureSeason=Number(seasonMatch[1]);
            }
            if(futureSeason)this.draw([],{unavailableSeason:futureSeason});
            else this.doesNotAnswer(new Error('Источник не указал сезон будущих серий'));
          } else if (items.length) {
            if (similar.length) {
              this.similars(similar);
              this.activity.loader(false);
            } else { //this.activity.loader(true)
              // Sort genuine season folders, not voice menus. Filmix
              // frequently returns Season 30 before Season 1.
              function sourceSeasonNumber(row){
                var name=String(row&&row.text||'');
                var match=name.match(/(?:сезон|season|сез\.)\s*[:№#.-]?\s*(\d{1,2})/i)||
                  name.match(/^(\d{1,2})\s*(?:-?й\s*)?(?:сезон|season)/i);
                return match?Number(match[1]):0;
              }
              var seasonFolders=items.filter(function(row){
                return sourceSeasonNumber(row)>0;
              });
              if(seasonFolders.length>=2&&seasonFolders.length===items.length)
                items=items.slice().sort(function(a,b){
                  return sourceSeasonNumber(a)-sourceSeasonNumber(b);
                });
              filter_find.season = items.map(function(row){
                return {title:row.text,url:row.url};
              });
              var select_season = this.getChoice(balanser).season;
              if(object.lampac_continue_season){
                var resume=Number(object.lampac_continue_season);
                var found=filter_find.season.findIndex(function(row){
                  var title=String(row.title||'');
                  var m=title.match(/(?:сезон|season)\s*[:№#.-]?\s*(\d+)/i);
                  return m?Number(m[1])===resume:title.trim()===String(resume);
                });
                if(found>=0){
                  select_season=found;
                  this.getChoice(balanser).season=found;
                }
                delete object.lampac_continue_season;
              }
              var season = filter_find.season[select_season];
              if (!season) season = filter_find.season[0];
              //console.log('Lampac', 'go to season', season);
              this.request(season.url);
            }
          } else {
            this.doesNotAnswer(new Error(
              'Источник вернул пустое меню серий или озвучек'));
          }
        }
      } catch (e) {
        //console.log('Lampac', 'error', e.stack);
        this.doesNotAnswer(e);
      }
    };
    this.similars = function(json) {
      var _this6 = this;
      var staged=document.createDocumentFragment();
      json.forEach(function(elem) {
        elem.title = elem.text;
        elem.info = '';
        var info = [];
        var year = ((elem.start_date || elem.year || object.movie.release_date || object.movie.first_air_date || '') + '').slice(0, 4);
        if (year) info.push(year);
        if (elem.details) info.push(elem.details);
        var name = elem.title || elem.text;
        elem.title = name;
        elem.time = elem.time || '';
        elem.info = info.join('<span class="online-prestige-split">●</span>');
        var item = Lampa.Template.get('lampac_prestige_folder', elem);
		if (elem.img) {
		  var image = $('<img style="height: 7em; width: 7em; border-radius: 0.3em;"/>');
		  item.find('.online-prestige__folder').empty().append(image);

		  if (elem.img !== undefined) {
		    if (elem.img.charAt(0) === '/')
		      elem.img = Defined.localhost + elem.img.substring(1);
		    if (elem.img.indexOf('/proxyimg') !== -1)
		      elem.img = account(elem.img);
		  }

		  Lampa.Utils.imgLoad(image, elem.img);
		}
        item.on('hover:enter', function() {
          _this6.reset();
          _this6.request(elem.url);
        }).on('hover:focus', function(e) {
          last = e.target;
          scheduleFocusScroll(e.target);
        });
        if(item&&item[0])staged.appendChild(item[0]);
      });
      // Lampa defines Element.append with appendChild: never pass HTML strings.
      var endSpacer=document.createElement('div');
      endSpacer.className='cso-end-spacer';
      endSpacer.setAttribute('aria-hidden','true');
      staged.appendChild(endSpacer);
      scroll.clear();
      scroll.append(staged);
      reportCatalogStep(4,'');
	  this.filter({
        season: filter_find.season.map(function(s) {
          return s.title;
        }),
        voice: filter_find.voice.map(function(b) {
          return b.title;
        })
      }, this.getChoice());
      Lampa.Controller.enable('content');
    };
    this.getChoice = function(for_balanser) {
      var name=for_balanser||balanser;
      if(!sessionChoices[name]){
        // Old source/voice versions are migrated and purged once at startup.
        // Never read amedia_auto_choice_* again after this point.
        var progress=Lampa.Storage.cache('amedia_auto_progress_'+name,3000,{});
        var saved=progress&&typeof progress==='object'&&!Array.isArray(progress)?
          progress[object.movie.id]:null;
        if(!saved||typeof saved!=='object'||Array.isArray(saved))saved={};
        var viewed=saved.episodes_view;
        if(!viewed||typeof viewed!=='object'||Array.isArray(viewed))viewed={};
        sessionChoices[name]={
          season:Math.max(0,Math.trunc(Number(saved.season)||0)),
          voice:0,voice_name:'',voice_url:'',voice_id:0,voice_manual:false,
          episodes_view:Object.assign({},viewed)
        };
      }
      return sessionChoices[name];
    };
    this.saveChoice = function(choice, for_balanser) {
      var name=for_balanser||balanser;
      sessionChoices[name]=choice;
      if(object.cso_download_mode)return;
      // Persist only playback progress, never the playback version.
      var data=Lampa.Storage.cache('amedia_auto_progress_'+name,3000,{});
      if(!data||typeof data!=='object'||Array.isArray(data))data={};
      var progress={
        season:Math.max(0,Math.trunc(Number(choice.season)||0)),
        episodes_view:choice.episodes_view&&typeof choice.episodes_view==='object'?
          Object.assign({},choice.episodes_view):{}
      };
      if(JSON.stringify(data[object.movie.id])!==JSON.stringify(progress)){
        data[object.movie.id]=progress;
        Lampa.Storage.set('amedia_auto_progress_'+name,data);
      }
    };
    this.replaceChoice = function(choice, for_balanser) {
      var to = this.getChoice(for_balanser);
      Lampa.Arrays.extend(to, choice, true);
      this.saveChoice(to, for_balanser);
    };
    this.clearImages = function() {
      lastEpisodeNode=null;seriesEndSpacer=null;seriesEndInset=-1;
      csoArtSwapQueue.length=0;
      csoLegacyArtSwapQueue.length=0;
      clearTimeout(csoLegacyArtFlushTimer);
      csoLegacyArtFlushTimer=0;
      if(csoArtSwapObserver){
        csoArtSwapObserver.disconnect();
        csoArtSwapObserver=null;
      }
      legacyThumbQueue.length=0;
      clearTimeout(legacyThumbTimer);
      legacyThumbTimer=0;
      if(thumbnailObserver){
        thumbnailObserver.disconnect();
        thumbnailObserver=null;
      }
      images.forEach(function(img) {
        img.onerror=null;
        img.onload=null;
        if(img.removeAttribute)img.removeAttribute('src');
      });
      images=[];
    };
    /**
     * Очистить список файлов
     */
    this.reset = function() {
      if(object.cso_download_mode)dlVisible=[];
      ++requestRevision;
      ++drawGeneration; // invalidate any late TMDB metadata callback
      clearTimeout(drawCatalogTimer);drawCatalogTimer=0;
      requestPathCounts=Object.create(null);
      cancelFocusScroll();
      last = seasonButton&&seasonButton.hasClass('focus')?
        seasonButton[0]:false;
      if(last)lastFocusZone='season';
      clearInterval(balanser_timer);
      network.clear();
      this.clearImages();
      scroll.render().find('.empty').remove();
      scroll.clear();scroll.reset();
      mountCatalogLoading(3,'Готовим список серий');
    };
    /**
     * Загрузка
     */
    this.loading = function(status) {
      if (status) this.activity.loader(true);
      else {
        this.activity.loader(false);
        this.activity.toggle();
      }
    };
    /**
     * Построить фильтр
     */
    this.updateSeasonButton = function(){
      if(nativeSurface){nativeRefresh();return;}
      if(!seasonButton||!seasonButton.length)return;
      var seasons=filter_find.season||[];
      seasonButton.toggleClass('hide',!seasons.length)
          .attr('aria-disabled',seasons.length?'false':'true');
      var selected=this.getChoice();
      var entry=seasons[selected.season]||seasons[0];
      var seasonLabel=entry?String(entry.title||'').trim():'';
      seasonLabel=seasonLabel.replace(/^(?:сезон|season)\s*[:№#-]?\s*/i,'');
      seasonButton.find('div').text(seasonLabel.slice(0,25));
      if(object.cso_download_mode){seasonButton.attr('data-cso-download-season',dlNumber(entry));dlUpdate();}
    };
    this.csoSwitchSeason = function(index,force){
      var self=this,seasons=filter_find.season||[],next=seasons[index],current=self.getChoice();
      if(!next)return false;
      if(current.season===index&&!force){Lampa.Controller.toggle('content');return true;}
      var nativeVoice=self.__csoAutoNativeVoice,
          keepNative=!!(nativeVoice&&!next.__csoVerified&&csoSafeAutoTarget(next.url)&&
            (!nativeVoice.voiceId||csoRezkaTranslationId(next.url)===nativeVoice.voiceId));
      self.__csoRecoveryEpoch=(Number(self.__csoRecoveryEpoch)||0)+1;
      self.replaceChoice({season:index,voice:0,voice_url:keepNative?nativeVoice.voiceMenuUrl:'',
        voice_name:keepNative?nativeVoice.voice:next.__csoVerified?next.voice||'':'',voice_manual:keepNative});
      if(!keepNative)self.__csoAutoNativeVoice=null;
      self.__csoActiveVerifiedSeason=next.__csoVerified?next:null;
      self.updateSeasonButton();self.reset();
      last=seasonButton&&seasonButton[0]||false;
      self.request(next.url,!!next.__csoVerified);
      var diag=window.__capsuleSeriesLastScan;
      if(diag&&next.__csoVerified){diag.renderedVoice=next.voice||'';diag.renderedSource=next.source;}
      Lampa.Controller.toggle('content');return true;
    };
    this.showSeasonPicker = function(){
      var self=this,seasons=filter_find.season||[];
      if(!seasons.length){Lampa.Noty.show('Доступные сезоны ещё загружаются');return;}
      var selected=this.getChoice().season;
      if(!object.cso_download_mode){
        Lampa.Select.show({title:'Сезон',items:seasons.map(function(item,index){return {title:item.title,index:index,selected:index===selected};}),
          onBack:function(){Lampa.Controller.toggle('content');},
          onSelect:function(item){if(!item||!seasons[item.index])return;Lampa.Select.close();self.csoSwitchSeason(item.index,false);}
        });return;
      }
      if(dlBatch)return;
      var longAt=0;
      function decorate(item,node){
        var el=$(node).closest('.selectbox-item');if(!el.length)el=$(node);
        el.toggleClass('cso-dl-season-choice',!!dlSeasons[item.number]);
        var mark=el.find('.cso-dl-season-mark');
        if(!mark.length){mark=$('<span class="cso-dl-season-mark" aria-hidden="true">✓</span>');el.append(mark);}
        mark.toggleClass('hide',!dlSeasons[item.number]);
      }
      Lampa.Select.show({title:'Сезон',items:seasons.map(function(item,index){
        return {title:item.title,index:index,number:dlNumber(item),selected:index===selected};
      }),onDraw:function(node,item){decorate(item,node);},
        onLong:function(item,node){var now=Date.now();if(now-longAt<650)return;longAt=now;
          if(dlToggleSeasonNumber(item.number))decorate(item,node);
        },
        onBeforeClose:function(){return Date.now()-longAt>650;},
        onBack:function(){dlUpdate();Lampa.Controller.toggle('content');},
        onSelect:function(item){if(!item||!seasons[item.index])return;self.csoSwitchSeason(item.index,false);}
      });
    };
    this.filter = function(filter_items, choice) {
      filter_items=filter_items||{};
      var _this7 = this;
      var select = [];
      var add = function add(type, title) {
        var need = _this7.getChoice();
        var items = filter_items[type]||[];
        var subitems = [];
        var value = need[type];
        items.forEach(function(name, i) {
          subitems.push({
            title: name,
            selected: value == i,
            index: i
          });
        });
        select.push({
          title: title,
          subtitle: items[value],
          items: subitems,
          stype: type
        });
      };
      filter_sources=filter_sources.filter(function(key){
        var row=sources[key];
        return !!(row&&filmSourceEnabled({balanser:key,name:row.name})&&
          filmValidUrl(row.url,true)&&csoSafeAutoTarget(row.url)&&
          (!ownerManualMode()||row.show));
      });
      filter_items.source = filter_sources.slice();
      select.push({
        title: Lampa.Lang.translate('torrent_parser_reset'),
        reset: true
      });
      // A single translation is not a choice. In addition to hiding the
      // button, don't insert a dead "Озвучка" selector in filter options.
      var hasVoiceVariants=Array.isArray(filter_items.voice)&&
        filter_items.voice.length>1;
      if(hasVoiceVariants)
        add('voice',Lampa.Lang.translate('torrent_parser_voice'));
      filter.set('filter',select);
      var voiceControl=filter.render().find('.filter--filter');
      if(voiceControl&&voiceControl.toggleClass)
        voiceControl.toggleClass('hide',!hasVoiceVariants);
      if(voiceControl&&voiceControl.css)
        voiceControl.css('display',hasVoiceVariants?'':'none');
      filter.set('sort',filter_sources.map(function(key){
        return {title:sources[key].name,source:key,
          csoDescription:sourceExplanation({balanser:key,name:sources[key].name}),
          recommended:key===balanser,selected:key===balanser};
      }));
      this.selected(filter_items);
      this.updateSeasonButton();
      // Compact view has no extended source/voice controls to hide.
    };
    /**
     * Показать что выбрано в фильтре
     */
    this.selected = function(filter_items) {
      var need = this.getChoice(),
        select = [];
      for (var i in need) {
        if (filter_items[i] && filter_items[i].length &&
            filter_items[i][need[i]]!==undefined) {
          if (i == 'voice') {
            select.push(filter_translate[i] + ': ' + filter_items[i][need[i]]);
          } else if(i!=='source'&&i!=='season') {
            select.push(filter_translate[i]+': '+filter_items[i][need[i]]);
          }
        }
      }
      filter.chosen('filter', select);
      var title=sources[balanser]?sources[balanser].name:balanser||'—';
      filter.chosen('sort', [title]);
    };
    // Fallback catalog metadata. TMDB and the original Lampa card remain first.
    // Backup requests never block the episode list or provide playback links.
    var metadataCache=Object.create(null),metadataPending=Object.create(null);
    var externalCache=Object.create(null),externalPending=Object.create(null);
    function localEpisodes(season){
      var card=object.movie||{},result=[];
      if(Array.isArray(card.episodes))result=card.episodes;
      else if(Array.isArray(card.season_episodes))result=card.season_episodes;
      else if(Array.isArray(card.seasons)){
        var entry=card.seasons.find(function(row){
          return row&&Number(row.season_number||row.number)===Number(season);
        });
        if(entry&&Array.isArray(entry.episodes))result=entry.episodes;
      }
      return result.filter(function(row){
        return row&&typeof row==='object'&&
          (!row.season_number||Number(row.season_number)===Number(season));
      });
    }
    // Prefer the metadata already held by Lampa for this EXACT show.
    // Do not use artwork to identify or alter playable stream links.
    function lampaEpisodeCards(){
      var movie=object.movie||{},list=[movie],used=[];
      try{
        if(object.cso_lampa_card)list.push(object.cso_lampa_card);
        if(object.card)list.push(object.card);
        var current=Lampa.Activity&&Lampa.Activity.active&&Lampa.Activity.active();
        if(current){
          if(current.card)list.push(current.card);
          if(current.movie)list.push(current.movie);
        }
      }catch(ignore){}
      function norm(value){
        return String(value||'').toLowerCase().replace(/ё/g,'е')
          .replace(/[^a-zа-я0-9]+/gi,' ').trim();
      }
      var wanted=[movie.name,movie.title,movie.original_name,
        movie.original_title].map(norm).filter(Boolean);
      return list.filter(function(card){
        if(!card||typeof card!=='object'||used.indexOf(card)>=0)return false;
        used.push(card);
        if(card===movie)return true;
        var sameImdb=movie.imdb_id&&card.imdb_id&&
          String(movie.imdb_id)===String(card.imdb_id);
        var sameSourceId=movie.id!=null&&card.id!=null&&
          String(movie.id)===String(card.id)&&
          String(movie.source||'tmdb')===String(card.source||'tmdb');
        var titleMatch=[card.name,card.title,card.original_name,
          card.original_title].map(norm).some(function(v){
            return !!v&&wanted.indexOf(v)>=0;
          });
        var year=String(card.first_air_date||card.release_date||
          card.year||'').slice(0,4),wantedYear=String(
          movie.first_air_date||movie.release_date||movie.year||'').slice(0,4);
        var sameYear=!/^\d{4}$/.test(year)||!/^\d{4}$/.test(wantedYear)||
          Math.abs(Number(year)-Number(wantedYear))<=1;
        return !!(sameImdb||sameSourceId||titleMatch&&sameYear);
      });
    }
    function lampaLocalEpisodeRows(season){
      var matches=lampaEpisodeCards(),out=[],seen=Object.create(null);
      matches.forEach(function(card){
        var sources=[],part=null;
        if(Array.isArray(card.seasons))
          part=card.seasons.find(function(row){
            return Number(row&&(
              row.season_number||row.number||row.season))===Number(season);
          });
        if(part&&Array.isArray(part.episodes))
          sources.push({rows:part.episodes,knownSeason:true});
        if(Array.isArray(card.season_episodes))
          sources.push({rows:card.season_episodes,knownSeason:
            Number(card.season_number||card.season)===Number(season)});
        if(Array.isArray(card.episodes))
          sources.push({rows:card.episodes,knownSeason:
            Number(card.season_number||card.season)===Number(season)});
        sources.forEach(function(group){
          group.rows.slice(0,500).forEach(function(row){
            var n=Number(row&&(row.episode_number||row.episode||row.number)),
                rowSeason=Number(row&&(
                  row.season_number||row.season||card.season_number||0));
            if(!row||!Number.isInteger(n)||n<1||n>500||
                rowSeason&&rowSeason!==Number(season)||
                !rowSeason&&!group.knownSeason)return;
            var raw=row.still_path||row.still||
              row.image&&(row.image.original||row.image.medium||row.image)||
              row.thumbnail||row.thumb||'',still=posterThumbUrl(raw);
            var dest=seen[n];
            if(!dest){
              dest={episode_number:n};seen[n]=dest;out.push(dest);
            }
            if(!dest.still_path&&still){
              dest.still_path=still;dest.__csoStillSource='Lampa';
            }
            if(!dest.name&&row.name)dest.name=String(row.name).slice(0,200);
            if(!dest.air_date&&row.air_date)dest.air_date=row.air_date;
            if(!dest.runtime&&row.runtime)dest.runtime=row.runtime;
          });
        });
      });
      return out;
    }
    function lampaVerifiedTmdbId(){
      var cards=lampaEpisodeCards();
      for(var i=0;i<cards.length;i++){
        var card=cards[i],id=Number(card.tmdb_id||
          ((!card.source||card.source==='tmdb')?card.id:0));
        if(Number.isInteger(id)&&id>0&&id<1000000000)return id;
      }
      return 0;
    }
    function genericEpisodeName(value){
      return !value||/^(?:episode|эпизод|серия|сер\.)\s*[#№]?\s*\d+$/i.test(String(value).trim());
    }
    function mergeEpisodes(first,second){
      var map=Object.create(null),order=[];
      (Array.isArray(first)?first:[]).forEach(function(row){
        var number=Number(row&&row.episode_number);
        if(!row||!(number>0&&number<=500))return;
        if(!map[number])order.push(number);
        map[number]=Object.assign({},row);
      });
      (Array.isArray(second)?second:[]).forEach(function(row){
        var number=Number(row&&row.episode_number);
        if(!row||!(number>0&&number<=500))return;
        if(!map[number]){map[number]={episode_number:number};order.push(number);}
        var dest=map[number];
        if(genericEpisodeName(dest.name)&&!genericEpisodeName(row.name))
          dest.name=row.name;
        if(!dest.still_path&&(row.still_path||row.image)){
          dest.still_path=row.still_path||row.image;
          if(row.__csoStillSource)dest.__csoStillSource=row.__csoStillSource;
        }
        if(!dest.air_date&&row.air_date)dest.air_date=row.air_date;
        if(!dest.runtime&&row.runtime)dest.runtime=row.runtime;
      });
      return order.sort(function(a,b){return a-b;}).map(function(n){return map[n];});
    }
    // An episode still is landscape art from that episode, not a series poster.
    // Classify before rendering so artwork never visibly swaps in the list.
    var artworkDimensions=Object.create(null);
    function artworkIdentity(value){
      var url=posterThumbUrl(value);
      if(!url)return '';
      return url.replace(/[?#].*$/,'')
        .replace(/\/(?:w\d+|original|w780|w300|w185)\//i,'/image/')
        .toLowerCase();
    }
    function prepareEpisodeArtwork(episodes,sourceItems,callback){
      episodes=Array.isArray(episodes)?episodes:[];
      sourceItems=Array.isArray(sourceItems)?sourceItems:[];
      var cards=episodes.concat(sourceItems),poster=artworkIdentity(episodePoster());
      var candidates=[],seen=Object.create(null),owners=Object.create(null);
      function candidate(row,source){
        if(!row)return '';
        var raw=source?(row.still_path||row.img||row.image||row.thumb||
          (!row.__csoThumbnail&&row.thumbnail)||''):
          (row.still_path||row.image||'');
        return posterThumbUrl(raw);
      }
      cards.forEach(function(row,index){
        var url=candidate(row,index>=episodes.length),id=artworkIdentity(url);
        if(!id)return;
        var episodeId=Number(row&&(row.episode_number||row.episode))||0;
        var ident=episodeId?'e'+episodeId:'unknown'+index;
        if(!owners[id])owners[id]=Object.create(null);
        owners[id][ident]=true;
      });
      cards.forEach(function(row,index){
        var source=index>=episodes.length,url=candidate(row,source);
        if(!url)return;
        var id=artworkIdentity(url);
        // Same still in two records for the SAME episode is legitimate.
        // Repeated across distinct episodes is probably a show poster.
        if(id===poster||(owners[id]&&Object.keys(owners[id]).length>1)){
          if(source)row.__csoSourceStillInvalid=true;
          else {row.still_path='';row.image='';}
          return;
        }
        if(!seen[id]){seen[id]=true;candidates.push({url:url,id:id});}
      });
      if(!candidates.length||typeof Image!=='function')return callback(episodes);
      var index=0,active=0,complete=0,finished=false,max=3;
      var timer=setTimeout(function(){settle();},320);
      function settle(){
        if(finished)return;
        finished=true;clearTimeout(timer);
        cards.forEach(function(row,i){
          var source=i>=episodes.length,url=candidate(row,source),id=artworkIdentity(url);
          if(!id)return;
          var size=artworkDimensions[id];
          // Unknown external image is not trusted as episode artwork.
          // Official TMDB/Lampa stills survive temporary image network errors.
          // Unknown dimensions at 320ms are not proof of bad artwork:
          // TV WebViews can decode valid images several seconds later.
          // A failed image probe is often just a cold TMDB proxy. The
          // source's exact still_path is still valid metadata, so keep it
          // and allow regular image fallback/retry. Reject verified portrait
          // dimensions and repeated show covers, not transient failures.
          var bad=!!(size&&size.ratio<1.12);
          if(bad){
            if(source)row.__csoSourceStillInvalid=true;
            else {row.still_path='';row.image='';}
          }
        });
        callback(episodes);
      }
      function pump(){
        if(finished)return;
        while(active<max&&index<candidates.length){
          (function(entry){
            active++;
            if(artworkDimensions[entry.id]!==undefined){
              active--;complete++;return;
            }
            var img=new Image(),didFinish=false;
            function end(ok){
              if(didFinish)return;
              didFinish=true;img.onload=null;img.onerror=null;
              var width=Number(img.naturalWidth)||0,
                  height=Number(img.naturalHeight)||0;
              artworkDimensions[entry.id]=ok&&height>0?
                {ratio:width/height}:false;
              active--;complete++;
              if(complete>=candidates.length)settle();else pump();
            }
            img.onload=function(){end(true);};
            img.onerror=function(){end(false);};
            img.src=entry.url;
          })(candidates[index++]);
        }
        if(complete>=candidates.length)settle();
      }
      pump();
    }
    function metadataTitleMatch(name){
      function norm(value){return String(value||'').toLowerCase().replace(/ё/g,'е')
        .replace(/[^a-zа-я0-9]+/gi,' ').trim();}
      var card=object.movie||{};
      var wanted=[card.title,card.name,card.original_title,card.original_name,
        object.search,object.search_one,object.search_two].map(norm).filter(Boolean);
      return !!norm(name)&&wanted.indexOf(norm(name))>=0;
    }
    function metadataYearMatch(year){
      var card=object.movie||{};
      var reference=Number(String(card.first_air_date||card.release_date||
        card.year||'').slice(0,4));
      return !reference||!year||Math.abs(reference-Number(year))<=1;
    }
    function metadataRequest(url,headers,callback){
      var req=new Network(),settled=false;
      var timer=setTimeout(function(){
        if(settled)return;settled=true;
        try{req.clear();}catch(ignored){}
        callback(null);
      },3650);
      function done(json){
        if(settled)return;settled=true;clearTimeout(timer);
        if(typeof json==='string'){try{json=JSON.parse(json);}catch(e){json=null;}}
        callback(json&&typeof json==='object'?json:null);
      }
      try{
        if(req.timeout)req.timeout(3300);
        req.silent(url,done,function(){done(null);},false,
          {headers:headers||{}});
      }catch(e){done(null);}
    }
    // TMDB exposes additional episode stills that are absent from the
    // season list. Query only the verified show ID + exact season/episode,
    // and only after Lampa, balancer, TVmaze and Cinemeta have had a chance.
    // These requests NEVER affect episode/playback identity.
    var exactStillCache=Object.create(null),exactStillCacheCount=0;
    function tmdbExactStillFrame(json){
      var stills=json&&Array.isArray(json.stills)?json.stills:[],
          choices=stills.filter(function(row){
            if(!row||typeof row.file_path!=='string'||
               !/^\/[a-zA-Z0-9_-]{8,}\.(?:jpg|jpeg|png|webp)$/i.test(row.file_path))
              return false;
            var w=Number(row.width)||0,h=Number(row.height)||0,
                ratio=Number(row.aspect_ratio)||(h?w/h:0);
            return ratio>=1.12&&ratio<=2.8;
          }).sort(function(a,b){
            return (Number(b.vote_average)||0)-(Number(a.vote_average)||0);
          });
      return choices.length?posterThumbUrl(choices[0].file_path):'';
    }
    function fetchTmdbExactStills(tmdbId,season,numbers,onBatch,onComplete){
      var api=Lampa.Api&&Lampa.Api.sources&&Lampa.Api.sources.tmdb,
          id=Number(tmdbId),sn=Number(season);
      if(!api||typeof api.get!=='function'||!Number.isInteger(id)||
         id<1||id>999999999||!Number.isInteger(sn)||sn<1||sn>80)
        return;
      var tasks=[],seen=Object.create(null),buffer=[];
      (Array.isArray(numbers)?numbers:[]).slice(0,450).forEach(function(value){
        var n=Number(value);
        if(!Number.isInteger(n)||n<1||n>500||seen[n]||
           tasks.length>=14)return;
        seen[n]=true;
        var key=id+':'+sn+':'+n,memo=exactStillCache[key];
        if(memo&&memo.until>Date.now()){
          if(memo.url)buffer.push({episode_number:n,
            still_path:memo.url,__csoStillSource:'TMDB'});
        }else tasks.push({key:key,n:n});
      });
      function publish(){
        if(!buffer.length)return;
        var rows=buffer.splice(0,buffer.length);
        try{onBatch(rows);}catch(ignore){}
      }
      publish();
      var cursor=0,active=0,settled=0,allDone=false;
      function complete(){
        if(allDone||active||cursor<tasks.length)return;
        allDone=true;publish();
        if(typeof onComplete==='function')onComplete();
      }
      function pump(){
        while(active<3&&cursor<tasks.length){
          (function(task){
            active++;
            var done=false,timer=setTimeout(function(){finish(null);},4100);
            function finish(json){
              if(done)return;
              done=true;clearTimeout(timer);
              var url=tmdbExactStillFrame(json);
              if(exactStillCacheCount>360){
                exactStillCache=Object.create(null);exactStillCacheCount=0;
              }
              if(!exactStillCache[task.key])exactStillCacheCount++;
              exactStillCache[task.key]={
                url:url,until:Date.now()+(url?20*60*1000:3*60*1000)
              };
              if(url)buffer.push({episode_number:task.n,
                still_path:url,__csoStillSource:'TMDB'});
              active--;settled++;
              if(buffer.length>=3)publish();
              if(settled===tasks.length)complete();
              else pump();
            }
            try{
              api.get('tv/'+id+'/season/'+sn+'/episode/'+task.n+
                '/images',{include_image_language:'null,en,ru'},
                function(json){finish(json);},
                function(){finish(null);});
            }catch(error){finish(null);}
          })(tasks[cursor++]);
        }
        if(!active&&cursor===tasks.length)complete();
      }
      pump();
    }
    function addExternalIdentity(meta){
      var card=object.movie||{};
      posterCandidatesCache=null;
      if(meta.poster&&!episodePoster()){
        // External URLs must stay absolute: no TMDB-only image prefix.
        if(!card.poster_path&&!card.poster)card.poster=meta.poster;
      }
      if(meta.title&&!card.title&&!card.name){
        if(isEpisodeMedia(card))card.name=meta.title;
        else card.title=meta.title;
      }
    }
    function fetchExternalEpisodes(season,callback){
      var card=object.movie||{},imdb=String(card.imdb_id||'').trim(),
          wanted=String(card.original_name||card.original_title||
            card.name||card.title||object.search||'').trim(),
          russian=String(card.title||card.name||object.search||wanted).trim(),
          kp=String(card.kp_id||card.kinopoiskId||
            ((card.source==='kinopoisk'||card.source==='kp')?
              card.kinopoisk_id:'')||'').trim(),
          key=String(Lampa.Storage.get('capsule_skaz_online_kinopoisk_key','')||'').trim(),
          token=[imdb,kp,wanted,season,!!key].join('|'),
          cached=externalCache[token];
      if(cached&&cached.until>Date.now())return callback(cached.meta);
      if(externalPending[token]){
        externalPending[token].push(callback);return;
      }
      externalPending[token]=[callback];
      var result={poster:'',title:'',episodes:[],sources:[]},
          finished=false,reportedStills=0,reportedEpisodes=0,reportedDates=0,
          hasImdb=/^tt\d{6,12}$/i.test(imdb),
          // TVmaze, Cinemeta, optional KinoPoisk run IN PARALLEL,
          // instead of 3.65s + 7.3s + 3.65s sequential waits.
          pending=1+(hasImdb?1:0)+(key?1:0),
          deadline=setTimeout(finish,11200);
      function sendPartial(){
        if(finished)return;
        var count=result.episodes.filter(function(row){
          return !!(row&&row.still_path);
        }).length;
        var dates=result.episodes.filter(function(row){return !!(row&&row.air_date);}).length;
        if(count<=reportedStills&&result.episodes.length<=reportedEpisodes&&dates<=reportedDates)return;
        reportedStills=count;reportedEpisodes=result.episodes.length;reportedDates=dates;
        var snapshot={poster:result.poster,title:result.title,
          episodes:result.episodes.slice(),sources:result.sources.slice()};
        (externalPending[token]||[]).forEach(function(cb){
          try{cb(snapshot);}catch(ignore){}
        });
      }
      function finish(){
        if(finished)return;finished=true;clearTimeout(deadline);
        result.complete=true;
        addExternalIdentity(result);
        externalCache[token]={meta:result,until:Date.now()+
          (result.episodes.some(function(ep){return !!ep.still_path;})?
            20*60*1000:45000)};
        var listeners=externalPending[token]||[];
        delete externalPending[token];
        window.__capsuleMetadataLast={
          sources:result.sources.slice(),episodeCount:result.episodes.length,
          stillCount:result.episodes.filter(function(ep){
            return !!ep.still_path;
          }).length,hasPoster:!!result.poster
        };
        listeners.forEach(function(cb){try{cb(result);}catch(ignore){}});
      }
      function done(){
        if(finished)return;
        pending=Math.max(0,pending-1);
        if(!pending)finish();
      }
      function merge(meta,source){
        if(finished||!meta)return;
        if(!result.poster&&/^https?:\/\//i.test(meta.poster||''))
          result.poster=String(meta.poster).slice(0,2048);
        if(!result.title&&meta.title)
          result.title=String(meta.title).slice(0,180);
        result.episodes=mergeEpisodes(result.episodes,
          (Array.isArray(meta.episodes)?meta.episodes:[]).map(function(row){
            return Object.assign({},row,{__csoStillSource:source});
          }));
        if(result.sources.indexOf(source)<0)result.sources.push(source);
        // Publish usable stills immediately; do not wait for the slowest
        // external metadata provider or block focus/navigation in Lampa.
        sendPartial();
      }
      function cinemeta(){
        metadataRequest('https://v3-cinemeta.strem.io/meta/series/'+
          encodeURIComponent(imdb)+'.json',null,function(json){
          var meta=json&&json.meta;
          if(meta&&String(meta.id||imdb).indexOf(imdb)>=0){
            merge({poster:meta.poster||'',title:meta.name||'',
              episodes:(Array.isArray(meta.videos)?meta.videos:[])
                .filter(function(row){
                  return Number(row.season)===Number(season)&&
                    Number(row.episode)>0;
                }).map(function(row){
                  return {episode_number:Number(row.episode),
                    name:row.title||row.name||'',
                    still_path:row.thumbnail||'',
                    air_date:String(row.released||'').slice(0,10)};
                })},'Cinemeta');
          }
          done();
        });
      }
      function tvmaze(){
        var url=hasImdb?
          'https://api.tvmaze.com/lookup/shows?imdb='+encodeURIComponent(imdb):
          wanted?'https://api.tvmaze.com/search/shows?q='+
            encodeURIComponent(wanted):'';
        if(!url)return done();
        metadataRequest(url,null,function(json){
          var show=Array.isArray(json)?
            (json.map(function(row){return row&&row.show;}).filter(function(row){
              return row&&metadataTitleMatch(row.name)&&
                metadataYearMatch(String(row.premiered||'').slice(0,4));
            })[0]||null):json;
          if(!show||!(Number(show.id)>0)||!hasImdb&&
              (!metadataTitleMatch(show.name)||
                !metadataYearMatch(String(show.premiered||'').slice(0,4))))
            return done();
          merge({poster:show.image&&
            (show.image.original||show.image.medium)||'',
            title:show.name||'',episodes:[]},'TVmaze');
          metadataRequest('https://api.tvmaze.com/shows/'+
            Number(show.id)+'/episodes',null,function(rows){
            if(Array.isArray(rows))merge({episodes:rows.filter(function(row){
              return Number(row.season)===Number(season)&&
                Number(row.number)>0;
            }).map(function(row){
              return {episode_number:Number(row.number),name:row.name||'',
                still_path:row.image&&(row.image.medium||
                  row.image.original)||'',
                air_date:row.airdate||'',runtime:Number(row.runtime)||0};
            })},'TVmaze');
            done();
          });
        });
      }
      function kinopoisk(){
        function gotFilm(json){
          if(!json||!metadataYearMatch(json.year||json.yearStart)||
             !(metadataTitleMatch(json.nameRu)||metadataTitleMatch(json.nameEn)||
               metadataTitleMatch(json.nameOriginal)))return done();
          var filmId=Number(json.kinopoiskId||json.filmId||kp);
          merge({title:json.nameRu||json.nameEn||'',
            poster:json.posterUrl||json.posterUrlPreview||'',episodes:[]},
            'Кинопоиск');
          if(!Number.isInteger(filmId)||filmId<1)return done();
          metadataRequest('https://kinopoiskapiunofficial.tech/api/v2.2/films/'+
            filmId+'/seasons',{'X-API-KEY':key},function(data){
            var group=(data&&Array.isArray(data.items)?data.items:[])
              .find(function(item){return Number(item.number)===Number(season);});
            if(group&&Array.isArray(group.episodes))
              merge({episodes:group.episodes.map(function(ep){
                return {episode_number:Number(ep.episodeNumber)||0,
                  name:ep.nameRu||ep.nameEn||'',
                  air_date:ep.releaseDate||''};
              })},'Кинопоиск');
            done();
          });
        }
        if(/^\d{1,10}$/.test(kp)){
          metadataRequest('https://kinopoiskapiunofficial.tech/api/v2.2/films/'+
            encodeURIComponent(kp),{'X-API-KEY':key},gotFilm);
        }else if(wanted){
          metadataRequest('https://kinopoiskapiunofficial.tech/api/v2.1/films/search-by-keyword?keyword='+
            encodeURIComponent(russian)+'&page=1',{'X-API-KEY':key},
            function(data){
              var found=(data&&Array.isArray(data.films)?data.films:[])
                .find(function(row){
                  return metadataYearMatch(row.year)&&
                    (metadataTitleMatch(row.nameRu)||
                      metadataTitleMatch(row.nameEn));
                });
              if(!found)return done();
              metadataRequest('https://kinopoiskapiunofficial.tech/api/v2.2/films/'+
                Number(found.filmId),{'X-API-KEY':key},gotFilm);
            });
        }else done();
      }
      tvmaze();
      if(hasImdb)cinemeta();
      if(key)kinopoisk();
    }
    this.getEpisodes = function(season,call,onUpdate,sourceItems,onCatalog){
      // Harvest current playable-row artwork; unlike playback routing,
      // image evidence may also come from a different verified balancer.
      if(typeof rememberBalancerEpisodeArt==='function')
        rememberBalancerEpisodeArt(sourceItems||[],activeContentUrl,balanser,season);
      var embedded=mergeEpisodes(mergeEpisodes(localEpisodes(season),
            lampaLocalEpisodeRows(season)),
            typeof balancerEpisodeArtRows==='function'?
              balancerEpisodeArtRows(season):[]),card=object.movie||{},
          id=lampaVerifiedTmdbId(),key=[
            String(card.imdb_id||card.original_name||card.name||card.id||''),
            String(id||''),Number(season)||0].join(':'),
          cached=metadataCache[key];
      if(!isEpisodeMedia(card)){call(embedded);return;}
      var seasonInfo=(Array.isArray(card.seasons)?card.seasons:[]).find(function(row){
        return row&&Number(row.season_number||row.number)===Number(season);
      }),declared=Number(seasonInfo&&seasonInfo.episode_count)||0;
      if(cached&&cached.expire>Date.now()&&
          (!onCatalog||cached.catalogReady&&(!declared||cached.episodes.length>=declared))){
        var warm=mergeEpisodes(cached.episodes,embedded);
        if(typeof onCatalog==='function')onCatalog(warm,true);
        return prepareEpisodeArtwork(warm,sourceItems||[],call);
      }
      if(metadataPending[key]){
        metadataPending[key].push({call:call,items:sourceItems||[],catalog:onCatalog});
        return;
      }
      metadataPending[key]=[{call:call,items:sourceItems||[],catalog:onCatalog}];
      var best=embedded,sourceRows=sourceItems||[],
          owner=this,finished=false,tmdbDone=false,tmdbSettled=false,
          externalStarted=false,catalogReady=false;
      function notifyCatalog(complete){
        catalogReady=catalogReady||!!complete;
        if(catalogReady&&metadataCache[key])metadataCache[key].catalogReady=true;
        var callbacks=[];
        if(typeof onCatalog==='function')callbacks.push(onCatalog);
        (metadataPending[key]||[]).forEach(function(listener){
          if(typeof listener.catalog==='function'&&callbacks.indexOf(listener.catalog)<0)
            callbacks.push(listener.catalog);
        });
        callbacks.forEach(function(cb){try{cb(best,catalogReady);}catch(ignore){}});
      }
      function publishLate(rows,preferIncoming){
        if(!finished||!Array.isArray(rows)||!rows.length)return;
        var live=metadataCache[key],
            merged=preferIncoming?
              mergeEpisodes(rows,live&&live.episodes||[]):
              mergeEpisodes(live&&live.episodes||[],rows);
        if(live)live.episodes=merged;
        else metadataCache[key]={episodes:merged,expire:Date.now()+20*60*1000};
        var entry=metadataCache[key];
        if(catalogReady)entry.catalogReady=true;
        var generation=entry.__csoLateGeneration=
              (Number(entry.__csoLateGeneration)||0)+1;
        if(typeof onUpdate==='function')
          prepareEpisodeArtwork(merged,sourceRows,function(prepared){
            var cache=metadataCache[key];
            if(!cache||cache.__csoLateGeneration!==generation)return;
            cache.episodes=prepared;
            try{onUpdate(prepared);}catch(ignore){}
          });
      }
      // One wall-clock budget instead of TMDB -> backups -> image probing
      // sequential waits. Late callbacks only warm the cache for next open.
      var deadline=setTimeout(finish,1150);
      function finish(){
        if(finished)return;
        finished=true;clearTimeout(deadline);
        var material=best,entry=metadataCache[key]||{},
            generation=(Number(entry.__csoLateGeneration)||0)+1;
        // Register initial metadata before image probing. A late TMDB
        // response can arrive DURING the 320ms probe, and must not be
        // overwritten by its older result.
        entry.__csoLateGeneration=generation;
        entry.episodes=material;
        entry.catalogReady=!!(catalogReady||entry.catalogReady);
        // Incomplete artwork must not be frozen in the cache for 20 min.
        var declared=Math.max(sourceRows.length,material.length);
        var stillCount=material.filter(function(row){
          return !!(row&&row.still_path);
        }).length;
        entry.expire=Date.now()+(declared&&stillCount>=declared?
          20*60*1000:65*1000);
        metadataCache[key]=entry;
        prepareEpisodeArtwork(material,sourceRows,function(rows){
          var live=metadataCache[key];
          if(live&&live.__csoLateGeneration===generation)
            live.episodes=rows;
          else if(live)rows=live.episodes||rows;
          var listeners=metadataPending[key]||[];
          delete metadataPending[key];
          listeners.forEach(function(listener){
            if(listener.items===sourceRows){
              try{listener.call(rows);}catch(ignore){}
            }else{
              prepareEpisodeArtwork(rows,listener.items,function(prepared){
                try{listener.call(prepared);}catch(ignore){}
              });
            }
          });
        });
      }
      function usefulStill(rows){
        return Array.isArray(rows)&&rows.length&&rows.some(function(row){
          return row&&row.still_path&&!genericEpisodeName(row.name);
        });
      }
      function imagesNeeded(rows){
        var needed=Math.max((sourceRows||[]).length,(rows||[]).length);
        if(!needed)return false;
        return (rows||[]).filter(function(row){
          return !!(row&&row.still_path);
        }).length<needed;
      }
      function needMore(rows){
        return !Array.isArray(rows)||!rows.length||
          rows.some(function(ep){
            return !ep||!ep.still_path||genericEpisodeName(ep.name);
          })||rows.length<Math.max(embedded.length,sourceRows.length);
      }
      function fallback(){
        if(externalStarted)return;
        artworkStat.external=true;
        externalStarted=true;
        fetchExternalEpisodes(season,function(meta){
          // Once rendered, do not visibly replace tiles. Future openings
          // may benefit from the completed external metadata.
          if(meta&&meta.episodes){
            artworkStat.externalStills=meta.episodes.filter(function(row){
              return !!(row&&row.still_path);
            }).length;
            var merged=mergeEpisodes(best,meta.episodes);
            best=merged;
            notifyCatalog(!!meta.complete&&best.length>0&&(!declared||best.length>=declared));
            if(!finished){
              if(tmdbDone&&usefulStill(best)&&!needMore(best))finish();
            }else publishLate(merged);
          }
        });
      }
      // The native Lampa episode screen uses Api.seasons(tv, [season]).
      // Reuse that built-in catalog/cache before making a duplicate TMDB
      // request. The later direct TMDB/English request is only a fallback.
      var artworkStat={
        season:Number(season)||0,cardRows:embedded.length,
        cardStills:embedded.filter(function(row){return !!row.still_path;}).length,
        balancerStills:0,nativeRows:0,nativeStills:0,tmdbRows:0,tmdbStills:0,
        externalStills:0,imdbResolved:false,
        directFallback:false,external:false,titleResolved:false,exactRequested:0,exactStills:0
      };
      window.__capsuleArtworkLast=artworkStat;
      // Never hold the first episode list open for provider artwork.
      // Only request up to two alternative verified season menus when
      // this season is missing frames; these are image-only reads.
      if(typeof loadBalancerArtRoutes==='function')
        setTimeout(function(){
          if(!imagesNeeded(best))return;
          loadBalancerArtRoutes(season,
            function(html,url){return owner.parseProviderRows(html,url);},
            function(rows){
              if(!rows||!rows.length)return;
              best=mergeEpisodes(best,rows);
              if(finished)publishLate(best);
              artworkStat.balancerStills=rows.filter(function(row){
                return !!row.still_path;
              }).length;
            });
        },650);
      var fallbackTimer=setTimeout(fallback,600),
          tmdbTimer=setTimeout(function(){
            if(!tmdbDone){tmdbDone=true;fallback();}
          },950),nativeSettled=false,directStarted=false;
      function acceptRows(rows,sourceName){
        rows=(Array.isArray(rows)?rows:[]).filter(function(row){
          var number=Number(row&&row.episode_number),
              group=Number(row&&row.season_number||0);
          return number>=1&&number<=500&&
            (!group||group===Number(season));
        }).map(function(row){
          return Object.assign({},row,{
            __csoStillSource:sourceName
          });
        });
        if(!rows.length)return false;
        best=mergeEpisodes(rows,best);
        notifyCatalog(!declared||best.length>=declared);
        var stills=rows.filter(function(row){return !!row.still_path;}).length;
        if(sourceName==='Lampa'){
          artworkStat.nativeRows=rows.length;artworkStat.nativeStills=stills;
        }else{
          artworkStat.tmdbRows=rows.length;artworkStat.tmdbStills=stills;
        }
        if(finished)publishLate(best,true);
        else if(!needMore(best)){
          clearTimeout(fallbackTimer);
          clearTimeout(tmdbTimer);
          finish();
        }
        return rows.some(function(row){return !!row.still_path;});
      }
      function directTmdb(tmdbId,english){
        if(directStarted)return;
        directStarted=true;artworkStat.directFallback=true;
        var tmdb=Lampa.Api&&Lampa.Api.sources&&Lampa.Api.sources.tmdb;
        if(!tmdb||typeof tmdb.get!=='function')return fallback();
        // Lampa's TMDB source accepts params.langs, NOT params.language.
        // See src/core/api/sources/tmdb.js -> url(method, params).
        var params=english?{langs:'en-US'}:{};
        try{
          tmdb.get('tv/'+tmdbId+'/season/'+season,params,
            function(data){
              if(tmdbSettled)return;
              tmdbSettled=true;tmdbDone=true;clearTimeout(tmdbTimer);
              if(!acceptRows(data&&data.episodes,'TMDB'))fallback();
            },
            function(){
              if(tmdbSettled)return;
              tmdbSettled=true;tmdbDone=true;fallback();
            });
        }catch(error){tmdbSettled=true;fallback();}
      }
      function searchExactEpisodeArtwork(tmdbId){
        setTimeout(function(){
          if(owner.__csoDead||!Number.isInteger(Number(tmdbId)))return;
          // Read the validated late cache so duplicate series covers that
          // failed the landscape/uniqueness filter count as missing.
          var current=metadataCache[key]&&metadataCache[key].episodes||best,
              known=Object.create(null),needed=Object.create(null);
          (current||[]).forEach(function(row){
            var number=Number(row&&row.episode_number);
            if(number>0&&row.still_path)known[number]=true;
            if(number>0)needed[number]=true;
          });
          (sourceRows||[]).forEach(function(row){
            var number=Number(row&&(row.episode||row.episode_number));
            if(number>0&&number<=500)needed[number]=true;
          });
          var missing=Object.keys(needed).map(Number).filter(function(n){
            return !known[n];
          }).sort(function(a,b){return a-b;});
          if(!missing.length)return;
          // 0.30.12 checked only the first 14 missing episodes in a
          // season. Long series stayed blank after episode 14. Process
          // further bounded batches sequentially (3 requests at a time).
          var candidates=missing.slice(0,56),offset=0;
          function nextBatch(){
            if(owner.__csoDead||offset>=candidates.length)return;
            var batch=candidates.slice(offset,offset+14);
            offset+=batch.length;
            artworkStat.exactRequested+=batch.length;
            fetchTmdbExactStills(tmdbId,season,batch,function(rows){
              if(!rows||!rows.length)return;
              artworkStat.exactStills=(artworkStat.exactStills||0)+rows.length;
              best=mergeEpisodes(rows,best);
              if(finished)publishLate(best,true);
              else if(!needMore(best))finish();
            },function(){
              if(offset<candidates.length)
                setTimeout(nextBatch,400);
            });
          }
          nextBatch();
        },2050);
      }
      function nativeLampa(tmdbId){
        if(!Number.isInteger(Number(tmdbId))||tmdbId<=0)return fallback();
        searchExactEpisodeArtwork(Number(tmdbId));
        var api=Lampa.Api;
        if(!api||typeof api.seasons!=='function')
          return directTmdb(tmdbId,false);
        var timer=setTimeout(function(){
          if(!nativeSettled)directTmdb(tmdbId,false);
        },1850);
        try{
          api.seasons({id:Number(tmdbId),source:'tmdb'},[Number(season)],
            function(payload){
              if(nativeSettled)return;
              nativeSettled=true;clearTimeout(timer);
              var response=payload&&payload[String(season)],
                  rows=response&&Array.isArray(response.episodes)?
                    response.episodes:[];
              acceptRows(rows,'Lampa');
              if(needMore(best)){
                // Even one still is insufficient if most episodes are
                // missing images. Fill gaps from the English TMDB catalog.
                directTmdb(tmdbId,true);
              }
            });
        }catch(error){
          clearTimeout(timer);nativeSettled=true;
          directTmdb(tmdbId,false);
        }
      }
      if(Number.isInteger(id)&&id>0){
        nativeLampa(id);
      }else{
        // Skaz calls the direct TMDB season endpoint, but its loose CUB
        // ID assumption can fetch unrelated shows. Resolve the true ID by
        // IMDb; when absent, use a strict title/year-checked TMDB TV search.
        var imdb=String(card.imdb_id||'').trim(),
            tmdb=Lampa.Api&&Lampa.Api.sources&&Lampa.Api.sources.tmdb;
        function byTitle(){
          var title=String(card.original_name||card.original_title||
            card.name||card.title||object.search||'').trim().slice(0,140);
          if(!title||!tmdb||typeof tmdb.get!=='function')
            return fallback();
          try{
            tmdb.get('search/tv',{query:encodeURIComponent(title)},
              function(answer){
                var matches=(answer&&Array.isArray(answer.results)?
                  answer.results:[]).filter(function(row){
                  return row&&Number.isInteger(Number(row.id))&&
                    Number(row.id)>0&&Number(row.id)<1000000000&&
                    metadataYearMatch(String(row.first_air_date||'').slice(0,4))&&
                    (metadataTitleMatch(row.name)||
                      metadataTitleMatch(row.original_name));
                });
                // Ambiguous remakes are worse than missing images.
                if(matches.length!==1)return fallback();
                artworkStat.titleResolved=true;
                nativeLampa(Number(matches[0].id));
              },function(){fallback();});
          }catch(error){fallback();}
        }
        if(!/^tt\d{6,12}$/i.test(imdb)||!tmdb||
            typeof tmdb.get!=='function')byTitle();
        else try{
          tmdb.get('find/'+encodeURIComponent(imdb)+
            '?external_source=imdb_id',{},function(answer){
              var candidates=answer&&Array.isArray(answer.tv_results)?
                answer.tv_results:[],
                match=candidates.find(function(row){
                  return row&&metadataYearMatch(String(
                    row.first_air_date||'').slice(0,4))&&
                    (metadataTitleMatch(row.name)||
                     metadataTitleMatch(row.original_name));
                });
              var discovered=Number(match&&match.id)||0;
              if(discovered>0&&discovered<1000000000){
                artworkStat.imdbResolved=true;
                nativeLampa(discovered);
              }else byTitle();
            },function(){byTitle();});
        }catch(error){byTitle();}
      }
    };
    this.watched = function(set) {
      var file_id = Lampa.Utils.hash(object.movie.number_of_seasons ? object.movie.original_name : object.movie.original_title);
      var watched = Lampa.Storage.cache('amedia_auto_watched_last', 5000, {});
      if (set) {
        if (!watched[file_id]) watched[file_id] = {};
        Lampa.Arrays.extend(watched[file_id], set, true);
        // Clean obsolete playback-version metadata from existing entries.
        delete watched[file_id].balanser;
        delete watched[file_id].balanser_name;
        delete watched[file_id].voice_id;
        delete watched[file_id].voice_name;
        Lampa.Storage.set('amedia_auto_watched_last', watched);
        this.updateWatched();
      } else {
        return watched[file_id];
      }
    };
    this.updateWatched = function() {
      if(nativeSurface){nativeRefresh();return;}
      var watched = this.watched();
      var body = scroll.body().find('.online-prestige-watched .online-prestige-watched__body').empty();
      if (watched) {
        var line = [];
        if (watched.season) line.push(Lampa.Lang.translate('torrent_serial_season') + ' ' + watched.season);
        if (watched.episode) line.push(Lampa.Lang.translate('torrent_serial_episode') + ' ' + watched.episode);
        line.forEach(function(n) {
          body.append('<span>' + n + '</span>');
        });
      } else body.append('<span>' + Lampa.Lang.translate('lampac_no_watch_history') + '</span>');
    };
    /**
     * Отрисовка файлов
     */
    var drawGeneration=0,drawCatalogTimer=0;
    this.draw = function(items) {
      clearTimeout(drawCatalogTimer);drawCatalogTimer=0;
      var generation=++drawGeneration;
      var drawRequestRevision=requestRevision,drawBalancer=balanser;
      var _this8 = this;
      var params = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : {};
      if (!items.length&&!params.unavailableSeason) return this.empty();
      // Playback rows stay authoritative. Await the season catalogue before
      // the first paint; image decoding remains lazy.
      var rowsByEpisode=Object.create(null),seasonRequested=Number(items[0]&&
            (items[0].season||items[0].season_number))||Number(params.unavailableSeason)||
            balancerArtSeasonFromUrl(activeContentUrl)||0,
          drawStarted=Date.now(),placeholderRows=Object.create(null),
          playableNumbers=Object.create(null),providerFuture=Object.create(null);
      var menu=this.__csoUpcomingMenu;
      if(menu&&menu.revision===requestRevision&&menu.source===balanser)
        (menu.rows||[]).slice(0,500).forEach(function(row){
          var number=balancerEpisodeNumber(row),
              season=Number(row.season||row.season_number)||seasonRequested;
          if(number&&season&&season===seasonRequested)providerFuture[number]=row;
        });
      items.forEach(function(item,index){
        playableNumbers[Number(item.episode||index+1)]=true;
      });
      function addUnavailableEpisodes(metadata,append,allowNew){
        if(!isEpisodeMedia(object.movie)||params.similars||!seasonRequested)return;
        var today=new Date(),dayStart=Date.UTC(today.getFullYear(),today.getMonth(),today.getDate()),
            catalog=Object.create(null);
        (metadata||[]).forEach(function(row){
          var number=Number(row&&row.episode_number);
          if(Number.isInteger(number)&&number>0&&number<=500)catalog[number]=row;
        });
        Object.keys(providerFuture).forEach(function(key){
          if(!catalog[key])catalog[key]={episode_number:Number(key)};
        });
        Object.keys(catalog).forEach(function(key){
          var n=Number(key),episode=catalog[key],provider=providerFuture[n];
          if(playableNumbers[n])return;
          var date=String(provider&&(provider.air_date||provider.release_date||
            provider.date)||episode.air_date||'').slice(0,10),day=NaN;
          if(/^\d{4}-\d{2}-\d{2}$/.test(date)){
            var utc=Date.parse(date+'T00:00:00Z');
            if(isFinite(utc)&&new Date(utc).toISOString().slice(0,10)===date)
              day=Math.round((utc-dayStart)/86400000);
          }
          var existing=placeholderRows[n];
          if(!existing&&allowNew===false)return;
          if(!provider&&!(day>=0)&&!existing)return;
          var label=day>0?'Скоро выйдет · '+day+' дн.':
            day===0?'Выходит сегодня':day<0?'Пока недоступно':'Скоро выйдет';
          var sourceTitle=String(provider&&(provider.title||provider.name||provider.text)||'')
            .replace(/\s*(?:[·—-]\s*)?(?:скоро выйдет|coming soon)\s*$/i,'').trim();
          var title=String(sourceTitle&&!genericEpisodeName(sourceTitle)?sourceTitle:
            episode.name||sourceTitle||'Серия '+n).slice(0,200);
          var runtime=Number(provider&&(provider.runtime||provider.duration_minutes)||episode.runtime)||0;
          var candidates=provider?balancerArtCandidates(provider):[],
              knownArt=balancerEpisodeArtUrls(seasonRequested,n),
              still=candidates[0]||knownArt[0]||balancerArtImageUrl(episode.still_path);
          var html=existing;
          if(!html){
            html=Lampa.Template.get('lampac_prestige_full',{title:'',time:'',info:'',quality:''});
            html.addClass('cso-unavailable-episode')
              .attr('data-cso-episode',seasonRequested+':'+n)
              .attr('aria-disabled','true').css('opacity','0.5');
            var image=html.find('.online-prestige__img');
            image.addClass('cso-episode-art cso-poster-pending');
            image.append($('<div class="online-prestige__episode-number"></div>')
              .text(csoEpisodeNumberText(n)));
            var img=image.find('img')[0],loader=html.find('.online-prestige__loader');
            if(img){
              img.__csoEpisodeArtKey=seasonRequested+':'+n;
              img.loading='lazy';img.decoding='async';
              img.onload=function(){csoArtworkSettled(img,image);loader.remove();};
              img.onerror=function(){
                if(usePosterThumb(img,image,img.currentSrc||img.src))return;
                csoArtworkMissing(img,image);loader.remove();
              };
              images.push(img);
              if(still)scheduleThumbnail(img,still);
              else if(!usePosterThumb(img,image))csoArtworkMissing(img,image);
            }
            loader.remove();
            html.on('hover:focus',function(e){
              var focused=e.currentTarget||e.target;
              last=focused;lastFocusZone='episode';
              lastFocusedEpisode=seasonRequested+':'+n;scheduleFocusScroll(focused);
            });
            placeholderRows[n]=html;append(html,n);
          }else if(still){
            var lateImg=html.find('img')[0],lateImage=html.find('.online-prestige__img');
            if(lateImg&&lateImg.__csoRequestedArtworkUrl!==still&&
                !lateImage.hasClass('cso-poster-ready')){
              lateImg.__csoPosterFallback=false;
              lateImg.onerror=function(){
                if(usePosterThumb(lateImg,lateImage,lateImg.currentSrc||lateImg.src))return;
                csoArtworkMissing(lateImg,lateImage);
              };
              scheduleThumbnail(lateImg,still);
            }
          }
          if(!existing||sourceTitle||episode.name)html.find('.online-prestige__title').text(title);
          if(!existing||isFinite(day))html.find('.online-prestige__quality').text(label);
          if(runtime>0&&runtime<=600)html.find('.online-prestige__time')
            .text(Lampa.Utils.secondsToTime(runtime*60,true));
          if(date&&isFinite(day))html.find('.online-prestige__info').text(date);
        });
      }
      function paintEpisodes(episodes){
        if(generation!==drawGeneration||drawRequestRevision!==requestRevision||
           drawBalancer!==balanser||_this8.__csoDead)return; // late source / season callback
        if(nativeSurface){nativePrepareEpisodes(items,episodes,params,seasonRequested);return;}
        // Lampa.Scroll.append ultimately calls DOM append(). Repeatedly
        // appending dozens of rows caused layout/paint churn on TV WebView.
        var stagedRows=document.createDocumentFragment();
        function stageRow(row){
          if(row&&row[0]){
            stagedRows.appendChild(row[0]);
            lastEpisodeNode=row[0];
          }
        }
        var episodeIndex=Object.create(null);
        episodes.forEach(function(row){
          if(row&&row.episode_number)episodeIndex[Number(row.episode_number)]=row;
        });
        var fallbackPoster=episodePoster();
        // Retire any queued swaps with the previous DOM generation before
        // the new fragment mounts. Old async image callbacks will fail the
        // isConnected guard rather than repainting detached television rows.
        csoArtSwapQueue.length=0;
        csoLegacyArtSwapQueue.length=0;
        clearTimeout(csoLegacyArtFlushTimer);
        csoLegacyArtFlushTimer=0;
        if(csoArtSwapObserver){
          csoArtSwapObserver.disconnect();
          csoArtSwapObserver=null;
        }
        var oldImages=images;images=[];
        var viewed = Lampa.Storage.cache('online_view', 5000, []);
        var lastPlayableEpisode=_this8.getLastEpisode(items);
        var serial = isEpisodeMedia(object.movie);
        var choice = _this8.getChoice();
        var fully = window.innerWidth > 480;
        var scroll_to_element = false;
        var scroll_to_mark = false;
        items.forEach(function(element, index) {
          var episode = serial&&!params.similars?
            (episodeIndex[Number(element.episode||index+1)]||false):false;
          var episode_num = element.episode || index + 1;
          var sourceTitle=String(element.title||element.name||element.text||'').trim();
          var specificTitle=!!sourceTitle&&
            !/^(?:(?:серия|эпизод|episode|сер\.)\s*[#№]?\s*\d+|\d+\s*(?:серия|эпизод|episode)?|дублированный|дубляж|по умолчанию)$/i.test(sourceTitle);
          var episode_last = choice.episodes_view[element.season];
          var voice_name = serial ?
            (element.__csoUnverifiedVoice?
              (csoSeriesTrackLabel(element)||'Неизвестно'):
            (element.__csoExpectedVoice||
              // The actual episode's named studio is more authoritative
              // than the choice label inherited from a parent menu.
              element.__csoOriginalVoice||csoSeriesTrackLabel(element)||
              (element.__csoSupplementSource&&element.voice_name)||
              choice.voice_name||(filter_find.voice[0]&&filter_find.voice[0].title)||
              element.voice_name||'Неизвестно')):
            (element.voice_name||element.translate_voice||element.text||
              choice.voice_name||'Неизвестно');
          if(serial)voice_name=csoSeriesDisplayVoice(
            element.__csoVerifiedSource||element.__csoSupplementSource||balanser,
            voice_name,!!element.__csoExpectedVoice);
          if (element.quality) {
            element.qualitys = element.quality;
            element.quality = Lampa.Arrays.getKeys(element.quality)[0];
          }
          Lampa.Arrays.extend(element, {
            voice_name: voice_name,
            info: voice_name.length > 60 ? voice_name.substr(0, 60) + '...' : voice_name,
            quality: '',
            time: serial?
              Lampa.Utils.secondsToTime((episode ? episode.runtime :
                object.movie.runtime||0)*60,true):
              csoFilmDurationLabel(element,object.movie)
          });
          var hash_timeline=csoTimelineHash(object.movie,
            element.season,element.episode);
          var hash_behold = Lampa.Utils.hash(element.season ? [element.season, element.season > 10 ? ':' : '', element.episode, object.movie.original_title||object.movie.original_name||'', element.voice_name].join('') : (object.movie.original_title||object.movie.title||object.movie.name||'') + element.voice_name);
          var data = {
            hash_timeline: hash_timeline,
            hash_behold: hash_behold
          };
          var info = [];
          if (element.season) {
            element.translate_episode_end = lastPlayableEpisode;
            element.translate_voice = element.voice_name;
          }
          if (element.text && !episode) element.title = element.text;
          // Link progress to the card rather than the provider/voice URL.
          // This allows native Lampa resume after switching Alloha/Filmix.
          element.timeline=csoTimelineFor(object.movie,
            element.season,element.episode);
          if (episode) {
            if(!specificTitle&&episode.name)element.title=episode.name;
            if (element.info.length < 30 && episode.vote_average) info.push(Lampa.Template.get('lampac_prestige_rate', {
              rate: parseFloat(episode.vote_average + '').toFixed(1)
            }, true));
            if (episode.air_date && fully) info.push(Lampa.Utils.parseTime(episode.air_date).full);
          } else if (object.movie.release_date && fully) {
            info.push(Lampa.Utils.parseTime(object.movie.release_date).full);
          }
          if (!serial && object.movie.tagline && element.info.length < 30) info.push(object.movie.tagline);
          if (element.info) info.push(element.info);
          if (info.length) element.info = info.map(function(i) {
            return '<span>' + i + '</span>';
          }).join('<span class="online-prestige-split">●</span>');
          var html = Lampa.Template.get('lampac_prestige_full', Object.assign({},element,{title:''}));
          html.find('.online-prestige__title').text(String(element.title||element.text||''));
          var episodeKey=String(element.season||0)+':'+String(element.episode||index+1);
          html.attr('data-cso-episode',episodeKey);
          csoDownloads.markEpisode(html,object.movie,element.season,element.episode);
          if(object.cso_download_mode){
            html.addClass('cso-dl-selectable');
            html.find('.online-prestige__img').append($('<span class="cso-dl-choose" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 4 4 10-10"/></svg></span>'));
          }
          var loader = html.find('.online-prestige__loader');
          var image = html.find('.online-prestige__img');
		  if(object.balanser) image.hide();
          if (serial && typeof episode_last !== 'undefined' && episode_last == episode_num) {
            scroll_to_element = html;
          }
          // When TMDB has no episode still, softly reuse the title poster.
          // Keep the frame and numbering stable; never request a blank TMDB URL.
          var img=html.find('img')[0];
          if(serial&&img){
            var selectedSeason=Number(element.season||seasonRequested)||0;
            img.__csoEpisodeArtKey=selectedSeason+':'+Number(episode_num);
          }
          var sourceStill=serial&&element.__csoSourceStillInvalid?'':
            posterThumbUrl(element.still_path||element.img||
            element.image||(serial?'':element.poster_path||element.poster)||
            element.thumb||(!element.__csoThumbnail?element.thumbnail:'')||
            (serial?'':element.cover));
          var still=sourceStill||(episode?posterThumbUrl(episode.still_path):
              posterThumbUrl(serial?'':object.movie.backdrop_path));
          // Persist the exact episode artwork URL as DATA, not a loaded
          // bitmap or image.src. TV lazy loading remains unchanged.
          if(serial)element.__csoPlaylistArtwork=sourceStill||
            (episode?posterThumbUrl(episode.still_path):'')||'';
          // A blurred placeholder exists before any episode still arrives.
          if(serial)image.addClass('cso-episode-art cso-poster-pending');
          if(img&&(serial||still||fallbackPoster)){
            // Number label is static; adding it on image load caused a
            // layout change during scroll, once for EVERY thumbnail.
            if(serial&&!image.find('.online-prestige__episode-number').length)
              image.append($('<div class="online-prestige__episode-number"></div>')
                .text(csoEpisodeNumberText(element.episode||index+1)));
            img.onload=function(){
              if(serial&&!img.__csoPosterFallback&&
                  img.naturalHeight>0&&img.naturalWidth/img.naturalHeight<1.12){
                var candidate=rowsByEpisode[Number(episode_num)];
                if(candidate)candidate.sourceImage=false;
                if(usePosterThumb(img,image,img.currentSrc||img.src))return;
              }
              element.thumbnail=img.src;
              if(serial)csoArtworkSettled(img,image);
              else image.addClass('online-prestige__img--loaded');
              loader.remove();
            };
            img.onerror=function(){
              if(usePosterThumb(img,image,img.currentSrc||img.src))
                return;
              if(serial)csoArtworkMissing(img,image);
              else{img.onerror=null;img.src='./img/img_broken.svg';}
              loader.remove();
            };
            img.loading='lazy';img.decoding='async';
            if(still)scheduleThumbnail(img,still);
            else if(!usePosterThumb(img,image))csoArtworkMissing(img,image);
            if(serial)loader.remove();
            images.push(img);
            element.thumbnail=img.src;
            element.__csoThumbnail=true;
          }else{
            loader.remove();
            if(serial){
              csoArtworkMissing(img,image);
              image.append($('<div class="online-prestige__episode-number"></div>')
                .text(csoEpisodeNumberText(element.episode||index+1)));
            }
          }
          if(serial)rowsByEpisode[Number(episode_num)]={
            html:html,img:img,image:image,element:element,
            specificTitle:specificTitle,sourceImage:!!sourceStill
          };
          html.find('.online-prestige__timeline').append(Lampa.Timeline.render(element.timeline));
          if (viewed.indexOf(hash_behold) !== -1) {
            scroll_to_mark = html;
            html.find('.online-prestige__img').append('<div class="online-prestige__viewed">' + Lampa.Template.get('icon_viewed', {}, true) + '</div>');
          }
          element.mark = function() {
            viewed = Lampa.Storage.cache('online_view', 5000, []);
            if (viewed.indexOf(hash_behold) == -1) {
              viewed.push(hash_behold);
              Lampa.Storage.set('online_view', viewed);
              if (html.find('.online-prestige__viewed').length == 0) {
                html.find('.online-prestige__img').append('<div class="online-prestige__viewed">' + Lampa.Template.get('icon_viewed', {}, true) + '</div>');
              }
            }
            choice = _this8.getChoice();
            if (serial) {
              choice.episodes_view[element.season] = episode_num;
            }
            _this8.saveChoice(choice);
            _this8.watched({
              episode: element.episode,
              season: element.season
            });
          };
          element.unmark = function() {
            viewed = Lampa.Storage.cache('online_view', 5000, []);
            if (viewed.indexOf(hash_behold) !== -1) {
              Lampa.Arrays.remove(viewed, hash_behold);
              Lampa.Storage.set('online_view', viewed);
              Lampa.Storage.remove('online_view', hash_behold);
              html.find('.online-prestige__viewed').remove();
            }
          };
          element.timeclear = function() {
            element.timeline.percent = 0;
            element.timeline.time = 0;
            element.timeline.duration = 0;
            Lampa.Timeline.update(element.timeline);
          };
          html.on('hover:enter', function() {
            if (object.movie.id&&!object.cso_download_mode) Lampa.Favorite.add('history', object.movie, 100);
            if (params.onEnter) params.onEnter(element, html, data);
          }).on('hover:focus', function(e) {
            var focused=e.currentTarget||e.target;
            last=focused;
            lastFocusZone='episode';
            lastFocusedEpisode=episodeKey;

            if(params.onFocus)params.onFocus(element,html,data);
            scheduleFocusScroll(focused);
          });
          if (params.onRender) params.onRender(element, html, data);
          if(!object.cso_download_mode)_this8.contextMenu({
            html: html,
            element: element,
            onFile: function onFile(call) {
              if (params.onContextMenu) params.onContextMenu(element, html, data, call);
            },
            onClearAllMark: function onClearAllMark() {
              items.forEach(function(elem) {
                elem.unmark();
              });
            },
            onClearAllTime: function onClearAllTime() {
              items.forEach(function(elem) {
                elem.timeclear();
              });
            }
          });
          stageRow(html);
        });
        addUnavailableEpisodes(episodes,function(html){stageRow(html);});
        // One atomic DOM swap rather than a blank frame + progressive rows.
        var wholeList=document.createDocumentFragment();
        var lastWatched=_this8.watched();
        if(!object.cso_download_mode&&!object.balanser&&lastWatched&&
           Number(lastWatched.season)>0&&Number(lastWatched.episode)>0){
          var watchedNode=Lampa.Template.get('lampac_prestige_watched',{});
          watchedNode.on('hover:focus',function(){
            last=this;lastFocusZone='watched';lastFocusedEpisode='';
            scheduleFocusScroll(this);
          }).on('hover:enter',function(){
            var watched=_this8.watched()||{};
            var key=String(Number(watched.season)||0)+':'+
              String(Number(watched.episode)||0);
            var match=scroll.body().find('.online-prestige--full').filter(function(){
              return $(this).attr('data-cso-episode')===key;
            }).first();
            if(match.length)match.trigger('hover:enter');
            else _this8.showSeasonPicker();
          });
          if(watchedNode&&watchedNode[0])wholeList.appendChild(watchedNode[0]);
        }
        wholeList.appendChild(stagedRows);
        var endSpacer=document.createElement('div');
        endSpacer.className='cso-end-spacer'+
          (serial?' cso-series-end-spacer':'');
        endSpacer.setAttribute('aria-hidden','true');
        wholeList.appendChild(endSpacer);
        scroll.clear();
        scroll.append(wholeList);
        seriesEndSpacer=serial?endSpacer:null;
        seriesEndInset=-1;
        if(seriesEndSpacer){
          var screen=scroll.render&&scroll.render()[0];
          if(screen&&screen.getBoundingClientRect){
            var schedule=window.requestAnimationFrame||
              function(cb){return setTimeout(cb,16);};
            schedule(function(){
              if(seriesEndSpacer!==endSpacer||endSpacer.isConnected===false)return;
              csoSeriesBottomInset(screen,csoVisibleSeriesBox(screen));
            });
          }
        }
        reportCatalogStep(4,'');
        queueLegacyVisibleThumbnails(45);
        var diag=window.__capsuleSeriesLastScan;
        if(diag&&isEpisodeMedia(object.movie)){
          diag.listPaintMs=Date.now()-drawStarted;
          diag.listPaintRows=items.length;
          diag.totalToListMs=_this8.__csoSearchStartedAt?
            Date.now()-_this8.__csoSearchStartedAt:0;
          diag.metadataDeferred=false;
          diag.catalogWaitMs=catalogWaitMs;
          diag.catalogTimedOut=catalogTimedOut;
        }
        if(!object.cso_download_mode)_this8.updateWatched();
        dlUpdate();
        if(object.cso_download_mode&&dlBatch){var batch=dlBatch;setTimeout(function(){if(dlBatch===batch&&currentDraw())dlRun(_this8,items);},0);}
        oldImages.forEach(function(img){
          if(!img)return;
          if(thumbnailObserver)thumbnailObserver.unobserve(img);
          img.__csoDeferredSrc='';
          img.onerror=null;img.onload=null;
          try{if(img.removeAttribute)img.removeAttribute('src');}
          catch(ignored){}
        });
        var rootBody=scroll.body(), rowFocus=null;
        if(lastFocusedEpisode){
          rowFocus=rootBody.find('.online-prestige--full[data-cso-episode="'+
            lastFocusedEpisode.replace(/[^0-9:]/g,'')+'"]').first();
        }
        var savedZone=lastFocusZone;
        if(savedZone==='download'&&object.cso_download_mode&&dlSubmit&&dlSubmit[0].isConnected)last=dlDelete&&last===dlDelete[0]?dlDelete[0]:dlSubmit[0];
        else if(savedZone==='season'&&seasonButton&&!seasonButton.hasClass('hide'))
          last=seasonButton[0];
        else if(savedZone==='watched'&&
                rootBody.find('.online-prestige-watched.selector').length)
          last=rootBody.find('.online-prestige-watched.selector').first()[0];
        else if(scroll_to_element&&scroll_to_element[0]&&
                scroll_to_element[0].isConnected)last=scroll_to_element[0];
        else if(scroll_to_mark)last=scroll_to_mark[0];
        else if(rowFocus&&rowFocus.length)last=rowFocus[0];
        else last=rootBody.find('.online-prestige--full.selector').first()[0]||false;

        Lampa.Controller.enable('content');

        // --- Auto-play continue episode ---
        if (!object.cso_download_mode&&object.lampac_continue_episode) {
          var target_ep = object.lampac_continue_episode;
          delete object.lampac_continue_episode; // prevent re-trigger on navigation

          var target_item = items.find(function(el) {
            return el.episode == target_ep;
          });

          if (target_item) {
            setTimeout(function() {
              if(generation!==drawGeneration||drawRequestRevision!==requestRevision||drawBalancer!==balanser||_this8.__csoDead)return;
               var target_html = scroll.body().find('.online-prestige--full').eq(items.indexOf(target_item));
              if (target_html.length) {
                last = target_html[0];
                scheduleFocusScroll(target_html[0]);
                target_html.trigger('hover:enter');
              }
            }, 300);
          }
        }
      }
      // Publish the available and scheduled episodes in one fragment.
      var localRows=mergeEpisodes(localEpisodes(seasonRequested),lampaLocalEpisodeRows(seasonRequested)),
          catalogRows=localRows,painted=false,catalogWaitMs=0,catalogTimedOut=false,
          metadataUpdateSeq=0;
      var serial=isEpisodeMedia(object.movie)&&!params.similars&&seasonRequested>0;
      var seasonMeta=(Array.isArray(object.movie.seasons)?object.movie.seasons:[])
        .find(function(row){return row&&Number(row.season_number||row.number)===Number(seasonRequested);}),
          declared=Number(seasonMeta&&seasonMeta.episode_count)||0;
      function currentDraw(){
        return generation===drawGeneration&&drawRequestRevision===requestRevision&&
          drawBalancer===balanser&&!_this8.__csoDead;
      }
      function catalogComplete(rows){
        if(!declared||declared>500)return false;
        var known=Object.create(null);
        Object.keys(playableNumbers).concat(Object.keys(providerFuture)).forEach(function(key){
          if(Number(key)>0&&Number(key)<=500)known[key]=true;
        });
        (rows||[]).forEach(function(row){
          var num=Number(row&&row.episode_number);
          if(num>0&&num<=500&&row.air_date)known[num]=true;
        });
        return Object.keys(known).length>=declared;
      }
      function paintOnce(timedOut){
        if(painted||!currentDraw())return;
        painted=true;clearTimeout(drawCatalogTimer);drawCatalogTimer=0;
        catalogTimedOut=!!timedOut;catalogWaitMs=Date.now()-drawStarted;
        paintEpisodes(catalogRows);
      }
      function receiveCatalog(rows,authoritative){
        if(painted||!currentDraw())return;
        var safe=(rows||[]).filter(function(row){return row&&typeof row==='object';})
          .map(function(row){return Object.assign({},row,{
            still_path:balancerArtImageUrl(row.still_path||row.image),image:''
          });});
        catalogRows=mergeEpisodes(safe,catalogRows);
        if(catalogComplete(catalogRows)||(!declared&&authoritative))paintOnce(false);
      }
      function receiveMetadata(rows){
        if(!currentDraw())return;
        if(!painted)receiveCatalog(rows,false);
        else if(nativeSurface){nativeMetadata=mergeEpisodes(rows,nativeMetadata);nativeRefresh();}
        else applyEpisodeMetadata(rows);
      }
      function applyEpisodeMetadata(metadata){
          if(generation!==drawGeneration||drawRequestRevision!==requestRevision||
             drawBalancer!==balanser||_this8.__csoDead)return;
          var updateSeq=++metadataUpdateSeq,
              changed=[],lookup=Object.create(null);
           // Late artwork may update existing cards, never insert rows.
           addUnavailableEpisodes(metadata,function(){},false);
          (metadata||[]).forEach(function(row){
            if(row&&Number(row.episode_number)>0)
              lookup[Number(row.episode_number)]=row;
          });
          Object.keys(rowsByEpisode).forEach(function(key){
            var entry=rowsByEpisode[key],row=lookup[Number(key)];
            if(!entry||!row)return;
            changed.push({entry:entry,row:row});
          });
          // Image requests are deferred by IntersectionObserver / visible
          // region checks, so it is safe to schedule them immediately.
          // Do not starve picture loading while the viewer uses the remote.
          changed.forEach(function(item){
            var entry=item.entry,meta=item.row,
                official=meta.__csoStillSource==='TMDB'||
                  meta.__csoStillSource==='Lampa',
                metadataStill=posterThumbUrl(meta.still_path);
            // All episodes keep playback art, whether or not the row was
            // scrolled into view. Never wait for an image to decode.
            if(entry.element&&entry.element.__csoSourceStillInvalid)
              entry.element.__csoPlaylistArtwork='';
            if(entry.element&&metadataStill&&(!entry.sourceImage||official))
              entry.element.__csoPlaylistArtwork=metadataStill;
            if(!entry.img||!entry.html[0]||!entry.html[0].isConnected||
                !meta.still_path||
                entry.sourceImage&&!entry.img.__csoPosterFallback&&
                meta.__csoStillSource!=='TMDB'&&
                meta.__csoStillSource!=='Lampa')return;
            var still=posterThumbUrl(meta.still_path);
            if(!still||entry.img.__csoDeferredSrc===still||
                entry.img.__csoRequestedArtworkUrl===still||
                entry.img.src===still)return;
            // Already visible artwork must NEVER blink back to the plain
            // placeholder while a different provider is being checked.
            if(entry.image.hasClass&&
               entry.image.hasClass('online-prestige__img--loaded')){
              if(entry.image.hasClass('cso-poster-ready'))return;
              if(csoQueueArtSwap(entry,still))return;
            }
            entry.img.__csoPosterFallback=false;
            entry.img.__csoRejectedPosterUrls=Object.create(null);
            entry.image.removeClass('cso-poster-fallback');
            csoArtworkPending(entry.image);
            // Earlier fallback failures remove onerror; restore it for
            // a future official frame or alternate CDN failure.
            entry.img.onerror=function(){
              if(usePosterThumb(entry.img,entry.image,
                  entry.img.currentSrc||entry.img.src))return;
              csoArtworkMissing(entry.img,entry.image);
            };
            scheduleThumbnail(entry.img,still);
          });
          var offset=0;
          function applyBatch(){
            if(updateSeq!==metadataUpdateSeq||
               generation!==drawGeneration||drawRequestRevision!==requestRevision||
               drawBalancer!==balanser||_this8.__csoDead)return;
            if(Date.now()-lastFocusAt<500){
              setTimeout(applyBatch,550);return;
            }
            var end=Math.min(offset+4,changed.length);
            while(offset<end){
              var item=changed[offset++],entry=item.entry,meta=item.row;
              if(!entry.html[0]||!entry.html[0].isConnected)continue;
              var title=String(meta.name||'').trim();
              if(title&&!entry.specificTitle&&!genericEpisodeName(title)){
                entry.element.title=title;
                var el=entry.html.find('.online-prestige__title').first();
                if(el.length&&el.text()!==title)el.text(title);
              }
            }
            if(offset<changed.length)setTimeout(applyBatch,45);
          }
          applyBatch();
        }
      if(!serial){paintOnce(false);return;}
      var nativeReady=catalogComplete(localRows)&&localRows.length>=items.length&&
        localRows.every(function(row){
          return row&&row.still_path&&!genericEpisodeName(String(row.name||''));
        });
      if(catalogComplete(localRows))paintOnce(false);
      else{
        reportCatalogStep(3,'Загружаем список всех серий');
        // Bounded wait: a failed catalogue cannot lock the player screen.
        drawCatalogTimer=setTimeout(function(){paintOnce(true);},5500);
      }
      if(!nativeReady){
        try{
          _this8.getEpisodes(seasonRequested,receiveMetadata,
            receiveMetadata,items,receiveCatalog);
        }catch(error){paintOnce(true);}
      }
    };
    /**
     * Меню
     */
    this.contextMenu = function(params) {
      params.html.on('hover:long', function() {
        function show(extra) {
          var enabled = Lampa.Controller.enabled().name;
          var menu = [];
          if (Lampa.Platform.is('webos')) {
            menu.push({
              title: Lampa.Lang.translate('player_lauch') + ' - Webos',
              player: 'webos'
            });
          }
          if (Lampa.Platform.is('android')) {
            menu.push({
              title: Lampa.Lang.translate('player_lauch') + ' - Android',
              player: 'android'
            });
          }
          menu.push({
            title: Lampa.Lang.translate('player_lauch') + ' - Lampa',
            player: 'lampa'
          });
          menu.push({
            title: Lampa.Lang.translate('lampac_video'),
            separator: true
          });
          menu.push({
            title: Lampa.Lang.translate('torrent_parser_label_title'),
            mark: true
          });
          menu.push({
            title: Lampa.Lang.translate('torrent_parser_label_cancel_title'),
            unmark: true
          });
          menu.push({
            title: Lampa.Lang.translate('time_reset'),
            timeclear: true
          });
          if (extra) {
            menu.push({
              title: Lampa.Lang.translate('copy_link'),
              copylink: true
            });
          }
          if (window.lampac_online_context_menu)
            window.lampac_online_context_menu.push(menu, extra, params);
          menu.push({
            title: Lampa.Lang.translate('more'),
            separator: true
          });
          if (Lampa.Account.logged() && params.element && typeof params.element.season !== 'undefined' && params.element.translate_voice) {
            menu.push({
              title: Lampa.Lang.translate('lampac_voice_subscribe'),
              subscribe: true
            });
          }
          menu.push({
            title: Lampa.Lang.translate('lampac_clear_all_marks'),
            clearallmark: true
          });
          menu.push({
            title: Lampa.Lang.translate('lampac_clear_all_timecodes'),
            timeclearall: true
          });
          Lampa.Select.show({
            title: Lampa.Lang.translate('title_action'),
            items: menu,
            onBack: function onBack() {
              Lampa.Controller.toggle(enabled);
            },
            onSelect: function onSelect(a) {
              if (a.mark) params.element.mark();
              if (a.unmark) params.element.unmark();
              if (a.timeclear) params.element.timeclear();
              if (a.clearallmark) params.onClearAllMark();
              if (a.timeclearall) params.onClearAllTime();
              if (window.lampac_online_context_menu)
                window.lampac_online_context_menu.onSelect(a, params);
              Lampa.Controller.toggle(enabled);
              if (a.player) {
                // "Запустить через Android" may override the configured
                // default internal player for this single video launch.
                requestedPlayer=a.player;
                Lampa.Player.runas(a.player);
                params.html.trigger('hover:enter');
              }
              if (a.copylink) {
                if (extra.quality) {
                  var qual = [];
                  for (var i in extra.quality) {
                    qual.push({
                      title: i,
                      file: extra.quality[i]
                    });
                  }
                  Lampa.Select.show({
                    title: Lampa.Lang.translate('settings_server_links'),
                    items: qual,
                    onBack: function onBack() {
                      Lampa.Controller.toggle(enabled);
                    },
                    onSelect: function onSelect(b) {
                      Lampa.Utils.copyTextToClipboard(b.file, function() {
                        Lampa.Noty.show(Lampa.Lang.translate('copy_secuses'));
                      }, function() {
                        Lampa.Noty.show(Lampa.Lang.translate('copy_error'));
                      });
                    }
                  });
                } else {
                  Lampa.Utils.copyTextToClipboard(extra.file, function() {
                    Lampa.Noty.show(Lampa.Lang.translate('copy_secuses'));
                  }, function() {
                    Lampa.Noty.show(Lampa.Lang.translate('copy_error'));
                  });
                }
              }
              if (a.subscribe) {
                Lampa.Account.subscribeToTranslation({
                  card: object.movie,
                  season: params.element.season,
                  episode: params.element.translate_episode_end,
                  voice: params.element.translate_voice
                }, function() {
                  Lampa.Noty.show(Lampa.Lang.translate('lampac_voice_success'));
                }, function() {
                  Lampa.Noty.show(Lampa.Lang.translate('lampac_voice_error'));
                });
              }
            }
          });
        }
        params.onFile(show);
      }).on('hover:focus', function() {
        // Repeated remote focus events must not rebuild a helper popup each frame.
         var now=Date.now();
         if(Lampa.Helper&&now-lastHelperFocusAt>850){
           lastHelperFocusAt=now;
           Lampa.Helper.show('online_file', Lampa.Lang.translate('helper_online_file'), params.html);
         }
      });
    };
    /**
     * Показать пустой результат
     */
    this.empty = function(skipRecovery) {
      var owner=this;
      if(!skipRecovery&&this.tryNativeSeasonRecovery(function(){owner.empty(true);}))return;
      if(nativeSurface){nativeItems=[];nativeLoading=false;nativeNotice='Нет доступных видео';nativeRefresh();this.loading(false);return;}
      var html = Lampa.Template.get('lampac_does_not_answer', {});
      html.find('.online-empty__buttons').remove();
      html.find('.online-empty__title').text(Lampa.Lang.translate('empty_title_two'));
      html.find('.online-empty__time').text(Lampa.Lang.translate('empty_text'));
      scroll.clear();
      scroll.append(html);
      reportCatalogStep(4,'');
      this.loading(false);
    };
    this.noConnectToServer = function(er) {
      if(dlBatch)dlFinish('Не удалось загрузить каталог сезона · добавлено '+dlBatch.added);
      if(nativeSurface){nativeItems=[];nativeLoading=false;nativeNotice='Не удалось получить каталог источников';nativeRefresh();this.loading(false);return;}
      var self=this,html=Lampa.Template.get('lampac_does_not_answer',{}),
          denied=!!(er&&er.accsdb),
          message=denied?'Требуется авторизация Skaz':String(
            er&&er.message||'Не удалось получить каталог источников');
      // Show actionable, sanitized reasons. Previously "(—)" hid EVERY
      // catalog error, making an empty snapshot look like a missing film.
      if(!/^(?:Skaz|Каталог|Не удалось|Нет доступных|Нет подходящих|Пустой каталог|Источник)/i.test(message))
        message='Не удалось получить каталог источников';
      html.find('.online-empty__title').text(Lampa.Lang.translate('title_error'));
      html.find('.online-empty__time').text(message.slice(0,180));
      html.find('.cancel').text('Повторить');
      html.find('.change').text('Загруженные / источники');
      var busy=false;
      html.find('.cancel').on('hover:enter click',function(){
        if(busy||self.__csoDead)return;
        busy=true;
        self.loading(true);
        reportCatalogStep(0,'Подготавливаем поиск');
        reportCatalogStep(1,'Получаем каталог источников');
        self.prepareSourcesFast()
          .then(function(){
             if(!self.__csoDead){
               reportCatalogStep(3,'Готовим список серий');
               self.search();
             }
           })
          .catch(function(error){
            if(!self.__csoDead)self.noConnectToServer(error);
          });
      });
      html.find('.change').on('hover:enter click',function(){
        if(!object.cso_download_mode&&csoDownloads.localSeries(object.movie))return;
        if(window.__capsuleOpenSkazChoices)
          window.__capsuleOpenSkazChoices(object.movie);
      });
      scroll.clear();
      scroll.append(html);
      reportCatalogStep(4,'');
      this.loading(false);
      Lampa.Controller.enable('content');
    };
    this.doesNotAnswer = function(er) {
      if(dlBatch)dlFinish('Не удалось загрузить каталог сезона · добавлено '+dlBatch.added);
      var _this9 = this;
      this.reset();
      if(nativeSurface){nativeLoading=false;nativeNotice='Источник недоступен. Попробуйте другой.';nativeRefresh();this.loading(false);return;}
      var html = Lampa.Template.get('lampac_does_not_answer', {
        balanser: balanser
      });
      if(er && er.accsdb) html.find('.online-empty__title').text(String(er.msg||''));
	  
      // No 5-second cyclic timer: on one source it could retry forever,
      // and on multiple sources it caused unsolicited repeated requests.
      html.find('.online-empty__time').text(
        'Источник недоступен. Выберите другой из разрешённых.');
      html.find('.cancel').on('hover:enter',function(){clearInterval(balanser_timer);});
      html.find('.change').on('hover:enter',function(){
        filter.render().find('.filter--sort').trigger('hover:enter');
      });
      scroll.clear();
      scroll.append(html);
      reportCatalogStep(4,'');
      this.loading(false);
    };
    this.getLastEpisode = function(items) {
      var last_episode = 0;
      items.forEach(function(e) {
        if (typeof e.episode !== 'undefined') last_episode = Math.max(last_episode, parseInt(e.episode));
      });
      return last_episode;
    };
    /**
     * Начать навигацию по файлам
     */
    this.start = function() {
      if (Lampa.Activity.active().activity !== this.activity) return;
      if (!initialized) {
        initialized = true;
        this.initialize();
      }
      if(object.cso_download_mode)dlUpdate();
      // Keep Lampa's already-rendered card background. Recomputing its blur
      // during source-screen start caused a full-screen WebView paint hitch.
      function visibleSeason(){
        return seasonButton&&seasonButton[0]&&
          !seasonButton.hasClass('hide')?seasonButton[0]:null;
      }
      function scrollRow(name){
        return scroll.body().find(name).first()[0]||null;
      }
      function focusNode(node){
        if(!node||node.isConnected===false)return false;
        last=node;
        if(object.cso_download_mode&&((dlSubmit&&node===dlSubmit[0])||(dlDelete&&node===dlDelete[0]))){lastFocusZone='download';lastFocusedEpisode='';}
        else if(node===visibleSeason()){
          lastFocusZone='season';lastFocusedEpisode='';
        }else if($(node).hasClass('online-prestige-watched')){
          lastFocusZone='watched';lastFocusedEpisode='';
        }else{
          lastFocusZone='episode';
          lastFocusedEpisode=String($(node).attr('data-cso-episode')||'');
        }
        var viewport=scroll.render(),inside=viewport&&viewport[0]&&
          viewport[0].contains(node);
        Lampa.Controller.collectionFocus(node,inside?viewport:files.render());
        if(inside)scheduleFocusScroll(node);
        return true;
      }
      function currentNode(){
        var root=files.render(),node=root&&root[0]&&
          root[0].querySelector('.selector.focus');
        if(node)return node;
        return last&&last.isConnected!==false?last:null;
      }
      function moveSeriesVertical(direction){
        if(!isEpisodeMedia(object.movie))return false;
        var node=currentNode(),season=visibleSeason();
        if(!node)return false;
        var watched=scrollRow('.online-prestige-watched.selector'),
            first=scrollRow('.online-prestige--full.selector, .online-prestige--folder.selector');
        if((season&&node===season||object.cso_download_mode&&(dlSubmit&&node===dlSubmit[0]||dlDelete&&node===dlDelete[0]))&&direction==='down')
          return focusNode(watched||first);
        if($(node).hasClass('online-prestige-watched')){
          if(direction==='down')return focusNode(first);
          // Auto-repeat must stop at the watched card, not jump to filters.
          if(Date.now()-lastUpKeyAt<320)return true;
          return !!(season&&focusNode(season));
        }
        if(!$(node).is('.online-prestige--full.selector,.online-prestige--folder.selector'))
          return false;
        var sibling=direction==='up'?node.previousElementSibling:
          node.nextElementSibling;
        while(sibling&&!$(sibling).is(
          '.online-prestige--full.selector,.online-prestige--folder.selector,.online-prestige-watched.selector')){
          sibling=direction==='up'?sibling.previousElementSibling:
            sibling.nextElementSibling;
        }
        if(sibling)return focusNode(sibling);
        if(direction==='up'){
          if(watched&&watched!==node)return focusNode(watched);
          // When no Continue card exists, hold UP at first row and only
          // allow a separate press to move into the season header.
          if(Date.now()-lastUpKeyAt<320)return true;
          return !!(season&&focusNode(season));
        }
        return true; // Last episode: stay in list rather than jumping to header.
      }
      Lampa.Controller.add('content', {
        toggle: function toggle() {
          if(nativeSurface){nativeRefresh();return;}
          Lampa.Controller.collectionSet(scroll.render(), files.render());
          var target=last&&last.isConnected!==false?last:false;
          var viewport=scroll.render(),inside=target&&viewport&&viewport[0]&&
            viewport[0].contains(target);
          Lampa.Controller.collectionFocus(target,inside?viewport:files.render());
        },
        gone: function gone() {
          clearTimeout(balanser_timer);
        },
        up: function up() {
          if(moveSeriesVertical('up')){lastUpKeyAt=Date.now();return;}
          lastUpKeyAt=Date.now();
          if(Navigator.canmove('up'))Navigator.move('up');
          else Lampa.Controller.toggle('head');
        },
        down: function down() {
          if(!moveSeriesVertical('down'))Navigator.move('down');
        },
        right: function right() {
          if (Navigator.canmove('right')) Navigator.move('right');
          else if(!object.cso_download_mode)filter.show(Lampa.Lang.translate('title_filter'), 'filter');
        },
        left: function left() {
          if (Navigator.canmove('left')) Navigator.move('left');
          else Lampa.Controller.toggle('menu');
        },
        back: this.back.bind(this)
      });
      Lampa.Controller.toggle('content');
    };
    this.render = function() {
      return files.render();
    };
    this.back = function() {
      Lampa.Activity.backward();
    };
    this.pause = function() {};
    this.stop = function() {};
    this.destroy = function() {
      this.__csoDead=true;clearTimeout(dlTimer);dlBatch=null;dlResolving=false;
      catalogProgressClosed=true;
      if(catalogProgress){catalogProgress.remove();catalogProgress=null;}
      ++drawGeneration;
      clearTimeout(drawCatalogTimer);drawCatalogTimer=0;
      ++requestRevision;
      cancelFocusScroll();
      network.clear();
      if(typeof document!=='undefined'&&typeof $==='function')
        $(document).off('hover:long.csoSources');
      this.clearImages();
      if(legacyThumbScrollRoot&&legacyThumbScrollRoot.removeEventListener)
        legacyThumbScrollRoot.removeEventListener('scroll',queueLegacyVisibleThumbnails);
      legacyThumbScrollRoot=null;
      files.destroy();
      scroll.destroy();
      clearInterval(balanser_timer);
    };
  }
  
  // Removed dead global search-provider registration and its network client.
  function startPlugin() {
    window.capsule_amedia_core_plugin = true;
    var manifst = {
      type: 'video',
      version: '0.30.82',
      name: 'Capsule Online · Skaz',
      description: 'Плагин для просмотра онлайн сериалов и фильмов',
      component: 'capsuleamedia',
      onContextMenu: function onContextMenu(object) {
        return {
          name: Lampa.Lang.translate('lampac_watch'),
          description: ''
        };
      },
      onContextLauch: function onContextLauch(object) {
        var movie = object || {};
        // The context/long-press action is the manual film source screen.
        // A normal tap on the Capsule Online button still auto-launches.
        if(!isEpisodeMedia(movie))return window.__capsuleOpenSkazChoices(movie);
        resetTemplates();
        Lampa.Component.add('capsuleamedia', component);
		
		var id = Lampa.Utils.hash(object.number_of_seasons ? object.original_name : object.original_title);
		var all = readClarificationStore();
		
		// --- Continue watching logic ---
		var isSeries = isEpisodeMedia(object);
		var continueEnabled = Lampa.Storage.field('amedia_auto_continue_play') === true;
		var file_id = Lampa.Utils.hash(object.number_of_seasons ? object.original_name : object.original_title);
		var watched = Lampa.Storage.cache('amedia_auto_watched_last', 5000, {});
		var watchedData = watched[file_id];

		if (isSeries && continueEnabled && watchedData && watchedData.season && watchedData.episode) {
		  var line = [];
		  
		  
		  line.push(Lampa.Lang.translate('torrent_serial_season') + ' ' + watchedData.season);
		  line.push(Lampa.Lang.translate('torrent_serial_episode') + ' ' + watchedData.episode);

		  Lampa.Select.show({
		    title: Lampa.Lang.translate('lampac_continue_watch'),
		    items: [
		      { title: '▶ ' + Lampa.Lang.translate('lampac_continue_yes') + ' (' + line.join(' · ') + ')', continue_yes: true },
		      { title: Lampa.Lang.translate('lampac_continue_no'), continue_no: true }
		    ],
		    onBack: function() {
		      Lampa.Controller.toggle('content');
		    },
		    onSelect: function(sel) {
		      Lampa.Select.close();

		      if (sel.continue_yes) {
                // Re-evaluate sources and voice when resuming; keep episode only.
                Lampa.Activity.push({
		          url: '',
		          title: Lampa.Lang.translate('title_online'),
		          component: 'capsuleamedia',
                  cso_manual_screen:true,
		          search: all[id] ? all[id] : object.title,
		          search_one: object.title,
		          search_two: object.original_title,
		          movie: object,
		          page: 1,
		          clarification: all[id] ? true : false,
		          lampac_continue_episode: parseInt(watchedData.episode) || 1,
                  lampac_continue_season: parseInt(watchedData.season) || 1
		        });
		      } else {
		        Lampa.Activity.push({
		          url: '',
		          title: Lampa.Lang.translate('title_online'),
		          component: 'capsuleamedia',
                  cso_manual_screen:true,
		          search: all[id] ? all[id] : object.title,
		          search_one: object.title,
		          search_two: object.original_title,
		          movie: object,
		          page: 1,
		          clarification: all[id] ? true : false
		        });
		      }
		    }
		  });
		} else {
        Lampa.Activity.push({
          url: '',
          title: Lampa.Lang.translate('title_online'),
          component: 'capsuleamedia',
                  cso_manual_screen:true,
          search: all[id] ? all[id] : object.title,
          search_one: object.title,
          search_two: object.original_title,
          movie: object,
          page: 1,
		  clarification: all[id] ? true : false
        });
		}
      }
    };
    Lampa.Manifest.plugins = manifst;
    Lampa.Lang.add({
      lampac_continue_watch: {
        ru: 'Продолжить просмотр?',
        en: 'Continue watching?',
        uk: 'Продовжити перегляд?',
        zh: '继续观看？'
      },
      lampac_continue_yes: {
        ru: 'Продолжить',
        en: 'Continue',
        uk: 'Продовжити',
        zh: '继续'
      },
      lampac_continue_no: {
        ru: 'Выбрать серию',
        en: 'Choose episode',
        uk: 'Обрати серію',
        zh: '选择剧集'
      },
      lampac_continue_enable: {
        ru: 'Предлагать продолжение',
        en: 'Suggest continue watching',
        uk: 'Пропонувати продовження',
        zh: '建议继续观看'
      },
      lampac_continue_enable_descr: {
        ru: 'Показывать диалог продолжения при входе в сериал',
        en: 'Show continue dialog when entering a series',
        uk: 'Показувати діалог продовження при вході в серіал',
        zh: '进入剧集时显示继续对话框'
      },
      lampac_watch: { //
        ru: 'Смотреть онлайн',
        en: 'Watch online',
        uk: 'Дивитися онлайн',
        zh: '在线观看'
      },
      lampac_video: { //
        ru: 'Видео',
        en: 'Video',
        uk: 'Відео',
        zh: '视频'
      },
      lampac_no_watch_history: {
        ru: 'Нет истории просмотра',
        en: 'No browsing history',
        ua: 'Немає історії перегляду',
        zh: '没有浏览历史'
      },
      lampac_nolink: {
        ru: 'Не удалось извлечь ссылку',
        uk: 'Неможливо отримати посилання',
        en: 'Failed to fetch link',
        zh: '获取链接失败'
      },
      lampac_balanser: { //
        ru: 'Источник',
        uk: 'Джерело',
        en: 'Source',
        zh: '来源'
      },
      helper_online_file: { //
        ru: 'Удерживайте клавишу "ОК" для вызова контекстного меню',
        uk: 'Утримуйте клавішу "ОК" для виклику контекстного меню',
        en: 'Hold the "OK" key to bring up the context menu',
        zh: '按住“确定”键调出上下文菜单'
      },
      title_online: { //
        ru: 'Онлайн',
        uk: 'Онлайн',
        en: 'Online',
        zh: '在线的'
      },
      lampac_voice_subscribe: { //
        ru: 'Подписаться на перевод',
        uk: 'Підписатися на переклад',
        en: 'Subscribe to translation',
        zh: '订阅翻译'
      },
      lampac_voice_success: { //
        ru: 'Вы успешно подписались',
        uk: 'Ви успішно підписалися',
        en: 'You have successfully subscribed',
        zh: '您已成功订阅'
      },
      lampac_voice_error: { //
        ru: 'Возникла ошибка',
        uk: 'Виникла помилка',
        en: 'An error has occurred',
        zh: '发生了错误'
      },
      lampac_clear_all_marks: { //
        ru: 'Очистить все метки',
        uk: 'Очистити всі мітки',
        en: 'Clear all labels',
        zh: '清除所有标签'
      },
      lampac_clear_all_timecodes: { //
        ru: 'Очистить все тайм-коды',
        uk: 'Очистити всі тайм-коди',
        en: 'Clear all timecodes',
        zh: '清除所有时间代码'
      },
      lampac_change_balanser: { //
        ru: 'Изменить балансер',
        uk: 'Змінити балансер',
        en: 'Change balancer',
        zh: '更改平衡器'
      },
      lampac_balanser_dont_work: { //
        ru: 'Поиск не дал результатов',
        uk: 'Пошук не дав результатів',
        en: 'Search  did not return any results',
        zh: '搜索 未返回任何结果'
      },
      lampac_balanser_timeout: { //
        ru: 'Источник будет переключен автоматически через <span class="timeout">10</span> секунд.',
        uk: 'Джерело буде автоматично переключено через <span class="timeout">10</span> секунд.',
        en: 'The source will be switched automatically after <span class="timeout">10</span> seconds.',
        zh: '平衡器将在<span class="timeout">10</span>秒内自动切换。'
      },
      lampac_does_not_answer_text: {
        ru: 'Поиск на ({balanser}) не дал результатов',
        uk: 'Пошук на ({balanser}) не дав результатів',
        en: 'Search on ({balanser}) did not return any results',
        zh: '搜索 ({balanser}) 未返回任何结果'
      }
    });
    Lampa.Template.add('lampac_css', "\n        <style>\n        @charset 'UTF-8';.online-prestige{position:relative;-webkit-border-radius:.3em;border-radius:.3em;background-color:rgba(0,0,0,0.3);display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex}.online-prestige__body{padding:1.2em;line-height:1.3;-webkit-box-flex:1;-webkit-flex-grow:1;-moz-box-flex:1;-ms-flex-positive:1;flex-grow:1;position:relative}@media screen and (max-width:480px){.online-prestige__body{padding:.8em 1.2em}}.online-prestige__img{position:relative;width:13em;-webkit-flex-shrink:0;-ms-flex-negative:0;flex-shrink:0;min-height:8.2em}.online-prestige__img>img{position:absolute;top:0;left:0;width:100%;height:100%;-o-object-fit:cover;object-fit:cover;-webkit-border-radius:.3em;border-radius:.3em;opacity:0;-webkit-transition:opacity .3s;-o-transition:opacity .3s;-moz-transition:opacity .3s;transition:opacity .3s}.online-prestige__img--loaded>img{opacity:1}@media screen and (max-width:480px){.online-prestige__img{width:7em;min-height:6em}}.online-prestige__folder{padding:1em;-webkit-flex-shrink:0;-ms-flex-negative:0;flex-shrink:0}.online-prestige__folder>svg{width:4.4em !important;height:4.4em !important}.online-prestige__viewed{position:absolute;top:1em;left:1em;background:rgba(0,0,0,0.45);-webkit-border-radius:100%;border-radius:100%;padding:.25em;font-size:.76em}.online-prestige__viewed>svg{width:1.5em !important;height:1.5em !important}.online-prestige__episode-number{position:absolute;top:0;left:0;right:0;bottom:0;display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex;-webkit-box-align:center;-webkit-align-items:center;-moz-box-align:center;-ms-flex-align:center;align-items:center;-webkit-box-pack:center;-webkit-justify-content:center;-moz-box-pack:center;-ms-flex-pack:center;justify-content:center;font-size:2em}.online-prestige__loader{position:absolute;top:50%;left:50%;width:2em;height:2em;margin-left:-1em;margin-top:-1em;background:url(./img/loader.svg) no-repeat center center;-webkit-background-size:contain;-o-background-size:contain;background-size:contain}.online-prestige__head,.online-prestige__footer{display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex;-webkit-box-pack:justify;-webkit-justify-content:space-between;-moz-box-pack:justify;-ms-flex-pack:justify;justify-content:space-between;-webkit-box-align:center;-webkit-align-items:center;-moz-box-align:center;-ms-flex-align:center;align-items:center}.online-prestige__timeline{margin:.8em 0}.online-prestige__timeline>.time-line{display:block !important}.online-prestige__title{font-size:1.7em;overflow:hidden;-o-text-overflow:ellipsis;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:1;line-clamp:1;-webkit-box-orient:vertical}@media screen and (max-width:480px){.online-prestige__title{font-size:1.4em}}.online-prestige__time{padding-left:2em}.online-prestige__info{display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex;-webkit-box-align:center;-webkit-align-items:center;-moz-box-align:center;-ms-flex-align:center;align-items:center}.online-prestige__info>*{overflow:hidden;-o-text-overflow:ellipsis;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:1;line-clamp:1;-webkit-box-orient:vertical}.online-prestige__quality{padding-left:1em;white-space:nowrap}.online-prestige__scan-file{position:absolute;bottom:0;left:0;right:0}.online-prestige__scan-file .broadcast__scan{margin:0}.online-prestige .online-prestige-split{font-size:.8em;margin:0 1em;-webkit-flex-shrink:0;-ms-flex-negative:0;flex-shrink:0}.online-prestige+.online-prestige{margin-top:1.5em}.online-prestige--folder .online-prestige__footer{margin-top:.8em}.online-prestige-watched{padding:1em}.online-prestige-watched__icon>svg{width:1.5em;height:1.5em}.online-prestige-watched__body{padding-left:1em;padding-top:.1em;display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex;-webkit-flex-wrap:wrap;-ms-flex-wrap:wrap;flex-wrap:wrap}.online-prestige-watched__body>span+span::before{content:' ● ';vertical-align:top;display:inline-block;margin:0 .5em}.online-prestige-rate{display:-webkit-inline-box;display:-webkit-inline-flex;display:-moz-inline-box;display:-ms-inline-flexbox;display:inline-flex;-webkit-box-align:center;-webkit-align-items:center;-moz-box-align:center;-ms-flex-align:center;align-items:center}.online-prestige-rate>svg{width:1.3em !important;height:1.3em !important}.online-prestige-rate>span{font-weight:600;font-size:1.1em;padding-left:.7em}.online-empty{line-height:1.4}.online-empty__title{font-size:1.8em;margin-bottom:.3em}.online-empty__time{font-size:1.2em;font-weight:300;margin-bottom:1.6em}.online-empty__buttons{display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex}.online-empty__buttons>*+*{margin-left:1em}.online-empty__button{background:rgba(0,0,0,0.3);font-size:1.2em;padding:.5em 1.2em;-webkit-border-radius:.2em;border-radius:.2em;margin-bottom:2.4em}.online-empty__button.focus{background:#fff;color:black}.online-empty__templates .online-empty-template:nth-child(2){opacity:.5}.online-empty__templates .online-empty-template:nth-child(3){opacity:.2}.online-empty-template{background-color:rgba(255,255,255,0.3);padding:1em;display:-webkit-box;display:-webkit-flex;display:-moz-box;display:-ms-flexbox;display:flex;-webkit-box-align:center;-webkit-align-items:center;-moz-box-align:center;-ms-flex-align:center;align-items:center;-webkit-border-radius:.3em;border-radius:.3em}.online-empty-template>*{background:rgba(0,0,0,0.3);-webkit-border-radius:.3em;border-radius:.3em}.online-empty-template__ico{width:4em;height:4em;margin-right:2.4em}.online-empty-template__body{height:1.7em;width:70%}.online-empty-template+.online-empty-template{margin-top:1em}\n        </style>\n    ");
    $('body').append(Lampa.Template.get('lampac_css', {}, true));

    function resetTemplates() {
      Lampa.Template.add('lampac_prestige_full', "<div class=\"online-prestige online-prestige--full selector\">\n            <div class=\"online-prestige__img\">\n                <img alt=\"\">\n                <div class=\"online-prestige__loader\"></div>\n            </div>\n            <div class=\"online-prestige__body\">\n                <div class=\"online-prestige__head\">\n                    <div class=\"online-prestige__title\">{title}</div>\n                    <div class=\"online-prestige__time\">{time}</div>\n                </div>\n\n                <div class=\"online-prestige__timeline\"></div>\n\n                <div class=\"online-prestige__footer\">\n                    <div class=\"online-prestige__info\">{info}</div>\n                    <div class=\"online-prestige__quality\">{quality}</div>\n                </div>\n            </div>\n        </div>");
      Lampa.Template.add('lampac_content_loading', "<div class=\"online-empty\">\n            <div class=\"broadcast__scan\"><div></div></div>\n\t\t\t\n            <div class=\"online-empty__templates\">\n                <div class=\"online-empty-template selector\">\n                    <div class=\"online-empty-template__ico\"></div>\n                    <div class=\"online-empty-template__body\"></div>\n                </div>\n                <div class=\"online-empty-template\">\n                    <div class=\"online-empty-template__ico\"></div>\n                    <div class=\"online-empty-template__body\"></div>\n                </div>\n                <div class=\"online-empty-template\">\n                    <div class=\"online-empty-template__ico\"></div>\n                    <div class=\"online-empty-template__body\"></div>\n                </div>\n            </div>\n        </div>");
      Lampa.Template.add('lampac_does_not_answer', "<div class=\"online-empty\">\n            <div class=\"online-empty__title\">\n                #{lampac_balanser_dont_work}\n            </div>\n            <div class=\"online-empty__time\">\n                #{lampac_balanser_timeout}\n            </div>\n            <div class=\"online-empty__buttons\">\n                <div class=\"online-empty__button selector cancel\">#{cancel}</div>\n                <div class=\"online-empty__button selector change\">#{lampac_change_balanser}</div>\n            </div>\n            <div class=\"online-empty__templates\">\n                <div class=\"online-empty-template\">\n                    <div class=\"online-empty-template__ico\"></div>\n                    <div class=\"online-empty-template__body\"></div>\n                </div>\n                <div class=\"online-empty-template\">\n                    <div class=\"online-empty-template__ico\"></div>\n                    <div class=\"online-empty-template__body\"></div>\n                </div>\n                <div class=\"online-empty-template\">\n                    <div class=\"online-empty-template__ico\"></div>\n                    <div class=\"online-empty-template__body\"></div>\n                </div>\n            </div>\n        </div>");
      Lampa.Template.add('lampac_prestige_rate', "<div class=\"online-prestige-rate\">\n            <svg width=\"17\" height=\"16\" viewBox=\"0 0 17 16\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\">\n                <path d=\"M8.39409 0.192139L10.99 5.30994L16.7882 6.20387L12.5475 10.4277L13.5819 15.9311L8.39409 13.2425L3.20626 15.9311L4.24065 10.4277L0 6.20387L5.79819 5.30994L8.39409 0.192139Z\" fill=\"#fff\"></path>\n            </svg>\n            <span>{rate}</span>\n        </div>");
      Lampa.Template.add('lampac_prestige_folder', "<div class=\"online-prestige online-prestige--folder selector\">\n            <div class=\"online-prestige__folder\">\n                <svg viewBox=\"0 0 128 112\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\">\n                    <rect y=\"20\" width=\"128\" height=\"92\" rx=\"13\" fill=\"white\"></rect>\n                    <path d=\"M29.9963 8H98.0037C96.0446 3.3021 91.4079 0 86 0H42C36.5921 0 31.9555 3.3021 29.9963 8Z\" fill=\"white\" fill-opacity=\"0.23\"></path>\n                    <rect x=\"11\" y=\"8\" width=\"106\" height=\"76\" rx=\"13\" fill=\"white\" fill-opacity=\"0.51\"></rect>\n                </svg>\n            </div>\n            <div class=\"online-prestige__body\">\n                <div class=\"online-prestige__head\">\n                    <div class=\"online-prestige__title\">{title}</div>\n                    <div class=\"online-prestige__time\">{time}</div>\n                </div>\n\n                <div class=\"online-prestige__footer\">\n                    <div class=\"online-prestige__info\">{info}</div>\n                </div>\n            </div>\n        </div>");
      Lampa.Template.add('lampac_prestige_watched', "<div class=\"online-prestige online-prestige-watched selector\">\n            <div class=\"online-prestige-watched__icon\">\n                <svg width=\"21\" height=\"21\" viewBox=\"0 0 21 21\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\">\n                    <circle cx=\"10.5\" cy=\"10.5\" r=\"9\" stroke=\"currentColor\" stroke-width=\"3\"/>\n                    <path d=\"M14.8477 10.5628L8.20312 14.399L8.20313 6.72656L14.8477 10.5628Z\" fill=\"currentColor\"/>\n                </svg>\n            </div>\n            <div class=\"online-prestige-watched__body\">\n                \n            </div>\n        </div>");
    }
    var button = '<div class="full-start__button selector view--online capsule-online--button">' +
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" aria-hidden="true">' +
      '<rect x="4" y="4" width="40" height="40" rx="13" stroke="currentColor" stroke-width="2.3"/>' +
      '<path d="M19 14.5L34 24 19 33.5V14.5Z" fill="currentColor"/></svg>' +
      '<span>Capsule Online</span></div>';
    Lampa.Component.add('capsuleamedia', component); //то же самое
    resetTemplates();
    csoDownloads.setCatalogSetup(function(){resetTemplates();Lampa.Component.add('capsuleamedia',component);});

    var lastOpenChoicesAt=0;
    window.__capsuleOpenSkazChoices=function(movie){
      if(!movie||!Lampa.Activity||!Lampa.Activity.push)return false;
      if(Date.now()-lastOpenChoicesAt<650)return true;
      lastOpenChoicesAt=Date.now();
      // Opening the manual picker cancels in-flight auto playback so a
      // slow 4K probe cannot unexpectedly launch over the source menu.
      if(capsuleFilmJob&&!capsuleFilmJob.closed)capsuleFilmJob.close();
      var card=Object.assign({},movie);
      var title=String(card.title||card.name||'');
      try{
        Lampa.Activity.push({
          url:'',title:Lampa.Lang.translate('title_online'),
          component:'capsuleamedia',movie:card,page:1,
          cso_manual_screen:true,
          search:title,search_one:title,
          search_two:String(card.original_title||card.original_name||title)
        });
        return true;
      }catch(error){
        if(Lampa.Noty&&Lampa.Noty.show)Lampa.Noty.show('Не удалось открыть список источников');
        return false;
      }
    };

    function lampaDisplayedPoster(root){
      if(!root||!root.find)return '';
      // Capture the poster already resolved and rendered by Lampa's full card.
      var list=root.find(
        '.full-start-new__poster img, .full-start__poster img,'+
        ' .full-start__background, .full-start-new__background');
      var result='';
      list.each(function(){
        if(result)return false;
        var value=String(this.currentSrc||
          (this.getAttribute&&this.getAttribute('src'))||this.src||'');
        if(/^\/\//.test(value))value='https:'+value;
        if(/^https?:\/\//i.test(value)&&
            !/(?:img_broken|placeholder|no_poster)(?:\.|\/)/i.test(value))
          result=value;
      });
      return result;
    }
    function capsuleLampaCard(movie,activityRoot){
      var copy=Object.assign({},movie||{}),
          displayed=lampaDisplayedPoster(activityRoot);
      if(displayed)copy.__csoLampaPoster=displayed;
      return copy;
    }
    function addButton(e) {
    var activityRoot = null;
    try { activityRoot = Lampa.Activity.active().activity.render(); } catch (ignored) {}
    if (!e || !e.movie || !activityRoot || !activityRoot.length) return;
    if (activityRoot.find('.capsule-online--button').length) return;
    var btn = $(Lampa.Lang.translate(button));
    var lastActivated=0,longPressedAt=0;
    function openLong(event){
        if(event&&event.preventDefault)event.preventDefault();
        if(event&&event.stopImmediatePropagation)event.stopImmediatePropagation();
        var now=Date.now();
        if(now-longPressedAt<700)return;
        longPressedAt=now;
        window.__capsuleOpenSkazChoices(
          capsuleLampaCard(e.movie,activityRoot));
    }
    function activate(){
        // Some WebViews fire a normal click after a long tap. Suppress it
        // so auto-play doesn't race the manual source picker.
        var now=Date.now();
        if(now-longPressedAt<1100)return;
        if (now-lastActivated<650)return;
        lastActivated=now;
        var movie=capsuleLampaCard(e.movie,activityRoot);
        if(!isEpisodeMedia(movie)&&csoDownloads.playLocal(movie,0,0))return;
        if(isEpisodeMedia(movie)&&window.navigator&&window.navigator.onLine===false&&csoDownloads.localSeries(movie))return;
        if (!isEpisodeMedia(movie)) {
            window.__capsuleFilmAutoLaunch(movie,function(){
              // Re-route a film-tagged serial to the same compact series
              // screen; never persist the override in Lampa's metadata.
              var fixed=Object.assign({},movie,{__csoForceSeries:true}),
                  title=String(fixed.title||fixed.name||'');
              Lampa.Activity.push({url:'',
                title:Lampa.Lang.translate('title_online'),
                component:'capsuleamedia',movie:fixed,page:1,
                search:title,search_one:title,
                search_two:String(fixed.original_title||fixed.original_name||title),
                cso_simple_series:true});
            });
            return;
        }
        resetTemplates();
        Lampa.Component.add('capsuleamedia', component);
        
        var id = Lampa.Utils.hash(movie.number_of_seasons ? movie.original_name : movie.original_title);
        var all = readClarificationStore();
        
        // --- Continue watching logic ---
        var isSeries = isEpisodeMedia(movie);
        var continueEnabled = Lampa.Storage.field('amedia_auto_continue_play') === true;
        var file_id = Lampa.Utils.hash(movie.number_of_seasons ? movie.original_name : movie.original_title);
        var watched = Lampa.Storage.cache('amedia_auto_watched_last', 5000, {});
        var watchedData = watched[file_id];

        if (isSeries && continueEnabled && watchedData && watchedData.season && watchedData.episode) {
          var line = [];
          
          
          line.push(Lampa.Lang.translate('torrent_serial_season') + ' ' + watchedData.season);
          line.push(Lampa.Lang.translate('torrent_serial_episode') + ' ' + watchedData.episode);

          Lampa.Select.show({
            title: Lampa.Lang.translate('lampac_continue_watch'),
            items: [
              { title: '▶ ' + Lampa.Lang.translate('lampac_continue_yes') + ' (' + line.join(' · ') + ')', continue_yes: true },
              { title: Lampa.Lang.translate('lampac_continue_no'), continue_no: true }
            ],
            onBack: function() {
              Lampa.Controller.toggle('content');
            },
            onSelect: function(sel) {
              Lampa.Select.close();

              if (sel.continue_yes) {
                // Resume episode with a freshly chosen source and dub.
                Lampa.Activity.push({
                  url: '',
                  title: Lampa.Lang.translate('title_online'),
                  component: 'capsuleamedia',
                  search: all[id] ? all[id] : movie.title,
                  search_one: movie.title,
                  search_two: movie.original_title,
                  movie: movie,
                  page: 1,
                  clarification: all[id] ? true : false,
            cso_simple_series:true,
                  lampac_continue_episode: parseInt(watchedData.episode) || 1,
                  lampac_continue_season: parseInt(watchedData.season) || 1
                });
              } else {
                Lampa.Activity.push({
                  url: '',
                  title: Lampa.Lang.translate('title_online'),
                  component: 'capsuleamedia',
                  search: all[id] ? all[id] : movie.title,
                  search_one: movie.title,
                  search_two: movie.original_title,
                  movie: movie,
                  page: 1,
                  clarification: all[id] ? true : false,
            cso_simple_series:true
                });
              }
            }
          });
        } else {
        Lampa.Activity.push({
            url: '',
            title: Lampa.Lang.translate('title_online'),
            component: 'capsuleamedia',
            search: all[id] ? all[id] : movie.title,
            search_one: movie.title,
            search_two: movie.original_title,
            movie: movie,
            page: 1,
            clarification: all[id] ? true : false,
            cso_simple_series:true
        });
        }
    }
    btn.on('hover:long contextmenu',openLong);
    btn.on('hover:enter',activate);
    btn.on('click',activate);

    // Place Capsule Online in the full-screen action row. The old
    // .view--torrent anchor is not present in all current Lampa layouts.
    var bar = activityRoot.find('.full-start-new__buttons, .full-start__buttons, .full-start__buttons-container').first();
    var first = activityRoot.find('.full-start__button').first();
    if (bar.length) bar.prepend(btn);
    else if (first.length) first.before(btn);
    else if (e.render && e.render.length) e.render.after(btn);
    else activityRoot.find('.full-start').first().prepend(btn);
    btn.attr('data-capsule-online','1');
    csoDownloads.button(btn,capsuleLampaCard(e.movie,activityRoot));
}
    csoDownloads.menu();
    Lampa.Listener.follow('app',function(e){if(e&&e.type==='ready'){csoDownloads.menu();setTimeout(csoDownloads.offlineStartup,0);}});
    setTimeout(csoDownloads.offlineStartup,0);
    Lampa.Listener.follow('full', function(e) {
      if (e.type == 'complite') {
        addButton({
          render: e.object.activity.render().find('.view--torrent'),
          movie: e.data.movie
        });
      }
    });
    try {
      if (Lampa.Activity.active().component == 'full') {
        addButton({
          render: Lampa.Activity.active().activity.render().find('.view--torrent'),
          movie: Lampa.Activity.active().card
        });
      }
    } catch (e) {}
    if (Lampa.Manifest.app_digital >= 177) {
      var balansers_sync = ["filmix", 'filmixtv', "fxapi", "rezka", "rhsprem", "lumex", "videodb", "collaps", "collaps-dash", "hdvb", "zetflix", "kodik", "ashdi", "kinoukr", "kinotochka", "remux", "iframevideo", "cdnmovies", "anilibria", "animedia", "animego", "animevost", "animebesst", "redheadsound", "alloha", "animelib", "moonanime", "kinopub", "vibix", "vdbmovies", "fancdn", "cdnvideohub", "vokino", "rc/filmix", "rc/fxapi", "rc/rhs", "vcdn", "videocdn", "mirage", "hydraflix","videasy","vidsrc","movpi","vidlink","twoembed","autoembed","smashystream","autoembed","rgshows", "pidtor", "videoseed", "iptvonline", "veoveo"];
      balansers_sync.forEach(function(name) {
        Lampa.Storage.sync('amedia_auto_progress_' + name, 'object_object');
      });
      Lampa.Storage.sync('amedia_auto_watched_last', 'object_object');
      Lampa.Storage.sync('amedia_auto_continue_play', 'bool');
    }
  }
  if (!window.capsule_amedia_core_plugin) startPlugin();
})();
/* CAPSULE AUTOPICK MODULE START */
/*
 * Capsule Online for Lampa 0.30.82
 * Single Skaz transport for both films and series; automatic matching and source selection.
 *
 * Contains the source adapter and automation without loading another plugin.
 * Media links and remote authentication still come from the source servers.
 * Installs by itself; original Skaz plugin is optional.
 */
(function (root) {
    'use strict';
    if (root.__capsuleSkazOnline) return;
    root.__capsuleSkazOnline = true;

    var L = null, installed = false, cssInstalled = false, settingsInstalled = false;
    var PREFIX = 'capsule_skaz_online_';
    var COMPONENT = 'capsule_skaz_online';
    var BOOT_ATTEMPTS = 0;
    function get(key, fallback) {
        try {
            var value = L.Storage.get(PREFIX + key, fallback);
            if (value === undefined || value === null) return fallback;
            if (typeof fallback === 'boolean') return value === true || value === 'true' || value === 1;
            return value;
        } catch (ignored) { return fallback; }
    }
    function info(message) {
        try { if (L.Noty && L.Noty.show) L.Noty.show(message); } catch (ignored) {}
    }
    function debug(message) {
        if (get('debug', false) && root.console && root.console.log)
            root.console.log('[Capsule Online]', message);
    }
    function isSeries(movie) {
        if(root.__capsuleFilmHelpers)return root.__capsuleFilmHelpers.isSeries(movie);
        if(!movie)return false;
        if(movie.media_type==='movie'||movie.type==='movie')return false;
        return !!(movie.media_type==='tv'||movie.type==='tv'||
            Number(movie.number_of_seasons)>0||(movie.name&&!movie.title&&!movie.release_date));
    }
    function keyOf(item) {
        if(root.__capsuleSerialKey)return root.__capsuleSerialKey(item);
        var id=String(item&&item.balanser||'').trim().toLowerCase();
        if(id)return id;
        var name=String(item&&item.name||'').toLowerCase().trim();
        if(/^hd\s*[-.]?\s*rezka\b/.test(name))return 'hdrezka';
        if(/^(?:мир\s*кино|mir\s*kino|mirkino)\s*[-.]?\s*z\b/i.test(name))
        return 'mirkinoz';
        if(/^skaz\s+tv\b/.test(name))return 'skaztv';
        return name.split(/[\s.:/-]+/)[0];
    }
    function resolution(name) {
        var value = String(name || '').toLowerCase();
        var match = value.match(/(?:^|[^\d])(2160|1440|1080|720|576|540|480|360)\s*[pр]?/);
        if (match) return Number(match[1]);
        if (/4k|uhd/.test(value)) return 2160;
        if (/2k|qhd/.test(value)) return 1440;
        if (/full.?hd|fhd/.test(value)) return 1080;
        if (/\bhd\b/.test(value)) return 720;
        if (/\bsd\b/.test(value)) return 480;
        return 0;
    }
    function qualityLimit() {
        var mode = String(get('quality', 'auto'));
        if (mode === 'max') return 4320;
        if (mode === '2160') return 2160;
        if (mode === '1080') return 1080;
        if (mode === '720') return 720;
        var height = 0, network = 0;
        try {
            height = Math.max(root.screen ? root.screen.height || 0 : 0,
                root.screen ? root.screen.width || 0 : 0);
            network = root.navigator && root.navigator.connection &&
                Number(root.navigator.connection.downlink) || 0;
        } catch (ignored) {}
        // The previous default silently capped 4K to Full HD and then
        // selected the 720 fallback. An UNKNOWN TV bandwidth is not slow.
        // Explicit quality settings still override this automatic ceiling.
        if(root.__capsuleFilmPriorities&&
            root.__capsuleFilmPriorities.mode()==='normal')return 2160;
        if(network&&network<7)return 720;
        if(network&&network<20)return 1080;
        return 2160;
    }
    // Curated series providers only. A large quality claim does not make an
    // unknown aggregator (Umbrella etc.) a safe automatic choice.
    // The wrapper must enforce the same strict curated allowlists even in
    // lightweight runtimes where the embedded core has not registered yet.
    function providerFamily(item) {
        var key=keyOf(item),name=String(item&&item.name||'').toLowerCase().trim();
        if(root.__capsuleFilmPriorities&&root.__capsuleFilmPriorities.source)
            return root.__capsuleFilmPriorities.source(item);
        if(/^(?:hdrezka(?:tv)?|hd-rezka|hdrezka-tv)$/.test(key)||
            /^hd\s*[-.]?\s*rezka\b/.test(name))return 'hdrezka';
        if(/^alloha(?:tv)?$/.test(key))return 'alloha';
        if(/^(?:rc\/)?(?:filmix(?:tv)?|fxapi)$/.test(key))return 'filmix';
        if(/^(?:vibix|vibixtv)$/.test(key))return 'vibix';
        if(/^(?:rezka|rezkatv)$/.test(key))return 'rezka';
        if(/^(?:kinopub|kinopubtv|kpu|kpu-tv)$/.test(key))return 'kinopub';
        if(/^skaz(?:tv)?$/.test(key))return 'skaztv';
        if(/^(?:kodik|kodiktv)$/.test(key))return 'kodik';
        if(/^(?:mirkino|mirkinoz|mir-kino(?:-z)?|mir_kino(?:_z)?|mirkino-z|mirkinotv-z)$/.test(key)||
            /^(?:мир\s*кино|mir\s*kino|mirkino)\s*[-.]?\s*z/i.test(name))
            return 'mirkinoz';
        return '';
    }
    function sourceOrder(rows,movie){
        var film=!!movie&&!isSeries(movie);
        var order=[],latest=Object.create(null),available=
            Array.isArray(rows)?rows:rows&&Array.isArray(rows.online)?rows.online:[];
        available.forEach(function(row){
            if(!row||typeof row!=='object')return;
            // Source type is enforced here independently of the core's
            // optional helper registration, so old providers cannot return.
            var family=providerFamily(row),
                allowed=film?['alloha','filmix','mirkinoz','hdrezka','skaztv','kodik']:
                  ['hdrezka','alloha','filmix','vibix','rezka','kodik','kinopub'];
            if((film?allowed.indexOf(family)<0:!root.__capsuleSerialAllowed&&allowed.indexOf(family)<0)||
                (!film&&root.__capsuleSerialAllowed&&
                 !root.__capsuleSerialAllowed(row)))return;
            if(root.__capsuleFilmPriorities&&root.__capsuleFilmPriorities.enabled&&
                !root.__capsuleFilmPriorities.enabled(film?row:{
                  balanser:root.__capsuleSerialFamily?
                    root.__capsuleSerialFamily(row):providerFamily(row)
                }))return;
            // Catalog provider metadata is not a playable movie.
            // Reject wrong titles only after resolving the actual stream.
            var key=family;
            if(!key)return;
            if(!Object.prototype.hasOwnProperty.call(latest,key)){
                order.push(key);latest[key]=row;
            }else{
                // An unavailable late alias must never erase a live source.
                var previous=latest[key],
                    previousURL=String(previous&&previous.url||''),
                    candidateURL=String(row.url||''),
                    prevGood=/^(?:https?:\/\/|\/(?!\/))/i.test(previousURL)&&
                      previous.show!==false&&previous.show!=='false',
                    nextGood=/^(?:https?:\/\/|\/(?!\/))/i.test(candidateURL)&&
                      row.show!==false&&row.show!=='false';
                if(nextGood||!prevGood&&candidateURL)latest[key]=row;
            }
        });
        var result=order.filter(function(key){
            var row=latest[key],url=String(row&&row.url||'');
            return !!(row&&/^(?:https?:\/\/|\/(?!\/))/i.test(url));
        }).map(function(key,index){
            var row=latest[key];
            return {key:key,name:String(row.name||key),
                score:film&&root.__capsuleFilmHelpers?
                    root.__capsuleFilmHelpers.sourceScore(row):0,
                original:index,
                seasonCount:Number(row.season_count||row.seasons_count||0)||0};
        });
        if(film)result.sort(function(a,b){
            if(root.__capsuleFilmPriorities&&root.__capsuleFilmPriorities.sources){
                var order=root.__capsuleFilmPriorities.sources();
                var aa=providerFamily({balanser:a.key,name:a.name});
                var bb=providerFamily({balanser:b.key,name:b.name});
                var ia=order.indexOf(aa),ib=order.indexOf(bb);
                return (ia<0?999:ia)-(ib<0?999:ib)||a.original-b.original;
            }
            var rank=['alloha','filmix','mirkinoz','hdrezka','skaztv','kodik'];
            return rank.indexOf(providerFamily({balanser:a.key,name:a.name}))-
              rank.indexOf(providerFamily({balanser:b.key,name:b.name}))||
              a.original-b.original;
        });
        else {
            var rank=['hdrezka','alloha','filmix','vibix','rezka','kodik','kinopub'];
            result.sort(function(a,b){
                return rank.indexOf(a.key)-rank.indexOf(b.key)||
                  b.seasonCount-a.seasonCount||a.original-b.original;
            });
        }
        return result;
    }
        function voiceScore(label){
        if(root.__capsuleFilmVoiceRank)return root.__capsuleFilmVoiceRank(label)*10;
        if(root.__capsuleNoAdVoice&&root.__capsuleNoAdVoice(label))return -10000;
        // Fallback until bundled core registers on older Lampa builds.
        var value=String(label||'').toLowerCase();
        if(/red.?head.?sound|\brhs\b/.test(value))return 80;
        if(/lost.?film/.test(value))return 60;
        if(/дубляж|дублирован/.test(value))return 70;
        if(/rezka|резка/.test(value))return 50;
        if(/tv.?show|тв.?шоу/.test(value))return 40;
        if(/кубик\s*в\s*кубе/.test(value))return 30;
        if(/любительск|нейросеть|одноголос/.test(value))return -10;
        return 10;
    }
    function qualityCandidate(qualityMap) {
        if (!qualityMap || typeof qualityMap !== 'object'||Array.isArray(qualityMap))return null;
        var limit = qualityLimit(), best = null, fallback = null,
            minimum = Number(get('min_quality','any'))||0;
        Object.keys(qualityMap).forEach(function(label){
            var url = qualityMap[label];
            if (url && typeof url === 'object') url = url.url || url.src;
            if (typeof url !== 'string') return;
            url = url.split(' or ')[0].trim();
            if (!/^https?:\/\//i.test(url)) return;
            var height = resolution(label);
            if (!height||height<minimum) return;
            var item = {label:label,url:url,height:height};
            if (!fallback || height < fallback.height) fallback = item;
            if (height <= limit && (!best || height > best.height)) best = item;
        });
        return best || (minimum?null:fallback);
    }
    function filmVideoScore(video){
        var policy=root.__capsuleSelectionV3;
        var label=String(video&&(video.voice_name||video.translate_voice||
            video.text||video.title)||'');
        if(policy)return policy.score({file:video,stream:video,voice:label,
            provider:{balanser:''}});
        // Only for shells which run the UI wrapper without the embedded core.
        // Normal Lampa always uses the exact same v3 selection engine above.
        if(/\b(?:camrip|cam|ts|telesync|trailer|teaser|sample)\b|экранка|трейлер/i.test(label))
            return -100000;
        var q=qualityCandidate(video&&(video.qualitys||video.quality));
        return (q?q.height:resolution(label))*100+Math.max(0,voiceScore(label))*10;
    }
    function decorate(instance, session) {
        try {
            var view = instance.render && instance.render();
            var jq=root.jQuery||root.$||(typeof $==='function'?$:null);
            var $view=view&&view.jquery?view:(jq&&jq(view));
            if (!$view || !$view.length) return;
            $view.addClass('cso-root');
            if(instance.__csoSimpleSeries)$view.addClass('cso-simple');
            if(instance.__csoTvDevice)$view.addClass('cso-tv-perf');
            if (session._lastView !== $view[0]) { session._lastView=$view[0];session._lastStatus=''; }
            var status = $view.find('.cso-status');
            if (!status.length) {
                status = jq('<div class="cso-status" aria-live="polite"></div>');
                // Files are appended asynchronously, whereas the filter header
                // is present immediately after the source's initialize().
                // Place the indicator in the head, outside the scroll item list:
                // no extra D-pad selector or shifted episode indexes.
                var head = $view.find('.torrent-filter').first();
                if (head.length) head.after(status);
                else $view.prepend(status);
            }
            var current = L.Storage.get('amedia_auto_active_balanser', '') || 'выбирается';
            var label=session.status==='recover' ? 'Подключаем резервный источник · '+current : '';
            if(session._lastStatus!==label){status.text(label);session._lastStatus=label;}
            if (session.status) status.attr('data-state', session.status);
            var kidsValue=L.Storage.get('capsule_skaz_online_kids',false),
                kidsMode=kidsValue===true||kidsValue==='true'||
                  kidsValue===1||kidsValue==='1',
                notice=root.__capsuleSeriesVoiceNotice?
                  root.__capsuleSeriesVoiceNotice(instance.__csoGapPlan,kidsMode):'';
            var alert=$view.find('.cso-voice-warning').first();
            if(notice){
                if(!alert.length){
                    alert=jq('<div class="cso-voice-warning"></div>');
                    var anchor=$view.find('.cso-simple-head,.torrent-filter').first();
                    if(anchor.length)anchor.after(alert);
                    else $view.prepend(alert);
                }
                var kind=kidsMode?'kids':'censored';
                if(alert.attr('data-kind')!==kind){
                    alert.empty();
                    if(kidsMode){
                        alert.append(jq('<span class="cso-voice-warning__stop" aria-hidden="true">STOP</span>'));
                    }
                    alert.append(jq('<span class="cso-voice-warning__text"></span>'));
                    alert.attr('data-kind',kind)
                         .attr('role',kidsMode?'alert':'status');
                }
                var message=alert.find('.cso-voice-warning__text');
                if(message.text()!==notice)message.text(notice);
                alert.show();
            }else if(alert.length)alert.hide();
        } catch (error) { debug('UI: '+error.message); }
    }
    function sameActivity(instance) {
        try { return L.Activity.active().activity === instance.activity; }
        catch (ignored) { return false; }
    }
    // Both films and series share one Skaz component and playback engine.
    // Automatic recovery stays on this screen; manual source selection wins.

    function csoSeriesRecoveryCandidates(rows,plan,season){
        // Only explicit routes for THIS season qualify as automatic backups.
        // show:true and declared season_count cannot prove episode playback.
        if(!Array.isArray(rows)||!plan||!plan.routes||
           !Array.isArray(plan.index)||!Number.isInteger(season)||
           season<1||season>80)return [];
        var active=plan.index.find(function(row){
            return row&&Number(row.number)===season;
        });
        if(!active)return [];
        function verified(route){
            return !!(route&&route.voice&&!route.nativeUnverified&&
                typeof route.url==='string'&&route.url.length<=4096&&
                /^https?:\/\/(?:[a-z0-9-]+\.)*skaz\.tv(?::(?:80|443))?\//i.test(route.url));
        }
        function distinct(route){
            return route.source!==active.source||route.url!==active.url||
                String(route.voiceId||'')!==String(active.voiceId||'')||
                String(route.voice||'')!==String(active.voice||'');
        }
        var viable=(plan.routes[season]||[]).filter(function(route){
            return verified(route)&&distinct(route);
        });
        function coverage(key){
            return Object.keys(plan.routes).reduce(function(total,n){
                return total+((plan.routes[n]||[]).some(function(route){
                    return verified(route)&&route.source===key;
                })?1:0);
            },0);
        }
        return rows.filter(function(row){
            return viable.some(function(route){return route.source===row.key;});
        }).sort(function(a,b){return coverage(b.key)-coverage(a.key);});
    }
    function enhance(instance,movie){
        if(!instance||instance.__csoEnhanced)return instance;
        instance.__csoEnhanced=true;
        var session={sourceOrder:[],bad:Object.create(null),
            attempts:0,status:'ready',autoSwitch:false,
            manualSelection:!!instance.__csoManualView,
            voiceTried:Object.create(null)};
        instance.__csoSession=session;
        var raw={
            startSource:instance.startSource,change:instance.changeBalanser,
            parse:instance.parse,quality:instance.setDefaultQuality,
            getFileUrl:instance.getFileUrl,
            display:instance.display,error:instance.doesNotAnswer,
            start:instance.start
        };
        function activeSource(){
            try{return String(L.Storage.get('amedia_auto_active_balanser',''));}
            catch(e){return '';}
        }
        function recoveryOrder(rows){
            var items=sourceOrder(rows,movie),scores=instance.__csoSeriesSourceScores;
            if(isSeries(movie)&&scores){
                items.sort(function(a,b){
                    var x=Object.prototype.hasOwnProperty.call(scores,a.key)?scores[a.key]:0,
                        y=Object.prototype.hasOwnProperty.call(scores,b.key)?scores[b.key]:0;
                    return y-x||a.original-b.original||
                        a.key.localeCompare(b.key);
                });
            }
            return items;
        }
        function fallback(reason,failedFile){
            if(!get('auto',true)||!get('fallback',true)||
               session.manualSelection||session.attempts>=8||
               !sameActivity(instance))return false;
            // A lifeevents update may contain only one provider; the core
            // catalog holds the complete set of available alternatives.
            if(typeof instance.currentSourceRows==='function'){
                var all=recoveryOrder(instance.currentSourceRows());
                if(all.length)session.sourceOrder=all;
            }
            var current=activeSource(),
                hint=failedFile&&Number(failedFile.season)||0,
                season=isSeries(movie)&&
                    typeof instance.activeSeriesSeasonNumber==='function'?
                    instance.activeSeriesSeasonNumber(hint):hint;
            var eligible=session.sourceOrder.filter(function(row){
                var policy=root.__capsuleFilmPriorities;
                return !session.bad[row.key+'|'+season]&&
                    (!policy||!policy.enabled||
                     policy.enabled({balanser:row.key,name:row.name}));
            });
            if(isSeries(movie))
                eligible=csoSeriesRecoveryCandidates(
                    eligible,instance.__csoGapPlan,season);
            else eligible=eligible.filter(function(row){return row.key!==current;});
            var next=eligible[0];
            if(!next)return false;
            session.attempts++;
            // One bad episode does not invalidate all seasons of HDRezka.
            session.bad[next.key+'|'+season]=true;
            session.status='recover';
            session.autoSwitch=true;
            try{
                // Manual source selection drops the merged season plan.
                // Automatic recovery must preserve it across ALL seasons.
                var failedProvider=failedFile&&(
                      failedFile.__csoVerifiedSource||
                      failedFile.__csoSupplementSource)||current,
                    ok=isSeries(movie)&&
                      typeof instance.recoverSeriesCatalog==='function'?
                      instance.recoverSeriesCatalog(next.key,hint,failedProvider):
                      raw.change.call(instance,next.key);
                if(ok===false)return fallback(reason,failedFile);
                decorate(instance,session);
                debug('Резервный источник '+next.name+' · '+reason);
                info('Skaz: пробуем '+next.name);
                return true;
            }catch(e){debug('Ошибка резервного источника: '+e.message);return false;}
            finally{session.autoSwitch=false;}
        }
        if(typeof raw.startSource==='function')instance.startSource=function(rows){
            session.sourceOrder=recoveryOrder(rows);
            var result=raw.startSource.apply(this,arguments);
            if(result&&typeof result.then==='function')
                return result.then(function(value){
                    if(typeof instance.currentSourceRows==='function'){
                        var all=recoveryOrder(instance.currentSourceRows());
                        if(all.length)session.sourceOrder=all;
                    }
                    return value;
                });
            return result;
        };
        if(typeof raw.change==='function')instance.changeBalanser=function(key){
            var result=raw.change.apply(this,arguments);
            if(result===false)return false;
            if(!session.autoSwitch){
                session.manualSelection=true;
                session.bad=Object.create(null);
                session.attempts=0;
                session.status='ready';
            }
            decorate(instance,session);
            return result;
        };
        // Native parse handles voice automation; avoid a competing wrapper.
        if(typeof raw.quality==='function')instance.setDefaultQuality=function(data){
            var result=raw.quality.apply(this,arguments);
            if(result===false)return false;
            if(get('auto',true)&&!instance.__csoManualView&&
                !isSeries(movie)){
                // Series core already selected from the signed stream;
                // the wrapper must not replace it with a stale 720 preview.
                var selected=qualityCandidate(data&&data.quality);
                if(selected){data.url=selected.url;data.__capsuleQuality=selected.label;}
            }
            return result;
        };
        if(typeof raw.getFileUrl==='function')
            instance.getFileUrl=function(file,callback,waiting){
                var owner=this,settled=false;
                return raw.getFileUrl.call(owner,file,function(stream,details){
                    if(settled)return;
                    settled=true;
                    if((!stream||!stream.url)&&!session.manualSelection)
                        fallback('нет подходящей ссылки или разрешённой озвучки',file);
                    if(typeof callback==='function')callback(stream,details);
                },waiting);
            };
        if(typeof raw.display==='function')instance.display=function(videos){
            var policy=root.__capsuleFilmPriorities;
            var sourceNow=activeSource();
            var currentChoice=instance.getChoice&&instance.getChoice();
            var voice=currentChoice&&currentChoice.voice_name||'';
            var selected=(Array.isArray(videos)?videos:[]).filter(function(file){
                return !policy||!policy.allowed||
                    policy.allowed({balanser:file.__csoVerifiedSource||file.__csoSupplementSource||sourceNow},file,file.__csoExpectedVoice||file.voice_name||voice,file,
                        file.method==='play',instance.__csoManualView);
            });
            if(!selected.length){
                if(!fallback('нет разрешённых версий у источника'))
                    info('Capsule Online: нет доступных версий с нужной озвучкой');
                return;
            }
            if(get('auto',true)&&!instance.__csoManualView&&
                !isSeries(movie)&&selected.length>1){
                selected.sort(function(a,b){
                    return filmVideoScore(b)-filmVideoScore(a);
                });
            }
            var result=raw.display.call(this,selected);
            session.status='ready';
            decorate(instance,session);
            return result;
        };
        if(typeof raw.error==='function')instance.doesNotAnswer=function(error){
            var status=String(error&&(error.status||error.code)||'');
            if(error&&error.accsdb||/^(401|403|429)$/.test(status))
                return raw.error.apply(this,arguments);
            // Try another VERIFIED route for this exact season before
            // treating an empty provider menu as a missing series.
            if(isSeries(movie)&&!session.manualSelection&&
                !instance.__csoManualView&&
                typeof instance.retryVerifiedSeasonOnEmpty==='function'&&
                instance.retryVerifiedSeasonOnEmpty())return;
            var owner=this,args=arguments;
            function next(){
              if(fallback(isSeries(movie)?'нет доступных серий':'нет подходящего фильма'))return;
              return raw.error.apply(owner,args);
            }
            if(isSeries(movie)&&!session.manualSelection&&
                typeof instance.tryNativeSeasonRecovery==='function'&&
                instance.tryNativeSeasonRecovery(next))return;
            return next();
        };
        if(typeof raw.start==='function')instance.start=function(){
            var result=raw.start.apply(this,arguments);
            decorate(instance,session);
            return result;
        };
        return instance;
    }

        function wrappedConstructor(original) {
        if (typeof original !== 'function' || original.__csoWrapped) return original;
        function CapsuleWrappedComponent(object) {
            var originalInstance = new original(object);
            return enhance(originalInstance,object && object.movie);
        }
        CapsuleWrappedComponent.prototype = original.prototype;
        CapsuleWrappedComponent.__csoWrapped = true;
        CapsuleWrappedComponent.__csoOriginal = original;
        return CapsuleWrappedComponent;
    }

    function hookComponent() {
        if (installed || !L || !L.Component || !L.Component.add) return;
        installed=true;
        var oldAdd = L.Component.add;
        L.Component.add = function(name, ctor) {
            if (name === 'capsuleamedia') ctor=wrappedConstructor(ctor);
            return oldAdd.call(this,name,ctor);
        };
        if (L.Component.get) {
            var existing=L.Component.get('capsuleamedia');
            if (existing && !existing.__csoWrapped)
                L.Component.add('capsuleamedia',existing);
        }
        debug('Единый движок Skaz зарегистрирован');
    }

    function installCSS() {
        if (cssInstalled || !root.document || !root.document.head) return;
        cssInstalled=true;
        var css = [
            '.cso-root .online-prestige{position:relative;border:0;border-radius:.8em;outline:none;border-radius:.8em;background:rgba(255,255,255,.055);overflow:hidden;box-shadow:none;transition:background-color .16s ease-out}',
            '.cso-root .online-prestige+.online-prestige{margin-top:.6em}',
            '.cso-folder-row .settings-param__name{font-weight:650}',
            '.cso-folder-row .settings-param__descr{opacity:.62}',
            '.cso-root .cso-end-spacer{display:block;clear:both;flex:0 0 auto;width:100%;height:clamp(3rem,6vh,5rem);min-height:3rem;pointer-events:none;user-select:none}',
            '.cso-root .cso-end-spacer.cso-series-end-spacer{height:var(--cso-end-inset,0px)!important;min-height:0!important}',
            '.cso-root .online-prestige::after{display:none!important}',
            '.cso-root .online-prestige.focus::after{content:""!important;display:block!important;position:absolute!important;inset:0!important;top:0!important;right:0!important;bottom:0!important;left:0!important;box-sizing:border-box!important;border:0!important;border-radius:inherit!important;box-shadow:inset 0 0 0 2px rgba(255,255,255,.96)!important;z-index:10!important;pointer-events:none!important}',
            '.cso-root .online-prestige.focus{background:rgba(255,255,255,.085)}',
            '.cso-root .online-prestige__body{padding:1em 1.25em;min-width:0}',
            '.cso-root .online-prestige__img{width:11.8em;min-height:7em}',
            '.cso-root .online-prestige__img>img{border-radius:.8em 0 0 .8em;transition:opacity .18s ease-out}',
            '.cso-root .online-prestige__img.cso-poster-fallback>img{filter:none;transform:none;opacity:.72;object-fit:cover}',
            '.cso-root .online-prestige__title{font-size:1.35em;font-weight:620;line-height:1.25;white-space:normal;-webkit-line-clamp:2;line-clamp:2}',
            '.cso-root .online-prestige__info{opacity:.78;font-size:.9em;min-width:0}',
            '.cso-root .online-prestige__quality{font-variant-numeric:tabular-nums;font-weight:650;opacity:.9}',
            '.cso-root .online-prestige__timeline{margin:.75em 0 .45em}',
            '.cso-root .online-prestige__time{opacity:.68;font-size:.88em}',
            '.cso-root .online-prestige--folder{background:rgba(255,255,255,.04)}',
            '.cso-root .online-prestige__episode-number{font-variant-numeric:tabular-nums;font-weight:700;text-shadow:0 2px 9px rgba(0,0,0,.3)}',
            '.cso-root .cso-episode-art{overflow:hidden;isolation:isolate;border-radius:.8em 0 0 .8em;background:#222a35}',
            '.cso-root .cso-episode-art::before{content:"";position:absolute;inset:-18%;z-index:0;pointer-events:none;background:radial-gradient(ellipse at 24% 28%,rgba(188,200,217,.35),transparent 59%),radial-gradient(ellipse at 84% 78%,rgba(95,111,140,.5),transparent 62%),linear-gradient(135deg,#394452,#1d2632 75%);filter:blur(4px);transform:scale(1.025);opacity:1;transition:opacity .52s cubic-bezier(.2,.7,.2,1)}',
            '.cso-root .cso-episode-art.cso-poster-ready::before{opacity:0}',
            '.cso-root .cso-episode-art>img{z-index:1;border-radius:0!important;opacity:0;filter:none;transform:scale(1);transition:opacity .48s cubic-bezier(.18,.72,.2,1),filter .4s ease,transform .4s ease}',
            '.cso-root .cso-episode-art.cso-poster-ready>img{opacity:1}',
            '.cso-root .cso-episode-art.cso-poster-pending>img,.cso-root .cso-episode-art.cso-poster-empty>img{opacity:0!important;filter:blur(3px)!important;transition:none!important}',
            '.cso-root .cso-episode-art.cso-poster-fallback.online-prestige__img--loaded>img{opacity:.72;filter:blur(3px) saturate(.92);transform:scale(1.045)}',
            '.cso-root.cso-tv-perf .online-prestige--full{contain:layout style}',
            '.cso-root.cso-tv-perf .cso-episode-art::before{filter:none!important;transform:none!important;transition:opacity .16s ease-out}',
            '.cso-root.cso-tv-perf .cso-episode-art.cso-poster-fallback.online-prestige__img--loaded>img{opacity:.82;filter:blur(1.5px) saturate(.96);transform:scale(1.01)}',
            '.cso-root.cso-tv-perf .cso-episode-art>img{transition:opacity .2s ease-out!important}',
            '.cso-root.cso-tv-perf .cso-episode-art .online-prestige__episode-number{transition:none}',
            '.cso-root.cso-tv-perf .online-prestige{transition:background-color .1s ease-out}',
            '.cso-root .cso-episode-art>img.cso-art-upgrade{z-index:3;opacity:0!important;filter:none!important;transform:none!important;pointer-events:none;transition:opacity .44s ease-out!important}',
            '.cso-root .cso-episode-art.cso-art-upgrading>img.cso-art-upgrade{opacity:1!important}',
            '.cso-root .cso-episode-art .online-prestige__episode-number{z-index:2;pointer-events:none;color:rgba(255,255,255,.96);font-weight:720;font-size:2.05em;line-height:1;text-shadow:0 2px 12px rgba(0,0,0,.4);transition:font-size .3s ease,color .3s ease,background-color .3s ease}',
            '.cso-root .cso-episode-art.cso-poster-ready .online-prestige__episode-number{inset:auto .62em .58em auto;display:flex;align-items:center;justify-content:center;width:auto;height:auto;min-width:1.75em;padding:.34em .42em;font-size:.92em;font-weight:660;line-height:1;border:1px solid rgba(255,255,255,.16);border-radius:.58em;background:rgba(12,18,26,.66);box-shadow:0 2px 10px rgba(0,0,0,.14);text-shadow:0 1px 3px rgba(0,0,0,.3);box-sizing:border-box}',
            '.cso-root .online-prestige{box-shadow:inset 0 0 0 1px rgba(255,255,255,.065);transition:background-color .2s ease,box-shadow .2s ease}',
            '.cso-root .online-prestige.focus{box-shadow:inset 0 0 0 1px rgba(255,255,255,.15)}',
            '.cso-root .online-prestige.focus::after{box-shadow:inset 0 0 0 2px rgba(255,255,255,.92),inset 0 0 0 3px rgba(0,0,0,.15)!important}',
            '.cso-root .online-prestige__title{overflow-wrap:anywhere;letter-spacing:-.012em;line-height:1.24}',
            '.cso-root .torrent-filter .selector{border-radius:.76em;border-color:rgba(255,255,255,.17);box-shadow:inset 0 1px 0 rgba(255,255,255,.055);transition:background-color .19s ease,border-color .19s ease,box-shadow .19s ease}',
            '.cso-root .torrent-filter .selector.focus{border-color:rgba(255,255,255,.88);background:rgba(255,255,255,.115);box-shadow:inset 0 1px 0 rgba(255,255,255,.1),0 0 0 1px rgba(255,255,255,.08)}',
            '.cso-root .torrent-filter .selector:active,.cso-root .cso-simple-head .capsule-season-button:active{background:rgba(255,255,255,.15)}',
            '.cso-root .cso-simple-head .capsule-season-button{border-radius:.76em;border-color:rgba(255,255,255,.19);box-shadow:inset 0 1px 0 rgba(255,255,255,.055);display:inline-flex;align-items:center;gap:.45em;box-sizing:border-box}',
            '.cso-root .cso-simple-head .capsule-season-button.focus{box-shadow:inset 0 0 0 1px rgba(255,255,255,.65)}',
            '.cso-root .torrent-filter .selector svg,.cso-root .cso-simple-head .capsule-season-button svg{flex-shrink:0}',
            '.cso-root .torrent-filter{display:flex!important;align-items:center;flex-wrap:wrap;gap:.55em;padding:.45em 0 .95em;margin:0 0 .7em;background:none!important;border-bottom:1px solid rgba(255,255,255,.10)}',
            '.cso-root .torrent-filter .simple-button--filter,.cso-root .torrent-filter .filter--sort,.cso-root .torrent-filter .filter--filter{display:flex;align-items:center;gap:.48em;max-width:100%;min-width:0;min-height:2.9em;box-sizing:border-box;border:1px solid rgba(255,255,255,.14);border-radius:.72em;padding:.5em .85em;margin:0!important;background:rgba(255,255,255,.045);box-shadow:none;transition:background-color .15s ease,border-color .15s ease}',
            '.cso-root .torrent-filter .filter--sort{order:1;flex:1 1 14em;min-width:10em}',
            '.cso-root .torrent-filter .filter--filter.hide{display:none!important}',
            '.cso-root .torrent-filter .capsule-season-button{order:2;flex:0 1 auto}',
            '.cso-root .torrent-filter .filter--filter{order:3;flex:0 1 auto}',
            '.cso-root .torrent-filter .filter--search{order:4;flex:0 1 auto;min-width:0}',
            '.cso-root .torrent-filter .selector{transition:background-color .16s ease,border-color .16s ease}',
            '.cso-root .torrent-filter .selector.focus{background:rgba(255,255,255,.12);border-color:rgba(255,255,255,.7)}',
            '.cso-root .torrent-filter .simple-button--filter span,.cso-root .torrent-filter .simple-button--filter div,.cso-root .torrent-filter .filter--sort span,.cso-root .torrent-filter .filter--filter span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}',
            '.cso-root .torrent-filter .capsule-season-button>span{font-weight:650}',
            '.cso-root .torrent-filter .capsule-season-button>div{opacity:.65;font-size:.9em}',
            '.cso-root .cso-simple-head{display:flex;align-items:center;justify-content:flex-start;gap:.5em;padding:.1em 0 .35em;border:0;background:none;min-height:2.7em}',
            '.cso-root .cso-simple-head .capsule-season-button{min-height:2.55em;margin:0;flex:0 0 auto;border:1px solid rgba(255,255,255,.17);border-radius:.75em;padding:.32em .85em;background:rgba(255,255,255,.065);transition:border-color .16s ease,background-color .16s ease}',
            '.cso-root .cso-simple-head .capsule-season-button.focus{border-color:rgba(255,255,255,.88);background:rgba(255,255,255,.13)}',
            '.cso-root .cso-loadbar{width:100%;box-sizing:border-box;padding:.6em .25em .9em;pointer-events:none}',
            '.cso-root .cso-loadbar__info{display:flex;gap:1em;justify-content:space-between;align-items:center;margin:0 0 .48em;font-size:.88em;line-height:1.35}',
            '.cso-root .cso-loadbar__label{font-weight:550;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
            '.cso-root .cso-loadbar__stage{flex:none;opacity:.78}',
            '.cso-root .cso-loadbar__track{width:100%;height:.26em;overflow:hidden;border-radius:100px;background:rgba(255,255,255,.12)}',
            '.cso-root .cso-loadbar__stripe{display:block;width:100%;height:100%;border-radius:inherit;background:#e35a59;transform-origin:left center;transform:scaleX(.12);transition:transform .26s ease-out,background-color .24s ease-out}',
            '.cso-root .cso-loadbar[data-step="1"] .cso-loadbar__stripe{transform:scaleX(.34)}',
            '.cso-root .cso-loadbar[data-step="2"] .cso-loadbar__stripe{transform:scaleX(.68)}',
            '.cso-root .cso-loadbar[data-step="3"] .cso-loadbar__stripe{transform:scaleX(.92)}',
            '.cso-root .cso-loadbar[data-step="4"] .cso-loadbar__stripe{transform:scaleX(1)}',
            '.cso-root .cso-loadbar[data-state="check"] .cso-loadbar__stripe{background:#efbe57}',
            '.cso-root .cso-loadbar[data-state="ready"] .cso-loadbar__stripe{background:#56c995}',
            '.cso-root .cso-voice-warning{box-sizing:border-box;width:100%;margin:.35em 0 .65em;padding:.58em .82em;border:1px solid rgba(204,198,185,.12);border-radius:.55em;background:rgba(148,144,137,.06);color:rgba(225,220,211,.76);font-size:.86em;font-weight:450;line-height:1.45;box-shadow:none}',
            '.cso-root .cso-voice-warning[data-kind=kids]{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:.8em;padding:1.35em .6em 1.55em;border:0;background:transparent;color:#f2eae7;box-shadow:none;text-align:center}',
            '.cso-root .cso-voice-warning__text{display:block;max-width:36em}',
            '.cso-root .cso-voice-warning__stop{display:none}',
            '.cso-root .cso-voice-warning[data-kind=kids] .cso-voice-warning__stop{display:flex;align-items:center;justify-content:center;width:6.25em;height:6.25em;flex:none;box-sizing:border-box;clip-path:polygon(29% 0,71% 0,100% 29%,100% 71%,71% 100%,29% 100%,0 71%,0 29%);border-radius:1.3em;background:#cc3f43;color:#fff;font-size:1.1em;font-weight:900;letter-spacing:.11em;text-indent:.11em}',
            '.cso-root .cso-voice-warning[data-kind=kids] .cso-voice-warning__text{font-size:1.12em;font-weight:650;line-height:1.45}',
            '.cso-root.cso-simple .cso-status{display:none!important}',
            '.cso-root .cso-status{display:none;padding:0 0 .65em;font-size:.82em;opacity:.8}',
            '.cso-root .cso-status[data-state=recover]{display:block;opacity:.88}',
            '@media(max-width:660px){.cso-root .cso-end-spacer{height:3.2rem;min-height:3.2rem}}',
            '@media(max-width:660px){.cso-root .torrent-filter{gap:.45em}.cso-root .torrent-filter .filter--sort{flex:1 0 100%;min-width:0}.cso-root .torrent-filter .simple-button--filter{min-height:2.65em;padding:.42em .7em}.cso-root .online-prestige{border-radius:.72em}.cso-root .online-prestige__img>img{border-radius:.72em 0 0 .72em}.cso-root .online-prestige__img{width:7em;min-height:5.9em}.cso-root .online-prestige__body{padding:.8em .92em}.cso-root .online-prestige__title{font-size:1.06em}.cso-root .online-prestige__head{align-items:flex-start;gap:.35em}.cso-root .online-prestige__time{padding-left:0}.cso-root .online-prestige__footer{gap:.5em}.cso-root .online-prestige__quality{padding-left:.3em}.cso-root .cso-status{font-size:.68em}}',
            '@media(prefers-reduced-motion:reduce){.cso-root .cso-loadbar__stripe{transition:none!important}}',
            '@media(prefers-reduced-motion:reduce){.cso-root .online-prestige,.cso-root .online-prestige::after,.cso-root .torrent-filter .selector,.cso-root .cso-simple-head .capsule-season-button,.cso-root .online-prestige__img>img{transition:none!important}}',
            '@media(prefers-reduced-motion:reduce){.cso-root .cso-episode-art::before,.cso-root .cso-episode-art>img,.cso-root .cso-episode-art .online-prestige__episode-number{transition:none!important}}',
            '@media(prefers-reduced-motion:reduce){.cso-root .cso-episode-art.cso-art-upgrading>img.cso-art-upgrade{transition:none!important}}',
        ].join('\n');
        var style=root.document.createElement('style');
        style.id='capsule-skaz-online-style';
        style.textContent=css;
        root.document.head.appendChild(style);
    }

    function registerSettings() {
        if(settingsInstalled||!L||!L.SettingsApi||
           !L.SettingsApi.addComponent||!L.SettingsApi.addParam)return;
        settingsInstalled=true;
        // Only the parent component is displayed in Lampa's main settings.
        // Children are native Settings.create pages accessed from parent buttons.
        // Storage key names never change during this UI migration.
        var groups=[
          [COMPONENT,'Capsule Online'],
          [COMPONENT+'_basic','Capsule Online · Основное'],
          [COMPONENT+'_video','Capsule Online · Видео'],
          [COMPONENT+'_sources','Capsule Online · Балансеры'],
          [COMPONENT+'_voices','Capsule Online · Озвучки'],
          [COMPONENT+'_system','Capsule Online · Система']
        ];
        var icon='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h6l3-7 3 14 3-7h3"/></svg>';
        groups.forEach(function(row){
          L.SettingsApi.addComponent({component:row[0],name:row[1],icon:icon});
        });
        // SettingsApi.addComponent registers every component in the main
        // settings view, so hide child folders when Lampa opens that view.
        // Lampa emits "open" with the current main.render() DOM before showing it.
        if(L.Settings&&L.Settings.listener&&L.Settings.listener.follow){
          L.Settings.listener.follow('open',function(e){
            if(e&&e.name==='main'&&e.body&&e.body.find)
              e.body.find('.settings-folder[data-component^="'+COMPONENT+'_"]').remove();
          });
        }
        function folder(key,title,description,index){
          var child=COMPONENT+'_'+key;
          L.SettingsApi.addParam({component:COMPONENT,
            param:{name:PREFIX+'open_'+key,type:'button'},
            field:{name:'›  '+title,description:description},
            onChange:function(){
              if(!L.Settings||!L.Settings.create)return;
              // Destroy parent settings scroll/listeners through the native
              // controller before opening another page; do not leak it.
              var active=L.Controller&&L.Controller.enabled&&L.Controller.enabled();
              if(active&&active.name==='settings_component'&&
                  active.controller&&typeof active.controller.back==='function')
                active.controller.back();
              L.Settings.create(child,{
                onBack:function(){L.Settings.create(COMPONENT,{last_index:index});}
              });
            },
            onRender:function(item){item.addClass('cso-folder-row');}
          });
        }
        [
          ['basic','Основное','Автовыбор и сравнение источников'],
          ['video','Видео','Качество и язык'],
          ['sources','Балансеры','Разрешённые источники'],
          ['voices','Озвучки','Приоритеты и ограничения переводов'],
          ['system','Система','Версия, кэш и диагностика']
        ].forEach(function(entry,index){
          folder(entry[0],entry[1],entry[2],index);
        });
        function select(group,key,title,description,values,defaultValue){
          L.SettingsApi.addParam({component:group,
            param:{name:PREFIX+key,type:'select',values:values,default:defaultValue},
            field:{name:title,description:description}
          });
        }
        function note(group,key,title,description){
          L.SettingsApi.addParam({component:group,
            param:{name:PREFIX+key,type:'static'},
            field:{name:title,description:description}
          });
        }
        function toggle(group,key,title){
          select(group,key,title,'Отключённый вариант не участвует в выборе и воспроизведении.',
            {true:'Разрешено',false:'Отключено'},true);
        }
        var basics=COMPONENT+'_basic';
        select(basics,'auto','Автовыбор',
          'Подбирать подходящий поток для фильмов и сериалов.',
          {true:'Включён',false:'Выключен'},true);
        select(basics,'search_mode','Режим поиска',
          'Фильмы: сравнение потоков трёх выбранных серверов. Сериалы: проверка озвучек Alloha, HDRezka и Filmix. Ручной режим показывает весь Skaz.',
          {normal:'Быстрый автоматический выбор'},'normal');

        var video=COMPONENT+'_video';
        select(video,'quality','Максимальное качество',
          'Верхний предел. Если он ниже минимального, подходящего потока нет.',
          {auto:'Авто · лучшее доступное',max:'Максимальное',
            2160:'До 4K',1080:'До 1080p',720:'До 720p'},'auto');
        select(video,'min_quality','Минимальное качество',
          'Жёсткое ограничение: не запускать поток ниже выбранного разрешения.',
          {any:'Без ограничения',480:'Не ниже 480p',720:'Не ниже 720p',
            1080:'Не ниже 1080p',2160:'Не ниже 4K'},'any');
        select(video,'language','Язык воспроизведения',
          'Авто предпочитает русский язык; точный язык запрещает другие дорожки.',
          {auto:'Авто · русский предпочтительно',ru:'Русский',
            uk:'Украинский',en:'Английский',original:'Оригинальная дорожка'},'auto');

        var sources=COMPONENT+'_sources';
        note(sources,'sources_info','Источники сериалов и фильмов',
          'Авто · сериалы: Alloha + HDRezka, объединение сезонов. '+
          'Авто · фильмы: сравнение Alloha + HDRezka + Filmix '+
          '(Filmix можно заменить на Мир кино Z). '+
          'Расширенный режим: все разрешённые источники с пригодным адресом.');
        select(sources,'film_third_source','Третий источник фильмов',
          'Заменяет Filmix на Мир кино Z. Проверяются только три источника.',
          {filmix:'Filmix',mirkinoz:'Мир кино Z'},'filmix');
        [
          ['alloha','Alloha'],['hdrezka','HDRezka'],
          ['filmix','Filmix'],['mirkinoz','Мир кино Z']
        ].forEach(function(row){
          select(sources,'source_'+row[0],row[1],
            'Отключённый источник скрывается и в расширенном режиме.',
            {true:'Разрешено',false:'Отключено'},true);
        });

        var voices=COMPONENT+'_voices';
        select(voices,'voice','Приоритет озвучки',
          'При одинаковых языке и качестве предпочитать RHS, дубляж, LostFilm и далее по рейтингу.',
          {smart:'Авто · по приоритету',force:'Авто · всегда по приоритету',
            original:'Не менять вручную'},'smart');
        select(voices,'kids','Детский режим',
          'Скрывает явно взрослые и нецензурные переводы; не заменяет возрастной рейтинг.',
          {true:'Включён',false:'Выключен'},false);
        note(voices,'voices_info','Разрешённые озвучки',
          'Отключённые переводы исключаются из поиска и списка выбора.');
        [
          ['rhs','RHS / Red Head Sound'],['dub','Дублированный перевод'],
          ['lostfilm','LostFilm'],['rezka','Rezka / HDRezka'],
          ['tvshows','TVShows'],['kubik','Кубик в Кубе'],
          ['rezka18','Rezka 18+'],['goblin','Гоблин'],
          ['original','Оригинальная дорожка / English'],
          ['amateur','Авторские / любительские / нейро'],
          ['other','Другие / неизвестные']
        ].forEach(function(row){toggle(voices,'voice_'+row[0],row[1]);});

        var system=COMPONENT+'_system';
        L.SettingsApi.addParam({component:system,
          // Lampa Params.update dereferences values[name][key] for inputs;
          // a string sentinel selects direct text rendering instead.
          param:{name:PREFIX+'kinopoisk_key',type:'input',values:'',default:''},
          field:{name:'Ключ API Кинопоиска',
            description:'Необязательно. Для русских названий, постеров и серий. Получить собственный ключ на kinopoiskapiunofficial.tech; без него работают TVmaze и Cinemeta.'}
        });
        select(system,'debug','Диагностика',
          'Технические сообщения без ссылок на видео и токенов.',
          {true:'Включена',false:'Выключена'},false);
        L.SettingsApi.addParam({
          component:system,
          param:{name:PREFIX+'last_catalog_scan',type:'button'},
          field:{name:'Проверка каталога Skaz',
            description:'Показывает ready, pending и этапы получения источников без ссылок и идентификаторов.'},
          onChange:function(){
            var scan=root.__capsuleCatalogLastScan;
            if(!scan){
              if(L.Noty&&L.Noty.show)
                L.Noty.show('Сначала откройте фильм или сериал.');
              return;
            }
            var lines=[
              {title:'Тип: '+(scan.media==='movie'?'Фильм':'Сериал')+
                ' · завершено: '+(scan.ready?'да':'нет')},
              {title:'Причина завершения: '+String(scan.reason||'?')+
                ' · запросов '+(Number(scan.attempts)||0)},
              {title:'Задач сервера: '+(Number(scan.tasks)||0)+
                ' · обработано '+(Number(scan.seen)||0)+
                ' · ещё проверяется '+(Number(scan.pendingCount)||0)},
              {title:'Время проверки: '+
                ((Number(scan.elapsed)||0)/1000).toFixed(1)+' с'},
              {title:'Ссылки в каталоге: '+(scan.found||[]).join(', ')},
              {title:'Сервер подтвердил: '+(scan.serverConfirmed||[]).join(', ')},
              {title:'Не подтвердил: '+(scan.serverUnconfirmed||[]).join(', ')},
              {title:'Не выдал адрес: '+(scan.missing||[]).join(', ')}
            ];
            if(L.Select&&L.Select.show)L.Select.show({
              title:'Capsule Online · каталог Skaz',
              items:lines,onSelect:function(){},
              onBack:function(){
                if(L.Settings&&L.Settings.create)L.Settings.create(system,{
                  onBack:function(){L.Settings.create(COMPONENT);}
                });
              }
            });
          }
        });
        L.SettingsApi.addParam({
          component:system,
          param:{name:PREFIX+'last_series_probe',type:'button'},
          field:{name:'Последнее сравнение сериалов',
            description:'Показывает охват сезонов по каждому балансеру, без ссылок и личных данных.'},
          onChange:function(){
            var report=root.__capsuleSeriesLastScan;
            if(!report){
              if(L.Noty&&L.Noty.show)
                L.Noty.show('Сначала откройте сериал в обычном режиме.');
              return;
            }
            var names=Array.isArray(report.compared)?report.compared:[],
                art=root.__capsuleArtworkLast,
                balancerImages=root.__capsuleBalancerArtworkStats||{},
                data=report.providers||{},result=[
                  {title:'Выбрано: '+String(report.selected||'не определено')},
                  {title:'Каталог: '+(Number(report.discovered)||names.length)+
                    ' · доступных адресов: '+(Number(report.eligible)||names.length)+
                    ' · ожидаемых сезонов: '+(Number(report.expectedSeasons)||'?')},
                  {title:'Сравнение: '+((Number(report.elapsed)||0)/1000).toFixed(2)+
                    ' с · лимит достигнут: '+((report.timeout||report.deadlineHit)?'да':'нет')},
                  {title:'ID: '+((Number(report.idLookupMs)||0)/1000).toFixed(2)+
                    ' с · каталог и сравнение: '+
                    ((Number(report.catalogAndComparisonMs)||0)/1000).toFixed(2)+
                    ' с · до открытия: '+
                    ((Number(report.readyMs)||0)/1000).toFixed(2)+' с'}
                ];
            var choices=Array.isArray(report.finalCandidates)?
              report.finalCandidates:[],absent=choices.filter(function(key){
                return names.indexOf(key)<0;
              });
            if(absent.length)result.push({title:'Не исследованы: '+absent.join(', ')});
            result.push({title:'Найдено озвучек: '+(Number(report.voicesFound)||0)+
              ' · проверено вариантов: '+(Number(report.verifiedVariants)||0)+
              ' · запросов: '+(Number(report.requests)||0)});
            result.push({title:'Лучшая озвучка: '+String(report.bestVoice||'?')+
              ' · сезонов: '+(Number(report.verifiedSeasons)||0)+
              ' · суммарное покрытие: '+(Number(report.unionSeasons)||0)});
            if(report.renderedFromVerifiedIndex)
              result.push({title:'Экран: '+(Number(report.renderedSeasons)||0)+
                ' сезонов · начиная с '+(Number(report.renderedFirstSeason)||'?')+
                ' · '+String(report.renderedVoice||'?')+
                ' / '+String(report.renderedSource||'?')});
            var lastQuality=root.__capsuleSeriesQualityLastDecision;
            if(lastQuality)
              result.push({title:'Качество последнего запуска: '+
                (lastQuality.selected?lastQuality.selected+'p':'неизвестно')+
                ' · доступно: '+(lastQuality.available||[]).join(', ')+
                ' · лимит: '+(Number(lastQuality.ceiling)||'?')+
                ' · источник: '+String(lastQuality.provider||'?').slice(0,20)});
            if(report.emptySeasonRecoveries)
              result.push({title:'Восстановлено пустых сезонов: '+
                Number(report.emptySeasonRecoveries)+
                ' · последний сезон: '+Number(report.lastEmptySeason)});
            if(report.totalToListMs)
              result.push({title:'От открытия до списка: '+
                (report.totalToListMs/1000).toFixed(2)+' с · отрисовка: '+
                ((Number(report.listPaintMs)||0)/1000).toFixed(2)+' с'});
            if(report.coverageCompleteEarly)
              result.push({title:'Полный охват подтверждён досрочно'});
            if(art){
              result.push({title:'Обложки балансеров: кандидатов '+
                (Number(balancerImages.stillCandidates)||0)+
                ' · меню '+(Number(balancerImages.menus)||0)+
                ' · дополнительных запросов '+
                (Number(balancerImages.routeRequests)||0)});
              result.push({title:'Обложки S'+(Number(art.season)||'?')+
                ': карточка Lampa '+(Number(art.cardStills)||0)+
                ' · API Lampa '+(Number(art.nativeStills)||0)+
                ' · TMDB '+(Number(art.tmdbStills)||0)+
                ' · другие каталоги '+(Number(art.externalStills)||0)+
                ' · балансеры '+(Number(art.balancerStills)||0)});
              result.push({title:'TMDB ID найден через IMDb: '+
                (art.imdbResolved?'да':'нет')+
                ' · доп. TMDB-запрос: '+(art.directFallback?'да':'нет')});
            }
            result.push({title:'Поиск студий внутри сезона: '+
              (Number(report.seasonVoiceProbes)||0)});
            (report.menuTimings||[]).forEach(function(t,i){
              result.push({title:'Переход '+(i+1)+' · '+t.stage+
                ' · '+((Number(t.ms)||0)/1000).toFixed(2)+' с'+
                (t.cache?' (память)':'')+' · '+t.result});
            });
            result.push({title:'Проверено озвучек: '+
              (Number(report.voicesAttempted)||0)+' из '+
              (Number(report.voicesTotal)||0)+' · кэш: '+
              (Number(report.cacheHits)||0)});
            var voiceSources=report.bySource||{};
            ['alloha','hdrezka','filmix'].forEach(function(key){
              var item=voiceSources[key]||{};
              result.push({title:key+': найдено озвучек '+(Number(item.voices)||0)+
                ' · меню проверено '+(Number(item.settled)||0)+
                ' · маршрутов с сезонами '+(Number(item.variants)||0)+
                ' · RHS '+(Number(item.rhs)||0)+
                ' · качество '+(Number(item.maxClaimed)>0?
                  (Number(item.maxClaimed)+'p заявлено'):'не указано')});
              var shape=(report.menuShapes||{})[key]||{};
              result.push({title:key+': ответов студий '+
                (Number(shape.opened)||0)+' · сезоны распознаны '+
                (Number(shape.withSeasons)||0)+' · без сезонов '+
                (Number(shape.noSeasons)||0)+' · папок «Сезоны» '+
                (Number(shape.seasonGateways)||0)+' · переходов по одной ссылке '+
                (Number(shape.nestedFollowed)||0)+' · прямых сезонов '+
                (Number(shape.flatEpisodeSeasons)||0)+' · серий в ответах '+
                (Number(shape.episodeRows)||0)+' · ошибок ответа '+
                (Number((report.badMenuBySource||{})[key])||0)});
            });
            result.push({title:'Покрытие исходных каталогов: '+
              Object.keys(report.nativeSeasonCoverage||{}).map(function(key){
                return key+' '+(Number(report.nativeSeasonCoverage[key])||0);
              }).join(' · ')+
              ' · выбран исходный: '+String(report.nativeCoverageChosen||'нет')+
              ' · добавлено сезонов '+(Number(report.nativeSeasonsMixed)||0)+
              ' · проверенных сохранено '+(Number(report.verifiedSeasonsRetained)||0)});
            result.push({title:'Filmix: внутри первого сезона '+
              (Number(report.filmixSeasonStudioProbes)||0)+' проверок · '+
              (Number(report.filmixNewVoicesInSeason)||0)+' новых озвучек'});
            result.push({title:'Filmix: каталогов проверено '+
              (Number(report.filmixRootsParsed)||0)+' из '+
              (Number(report.filmixRootsAdvertised)||0)+
              ' · запросов '+(Number(report.filmixRootsChecked)||0)});
            result.push({title:'Filmix: веток качества '+
              (Number(report.filmixQualityFound)||0)+' найдено · '+
              (Number(report.filmixQualityChecked)||0)+' проверено · '+
              (Number(report.filmixQualityFailed)||0)+' ошибок'});
            var comparison=report.episodeComparison;
            if(comparison)result.push({title:'Сравнение серий S'+comparison.season+': '+
              comparison.requested.map(function(key){
                return key+' '+(comparison.accepted[key]||0)+'/'+(comparison.rows[key]||0);
              }).join(' · ')});
            if(report.nativeRecovery)result.push({title:'Повторная проверка S'+report.nativeRecovery.season+' · '+report.nativeRecovery.source+' · '+report.nativeRecovery.status});
            if(comparison&&comparison.rejected)Object.keys(comparison.rejected).forEach(function(key){
              var rejected=comparison.rejected[key];
              result.push({title:key+' · отказы: '+Object.keys(rejected).map(function(reason){return reason+' '+rejected[reason];}).join(' · ')});
            });
            var recovery=root.__capsulePlaybackRecovery;
            if(recovery)result.push({title:'Восстановление: '+String(recovery.source||'?')+' · '+String(recovery.stage||'?')+(recovery.replacement?' → '+recovery.replacement:'')});
            var winner=root.__capsuleEpisodeWinner;
            if(winner)result.push({title:'Выбранный поток: '+winner.source+' · '+
              (winner.height?winner.height+'p':'качество неизвестно')+
              ' · S'+winner.season+'E'+winner.episode+' · проверено '+winner.candidates});
            var timing=root.__capsuleLastServerTiming;
            if(timing)result.push({title:'Ответ сервера каталога: '+
              ((Number(timing.firstCatalogMs)||0)/1000).toFixed(2)+
              ' с · резервное зеркало: '+(timing.hedged?'да':'нет')+
              ' · источник: '+String(timing.route||'?').slice(0,32)});
            var dub=root.__capsuleLastDubValidation;
            if(dub){
              result.push({title:'Проверка дорожки: '+
                String(dub.source||'?').slice(0,20)+' / '+
                String(dub.voice||'?').replace(/[<>]/g,'').slice(0,44)});
              result.push({title:'ID t: выбран '+String(dub.expected||'?')+
                ', в файле '+String(dub.observed||'?')+
                ' · прямой voice: '+(dub.directVoice?'да':'нет')});
              result.push({title:'Сезон: выбран '+(Number(dub.expectedSeason)||'?')+
                ', у файла '+(Number(dub.requestedSeason)||'?')});
              result.push({title:'Метаданные аудио: '+
                String(dub.declaredTrack||'не указаны')
                  .replace(/[<>]/g,'').slice(0,60)});
              result.push({title:'Маршрут: '+
                (dub.mode==='manual'?'ручной':
                  dub.mode==='automatic_native'?'авто через меню студии':
                  'автоматический')+
                ' · исходная ссылка сохранена: '+
                (dub.routeUnchanged?'да':'нет')});
              var routeCompare=root.__capsuleDubRouteComparison;
              if(routeCompare&&routeCompare.compared)
                result.push({title:'Авто и ручной запуск той же серии: '+
                  (routeCompare.same?'запросы совпадают':'ЗАПРОСЫ РАЗЛИЧАЮТСЯ')});
              else result.push({title:
                'Сравнение авто/ручного запуска: нужен запуск одной серии обоими способами'});
              result.push({title:'Результат разрешения: '+String(dub.result||'?')});
            }
            if(report.partial)
              result.push({title:'ВНИМАНИЕ: каталог проверен не полностью'+
                (report.budgetReached?' (лимит времени)':'')});
            if(Number(report.failedMenus)>0)
              result.push({title:'Без ответа: '+Number(report.failedMenus)});
            names.forEach(function(name){
              var row=data[name]||{};
              result.push({title:name+
                ' · этап: '+String(row.stage||'каталог')+
                ' · озвучка: '+String(row.voice||'не определена')+
                ' · сезоны: '+(Number(row.seasons)||0)+
                (Number(row.estimatedSeasons)>Number(row.seasons)?
                   ' / оценка '+row.estimatedSeasons:'')+
                (row.variant&&row.variant!==row.name?
                  ' · вариант: '+row.variant:'')+
                (Number(row.sampleEpisodes)>0?
                  ' · серий в выборке: '+row.sampleEpisodes:'')+
                ' · запросы: '+(Number(row.requests||row.inspected)||0)+
                (row.voiceVariants!==undefined?' · озвучек: '+row.voiceVariants:'')+
                (row.authRequired?' · нужна авторизация':'')+
                (!row.responses&&row.requests?' · нет ответа сервера':'')});
              if(row.rootSeasons)result.push({title:
                '  Корневых сезонов: '+row.rootSeasons+
                ' · проверено выборок: '+(Number(row.samples)||0)});
            });
            if(L.Select&&L.Select.show)L.Select.show({
              title:'Capsule Online · сравнение сериалов',
              items:result,onSelect:function(){},
              onBack:function(){
                if(L.Settings&&L.Settings.create)L.Settings.create(system,{
                  onBack:function(){L.Settings.create(COMPONENT);}
                });
              }
            });
          }
        });
        L.SettingsApi.addParam({
          component:system,
          param:{name:PREFIX+'last_film_probe',type:'button'},
          field:{name:'Последний поиск фильма',
            description:'Показывает этапы поиска без названий, ссылок, аккаунта и токенов.'},
          onChange:function(){
            var report=root.__capsuleFilmLastScan;
            if(!report){
              if(L.Noty&&L.Noty.show)L.Noty.show('Сначала запустите поиск фильма.');
              return;
            }
            var stages=report.providerStages||{},
                names=['alloha','filmix','mirkinoz','kinopub',
                  'rezka','hdrezka','redheadsound','collaps','kodik','vibix'];
            var selected=report.selected,
                resolved=report.resolvedBySource||{},
                compared=report.comparisonBySource||{};
            var entries=[
              {title:'Этап: '+String(report.status||'неизвестен')+
                ' · режим: '+String(report.mode||'?')},
              {title:'В каталоге: '+(Array.isArray(report.catalog)?
                report.catalog.join(', ').slice(0,165):'нет данных')},
              {title:'Всего видеоверсий: '+(Number(report.candidateCount)||0)+
                ' · подтверждено: '+(Number(report.resolvedCount)||0)},
              {title:'Время: '+(report.elapsedMs?
                (report.elapsedMs/1000).toFixed(1)+' с':'ещё выполняется')+
                ' · HTTP: '+(Number(report.httpRequests)||0)+
                ' · общих подписей: '+(Number(report.signedCallsCoalesced)||0)+
                ' · ID из памяти: '+(report.idsReused?'да':'нет')},
              {title:'Этапы: каталог '+((report.catalogMs||0)/1000).toFixed(1)+
                ' с · обзор '+((report.scanMs||0)/1000).toFixed(1)+
                ' с · проверка '+((report.resolveMs||0)/1000).toFixed(1)+' с'}
            ];
            if(selected)entries.push({title:'Выбрано: '+selected.source+
              ' · '+(selected.quality||'?')+'p'+
              ' · язык '+String(selected.language||'?')});
            if(report.runtimeReference)entries.push({
              title:'Проверка продолжительности: '+report.runtimeReference+' мин'
            });
            names.forEach(function(name){
              var p=stages[name],v=resolved[name],c=compared[name];
              if(!p&&!v&&!c&&(!Array.isArray(report.catalog)||
                  report.catalog.indexOf(name)<0))return;
              p=p||{};v=v||{};c=c||{};
              entries.push({title:name+' · запросы '+(p.requests||0)+
                ', ответы '+(p.responses||0)+
                ', папки '+((p.voiceFolders||0)+(p.linkFolders||0))+
                ', видео '+(p.videoRows||0)+', принято '+(p.accepted||0)});
              entries.push({title:'  Проверено: '+(v.checked||0)+
                ' · прошло: '+(v.passed||0)+
                ' · макс. поток: '+(v.maxQuality||0)+'p'});
              if(c.count)entries.push({title:'  В финале: '+c.count+
                ' · оценка: '+c.quality+'p, язык '+c.languageTier+
                ' ('+String(c.languageEvidence||'?')+')'+
                ', озвучка '+c.voiceRank});
              var rejected=v.rejected||{};
              var reasons=Object.keys(rejected).map(function(reason){
                return reason+': '+rejected[reason];
              });
              if(reasons.length)entries.push({title:'  Отсеяно: '+
                reasons.join('; ').slice(0,180)});
            });
            if(report.error)entries.push({title:'Ошибка: '+
                String(report.error).slice(0,155)});
            if(L.Select&&L.Select.show)L.Select.show({
              title:'Диагностика фильма · без ссылок',
              items:entries,
              onSelect:function(){},
              onBack:function(){
                if(L.Settings&&L.Settings.create)L.Settings.create(system,{
                  onBack:function(){L.Settings.create(COMPONENT);}
                });
              }
            });
          }
        });
        note(system,'cache_info','Кэш версий отключён',
          'Старые записи выбора источника и озвучки удаляются однократно. Прогресс просмотра сохраняется.');
        note(system,'version','Версия: '+String(root.__capsuleOnlineVersion||'неизвестна'),
          'Фильмы: сравнение Alloha, HDRezka и Filmix/Мир кино Z. Сериалы: объединение сезонов Alloha, HDRezka и Filmix.');
    }

    function migrateOldPlaybackCache(){
        // V2 migration runs once per device. It only touches this plugin's
        // legacy selection keys, not Lampa's global video cache or history.
        var marker=PREFIX+'playback_cache_cleanup_v2';
        try{if(L.Storage.get(marker,false)===true)return;}catch(e){}
        var providers=[
          'alloha','allohatv','filmix','filmixtv','fxapi','rc/filmix','rc/fxapi',
          'kinopub','kpu','kpu-tv','rezka','rezkatv','hdrezka','hdrezkatv',
          'skaztv','skazonline','skaz','mirkino','mirkinoz','mir-kino-z',
          'mir_kino_z','mirkinotv-z','rhsprem','lumex','videodb','collaps',
          'collaps-dash','hdvb','zetflix','kodik','ashdi','kinoukr',
          'kinotochka','remux','iframevideo','cdnmovies','anilibria',
          'animedia','animego','animevost','animebesst','redheadsound',
          'animelib','moonanime','vibix','vdbmovies','fancdn','cdnvideohub',
          'vokino','rc/rhs','rc/fxapi','rc/filmix','vcdn','videocdn',
          'mirage','hydraflix','veoveo','veo2','veo'
        ];
        var failures=0,migrated=0;
        function objectMap(value){
          if(typeof value==='string'){
            try{value=JSON.parse(value);}catch(ignore){value=null;}
          }
          return value&&typeof value==='object'&&!Array.isArray(value)?value:{};
        }
        function clear(key){
          try{
            if(typeof L.Storage.remove==='function')L.Storage.remove(key);
            else L.Storage.set(key,{});
            return true;
          }catch(error){failures++;return false;}
        }
        var seen=Object.create(null);
        providers.forEach(function(provider){
          if(seen[provider])return;
          seen[provider]=true;
          var legacyKey='amedia_auto_choice_'+provider,
              old=objectMap(L.Storage.get(legacyKey,{}));
          var ids=Object.keys(old);
          if(!ids.length){clear(legacyKey);return;}
          var progressKey='amedia_auto_progress_'+provider;
          var progress=objectMap(L.Storage.get(progressKey,{})),modified=false;
          ids.forEach(function(id){
            var saved=old[id];
            if(!saved||typeof saved!=='object'||Array.isArray(saved)||
               Object.prototype.hasOwnProperty.call(progress,id))return;
            var episodes=objectMap(saved.episodes_view);
            progress[id]={
              season:Math.max(0,Math.trunc(Number(saved.season)||0)),
              episodes_view:Object.assign({},episodes)
            };
            modified=true;migrated++;
          });
          if(modified){
            try{L.Storage.set(progressKey,progress);}
            catch(error){failures++;return;} // never delete un-migrated data
          }
          clear(legacyKey);
        });
        // Watched episode/season positions stay intact; stale voice/source go.
        try{
          var watched=objectMap(L.Storage.get('amedia_auto_watched_last',{}));
          var changed=false;
          Object.keys(watched).forEach(function(key){
            var entry=watched[key];
            if(!entry||typeof entry!=='object')return;
            ['balanser','balanser_name','voice_id','voice_name'].forEach(function(field){
              if(Object.prototype.hasOwnProperty.call(entry,field)){
                delete entry[field];changed=true;
              }
            });
          });
          if(changed)L.Storage.set('amedia_auto_watched_last',watched);
        }catch(error){failures++;}
        clear('amedia_auto_last_balanser');
        clear('amedia_auto_active_balanser');
        if(!failures){
          try{L.Storage.set(marker,true);}
          catch(error){failures++;}
        }
        if(failures)debug('Не все старые записи удалены; повторим при новом запуске.');
        else debug('Старые версии очищены; перенесено записей прогресса: '+migrated);
    }

        function boot() {
        if (!root.Lampa || !root.Lampa.Component || !root.Lampa.Storage) {
            if (++BOOT_ATTEMPTS < 35) setTimeout(boot,300);
            return;
        }
        L=root.Lampa;
        migrateOldPlaybackCache();
        installCSS();
        hookComponent();
        registerSettings();
        
        if (L.Listener && L.Listener.follow) L.Listener.follow('app',function(e){
            if (e && e.type === 'ready') {
                installCSS();
                registerSettings();
                
            }
        });
        // Skaz-compatible transport is bundled in this file.
    }
    boot();

    // Expose pure ranking helpers for regression tests; no tokens or URLs.
    root.__capsuleSkazOnlineDebug = {
        sourceOrder:sourceOrder,voiceScore:voiceScore,filmVideoScore:filmVideoScore,
        qualityCandidate:qualityCandidate,resolution:resolution,qualityLimit:qualityLimit
    };
})(window);
