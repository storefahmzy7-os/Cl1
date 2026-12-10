/**
 * firebase-messaging-sw.js - the app's push service worker (Phase 47).
 *
 * This is PLAIN classic JS, never bundled: Vite copies `public/` verbatim to
 * the `dist-web` root, so this file ships byte-for-byte. It loads no SDK and
 * registers no `fetch` listener; the file name and the scope
 * (`/firebase-cloud-messaging-push-scope`) are kept so an existing
 * registration and its push subscription stay valid, and the page keeps
 * minting the device token itself (`getToken` with this worker's
 * registration).
 *
 * ── THE WORKER OWNS DISPLAY ──
 *
 * The backend sends DATA-ONLY pushes (`data.{title, body, icon, tag, renotify,
 * link, push_type}`, no notification part), so nothing in the browser displays
 * them on its own: the `push` handler below turns each one into exactly one
 * `showNotification`. During the cutover it also reads the legacy shape
 * (`notification.{title, body, icon, tag, renotify, badge}` plus
 * `fcmOptions.link`); the two shapes are never mixed in one payload.
 *
 * ── THE 12 SERVICE WORKER RULES, BY NAME ──
 *
 *  SW-DATA-ONLY                  data-only payloads are the contract; a legacy
 *                                payload is still shown exactly once.
 *  SW-NO-STOCK-SW                this file is the only push worker; no stock
 *                                SDK worker runs beside it.
 *  SW-WEBKIT-ALWAYS-SHOW         on WebKit every push calls showNotification
 *                                inside event.waitUntil.
 *  SW-NEVER-REJECT               the promise given to waitUntil never rejects;
 *                                any error falls back to a generic notice.
 *  SW-SKIP-CHROMIUM-FIREFOX-ONLY only a positive Chromium or Firefox UA may
 *                                skip display, and only with a visible window
 *                                (found with includeUncontrolled); the push is
 *                                then posted to that window instead.
 *  SW-WEBKIT-NEVER-SKIP          WebKit (every iOS and iPadOS browser, Safari)
 *                                never skips: three silent pushes revoke the
 *                                origin's subscriptions.
 *  SW-WEBKIT-DOUBLE-ALERT        a WebKit user with a visible tab gets the
 *                                live bell and an OS notification; expected.
 *  SW-WEBKIT-ONMESSAGE           nothing here relies on a foreground message
 *                                handler on WebKit.
 *  SW-NO-AGE-DROP                a push is never dropped for being old.
 *  SW-TAG-NOT-DEDUPE             `tag` is a display nicety only; it never drops
 *                                a push.
 *  SW-RECORD-PLATFORM            registration-side, filed as a follow-up todo.
 *  FG-DOT-ONLY                   a visible tab renders nothing from a push; the
 *                                page bridge only refreshes counts.
 *
 * ── THE NOTIFICATION PRESS HANDLES EVERY LINK ITSELF (Phase 44 D-31) ──
 *
 * The `notificationclick` listener resolves the link, posts
 * `{ type: "push-navigate", path }` to the best open tab (so
 * `PushNavigateBridge`, `src/app-web/push-navigate-bridge.tsx`, can drive
 * react-router), focuses that tab, or opens a new window. The link comes from
 * `notification.data.link` (set by this worker's own display), with a fallback
 * to the old worker's `data.FCM_MSG` shape for notifications that were
 * displayed before this worker took over and are still on screen.
 *
 * The WindowClient's own navigate capability is never used here: this worker's
 * scope controls NO app tab (every app page is served from `/`), so
 * `postMessage` is the only channel into an app tab.
 *
 * Besides `push-navigate`, the worker posts two more message types that
 * `PushNavigateBridge` validates by source pathname: `push-received` (a push
 * arrived while a tab was visible and display was skipped) and
 * `push-subscription-changed` (the browser replaced the push subscription).
 */

/*
 * Bump this string on a worker change that has no other byte change: a byte
 * difference in the script is what makes the browser install a new worker.
 */
var SW_VERSION = "47-1";

var FALLBACK_BADGE = "/icons/badge-96.png";

/*
 * Shown when a push carries no usable icon (komentar sends one only for avatar
 * hosts in inbox.push_icon_hosts; chapter pushes always send one) and on every
 * generic notice. A payload icon always wins. push-assets.test.ts "soy fallback
 * icon" pins this constant to a real file under public/.
 */
