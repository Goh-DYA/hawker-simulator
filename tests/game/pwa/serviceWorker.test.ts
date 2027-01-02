/**
 * Tests for `public/sw.js`, run as shipped in a sandbox with a stand-in network and cache storage.
 *
 * They follow a player through an update: the art is downloaded in full in the background, outlives
 * the build that fetched it, and is thrown away only once newer art has replaced all of it.
 */
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it } from "vitest";

import { expect_console_warning } from "@/tests/console";

const SOURCE = readFileSync(new URL("../../../public/sw.js", import.meta.url), "utf8");
const ORIGIN = "https://game.test";
const SHELL = ["/", "/offline.html", "/manifest.webmanifest", "/icons/icon.svg"];

type Handler = (event: Record<string, unknown>) => void;
type Target = string | { readonly url: string };

const url_of = (target: Target) =>
  new URL(typeof target === "string" ? target : target.url, ORIGIN).href;

/** A browser profile: its cache storage, and the files the server has now. */
function create_browser() {
  const storage = new Map<string, Map<string, Response>>();
  const files = new Map<string, string>(SHELL.map((path) => [path, path]));
  const requests: string[] = [];
  /** How many files the browser has room for. */
  let room = Infinity;

  async function fetch_file(target: Target): Promise<Response> {
    const { pathname } = new URL(url_of(target));
    requests.push(pathname);
    const body = files.get(pathname);
    if (body === undefined) return new Response("", { status: 404 });
    const type = pathname === "/" ? "text/html" : "text/plain";
    return new Response(body, { headers: { "content-type": type } });
  }

  async function open(name: string) {
    const entries = storage.get(name) ?? new Map<string, Response>();
    storage.set(name, entries);
    const put = async (target: Target, response: Response) => {
      const kept = [...storage.values()].reduce((count, cache) => count + cache.size, 0);
      if (kept >= room) throw new DOMException("No room is left", "QuotaExceededError");
      entries.set(url_of(target), response);
    };
    const add = async (target: Target) => {
      const response = await fetch_file(target);
      if (!response.ok) throw new TypeError(`${url_of(target)} answered ${response.status}`);
      await put(target, response);
    };
    return {
      add,
      put,
      addAll: async (targets: Target[]) => void (await Promise.all(targets.map(add))),
      match: async (target: Target) => entries.get(url_of(target))?.clone(),
      keys: async () => [...entries.keys()].map((url) => ({ url })),
      delete: async (target: Target) => entries.delete(url_of(target)),
    };
  }

  /** Starts the worker of a build. */
  function start_worker(build: string) {
    const handlers = new Map<string, Handler>();
    runInNewContext(SOURCE.replace(/const BUILD_ID = "[^"]+"/, `const BUILD_ID = "${build}"`), {
      self: {
        location: { origin: ORIGIN },
        clients: { claim: async () => undefined },
        skipWaiting: () => undefined,
        addEventListener: (type: string, handler: Handler) => handlers.set(type, handler),
      },
      caches: {
        open,
        keys: async () => [...storage.keys()],
        delete: async (name: string) => storage.delete(name),
      },
      fetch: fetch_file,
      console,
      URL,
    });
    const dispatch = async (type: string, event: Record<string, unknown> = {}) => {
      let result: unknown;
      const keep = (promise: unknown) => {
        result = promise;
      };
      handlers.get(type)?.({ ...event, waitUntil: keep, respondWith: keep });
      return await result;
    };
    return {
      activate: async () => {
        await dispatch("install");
        await dispatch("activate");
      },
      get: async (path: string) =>
        (await dispatch("fetch", {
          request: { method: "GET", mode: "cors", url: ORIGIN + path },
        })) as Response,
      warm_art: (url: string) => dispatch("message", { data: { type: "WARM_ART", url } }),
    };
  }

  /** Puts a release of the art on the server in place of the last one. */
  function publish_art(hash: string): string {
    for (const path of files.keys()) if (path.startsWith("/art/")) files.delete(path);
    const manifest = {
      groups: {
        hall: { pages: [`hall-0.${hash}.webp`] },
        over: { pages: ["over-0.aaaaaaaa.webp"] },
      },
      ground: { grass: `ground-grass.${hash}.webp` },
      thumbs: { stool: `stool.${hash}.webp` },
    };
    const path = `/art/atlas.${hash}.json`;
    files.set(path, JSON.stringify(manifest));
    for (const name of [`hall-0.${hash}`, "over-0.aaaaaaaa", `ground-grass.${hash}`]) {
      files.set(`/art/pages/${name}.webp`, name);
    }
    files.set(`/art/thumb/stool.${hash}.webp`, "stool");
    return path;
  }

  return {
    files,
    requests,
    start_worker,
    publish_art,
    limit_room: (files_kept: number) => {
      room = files_kept;
    },
    list_art: () =>
      [...(storage.get("hawker-simulator-art")?.keys() ?? [])]
        .map((url) => new URL(url).pathname)
        .sort(),
  };
}

