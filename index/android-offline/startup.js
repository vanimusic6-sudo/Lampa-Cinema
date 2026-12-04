/* Lampa local startup: the vector matches the Android launcher lamp silhouette. */
(function(){
 'use strict';
 if (!window.lampa_offline_bundle || document.getElementById('capsule-welcome')) return;
 // Native Android draws the same lamp. Web startup is retained for browser builds.
 var overlay=document.createElement('div');
 overlay.id='capsule-welcome'; overlay.setAttribute('role','status'); overlay.setAttribute('aria-label','Запуск Lampa');
 overlay.innerHTML='<div class="capsule-welcome__halo"></div><button type="button" class="capsule-welcome__lamp" aria-label="Включить лампу"><svg viewBox="0 0 96 110" aria-hidden="true"><path class="capsule-welcome__shade" d="M20 56 L32 25 Q34 21 39 21 H57 Q62 21 64 25 L76 56Z M44 60 H52 V70 H60 V75 H36 V70 H44Z"/><g class="capsule-welcome__cord"><path d="M65 56V83" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/><circle cx="65" cy="85" r="2.8" fill="currentColor"/></g></svg></button><div class="capsule-welcome__word">Lampa</div>';
 document.body.appendChild(overlay);
 var timers=[], closed=false, lit=false, start=Date.now();
 var later=function(fn,ms){var id=setTimeout(fn,ms);timers.push(id);return id;};
 function light(){if(lit||closed)return;lit=true;overlay.classList.add('capsule-welcome--lit');}
 function close(){if(closed)return;closed=true;timers.forEach(clearTimeout);overlay.classList.add('capsule-welcome--exit');setTimeout(function(){overlay.remove();},320);}
 overlay.querySelector('button').addEventListener('click',function(e){e.stopPropagation();light();});
 later(light,140);
 function ready(){if(closed)return;if(window.show_app||document.querySelector('.no-network:not(.hide)')){light();later(close,Math.max(0,520-(Date.now()-start)));}else later(ready,80);}
 later(ready,80);later(close,12000);
})();