var FALLBACK_ICON = "/icons/icon-192.png";

/*
 * ── THE ONE CROSS-ORIGIN EXCEPTION: THE PUSH LINK REDIRECT ORIGIN ──
 *
 * The backend builds chapter-push links on a stable redirect domain
 * (WEB_APP_BASE_URL), which Cloudflare forwards, path preserved, to
 * whichever frontend domain is live after an ISP block. A push subscription
 * stays bound to the origin it was created on, so that link is cross-origin
 * here. When `linkOrigin` (from `pushLinkRedirectOrigin` in src/config.json)
 * is set, an https link on exactly that origin is still routed in-app (an
 * open tab is navigated via postMessage; with none, `openWindow` opens the
 * redirect href, keeping the ISP-block protection). Every other
 * cross-origin link is refused: close only, no post, no open (D-35).
 */
var params = new URL(self.location.href).searchParams;

var linkRedirectOrigin = (function () {
  var raw = params.get("linkOrigin");
  if (!raw) return "";
  try {
    var parsed = new URL(raw);
    return parsed.protocol === "https:" ? parsed.origin : "";
  } catch (e) {
    return "";
  }
})();

/**
 * Resolves the click's link into a routing target. `kind: "app"` means an
 * in-repo page to post/focus/open; `kind: "none"` means no usable link
 * (close + focus a client if any exist, nothing otherwise); `kind: "refuse"`
 * means a link this worker will not act on at all beyond closing the
 * notification (any other origin, or credentials embedded in the URL —
 * D-35 normalization, review round 1).
 */
function resolveTarget(link) {
  if (!link) {
    return { kind: "none" };
  }
  var target;
  try {
    target = new URL(link, self.location.href);
  } catch (e) {
    return { kind: "none" };
  }
  if (target.username !== "" || target.password !== "") {
    return { kind: "refuse" };
  }
  if (target.origin === self.location.origin) {
    var path = target.pathname + target.search + target.hash;
    return { kind: "app", path: path, openUrl: self.location.origin + path };
  }
  if (linkRedirectOrigin && target.protocol === "https:" && target.origin === linkRedirectOrigin) {
    var redirectPath = target.pathname + target.search + target.hash;
    return { kind: "app", path: redirectPath, openUrl: linkRedirectOrigin + redirectPath };
  }
  return { kind: "refuse" };
}

/**
 * D-33 rule 1: true when `clientUrl` is already on the target page, ignoring
 * the `c` (comment-anchor) query param and query-param ORDER. This lets a
 * tab already on `/chapter/x?tab=1` still match a target of
 * `/chapter/x?c=5&tab=1` even though 44-06/07 strip `?c=` from the URL on
 * arrival — a full-URL compare would never match the comment-link case this
 * rule exists for. A matching tab still gets the post, so `?c=` re-scrolls.
 */
function samePageIgnoringComment(clientUrl, path) {
  var client;
  var target;
  try {
    client = new URL(clientUrl, self.location.href);
    target = new URL(path, self.location.href);
  } catch (e) {
    return false;
  }
  if (client.pathname !== target.pathname) return false;
  return normalizeSearchIgnoringComment(client.search) === normalizeSearchIgnoringComment(target.search);
}

function normalizeSearchIgnoringComment(search) {
  var params = new URLSearchParams(search);
  params.delete("c");
  params.sort();
  return params.toString();
}

/**
 * D-33 tab priority: (1) a window already on the target page (rule 1
 * above); (2) the focused window; (3) a visible window; (4) `clients[0]`
 * (the list's most-recently-focused entry, per the Clients API).
 */
function pickClient(clientList, path) {
  for (var i = 0; i < clientList.length; i++) {
    if (samePageIgnoringComment(clientList[i].url, path)) return clientList[i];
  }
  for (var j = 0; j < clientList.length; j++) {
    if (clientList[j].focused) return clientList[j];
  }
  for (var k = 0; k < clientList.length; k++) {
    if (clientList[k].visibilityState === "visible") return clientList[k];
  }
  return clientList[0];
}

