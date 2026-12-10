/**
 * Helpers partagés entre les tests E2E.
 *
 * Plus d'inscription : chaque navigateur de test (contexte Playwright neuf)
 * reçoit automatiquement son compte anonyme d'appareil au premier chargement.
 */
import { API_BASE_URL } from './config.js';

/**
 * Crée un appareil anonyme via POST /api/v1/auth/device/ (sans navigateur).
 * @returns {Promise<{device_secret: string, access: string, refresh: string}>}
 */
export async function createDevice(apiContext) {
  const response = await apiContext.post(`${API_BASE_URL}/auth/device/`, { data: {} });
  if (!response.ok()) {
    throw new Error(`Création d'appareil échouée : ${response.status()} ${await response.text()}`);
  }
  return response.json();
}
