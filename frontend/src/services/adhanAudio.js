// ===========================================================================
// Lecture du son d'Adhan (côté fenêtre de l'application).
// ---------------------------------------------------------------------------
// Deux usages :
//   1. Aperçu dans les réglages (bouton « Écouter ») ;
//   2. Lecture déclenchée par une notification push : le service worker
//      reçoit l'événement « push », affiche la notification puis transmet
//      { type: 'PLAY_ADHAN', soundUrl } à une fenêtre ouverte de l'app
//      (un SW ne peut PAS jouer d'audio lui-même). Ce module écoute ces
//      messages et joue le son.
//
// L'URL du son est relative (ex. « /adhan/abdul-basit.mp3 ») : résolue par
// rapport à l'origine de l'app, le MP3 est donc servi par le frontend.
// ===========================================================================

import { ref } from 'vue';

/** Élément <audio> courant (une seule lecture à la fois, app-wide). */
let currentAudio = null;

/**
 * Élément <audio> partagé, « déverrouillé » au premier geste de l'utilisateur.
 * Les navigateurs (Safari iOS, Chrome Android) refusent `play()` sans geste
 * récent : un élément déjà lu une fois pendant un geste peut ensuite être
 * relancé par programme (message du service worker à l'heure de la prière).
 */
let sharedAudio = null;
let unlocked = false;
/** Incrémenté à chaque lecture : invalide les montées de volume précédentes. */
let playId = 0;

/** WAV silencieux très court, pour déverrouiller l'élément sans bruit. */
const SILENT_WAV =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=';

/**
 * Adhan en attente : la lecture a été refusée par le navigateur. L'app
 * affiche alors un bouton « Écouter l'Adhan » (un clic suffit à le jouer).
 * @type {import('vue').Ref<null | { url: string, options: Object }>}
 */
export const pendingAdhan = ref(null);

function getSharedAudio() {
  if (sharedAudio) return sharedAudio;
  const audio = new Audio();
  audio.preload = 'auto';
  const release = () => {
    if (currentAudio === audio) {
      currentAudio = null;
      notifyStateChange(false);
    }
  };
  audio.addEventListener('ended', release);
  audio.addEventListener('error', release);
  sharedAudio = audio;
  return audio;
}

/** À appeler pendant un geste (toucher, clic, touche) : déverrouille l'audio. */
function unlockAudio() {
  if (unlocked) return;
  const audio = getSharedAudio();
  if (currentAudio === audio) return; // déjà en lecture
  audio.muted = true;
  audio.src = SILENT_WAV;
  const p = audio.play();
  if (p && typeof p.then === 'function') {
    p.then(() => {
      unlocked = true;
      if (currentAudio !== audio) audio.pause();
      audio.muted = false;
    }).catch(() => {
      audio.muted = false;
    });
  }
}

/** URL d'Adhan acceptée : MP3 servi par l'app (catalogue /adhan/). */
function isAdhanUrl(url) {
  return typeof url === 'string' && /^\/adhan\/[\w.-]+\.mp3$/.test(url);
}

/** Callback optionnel notifiant l'UI du changement d'état (lecture/arrêt). */
let onStateChange = null;

/**
 * Enregistre un écouteur d'état (appelé avec `true` quand une lecture
 * démarre, `false` quand elle s'arrête). Utilisé par le sélecteur des
 * réglages pour afficher l'état « en lecture ».
 * @param {(playing: boolean) => void} callback
 */
export function setAdhanAudioStateListener(callback) {
  onStateChange = callback;
}

/** Notifie l'UI du changement d'état (silencieux si aucun écouteur). */
function notifyStateChange(playing) {
  if (typeof onStateChange === 'function') {
    try {
      onStateChange(playing);
    } catch {
      /* l'UI ne doit jamais faire échouer la lecture */
    }
  }
}

/**
 * Joue un son d'Adhan (arrête toute lecture en cours).
 * @param {string} url chemin relatif du MP3 (ex. « /adhan/alafasy.mp3 »)
 * @returns {Promise<void>} résolue au démarrage effectif de la lecture
 */
export function playAdhanSound(url, options = {}) {
  // Arrête la lecture précédente (une seule à la fois).
  stopAdhanSound();
  pendingAdhan.value = null;
  const audio = getSharedAudio();
  const id = ++playId;
  audio.muted = false;
  audio.src = url;
  // Volume propre à l'Adhan (0-100), indépendant du lecteur du Coran.
  const target = clampVolume(options.volume);
  audio.volume = options.fadeIn ? 0 : target;
  currentAudio = audio;
  notifyStateChange(true);
  const p = audio.play();
  if (options.fadeIn) fadeIn(audio, target, id);
  return Promise.resolve(p).catch((err) => {
    if (currentAudio === audio && playId === id) {
      currentAudio = null;
      notifyStateChange(false);
    }
    throw err;
  });
}

