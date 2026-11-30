// Store Pinia « preferences » : préférences de notification de l'utilisateur.
// Squelette volontairement minimal — sera complété aux étapes 2-3 du projet
// (formulaire de réglages, mode silencieux, méthode de calcul, etc.).
import { defineStore } from 'pinia';
import client from '../api/client';

export const usePreferencesStore = defineStore('preferences', {
  state: () => ({
    // Préférences courantes, format contrat API :
    // { id, notifications_enabled, fajr, sunrise, dhuhr, asr, maghrib, isha,
    //   quiet_hours_start, quiet_hours_end, calculation_method, madhhab,
    //   default_location }
    preference: null,
    loading: false,
  }),

  actions: {
    /** GET /auth/preferences/ — charge les préférences de l'utilisateur connecté. */
    async fetch() {
      this.loading = true;
      try {
        const response = await client.get('/auth/preferences/');
        this.preference = response.data;
        return this.preference;
      } finally {
        this.loading = false;
      }
    },

    /**
     * PATCH /auth/preferences/ — mise à jour partielle (ex. lieu par défaut seul).
     * @param {Object} payload champs à modifier
     */
    async patch(payload) {
      const response = await client.patch('/auth/preferences/', payload);
      this.preference = response.data;
      return this.preference;
    },

    /**
     * Enregistre le lieu courant comme lieu par défaut du compte : sans lui,
     * le serveur ne peut ni envoyer les notifications ni servir /today/.
     * Silencieux en cas d'échec (l'affichage des horaires n'en dépend pas).
     * @param {{ latitude?: number, longitude?: number, city?: string, country?: string }} location
     * @param {string} [timezone] fuseau renvoyé par l'API des horaires
     */
    async saveDefaultLocation(location, timezone) {
      if (!location) return null;
      const payload = {};
      if (location.latitude != null && location.longitude != null) {
        payload.latitude = Number(location.latitude);
        payload.longitude = Number(location.longitude);
      }
      if (location.city) {
        payload.city = location.city;
        payload.country = location.country ?? '';
      }
      if (timezone) payload.timezone = timezone;
      try {
        return await this.patch({ default_location: payload });
      } catch {
        return null;
      }
    },

    /** PUT /auth/preferences/ — met à jour les préférences puis stocke le résultat. */
    async update(payload) {
      this.loading = true;
      try {
        const response = await client.put('/auth/preferences/', payload);
        this.preference = response.data;
        return this.preference;
      } finally {
        this.loading = false;
      }
    },
  },
});
