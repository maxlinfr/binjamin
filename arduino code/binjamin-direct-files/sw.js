// Retire the old offline service worker; camera endpoints must never be cached.
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const key of await caches.keys())if(key.startsWith('binjamin-'))await caches.delete(key);
  await self.clients.claim();
  await self.registration.unregister();
})()));
