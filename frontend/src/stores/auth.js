// Store Pinia « auth » : session de l'appareil (jetons JWT).
// Pas d'inscription ni de connexion pour le grand public : chaque appareil
// reçoit un compte anonyme au premier lancement (voir api/client.js).
import { defineStore } from 'pinia';
import * as authApi from '../api/auth';
import { getTokens, deviceSession } from '../api/client';

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null, // { id, email, first_name, last_name }
    tokens: getTokens(), // { access, refresh } | null
  }),

  getters: {
    /** Vrai si l'appareil a une session (jetons présents). */
    isAuthenticated: (state) => Boolean(state.tokens?.access),
  },

  actions: {
    /**
     * Ouvre ou renouvelle la session de l'appareil, sans rien demander à
     * l'utilisateur. Rejette si le serveur est injoignable (hors ligne) :
     * l'application reste utilisable avec ses réglages locaux.
     */
    async ensureSession() {
      this.tokens = await deviceSession();
      return this.tokens;
    },

    /** Charge (ou recharge) le profil de l'appareil. */
    async fetchMe() {
      this.user = await authApi.me();
      return this.user;
    },
  },
});

// Synchronise le store avec l'intercepteur Axios : session rouverte
// automatiquement (auth:session) ou impossible (auth:logout).
if (typeof window !== 'undefined') {
  window.addEventListener('auth:session', () => {
    useAuthStore().tokens = getTokens();
  });
  window.addEventListener('auth:logout', () => {
    const auth = useAuthStore();
    auth.tokens = null;
    auth.user = null;
  });
}
