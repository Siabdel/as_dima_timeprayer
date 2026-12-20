// ===========================================================================
// Service worker personnalisé (vite-plugin-pwa, stratégie « injectManifest »).
// ---------------------------------------------------------------------------
// Reprend le pré-cache Workbox de la coquille applicative (comme la version
// générée par défaut) et AJOUTE la gestion des notifications Web Push :
//   * « push »           : affiche la notification Adhan puis transmet
//                          { type: 'PLAY_ADHAN', soundUrl } à une fenêtre
//                          ouverte de l'app — un service worker ne peut pas
//                          jouer d'audio lui-même ;
//   * « notificationclick» : met l'app au premier plan (ou l'ouvre).
//
// IMPORTANT : les MP3 d'Adhan ne sont PAS pré-cachés (5 MB chacun) — la
// lecture est faite par une fenêtre de l'app, au moment du push, en ligne.
// ===========================================================================
import { clientsClaim } from 'workbox-core';
import {
  cleanupOutdatedCaches,
  createHandlerBoundToURL,
  precacheAndRoute,
} from 'workbox-precaching';
import { NavigationRoute, registerRoute } from 'workbox-routing';
import { CacheFirst } from 'workbox-strategies';
import { RangeRequestsPlugin } from 'workbox-range-requests';
import { ExpirationPlugin } from 'workbox-expiration';
import { CacheableResponsePlugin } from 'workbox-cacheable-response';

// --- Pré-cache de la coquille applicative (généré par vite-plugin-pwa) -----
precacheAndRoute(self.__WB_MANIFEST);
cleanupOutdatedCaches();

// Application monopage : toute navigation bascule sur index.html pré-caché,
// sauf les pages servies par le backend Django (admin, API, statiques,
// santé) : sans cette exclusion, /admin/ ouvrait l'app au lieu de l'admin.
registerRoute(
  new NavigationRoute(createHandlerBoundToURL('/index.html'), {
    denylist: [/^\/admin(\/|$)/, /^\/api\//, /^\/static\//, /^\/health(\/|$)/],
  })
);

// Audio du Coran : cache d'exécution (écoute hors ligne + économie de données).
// Les requêtes « Range » (lecture/seek) sont servies depuis le cache ; la page
// Réglages permet de le vider (cache « pc-audio-v1 »).
registerRoute(
  // Audio externe uniquement : les récitations hébergées par l'app
  // (/quran/<slug>/*.mp3, jusqu'à ~65 Mo) sont déjà locales — inutile de les dupliquer.
  ({ request, url }) =>
    request.destination === 'audio' && url.origin !== self.location.origin,
  new CacheFirst({
    cacheName: 'pc-audio-v1',
    plugins: [
      new CacheableResponsePlugin({ statuses: [200] }),
      new RangeRequestsPlugin(),
      new ExpirationPlugin({ maxEntries: 40, purgeOnQuotaError: true }),
    ],
  })
);

// Mise à jour immédiate (registerType « autoUpdate ») : la nouvelle version
// s'active sans attendre la fermeture des onglets, puis la page se recharge.
self.skipWaiting();
// Prend le contrôle de toutes les fenêtres dès l'activation.
clientsClaim();

// Compatibilité avec registerSW({ immediate }) qui demande l'activation par message.
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

// ---------------------------------------------------------------------------
// Événement « push » : affiche la notification et orchestre la lecture du son
// ---------------------------------------------------------------------------
self.addEventListener('push', (event) => {
  let payload = {};
  try {
    payload = event.data ? event.data.json() : {};
  } catch {
    // Payload non JSON : notification générique pour rester visible.
    payload = { title: '🕌 Adhan', body: "Il est l'heure de la prière." };
  }

  const soundUrl = payload.data?.sound_url ?? null;
  const alertMode = payload.data?.alert_mode ?? 'full';
  const options = {
    // Vibreur : motif long pour « vibrate », court sinon ; rien si bip/son seuls.
    vibrate: alertMode === 'vibrate' ? [400, 150, 400, 150, 400] : undefined,
    body: payload.body || '',
    tag: payload.tag || 'prayer',
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-192.png',
    data: payload.data || {},
  };

  event.waitUntil(
    (async () => {
      await self.registration.showNotification(payload.title || '🕌 Adhan', options);

      // Lecture du son : une fenêtre ouverte de l'app est nécessaire.
      if (!soundUrl && alertMode !== 'beep') return;
      const windows = await self.clients.matchAll({
        type: 'window',
        includeUncontrolled: true,
      });
      // Une seule fenêtre joue le son : de préférence celle qui est visible.
      const win =
        windows.find((w) => w.focused) ||
        windows.find((w) => w.visibilityState === 'visible') ||
        windows[0];
      if (win) {
        win.postMessage({
          type: 'PLAY_ADHAN',
          soundUrl,
          alertMode,
          volume: payload.data?.volume ?? 100,
          fadeIn: payload.data?.fade_in === true,
        });
      }
    })()
  );
});

// ---------------------------------------------------------------------------
// Événement « notificationclick » : ouvre / met au premier plan l'app
// ---------------------------------------------------------------------------
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const data = event.notification.data || {};
  // Adhan de la notification : rejoué dans l'app au clic (le clic est un
  // geste de l'utilisateur, la lecture est alors autorisée).
  const soundUrl =
    typeof data.sound_url === 'string' && /^\/adhan\/[\w.-]+\.mp3$/.test(data.sound_url)
      ? data.sound_url
      : null;
  const root = new URL('/', self.location.origin).href;

  event.waitUntil(
    (async () => {
      const windows = await self.clients.matchAll({
        type: 'window',
        includeUncontrolled: true,
      });
      const win = windows.find((w) => w.url.startsWith(root)) || null;
      if (win && 'focus' in win) {
        await win.focus();
        if (soundUrl) {
          win.postMessage({
            type: 'PLAY_ADHAN',
            soundUrl,
            alertMode: 'full',
            volume: data.volume ?? 100,
            fadeIn: data.fade_in === true,
          });
        }
        return;
      }
      if (self.clients.openWindow) {
        const target = new URL('/', self.location.origin);
        if (soundUrl) {
          target.searchParams.set('adhan', soundUrl);
          target.searchParams.set('volume', String(data.volume ?? 100));
          if (data.fade_in === true) target.searchParams.set('fade', '1');
        }
        await self.clients.openWindow(target.href);
      }
    })()
  );
});
