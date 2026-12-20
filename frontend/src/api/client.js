// Client HTTP Axios centralisé pour l'API v1 du backend.
// - baseURL configurable via VITE_API_BASE_URL (aucun secret en dur) ;
// - tokens JWT persistés dans le localStorage (clé « pc_tokens ») ;
// - refresh token automatique UNE SEULE FOIS en cas de 401, avec une
//   promesse partagée pour éviter les rafraîchissements en cascade ;
// - compte par appareil : pas d'inscription. Au premier lancement, le
//   backend crée un compte anonyme et renvoie un secret d'appareil (clé
//   « pc_device ») qui permet ensuite de récupérer des jetons sans
//   identifiants, y compris quand le refresh token a expiré.
import axios from 'axios';

// URL de base de l'API (peut être surchargée au build ou au runtime Vite).
// En production (image nginx), l'API est proxifiée sur la même origine : « /api/v1 »
// fonctionne sur n'importe quel domaine (téléphones d'amis, tunnel, VPS).
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.PROD ? '/api/v1' : 'http://localhost:8000/api/v1');

const TOKENS_KEY = 'pc_tokens';
const DEVICE_KEY = 'pc_device';

/**
 * Retourne les tokens stockés ({ access, refresh }) ou null.
 * @returns {{ access: string, refresh: string } | null}
 */
