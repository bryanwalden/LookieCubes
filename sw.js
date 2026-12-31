/* Lookie Cubes Service Worker — offline app shell + cache-first audio with Range support */
const CACHE_VERSION = "lookie-cubes-v1";
const SHELL_CACHE = `${CACHE_VERSION}-shell`;
const AUDIO_CACHE = `${CACHE_VERSION}-audio`;

const SHELL_ASSETS = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-512-maskable.png",
  "./icons/apple-touch-icon.png",
];

// Pre-warm core action, shape, and first 10 number clips during install.
const CORE_AUDIO_ASSETS = [
  "./audio/mode_1.mp3",
  "./audio/zone_fused.mp3",
  "./audio/smash.mp3",
  "./audio/chop.mp3",
  "./audio/and.mp3",
  "./audio/equal_yes.mp3",
  "./audio/left_more.mp3",
  "./audio/right_more.mp3",
  "./audio/party_10.mp3",
  "./audio/party_100.mp3",
  "./audio/peel.mp3",
  "./audio/shape_3.mp3",
  "./audio/shape_4.mp3",
  "./audio/shape_5.mp3",
  "./audio/shape_6.mp3",
  "./audio/shape_7.mp3",
  "./audio/shape_8.mp3",
  "./audio/shape_9.mp3",
  "./audio/shape_10.mp3",
  "./audio/num_1.mp3",
  "./audio/num_2.mp3",
  "./audio/num_3.mp3",
  "./audio/num_4.mp3",
  "./audio/num_5.mp3",
  "./audio/num_6.mp3",
  "./audio/num_7.mp3",
  "./audio/num_8.mp3",
  "./audio/num_9.mp3",
  "./audio/num_10.mp3",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const shellCache = await caches.open(SHELL_CACHE);
      await shellCache.addAll(SHELL_ASSETS);

      const audioCache = await caches.open(AUDIO_CACHE);
      await Promise.allSettled(
        CORE_AUDIO_ASSETS.map(async (url) => {
          const existing = await audioCache.match(url);
          if (existing) return;
          const resp = await fetch(url);
          if (resp.ok && resp.status === 200) {
            await audioCache.put(url, resp.clone());
          }
        })
      );

      await self.skipWaiting();
    })()
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter((key) => !key.startsWith(`${CACHE_VERSION}-`))
          .map((key) => caches.delete(key))
      );
      await self.clients.claim();
    })()
  );
});

function buildRangeResponse(buffer, rangeHeader) {
  const total = buffer.byteLength;
  const match = /bytes=(\d*)-(\d*)/.exec(rangeHeader);
  if (!match) return null;

  let start = match[1] ? Number.parseInt(match[1], 10) : 0;
  let end = match[2] ? Number.parseInt(match[2], 10) : total - 1;

  if (!Number.isFinite(start) || start < 0) start = 0;
  if (!Number.isFinite(end) || end >= total) end = total - 1;
  if (start > end || start >= total) {
    return new Response(null, {
      status: 416,
      headers: {
        "Content-Range": `bytes */${total}`,
      },
    });
  }

  const chunk = buffer.slice(start, end + 1);
  return new Response(chunk, {
    status: 206,
    statusText: "Partial Content",
    headers: {
      "Content-Type": "audio/mpeg",
      "Content-Length": String(chunk.byteLength),
      "Content-Range": `bytes ${start}-${end}/${total}`,
      "Accept-Ranges": "bytes",
    },
  });
}

async function handleAudioRequest(request, url) {
  const cache = await caches.open(AUDIO_CACHE);
  const cacheKey = new Request(url.href, { method: "GET" });
  const rangeHeader = request.headers.get("range");

  let fullResponse = await cache.match(cacheKey);
  if (!fullResponse) {
    const networkResponse = await fetch(cacheKey);
    if (networkResponse.ok && networkResponse.status === 200) {
      await cache.put(cacheKey, networkResponse.clone());
      fullResponse = networkResponse;
    } else {
      return networkResponse;
    }
  }

  if (rangeHeader) {
    const buffer = await fullResponse.arrayBuffer();
    const ranged = buildRangeResponse(buffer, rangeHeader);
    if (ranged) return ranged;
  }

  return fullResponse;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Cache-first for local MP3 voice clips (with 206 Range slicing for iOS/Chromium <audio>)
  if (url.pathname.includes("/audio/") && url.pathname.endsWith(".mp3")) {
    event.respondWith(handleAudioRequest(request, url));
    return;
  }

  // Network-first for HTML navigations with offline shell fallback
  if (request.mode === "navigate") {
    event.respondWith(
      (async () => {
        const cache = await caches.open(SHELL_CACHE);
        try {
          const networkResponse = await fetch(request);
          if (networkResponse.ok && networkResponse.status === 200) {
            await cache.put("./index.html", networkResponse.clone());
          }
          return networkResponse;
        } catch {
          return (await cache.match("./index.html")) || (await cache.match("./")) || Response.error();
        }
      })()
    );
    return;
  }

  // Cache-first for static shell assets (manifest, icons, etc.)
  event.respondWith(
    (async () => {
      const cache = await caches.open(SHELL_CACHE);
      const cached = await cache.match(request);
      if (cached) return cached;

      const networkResponse = await fetch(request);
      if (networkResponse.ok && networkResponse.status === 200) {
        await cache.put(request, networkResponse.clone());
      }
      return networkResponse;
    })()
  );
});