/** Volume 0-100 → 0..1 (défaut 1). */
function clampVolume(percent) {
  const n = Number(percent);
  if (!Number.isFinite(n)) return 1;
  return Math.min(1, Math.max(0, n / 100));
}

/** Montée progressive du volume (≈ 4 s) jusqu'à la cible. */
function fadeIn(audio, target, id, durationMs = 4000) {
  const steps = 20;
  let i = 0;
  const timer = setInterval(() => {
    i += 1;
    const active = currentAudio === audio && playId === id;
    if (!active || i >= steps) {
      clearInterval(timer);
      if (active) audio.volume = target;
      return;
    }
    audio.volume = target * (i / steps);
  }, durationMs / steps);
}

/** Bip court (Web Audio), pour le mode d'alerte « bip ». */
export function playBeep(volume = 100) {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    gain.gain.value = clampVolume(volume) * 0.4;
    osc.frequency.value = 880;
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.35);
    osc.onended = () => ctx.close();
  } catch {
    /* audio indisponible : la notification reste visible */
  }
}

/** Arrête la lecture courante (idempotent). */
export function stopAdhanSound() {
  if (!currentAudio) return;
  const audio = currentAudio;
  currentAudio = null;
  try {
    audio.pause();
    audio.currentTime = 0;
  } catch {
    /* déjà arrêté ou média non chargé */
  }
  notifyStateChange(false);
}

/**
 * Joue l'Adhan demandé par une notification ; si le navigateur refuse
 * (pas de geste récent), le garde en attente pour le bouton « Écouter ».
 */
function playFromNotification(url, options) {
  if (!isAdhanUrl(url)) return;
  // Déjà en cours (push reçu puis clic sur la notification) : ne pas relancer.
  if (currentAudio && currentAudio.src.endsWith(url) && !currentAudio.paused) return;
  playAdhanSound(url, options).catch(() => {
    pendingAdhan.value = { url, options };
  });
}

/** Bouton « Écouter l'Adhan » : lecture pendant le geste de l'utilisateur. */
export function playPendingAdhan() {
  const pending = pendingAdhan.value;
  if (!pending) return;
  pendingAdhan.value = null;
  playAdhanSound(pending.url, pending.options).catch(() => {});
}

/** Ferme le bouton « Écouter l'Adhan » sans jouer. */
export function dismissPendingAdhan() {
  pendingAdhan.value = null;
}

/**
 * Écoute les messages du service worker (notification push → lecture),
 * déverrouille l'audio au premier geste et lit l'Adhan demandé dans l'URL
 * (`/?adhan=/adhan/xxx.mp3`, app ouverte par un clic sur la notification).
 * À appeler UNE fois au montage de l'app (App.vue).
 */
export function initAdhanPushListener() {
  if (typeof window === 'undefined') return;

  const onGesture = () => {
    unlockAudio();
    if (unlocked) {
      window.removeEventListener('pointerdown', onGesture, true);
      window.removeEventListener('keydown', onGesture, true);
    }
  };
  window.addEventListener('pointerdown', onGesture, true);
  window.addEventListener('keydown', onGesture, true);

  // App ouverte depuis la notification : Adhan passé dans l'URL.
  try {
    const params = new URLSearchParams(window.location.search);
    const url = params.get('adhan');
    if (url) {
      const options = {
        volume: Number(params.get('volume') ?? 100),
        fadeIn: params.get('fade') === '1',
      };
      params.delete('adhan');
      params.delete('volume');
      params.delete('fade');
      const qs = params.toString();
      window.history.replaceState(
        window.history.state, '',
        window.location.pathname + (qs ? `?${qs}` : '') + window.location.hash
      );
      playFromNotification(url, options);
    }
  } catch {
    /* URL illisible : ignorée */
  }

  if (!('serviceWorker' in navigator)) return;
  navigator.serviceWorker.addEventListener('message', (event) => {
    const data = event.data;
    if (!data || data.type !== 'PLAY_ADHAN') return;
    if (data.alertMode === 'beep') {
      playBeep(data.volume);
      return;
    }
    if (!data.soundUrl) return;
    playFromNotification(data.soundUrl, {
      volume: data.volume,
      fadeIn: data.fadeIn === true,
    });
  });
}