export function getTokens() {
  try {
    const raw = window.localStorage.getItem(TOKENS_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    // JSON invalide ou localStorage indisponible : on considère déconnecté.
    return null;
  }
}

/**
 * Persiste les tokens dans le localStorage.
 * @param {{ access: string, refresh: string }} tokens
 */
export function setTokens(tokens) {
  window.localStorage.setItem(TOKENS_KEY, JSON.stringify(tokens));
}

/**
 * Supprime les tokens du localStorage (déconnexion ou refresh impossible).
 */
export function clearTokens() {
  window.localStorage.removeItem(TOKENS_KEY);
}

/** Secret d'appareil stocké, ou null (premier lancement, données effacées). */
export function getDeviceSecret() {
  try {
    return window.localStorage.getItem(DEVICE_KEY);
  } catch {
    return null;
  }
}

function setDeviceSecret(secret) {
  try {
    window.localStorage.setItem(DEVICE_KEY, secret);
  } catch {
    /* stockage indisponible (navigation privée) : session limitée à l'onglet */
  }
}

function clearDeviceSecret() {
  try {
    window.localStorage.removeItem(DEVICE_KEY);
  } catch {
    /* rien à faire */
  }
}

// ---------------------------------------------------------------------------
// Invitation : l'application est sur invitation. Le lien du QR code
// (« /?invite=CODE ») apporte un code, gardé ici jusqu'à la création du
// compte de l'appareil, seul moment où le backend l'exige.
// ---------------------------------------------------------------------------
const INVITE_KEY = 'pc_invite';

/** Lit « ?invite= » dans l'adresse, le garde et le retire de la barre d'adresse. */
export function captureInviteFromUrl() {
  try {
    const url = new URL(window.location.href);
    const code = url.searchParams.get('invite');
    if (!code) return;
    window.localStorage.setItem(INVITE_KEY, code);
    url.searchParams.delete('invite');
    window.history.replaceState(window.history.state, '', url.pathname + url.search + url.hash);
  } catch {
    /* stockage indisponible : le code est perdu, l'écran d'invitation s'affichera */
  }
}

function getInvite() {
  try {
    return window.localStorage.getItem(INVITE_KEY);
  } catch {
    return null;
  }
}

function clearInvite() {
  try {
    window.localStorage.removeItem(INVITE_KEY);
  } catch {
    /* rien à faire */
  }
}

/** Vrai si le backend a refusé un nouvel appareil faute d'invitation valide. */
export function isInviteRequiredError(error) {
  return (
    error?.response?.status === 403 &&
    error.response.data?.error?.code === 'invite_required'
  );
}

// ---------------------------------------------------------------------------
// Session administrateur : un admin peut se connecter par mot de passe
// (/auth/token/, réservé aux comptes is_staff). Ses jetons remplacent ceux
// de l'appareil ; le secret d'appareil est conservé pour revenir au compte
// anonyme à la déconnexion (ou si la session admin expire).
// ---------------------------------------------------------------------------
const STAFF_KEY = 'pc_staff';

/** Vrai si les jetons stockés sont ceux d'un administrateur connecté. */
export function isStaffSession() {
  try {
    return window.localStorage.getItem(STAFF_KEY) === '1' && Boolean(getTokens()?.access);
  } catch {
    return false;
  }
}

function setStaffSession(on) {
  try {
    if (on) window.localStorage.setItem(STAFF_KEY, '1');
    else window.localStorage.removeItem(STAFF_KEY);
  } catch {
    /* stockage indisponible */
  }
}

/**
 * Connexion administrateur par e-mail et mot de passe.
 * @returns {Promise<{ access: string, refresh: string }>}
 */
export async function staffLogin(email, password) {
  const { data } = await axios.post(`${API_BASE_URL}/auth/token/`, { email, password });
  setTokens(data);
  setStaffSession(true);
  return data;
}

/** Déconnexion administrateur : retour au compte anonyme de l'appareil. */
export function staffLogout() {
  setStaffSession(false);
  clearTokens();
  return deviceSession();
}

// Promesse partagée : plusieurs appels simultanés n'ouvrent qu'une session.
let devicePromise = null;

/**
 * Ouvre (ou rouvre) la session de l'appareil et persiste les jetons.
 *  - secret connu → reconnexion au même compte anonyme ;
 *  - secret refusé (compte purgé) → nouvel appareil ;
 *  - aucun secret → nouvel appareil. Si d'anciens jetons d'un compte e-mail
 *    sont encore valides, le backend rattache l'appareil à ce compte.
 * @returns {Promise<{ access: string, refresh: string }>}
 */
export function deviceSession() {
  if (!devicePromise) {
    devicePromise = (async () => {
      const url = `${API_BASE_URL}/auth/device/`;
      const secret = getDeviceSecret();
      if (secret) {
        try {
          const { data } = await axios.post(url, { device_secret: secret });
          setTokens(data);
          setStaffSession(false);
          return data;
        } catch (error) {
          // Réseau indisponible : on garde le secret pour la prochaine fois.
          if (error.response?.status !== 401) throw error;
          clearDeviceSecret();
        }
      }
      // Ancien compte e-mail : on rafraîchit d'abord ses jetons pour que le
      // backend puisse lui rattacher l'appareil (préférences conservées).
      const previous = getTokens();
      if (previous?.refresh) {
        await refreshTokens(previous.refresh).catch(() => clearTokens());
      }
      const access = getTokens()?.access;
      const body = { invite: getInvite() || undefined };
      const { data } = await axios.post(
        url,
        body,
        access ? { headers: { Authorization: `Bearer ${access}` } } : undefined
      ).catch((error) => {
        // Ancien jeton expiré : on crée simplement un nouvel appareil.
        if (access && error.response?.status === 401) return axios.post(url, body);
        throw error;
      });
      clearInvite();
      setDeviceSecret(data.device_secret);
      const tokens = { access: data.access, refresh: data.refresh };
      setTokens(tokens);
      setStaffSession(false);
      return tokens;
    })().finally(() => {
      devicePromise = null;
    });
  }
  return devicePromise;
}

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

// Intercepteur requête : ajoute le header Authorization si un access token existe.
client.interceptors.request.use((config) => {
  const tokens = getTokens();
  if (tokens?.access) {
    config.headers.Authorization = `Bearer ${tokens.access}`;
  }
  return config;
});

// Promesse partagée : plusieurs 401 simultanés ne déclenchent qu'un seul refresh.
let refreshPromise = null;

/**
 * Demande une nouvelle paire de tokens et met à jour le localStorage.
 * @param {string} refresh Refresh token encore valide
 * @returns {Promise<{ access: string, refresh: string }>}
 */
function refreshTokens(refresh) {
  if (!refreshPromise) {
    refreshPromise = axios
      .post(`${API_BASE_URL}/auth/token/refresh/`, { refresh })
      .then((response) => {
        setTokens(response.data);
        return response.data;
      })
      .finally(() => {
        // La promesse est consommée : un futur refresh redevient possible.
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

// Intercepteur réponse : sur 401, tente un unique refresh puis rejoue la requête.
client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;

    // Pas de réponse HTTP (réseau, CORS, ...) : rien à rafraîchir.
    if (!error.response || !original) {
      return Promise.reject(error);
    }

    const tokens = getTokens();
    const url = original.url || '';
    // Jamais de refresh sur les endpoints d'authentification (évite une boucle).
    const isAuthCall = url.includes('/auth/token/') || url.includes('/auth/device/');

    if (error.response.status === 401 && !original._retry && !isAuthCall) {
      original._retry = true;
      try {
        if (tokens?.refresh) {
          try {
            await refreshTokens(tokens.refresh);
          } catch {
            // Refresh expiré : le secret d'appareil rouvre une session.
            await deviceSession();
          }
        } else {
          await deviceSession();
        }
        window.dispatchEvent(new CustomEvent('auth:session'));
        // Rejoue la requête initiale : l'intercepteur requête ajoutera
        // le nouvel access token automatiquement.
        return client(original);
      } catch {
        // Aucune session possible (hors ligne…) : purge locale + notification.
        clearTokens();
        window.dispatchEvent(new CustomEvent('auth:logout'));
        return Promise.reject(error);
      }
    }

    return Promise.reject(error);
  }
);

export default client;
