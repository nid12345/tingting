// 听听 PWA service worker：只缓存外壳，接口与音频永远走网络
const C='tingting-shell-v68';
const SHELL=['/','/manifest.webmanifest?v=2400','/favicon-2060.png','/tingting-192.png','/tingting-512.png','/tingting-touch-180.png'];
const SHELL_PATHS=SHELL.map(x=>new URL(x,self.location.origin).pathname);
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET'||u.pathname.startsWith('/api/'))return;
  e.respondWith(fetch(e.request).then(r=>{
    if(r.ok&&SHELL_PATHS.includes(u.pathname)){const cp=r.clone();caches.open(C).then(c=>c.put(u.pathname,cp))}
    return r;
  }).catch(()=>caches.match(u.pathname,{ignoreSearch:true})));
});
