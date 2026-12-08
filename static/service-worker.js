
const CACHE_NAME = "playnova-v1";

const APP_SHELL = [
    "/",
    "/manifest.json"
];

// Install: cache essential app resources
self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then((cache) => cache.addAll(APP_SHELL))
            .then(() => self.skipWaiting())
    );
});

// Activate: remove old cache versions
self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((keys) =>
            Promise.all(
                keys
                    .filter((key) => key !== CACHE_NAME)
                    .map((key) => caches.delete(key))
            )
        ).then(() => self.clients.claim())
    );
});

// Fetch: network-first for pages, cache-first for static files
self.addEventListener("fetch", (event) => {
    const request = event.request;

    if (request.method !== "GET") return;

    const url = new URL(request.url);

    // Never cache external games or third-party resources
    if (url.origin !== self.location.origin) return;

    // API requests should always use the network
    if (url.pathname.startsWith("/api/")) return;

    if (request.mode === "navigate") {
        event.respondWith(
            fetch(request)
                .then((response) => {
                    if (response.ok) {
                        const copy = response.clone();
                        caches.open(CACHE_NAME).then((cache) => {
                            cache.put("/", copy);
                        });
                    }
                    return response;
                })
                .catch(async () => {
                    return await caches.match("/")
                        || new Response(
                            "You are offline. Please reconnect to play games.",
                            {
                                headers: {
                                    "Content-Type": "text/plain"
                                }
                            }
                        );
                })
        );
        return;
    }

    event.respondWith(
        caches.match(request).then((cached) => {
            if (cached) return cached;

            return fetch(request).then((response) => {
                if (response.ok) {
                    const copy = response.clone();
                    caches.open(CACHE_NAME).then((cache) => {
                        cache.put(request, copy);
                    });
                }
                return response;
            });
        })
    );
});
