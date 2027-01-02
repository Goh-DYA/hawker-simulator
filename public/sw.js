const BUILD_ID = "hawker-simulator-1.0.0-057741b3a3ec";
const CACHE_PREFIX = "hawker-simulator-";
const SHELL_CACHE = `${BUILD_ID}-shell`;
const RUNTIME_CACHE = `${BUILD_ID}-runtime`;
/** Rendered art. Its file names carry a hash of their content, so it is kept from build to build. */
const ART_CACHE = `${CACHE_PREFIX}art`;
const ART_FOLDER = "/art/";
/** Art files fetched at a time, which leaves the connection free for the game itself. */
const ART_DOWNLOADS = 4;
const CORE = ["/", "/offline.html", "/manifest.webmanifest", "/icons/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL_CACHE).then((cache) => cache.addAll(CORE)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter(
              (key) =>
                key.startsWith(CACHE_PREFIX) && !key.startsWith(BUILD_ID) && key !== ART_CACHE,
            )
            .map((key) => caches.delete(key)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

/** Tells whether a file is art whose name changes with its content. */
function is_hashed_art(url) {
  return (
    url.origin === self.location.origin &&
    url.pathname.startsWith(ART_FOLDER) &&
    /\.[0-9a-f]{8}\.(webp|json)$/.test(url.pathname)
  );
}

/** Answers with a kept art file, or from the network while keeping a copy if there is room. */
async function read_art(request) {
  const cache = await caches.open(ART_CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok) {
    await cache.put(request, response.clone()).catch((error) => {
      console.warn("[sw] an art file could not be kept", error);
    });
  }
  return response;
}

/**
 * Keeps the art files that are not kept yet, a few at a time.
 *
 * It stops when the storage is full, because every further download would be thrown away.
 * @returns How many files are still missing, and whether that is for want of room.
 */
async function keep_art(cache, urls) {
  const waiting = [...urls];
  let missing = 0;
  let is_full = false;
  const download = async () => {
    for (let url = waiting.shift(); url; url = waiting.shift()) {
      try {
        if (!(await cache.match(url))) await cache.add(url);
      } catch (error) {
        missing += 1;
        if (error?.name === "QuotaExceededError") {
          is_full = true;
          missing += waiting.splice(0).length;
        }
      }
    }
  };
  await Promise.all(Array.from({ length: ART_DOWNLOADS }, download));
  return { missing, is_full };
}

/** Drops the kept art that is not in a list, and tells how many files that was. */
async function drop_other_art(cache, urls) {
  const wanted = new Set(urls);
  const others = (await cache.keys()).filter((request) => !wanted.has(request.url));
  await Promise.all(others.map((request) => cache.delete(request)));
  return others.length;
}

/**
 * Keeps everything an art manifest lists, then drops the art of earlier releases.
 *
 * The older art goes first only when there is no room for both. A file that fails is left for the
 * next visit, and until all of the new art is here the older art stays.
 */
async function warm_art(manifest_url) {
  const cache = await caches.open(ART_CACHE);
  const response = (await cache.match(manifest_url)) ?? (await fetch(manifest_url));
  if (!response.ok) throw new Error(`The art manifest answered ${response.status}`);
  const manifest = await response.json();
  const pages = Object.values(manifest.groups).flatMap((group) => group.pages);
  const folder = new URL(ART_FOLDER, self.location.origin).href;
  const wanted = [
    manifest_url,
    ...[...pages, ...Object.values(manifest.ground)].map((name) => `${folder}pages/${name}`),
    ...Object.values(manifest.thumbs).map((name) => `${folder}thumb/${name}`),
  ];
  let { missing, is_full } = await keep_art(cache, wanted);
  if (is_full && (await drop_other_art(cache, wanted)) > 0) {
    ({ missing } = await keep_art(cache, wanted));
  }
  if (missing > 0) {
    console.warn(`[sw] ${missing} art files could not be kept for offline play`);
    return;
  }
  await drop_other_art(cache, wanted);
}

self.addEventListener("message", (event) => {
  if (event.data?.type === "ACTIVATE_UPDATE") {
    self.skipWaiting();
    return;
  }
  if (event.data?.type === "WARM_ART" && typeof event.data.url === "string") {
    const url = new URL(event.data.url, self.location.origin);
    if (!is_hashed_art(url)) return;
    event.waitUntil(
      warm_art(url.href).catch((error) => {
        console.warn("[sw] the art could not be kept for offline play", error);
      }),
    );
    return;
  }
  if (event.data?.type === "WARM_CACHE" && Array.isArray(event.data.urls)) {
    const sameOriginUrls = event.data.urls.filter((value) => {
      try {
        return new URL(value, self.location.origin).origin === self.location.origin;
      } catch {
        return false;
      }
    });
    event.waitUntil(
      caches.open(RUNTIME_CACHE).then(async (cache) => {
        const results = await Promise.allSettled(
          sameOriginUrls.map(async (url) => {
            if (await cache.match(url)) return;
            await cache.add(url);
          }),
        );
        const failed = results.filter((result) => result.status === "rejected").length;
        event.ports[0]?.postMessage({ ok: failed === 0, failed, cached: results.length - failed });
      }),
    );
  }
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(
      (async () => {
        try {
          const response = await fetch(request);
          if (
            response.ok &&
            url.pathname === "/" &&
            response.headers.get("content-type")?.includes("text/html")
          ) {
            const cache = await caches.open(SHELL_CACHE);
            await cache.put("/", response.clone());
          }
          return response;
        } catch {
          const cache = await caches.open(SHELL_CACHE);
          return (await cache.match("/")) || (await cache.match("/offline.html"));
        }
      })(),
    );
    return;
  }

  if (is_hashed_art(url)) {
    event.respondWith(read_art(request));
    return;
  }

  event.respondWith(
    (async () => {
      const shell = await caches.open(SHELL_CACHE);
      const runtime = await caches.open(RUNTIME_CACHE);
      const cached = (await runtime.match(request)) || (await shell.match(request));
      if (cached) return cached;
      const response = await fetch(request);
      if (response.ok) await runtime.put(request, response.clone());
      return response;
    })(),
  );
});
