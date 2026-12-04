/* Local Lampa hero presentation. Uses the native detail view and its original actions.
   Artwork and cast are optional enhancements using data already returned by Lampa. */
(function () {
    'use strict';
    // Each slot is backed by a native action; never save a URL or executable callback.
    function configureActions(app, card) {
        var bar = card.querySelector('.full-start-new__buttons');
        if (!bar || !app.Select || !app.Controller || !window.jQuery) return;
        var $ = window.jQuery;
        var storageKey = 'offline_hero_actions_v1_' + (document.body.classList.contains('true--mobile') ? 'mobile' : 'tv');
        var pref = [];
        try {
            var saved = JSON.parse(localStorage.getItem(storageKey) || '[]');
            if (Array.isArray(saved)) pref = saved.filter(function(x){return typeof x === 'string' && x.length < 350;}).slice(0,40);
        } catch (e) {}
        var originalOrder = new WeakMap(), bound = new WeakSet(), next = 0, pending = false, opened = false;
        function key(el, source) {
            var classes = Array.from(el.classList).filter(function(c){return /^(button|view)--[\w-]+$/.test(c) && !/^(button--priority|button--kinopoisk)$/.test(c);}).sort();
            if (el.classList.contains('button--priority')) return 'native:priority';
            var name = (el.textContent || '').trim().replace(/\s+/g,' ').slice(0,160);
            var stock = !source && classes.length === 1 && /^(button--play|button--book|button--reaction|button--subscribe|button--options)$/.test(classes[0]);
            return (source ? 'source:' : 'native:') + (classes.length ? classes.join('.') + (stock ? '' : ':' + name) : name);
        }
        function label(el) {
            return (el.textContent || '').trim().replace(/\s+/g,' ').slice(0,120) || (el.classList.contains('button--options') ? 'Ещё' : 'Действие');
        }
        function isAvailable(el) { return !el.classList.contains('hide') && !el.hidden && el.style.display !== 'none'; }
        function sources() {
            var map = new Map();
            card.querySelectorAll('.buttons--container > .full-start__button').forEach(function(el){
                if (isAvailable(el)) { var k = key(el,true); if (!map.has(k)) map.set(k,el); }
            });
            return map;
        }
        function direct() { return Array.from(bar.children).filter(function(el){return el.classList.contains('full-start__button') && !el.hasAttribute('data-offline-source');}); }
        function entries() {
            var seen = new Set();
            return direct().filter(isAvailable).map(function(el){return {key:key(el,false),el:el};}).filter(function(x){if(seen.has(x.key))return false;seen.add(x.key);return true;});
        }
        function persist() { try { localStorage.setItem(storageKey,JSON.stringify(pref)); } catch (e) {} }
        function menu(el) {
            if (opened || !card.isConnected) return;
            var current = el.getAttribute('data-offline-source') || key(el,false);
            var choices = entries(), seen = new Set(choices.map(function(x){return x.key;}));
            sources().forEach(function(node,k){ if(!seen.has(k)) choices.push({key:k,el:node}); });
            var escape = function(s){return s.replace(/[&<>"'${}]/g,function(c){return '&#'+c.charCodeAt(0)+';';});};
            var items = choices.filter(function(x){return x.key!==current;}).map(function(x){return {title:escape(label(x.el)),actionKey:x.key};});
            if(el.classList.contains('button--priority')) items.push({title:'Убрать приоритет источника',nativeReset:true});
            items.push({title:'Сбросить расположение',reset:true});
            opened = true;
            function close(){opened=false;app.Controller.toggle('content');}
            try { app.Select.show({title:'Назначение кнопки',items:items,onBack:close,onSelect:function(item){
                if(item.nativeReset){$(el).trigger('hover:long');pref=[];}
                else if (item.reset) pref=[];
                else {
                    var keys = Array.from(bar.children).filter(function(n){return n.classList.contains('full-start__button')&&isAvailable(n);}).map(function(n){return n.getAttribute('data-offline-source')||key(n,false);});
                    keys=keys.filter(function(k,i){return keys.indexOf(k)===i;});
                    var a=keys.indexOf(current), b=keys.indexOf(item.actionKey);
                    if(a>=0){if(b>=0)keys[b]=current;else keys.push(current);keys[a]=item.actionKey;pref=keys.slice(0,40);}
                }
                persist(); refresh(); close();
            }}); } catch(e) { opened=false; }
        }
        function bind(el) {
            if(bound.has(el))return;
            bound.add(el);
            // The native controller sends a non-bubbling DOM event for touch and D-pad.
            // Capture only long-press; the ordinary action and its existing handlers stay intact.
            var held=false;
            el.addEventListener('pointerdown',function(){held=false;},true);
            el.addEventListener('touchstart',function(){held=false;},true);
            el.addEventListener('click',function(e){if(held){held=false;e.preventDefault();e.stopImmediatePropagation();}},true);
            el.addEventListener('hover:long',function(e){held=true;e.stopImmediatePropagation();menu(el);},true);
        }
        function refresh() {
            var available = sources(), wanted = new Set(pref.filter(function(k){return k.indexOf('source:')===0;}));
            Array.from(bar.querySelectorAll('[data-offline-source]')).forEach(function(el){
                var k=el.getAttribute('data-offline-source');if(!wanted.has(k)||!available.has(k))el.remove(); else {var caption=el.querySelector('span');if(caption&&caption.textContent!==label(available.get(k)))caption.textContent=label(available.get(k));}
            });
            direct().forEach(function(el){
                if(!originalOrder.has(el))originalOrder.set(el,next++);
                if(el.classList.contains('button--options')&&!el.querySelector('span')){
                    var caption=document.createElement('span');caption.textContent='Ещё';el.appendChild(caption);
                }
                bind(el);
            });
            wanted.forEach(function(k){
                if(!available.has(k)||Array.from(bar.children).some(function(n){return n.getAttribute('data-offline-source')===k;}))return;
                var el=document.createElement('div');el.className='full-start__button selector offline-source-action';el.setAttribute('data-offline-source',k);
                var svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),use=document.createElementNS('http://www.w3.org/2000/svg','use');use.setAttributeNS('http://www.w3.org/1999/xlink','xlink:href','#sprite-play');svg.appendChild(use);el.appendChild(svg);
                var span=document.createElement('span');span.textContent=label(available.get(k));el.appendChild(span);
                $(el).on('hover:enter',function(){var src=sources().get(k);if(src)$(src).trigger('hover:enter');});
                bind(el);bar.appendChild(el);
            });
            var nodes=Array.from(bar.children).filter(function(el){return el.classList.contains('full-start__button');});
            var sorted=nodes.slice().sort(function(a,b){
                function rank(el){var k=el.getAttribute('data-offline-source')||key(el,false), i=pref.indexOf(k);if(i>=0)return i; if(el.classList.contains('button--priority'))return 100;return 101+(originalOrder.get(el)||0);}
                return rank(a)-rank(b);
            });
            if(pref.length && !sorted.some(function(el){return isAvailable(el)&&(el.getAttribute('data-offline-source')||key(el,false))===pref[0];})){
                var fallback=sorted.find(function(el){return isAvailable(el)&&el.classList.contains('button--priority');})||sorted.find(function(el){return isAvailable(el)&&el.classList.contains('button--play');});
                if(fallback){sorted.splice(sorted.indexOf(fallback),1);sorted.unshift(fallback);}
            }
            if(sorted.some(function(el,i){return el!==nodes[i];}))sorted.forEach(function(el){bar.appendChild(el);});
            var visible=sorted.filter(isAvailable), main=visible[0];
            sorted.forEach(function(el){var primary=el===main;if(el.classList.contains('offline-action-main')!==primary)el.classList.toggle('offline-action-main',primary);if(!el.getAttribute('aria-label'))el.setAttribute('aria-label',label(el));});
            var count=Math.max(0,visible.length-1);bar.dataset.offlineColumns=String(count<=2?Math.max(1,count):count===4?4:3);
            bar.classList.add('offline-custom-actions');
        }
        function schedule(){if(pending)return;pending=true;requestAnimationFrame(function(){pending=false;refresh();});}
        var observer=new MutationObserver(function(changes){if(changes.some(function(m){return m.type==='childList' && (m.target===bar||m.target.classList&&m.target.classList.contains('buttons--container')) || m.type==='attributes'&&m.target.classList.contains('full-start__button')&&((m.oldValue||'').split(/\s+/).includes('hide')!==m.target.classList.contains('hide')||m.attributeName==='hidden');}))schedule();});
        observer.observe(card,{childList:true,subtree:true,attributes:true,attributeFilter:['class','hidden'],attributeOldValue:true});
        refresh();schedule();
    }

    function install() {
        var app = window.Lampa;
        if (!app || !app.Listener || window.offlineHeroInstalled) return;
        window.offlineHeroInstalled = true;
        app.Listener.follow('full', function (event) {
            if (!event || event.type !== 'complite' || !event.body || !event.body[0]) return;
            var root = event.body[0], card = root.querySelector('.full-start-new');
            if (!card || card.classList.contains('plymo-atv-card') || card.classList.contains('offline-hero')) return;
            var data = event.data || {}, movie = data.movie || {};
            var content = card.querySelector('.full-start-new__right');
            var title = card.querySelector('.full-start-new__title');
            if (!content || !title) return;
            card.classList.add('offline-hero');
            // Make the primary action visible before the supporting metadata on phones.
            var actions = content.querySelector('.full-start-new__buttons');
            var rates = content.querySelector('.full-start-new__rate-line');
            if (actions && rates && document.body.classList.contains('true--mobile')) content.insertBefore(actions,rates);
            configureActions(app,card);
            var iconPaths = {
                'button--book': 'M6.5 3.5h11a1.5 1.5 0 0 1 1.5 1.5v15l-7-4.6L5 20V5a1.5 1.5 0 0 1 1.5-1.5Z',
                'button--subscribe': 'M18 9a6 6 0 0 0-12 0c0 4.5-1.3 5.8-2.5 7.5h17C19.3 14.8 18 13.5 18 9ZM9.6 20a2.8 2.8 0 0 0 4.8 0'
            };
            Object.keys(iconPaths).forEach(function (name) {
                var icon = card.querySelector('.' + name + ' > svg');
                if (!icon || icon.querySelector('use')) return;
                var ns = 'http://www.w3.org/2000/svg', path = document.createElementNS(ns,'path');
                path.setAttribute('d',iconPaths[name]);
                path.setAttribute('fill','none'); path.setAttribute('stroke','currentColor');
                path.setAttribute('stroke-width','1.75'); path.setAttribute('stroke-linecap','round');
                path.setAttribute('stroke-linejoin','round');
                icon.setAttribute('viewBox','0 0 24 24'); icon.replaceChildren(path);
            });
            // Never alter the stock artwork policy for adult or filtered content.
            var background = root.querySelector('.full-start__background');
            if (background && !movie.adult) {
                var markReady = function () {
                    if (background.naturalWidth > 0 && !/\/img_broken\.svg(?:[?#]|$)/.test(background.src)) {
                        root.classList.add('offline-hero-art');
                        card.classList.add('offline-hero-wide');
                    }
                };
                if (background.complete) markReady();
                else background.addEventListener('load', markReady, {once:true});
            }
            if (movie.adult) return;
            var cast = data.persons && data.persons.cast;
            if (Array.isArray(cast)) {
                var names = [];
                cast.some(function (person) {
                    var name = person && (person.name || person.original_name);
                    if (typeof name === 'string' && name.trim() && names.indexOf(name) < 0) names.push(name.slice(0,100));
                    return names.length === 3;
                });
                if (names.length) {
                    var line = document.createElement('div');
                    line.className = 'offline-hero-cast';
                    line.textContent = names.join(' · ');
                    content.appendChild(line);
                }
            }
            // The full TMDB response already contains logos; no metadata request.
            // Keep the text title visible until an image is successfully decoded.
            if (movie.source !== 'tmdb' || !movie.images || !Array.isArray(movie.images.logos) || !app.Api || typeof app.Api.img !== 'function') return;
            if (app.Storage && app.Storage.field && app.Storage.field('light_version')) return;
            if (title.childElementCount || !title.textContent.trim()) return;
            var language = String((app.Storage && app.Storage.field && app.Storage.field('tmdb_lang')) || 'ru').split(/[-_]/)[0];
            var logo = movie.images.logos.filter(function (entry) {
                return entry && typeof entry.file_path === 'string' && /^\/[A-Za-z0-9_-]+\.(png|svg)$/i.test(entry.file_path) && entry.iso_639_1 === language;
            }).sort(function (a,b) { return (Number(b.vote_count)||0) - (Number(a.vote_count)||0); })[0];
            if (!logo) return;
            var src;
            try { src = new URL(app.Api.img(logo.file_path.replace(/\.svg$/i,'.png'),'w500'), location.href); } catch (error) { return; }
            if (src.protocol !== 'https:' && src.protocol !== 'http:') return;
            var text = title.textContent;
            var image = document.createElement('img');
            image.className = 'offline-hero-logo';
            image.alt = '';
            image.setAttribute('aria-hidden', 'true');
            image.decoding = 'async';
            image.addEventListener('load', function () {
                if (!image.naturalWidth || !title.isConnected || title.textContent !== text || title.childElementCount) return;
                var label = document.createElement('span');
                label.className = 'offline-hero-title-text';
                label.textContent = text;
                title.replaceChildren(label, image);
                title.classList.add('offline-hero-title-art');
            }, {once:true});
            image.src = src.href;
        });
    }
    // Loaded after the local app bundle, whose global API is initialized synchronously.
    install();
})();
