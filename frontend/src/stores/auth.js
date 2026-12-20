// Store Pinia « auth » : session de l'appareil (jetons JWT).
// Pas d'inscription ni de connexion pour le grand public : chaque appareil
// reçoit un compte anonyme au premier lancement (voir api/client.js).
import { defineStore } from 'pinia';
import * as authApi from '../api/auth';
import {
  getTokens,
  deviceSession,
  isInviteRequiredError,
  isStaffSession,
  staffLogin,
  staffLogout,
} from '../api/client';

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
      // Admin connecté : on garde sa session (l'intercepteur la rafraîchit,
      // et revient au compte de l'appareil si elle a expiré).
      if (isStaffSession()) {
        this.tokens = getTokens();
        this.fetchMe().catch(() => null);
        return this.tokens;
      }
      try {
        this.tokens = await deviceSession();
        this.inviteRequired = false;
        return this.tokens;
      } catch (error) {
        if (isInviteRequiredError(error)) this.inviteRequired = true;
        throw error;
      }
    },

    /** Connexion administrateur (e-mail + mot de passe). */
    async login(email, password) {
      this.tokens = await staffLogin(email, password);
      this.inviteRequired = false;
      await this.fetchMe();
    },

    /** Déconnexion administrateur : retour au compte anonyme de l'appareil. */
    async logout() {
      this.user = null;
      try {
        this.tokens = await staffLogout();
        await this.fetchMe();
      } catch {
        this.tokens = getTokens();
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
    const auth = useAuthStore();
    auth.tokens = getTokens();
    // Session admin expirée → compte de l'appareil : le menu doit le refléter.
    if (auth.user?.is_staff && !isStaffSession()) auth.fetchMe().catch(() => null);
  });
  window.addEventListener('auth:logout', () => {
    const auth = useAuthStore();
    auth.tokens = null;
    auth.user = null;
  });
}
