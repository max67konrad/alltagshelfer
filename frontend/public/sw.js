/* Alltagshelfer PWA: only immutable assets are cached; NEVER cache /api or user data. */
const VERSION = 'alltagshelfer-assets-v0.17.1';
self.addEventListener('install', event => { event.waitUntil(self.skipWaiting()); });
self.addEventListener('activate', event => {
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(k=>k.startsWith('alltagshelfer-')&&k!==VERSION).map(k=>caches.delete(k)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const req=event.request;
  if(req.method!=='GET')return;
  const url=new URL(req.url);
  if(url.origin!==self.location.origin || url.pathname.startsWith('/api/') || url.pathname.startsWith('/auth/'))return;
  // HTML is always network-only, to avoid showing stale application versions.
  if(req.mode==='navigate')return;
  if(url.pathname.startsWith('/assets/') || url.pathname.startsWith('/icons/')){
    event.respondWith((async()=>{
      const cache=await caches.open(VERSION);
      const hit=await cache.match(req);
      if(hit)return hit;
      const response=await fetch(req);
      if(response.ok)await cache.put(req,response.clone());
      return response;
    })());
  }
});
self.addEventListener('push', event => {
  let data={title:'Alltagshelfer',body:'Du hast eine neue Erinnerung.',url:'/reminders'};
  try {if(event.data)data=Object.assign(data,event.data.json());} catch{}
  const target=typeof data.url==='string'&&data.url.startsWith('/')&&!data.url.startsWith('//')?data.url:'/';
  event.waitUntil(self.registration.showNotification(String(data.title).slice(0,120),{
    body:String(data.body).slice(0,500),icon:'/icons/alltagshelfer-ah-192.png',badge:'/icons/alltagshelfer-ah-192.png',tag:'ah-'+String(data.title).slice(0,80),data:{url:target}
  }));
});
self.addEventListener('notificationclick', event => {
  event.notification.close();
  const destination=new URL(event.notification.data?.url||'/',self.location.origin).href;
  event.waitUntil((async()=>{
    const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true});
    for(const window of windows){if(new URL(window.url).origin===self.location.origin){await window.focus();await window.navigate(destination);return;}}
    await self.clients.openWindow(destination);
  })());
});