/**
 * Routes an already-resolved target to the best open tab, or opens one.
 * `refuse` resolves immediately (nothing beyond the unconditional
 * close/stopImmediatePropagation the caller already did). `none` focuses
 * whatever tab exists (`clients[0]`) and does nothing when there are none.
 * `app` picks a tab per D-33 (`pickClient`), posts
 * `{ type: "push-navigate", path }` to it FIRST, then focuses it (D-32) —
 * post never depends on focus succeeding — or opens a new window when no
 * tab exists. This is the ONE `waitUntil` call site's promise (see the
 * listener below). Never asks a client to navigate directly (D-31's docblock).
 */
function routeClick(target) {
  if (target.kind === "refuse") {
    return Promise.resolve();
  }
  return self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (clientList) {
    if (target.kind === "none") {
      if (clientList.length === 0) return;
      return focusClient(clientList[0]);
    }
    if (clientList.length === 0) {
      return self.clients.openWindow(target.openUrl);
    }
    var client = pickClient(clientList, target.path);
    client.postMessage({ type: "push-navigate", path: target.path });
    return focusClient(client);
  });
}

/** `focus()` rejecting (e.g. a stale/closing tab) must never surface past the post that already happened (D-32). */
function focusClient(client) {
  try {
    var focused = client.focus();
    if (focused && typeof focused.catch === "function") {
      focused.catch(function () {});
    }
  } catch (e) {
    // ignore synchronous focus() failures the same way
  }
}

/**
 * Reads the link of a pressed notification: `data.link` (set by this worker's
 * own display) first, then the old worker's `FCM_MSG` shape.
 */
function linkOfNotification(notification) {
  var data = notification && notification.data;
  if (!data) return "";
  if (typeof data.link === "string" && data.link) return data.link;
  var legacy = data.FCM_MSG;
  if (!legacy) return "";
  return (
    (legacy.fcmOptions && legacy.fcmOptions.link) ||
    (legacy.notification && legacy.notification.click_action) ||
    ""
  );
}

self.addEventListener("notificationclick", function (event) {
  var link = linkOfNotification(event.notification);

  event.stopImmediatePropagation();
  event.notification.close();

  var target = resolveTarget(link);
  var routing = routeClick(target);
  try {
    event.waitUntil(routing);
  } catch (e) {
    // Synthetic NotificationEvents (e.g. a test dispatch with no real push
    // lifecycle behind it) have no extend-lifetime observer and make
    // waitUntil throw InvalidStateError. The routing promise above already
    // started running regardless, so the press is still handled.
  }
});

/* ── push display ─────────────────────────────────────────────────────── */

function textOf(value) {
  return typeof value === "string" ? value : "";
}

/** The legacy shape carries no `push_type`; derive it from the data `type` when present. */
function legacyPushType(data) {
  var kind = textOf(data && data.type);
  if (kind === "chapter_release") return "chapter";
  if (kind === "series") return "series";
  if (kind === "inbox") return "inbox";
  return "";
}

/**
 * Builds the display from the push event. Never throws: an unreadable body
 * becomes the generic notification (`generic: true`).
 *
 * Data-only: `payload.data.{title, body, icon, tag, renotify, link, push_type}`.
 * Legacy: `payload.notification.{title, body, icon, tag, renotify, badge}` and
 * `payload.fcmOptions.link`, else `payload.notification.click_action`.
 *
 * `options.icon` is the payload icon when it is a non-empty string, else FALLBACK_ICON.
 */
function parsePush(event) {
  var payload = null;
  try {
    payload = event && event.data ? event.data.json() : null;
  } catch (e) {
    payload = null;
  }
  if (!payload || typeof payload !== "object") {
    return genericPush();
  }
  try {
    var legacy = payload.notification && typeof payload.notification === "object" ? payload.notification : null;
    var data = payload.data && typeof payload.data === "object" ? payload.data : {};
    var source = legacy || data;
    // The legacy order matches the click handler's FCM_MSG fallback (47-REVIEW IN-06).
    var link = legacy
      ? textOf(payload.fcmOptions && payload.fcmOptions.link) ||
        textOf(legacy.click_action) ||
        textOf(data.link)
      : textOf(data.link);
    var pushType = legacy ? textOf(data.push_type) || legacyPushType(data) : textOf(data.push_type);
    var tag = textOf(source.tag);
    var options = {
      body: textOf(source.body),
      data: { link: link, push_type: pushType, tag: tag },
      badge: textOf(source.badge) || FALLBACK_BADGE,
    };
    var icon = textOf(source.icon);
    options.icon = icon || FALLBACK_ICON;
    // `renotify` without a `tag` makes showNotification throw a TypeError, so
    // both are set together or not at all.
    if (tag) {
      options.tag = tag;
      options.renotify = source.renotify === true || source.renotify === "true";
    }
    return {
      title: textOf(source.title) || "Shinigami",
      options: options,
      pushType: pushType,
      tag: tag,
      generic: false,
    };
  } catch (e) {
    return genericPush();
  }
}