const list_release = (hash: string) =>
  [
    `/art/atlas.${hash}.json`,
    `/art/pages/ground-grass.${hash}.webp`,
    `/art/pages/hall-0.${hash}.webp`,
    "/art/pages/over-0.aaaaaaaa.webp",
    `/art/thumb/stool.${hash}.webp`,
  ].sort();

describe("the service worker's art cache", () => {
  it("keeps every page and thumbnail the manifest lists, for play without a network", async () => {
    const browser = create_browser();
    const worker = browser.start_worker("hawker-simulator-1");
    await worker.activate();
    await worker.warm_art(ORIGIN + browser.publish_art("11111111"));
    expect(browser.list_art()).toEqual(list_release("11111111"));

    browser.files.clear();
    expect(await (await worker.get("/art/thumb/stool.11111111.webp")).text()).toBe("stool");
  });

  it("outlives an update and fetches only the files that changed", async () => {
    const browser = create_browser();
    const first = browser.start_worker("hawker-simulator-1");
    await first.activate();
    await first.warm_art(ORIGIN + browser.publish_art("11111111"));

    const second = browser.start_worker("hawker-simulator-2");
    await second.activate();
    expect(browser.list_art()).toEqual(list_release("11111111"));

    const manifest = browser.publish_art("22222222");
    browser.requests.length = 0;
    await second.warm_art(ORIGIN + manifest);
    expect(browser.list_art()).toEqual(list_release("22222222"));
    expect(browser.requests).not.toContain("/art/pages/over-0.aaaaaaaa.webp");
  });

  it("keeps the older art until all of the newer art is here", async () => {
    expect_console_warning(/\[sw\] 1 art files could not be kept/);
    const browser = create_browser();
    const worker = browser.start_worker("hawker-simulator-1");
    await worker.activate();
    await worker.warm_art(ORIGIN + browser.publish_art("11111111"));
    const manifest = browser.publish_art("22222222");
    browser.files.delete("/art/pages/hall-0.22222222.webp");
    await worker.warm_art(ORIGIN + manifest);
    expect(browser.list_art()).toContain("/art/pages/hall-0.11111111.webp");
    expect(browser.list_art()).not.toContain("/art/pages/hall-0.22222222.webp");
  });

  it("drops the older art first when there is no room for both", async () => {
    const browser = create_browser();
    const worker = browser.start_worker("hawker-simulator-1");
    await worker.activate();
    await worker.warm_art(ORIGIN + browser.publish_art("11111111"));
    browser.limit_room(SHELL.length + list_release("11111111").length);
    await worker.warm_art(ORIGIN + browser.publish_art("22222222"));
    expect(browser.list_art()).toEqual(list_release("22222222"));
  });

  it("stops downloading art once the storage is full", async () => {
    expect_console_warning(/\[sw\] 5 art files could not be kept/);
    const browser = create_browser();
    const worker = browser.start_worker("hawker-simulator-1");
    await worker.activate();
    browser.limit_room(SHELL.length);
    const manifest = browser.publish_art("11111111");
    browser.requests.length = 0;
    await worker.warm_art(ORIGIN + manifest);
    // The manifest is read once, then the first few downloads find that there is no room.
    expect(browser.requests).toHaveLength(5);
    expect(browser.list_art()).toEqual([]);
  });

  it("still shows a picture the browser has no room to keep", async () => {
    expect_console_warning(/\[sw\] an art file could not be kept/);
    const browser = create_browser();
    const worker = browser.start_worker("hawker-simulator-1");
    await worker.activate();
    browser.publish_art("11111111");
    browser.limit_room(SHELL.length);
    expect((await worker.get("/art/thumb/stool.11111111.webp")).ok).toBe(true);
  });

  it("reports a manifest it cannot fetch and ignores addresses that are not art", async () => {
    expect_console_warning(/\[sw\] the art could not be kept/);
    const browser = create_browser();
    const worker = browser.start_worker("hawker-simulator-1");
    await worker.activate();
    await worker.warm_art(`${ORIGIN}/art/atlas.99999999.json`);
    browser.requests.length = 0;
    await worker.warm_art("https://elsewhere.test/art/atlas.11111111.json");
    await worker.warm_art(`${ORIGIN}/index.html`);
    expect(browser.requests).toEqual([]);
  });
});
