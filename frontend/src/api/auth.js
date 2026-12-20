// Fonctions de profil et de préférences, basées sur le client Axios
// (session d'appareil et intercepteurs gérés dans client.js).
import client from './client';

/**
 * Profil de l'appareil connecté (nécessite un access token valide).
 * Contrat : GET /auth/me/ → { id, email, first_name, last_name, is_staff }
 */
export function me() {
  return client.get('/auth/me/').then((response) => response.data);
}

/**
 * Mise à jour des préférences de notification de l'appareil.
 * Contrat : PUT /auth/preferences/ → préférences après mise à jour
 * @param {object} payload Préférences partielles ou complètes
 */
export function updatePreferences(payload) {
  return client.put('/auth/preferences/', payload).then((response) => response.data);
}

/**
 * Code d'invitation courant (administrateurs seulement).
 * Contrat : GET /auth/invitation/ → { code, renewed_at, valid_until, invite_required }
 */
export function invitation() {
  return client.get('/auth/invitation/').then((response) => response.data);
}
