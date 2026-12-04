const cacheName = 'lampa-offline-plugin-scripts-v1'
const scope = new URL(self.registration.scope)

self.addEventListener('install', event=>event.waitUntil(self.skipWaiting()))
self.addEventListener('activate', event=>event.waitUntil(self.clients.claim()))

self.addEventListener('fetch', event=>{
    const request = event.request

    if(request.method !== 'GET' || request.destination !== 'script' || request.mode !== 'no-cors') return

    const url = new URL(request.url)
    const path = scope.pathname + '_offline_plugin/'

    if(url.origin !== scope.origin || url.search || !url.pathname.startsWith(path) ||
        !/^[a-f0-9]{64}\.js$/.test(url.pathname.slice(path.length))) return

    event.respondWith(caches.open(cacheName).then(cache=>cache.match(request.url)).then(
        result=>result || new Response(null, {status: 404})
    ))
})