function genericOptions() {
  return { body: "Ada notifikasi baru", badge: FALLBACK_BADGE, icon: FALLBACK_ICON };
}

function genericPush() {
  return { title: "Shinigami", options: genericOptions(), pushType: "", tag: "", generic: true };
}

/**
 * D-22: only a positive Chromium or Firefox user agent may skip display.
 * Every iOS and iPadOS browser is WebKit (CriOS, FxiOS and EdgiOS included),
 * and Safari carries no Chromium token, so the default is "show".
 */
function canSkipDisplay(ua) {
  if (typeof ua !== "string" || !ua) return false;
  if (/iPhone|iPad|iPod|CriOS|FxiOS|EdgiOS/.test(ua)) return false;
  return /Chrome\/|Chromium\/|Edg\/|Firefox\//.test(ua);
}

/** Window clients that are visible right now; `[]` on any failure. */
function visibleClients() {
  try {
    return Promise.resolve(self.clients.matchAll({ type: "window", includeUncontrolled: true })).then(
      function (clientList) {
        var visible = [];
        for (var i = 0; i < clientList.length; i++) {
          if (clientList[i].visibilityState === "visible") visible.push(clientList[i]);
        }
        return visible;
      },
      function () {
        return [];
      },
    );
  } catch (e) {
    return Promise.resolve([]);
  }
}

/** Posts `message` to each client; one client failing never stops the rest. */
function postToClients(clientList, message) {
  for (var i = 0; i < clientList.length; i++) {
    try {
      clientList[i].postMessage(message);
    } catch (e) {
      // a closing tab must not turn a handled push into a failure
    }
  }
}

function showFallback() {
  return Promise.resolve()
    .then(function () {
      return self.registration.showNotification("Shinigami", genericOptions());
    })
    .catch(function () {});
}

/**
 * The one `waitUntil` promise of a push (SW-NEVER-REJECT): it always
 * resolves. Exactly one notification is shown, except when a positive
 * Chromium or Firefox agent has a visible window, which gets the
 * `push-received` message instead (D-22).
 */
function handlePush(event) {
  return Promise.resolve()
    .then(function () {
      var n = parsePush(event);
      var skipAllowed = !n.generic && canSkipDisplay(self.navigator && self.navigator.userAgent);
      var visible = skipAllowed ? visibleClients() : Promise.resolve([]);
      return visible.then(function (visibleList) {
        if (visibleList.length > 0) {
          postToClients(visibleList, { type: "push-received", pushType: n.pushType, tag: n.tag });
          return;
        }
        return self.registration.showNotification(n.title, n.options);
      });
    })
    .catch(function () {
      return showFallback();
    })
    .catch(function () {});
}

self.addEventListener("push", function (event) {
  event.waitUntil(handlePush(event));
});

/* ── lifecycle ────────────────────────────────────────────────────────── */

// There is no fetch handler, so taking over immediately is safe.
self.addEventListener("install", function () {
  self.skipWaiting();
});

/**
 * The browser replaced the push subscription. Re-subscribe best-effort with
 * the old options, then tell every window so the page re-registers its token
 * (the worker cannot mint one itself). With no tab open, the next app start
 * repairs it.
 */
function handleSubscriptionChange(event) {
  return Promise.resolve()
    .then(function () {
      var oldSubscription = event.oldSubscription;
      if (!oldSubscription) return;
      return self.registration.pushManager.subscribe(oldSubscription.options);
    })
    .catch(function () {})
    .then(function () {
      return self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (clientList) {
        postToClients(clientList, { type: "push-subscription-changed" });
      });
    })
    .catch(function () {});
}

self.addEventListener("pushsubscriptionchange", function (event) {
  event.waitUntil(handleSubscriptionChange(event));
});
