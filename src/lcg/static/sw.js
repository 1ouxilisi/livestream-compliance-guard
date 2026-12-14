/* 直播合规体检 · 离线壳
   页面走网络优先（保证改版即时生效），静态资源走缓存优先；断网时回落到上次打开的首页。 */
const CACHE = "lcg-shell-v7";
const SHELL = [
  "/app", "/audit", "/demo", "/pricing",
  "/manifest.webmanifest",
  "/static/favicon.svg", "/static/icon-192.png", "/static/icon-512.png",
  "/static/contact_qr.png", "/static/wechat_qr.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => Promise.allSettled(SHELL.map((url) => cache.add(url))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // 接口不缓存
  if (url.pathname.startsWith("/v1/") || url.pathname.startsWith("/demo/analyze") || url.pathname === "/mcp") return;

  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match(req).then((hit) => hit || caches.match("/app")))
    );
    return;
  }

  if (url.pathname.startsWith("/static/") || url.pathname === "/manifest.webmanifest") {
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
        return res;
      }))
    );
  }
});
