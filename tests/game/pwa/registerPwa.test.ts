/**
 * Tests for the service-worker update protocol in `registerPwa`.
 *
 * They pin the message type strings, check that the shipped `public/sw.js` handles each
 * one, and pin the order of calls `activate_waiting_update` makes against a stubbed
 * `navigator.serviceWorker`.
 */
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ART_MANIFEST_NAME } from "@/src/config/art";
import {
  activate_waiting_update,
  registerPwa,
  SW_MESSAGE,
  WARM_CACHE_TIMEOUT_MS,
} from "@/src/game/pwa/registerPwa";

// The worker is registered only in production builds.
vi.mock("@/src/config/env", async (load_original) => ({
  ...(await load_original<typeof import("@/src/config/env")>()),
  IS_PRODUCTION_BUILD: true,
}));

const SERVICE_WORKER_SOURCE = readFileSync(
  new URL("../../../public/sw.js", import.meta.url),
  "utf8",
);

/** Stub `navigator.serviceWorker` with a registration, recording each call in order. */
function stub_service_worker(registration: { waiting?: { postMessage(message: unknown): void } }) {
  const calls: unknown[][] = [];
  const listeners: Array<() => void> = [];
  vi.stubGlobal("navigator", {
    serviceWorker: {
      getRegistration: async () => {
        calls.push(["getRegistration"]);
        return registration;
      },
      addEventListener: (type: string, listener: () => void, options: unknown) => {
        calls.push(["addEventListener", type, options]);
        listeners.push(listener);
      },
    },
  });
  return { calls, listeners };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("service-worker messages", () => {
  it("pins the message type strings and the warm-cache timeout", () => {
    expect([SW_MESSAGE, WARM_CACHE_TIMEOUT_MS]).toEqual([
      { WARM_CACHE: "WARM_CACHE", WARM_ART: "WARM_ART", ACTIVATE_UPDATE: "ACTIVATE_UPDATE" },
      20_000,
    ]);
  });

  it.each(Object.values(SW_MESSAGE))("is handled by public/sw.js: %s", (type) => {
    expect(SERVICE_WORKER_SOURCE).toContain(`event.data?.type === "${type}"`);
  });
});

describe("registerPwa", () => {
  const ORIGIN = "https://game.test";

  /** Stub a browser with an active worker that answers every warming request with success. */
  function stub_browser(resources: readonly string[]) {
    const posted: { type: string; urls?: string[]; url?: string }[] = [];
    const active = {
      postMessage(message: { type: string }, ports: MessagePort[] = []) {
        posted.push(message);
        ports[0]?.postMessage({ ok: true, failed: 0 });
        ports[0]?.close();
      },
    };
    const registration = { active, addEventListener: () => undefined };
    const serviceWorker = { register: async () => registration, ready: registration };
    vi.stubGlobal("navigator", { onLine: true, serviceWorker });
    vi.stubGlobal("location", { origin: ORIGIN });
    vi.stubGlobal("window", {
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      setTimeout,
      clearTimeout,
    });
    vi.spyOn(performance, "getEntriesByType").mockReturnValue(
      resources.map((name) => ({ name }) as PerformanceEntry),
    );
    return posted;
  }

  it("reports offline play without waiting for the art, which it warms separately", async () => {
    const posted = stub_browser([
      `${ORIGIN}/_next/app.js`,
      `${ORIGIN}/art/pages/hall-0.11111111.webp`,
      `${ORIGIN}/art/welcome.webp`,
      `${ORIGIN}/icons/badge.11111111.webp`,
      "https://elsewhere.test/font.woff2",
    ]);
    const handlers = {
      onOfflineReady: vi.fn(),
      onUpdateReady: vi.fn(),
      onConnectivityChange: vi.fn(),
      onOfflineError: vi.fn(),
    };
    registerPwa(handlers)();
    await vi.waitFor(() => expect(posted).toHaveLength(2));
    expect(posted).toEqual([
      {
        type: "WARM_CACHE",
        urls: [
          `${ORIGIN}/`,
          `${ORIGIN}/_next/app.js`,
          `${ORIGIN}/art/welcome.webp`,
          `${ORIGIN}/icons/badge.11111111.webp`,
        ],
      },
      { type: "WARM_ART", url: `${ORIGIN}/art/${ART_MANIFEST_NAME}` },
    ]);
    expect(handlers.onOfflineReady).toHaveBeenCalledTimes(1);
    expect(handlers.onOfflineError).not.toHaveBeenCalled();
  });
});

describe("activate_waiting_update", () => {
  it("reloads at once when no worker is waiting", async () => {
    const { calls } = stub_service_worker({});
    const reload = vi.fn();
    await activate_waiting_update(reload);
    expect([calls, reload.mock.calls.length]).toEqual([[["getRegistration"]], 1]);
  });

  it("reloads at once when the browser has no service worker support", async () => {
    vi.stubGlobal("navigator", {});
    const reload = vi.fn();
    await activate_waiting_update(reload);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("listens for the controller change, then asks the waiting worker to activate", async () => {
    const posted: unknown[] = [];
    const { calls } = stub_service_worker({
      waiting: { postMessage: (message) => posted.push(message) },
    });
    const reload = vi.fn();
    await activate_waiting_update(reload);
    expect([calls, posted, reload.mock.calls.length]).toEqual([
      [["getRegistration"], ["addEventListener", "controllerchange", { once: true }]],
      [{ type: "ACTIVATE_UPDATE" }],
      0,
    ]);
  });

  it("reloads once the new worker takes control", async () => {
    const { listeners } = stub_service_worker({ waiting: { postMessage: () => undefined } });
    const reload = vi.fn();
    await activate_waiting_update(reload);
    listeners[0]!();
    expect(reload).toHaveBeenCalledTimes(1);
  });
});
