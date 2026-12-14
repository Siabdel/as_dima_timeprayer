// Store Pinia « auth » : session de l'appareil (jetons JWT).
// Pas d'inscription ni de connexion pour le grand public : chaque appareil
// reçoit un compte anonyme au premier lancement (voir api/client.js).
import { defineStore } from 'pinia';
import * as authApi from '../api/auth';
import { getTokens, deviceSession, isInviteRequiredError } from '../api/client';

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null, // { id, email, first_name, last_name, is_staff }
    tokens: getTokens(), // { access, refresh } | null
    /** Nouvel appareil refusé : pas de code d'invitation valide (app sur invitation). */
    inviteRequired: false,
  }),

  getters: {
    /** Vrai si l'appareil a une session (jetons présents). */
    isAuthenticated: (state) => Boolean(state.tokens?.access),
    /** Administrateur (réglages avancés visibles). */
    isStaff: (state) => state.user?.is_staff === true,
  },

  actions: {
    /**
     * Ouvre ou renouvelle la session de l'appareil, sans rien demander à
     * l'utilisateur. Rejette si le serveur est injoignable (hors ligne) :
     * l'application reste utilisable avec ses réglages locaux.
     */
    async ensureSession() {
      try {
        this.tokens = await deviceSession();
        this.inviteRequired = false;
        return this.tokens;
      } catch (error) {
        if (isInviteRequiredError(error)) this.inviteRequired = true;
        throw error;
      }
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
