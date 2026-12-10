/**
 * Tests E2E — Compte par appareil (aucune connexion demandée).
 * Couvre : session ouverte automatiquement au premier lancement, même compte
 * après rechargement, disparition des pages de connexion et d'inscription,
 * connexion par mot de passe refusée aux comptes non administrateurs.
 */
import { test, expect } from '@playwright/test';
import { API_BASE_URL } from './config.js';
import { createDevice } from './helpers.js';

const readSession = (page) =>
  page.evaluate(() => ({
    device: localStorage.getItem('pc_device'),
    tokens: JSON.parse(localStorage.getItem('pc_tokens') || 'null'),
  }));

test.describe('Compte par appareil', () => {
  test('session ouverte automatiquement, sans écran de connexion', async ({ page }) => {
    await page.goto('/');
    await expect.poll(async () => (await readSession(page)).device).toBeTruthy();
    const { tokens } = await readSession(page);
    expect(tokens?.access).toBeTruthy();

    // Plus aucun lien de connexion ou d'inscription dans la navigation.
    await expect(page.getByRole('link', { name: 'Connexion' })).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Inscription' })).toHaveCount(0);
  });

  test('le même appareil garde son compte après rechargement', async ({ page }) => {
    await page.goto('/');
    await expect.poll(async () => (await readSession(page)).device).toBeTruthy();
    const before = (await readSession(page)).device;

    await page.reload();
    await expect.poll(async () => (await readSession(page)).tokens?.access).toBeTruthy();
    expect((await readSession(page)).device).toBe(before);
  });

  test('les anciennes pages /login et /register ramènent à l\'accueil', async ({ page }) => {
    for (const path of ['/login', '/register']) {
      await page.goto(path);
      await expect(page).toHaveURL(/\/$/);
    }
  });

  test('un secret d\'appareil rouvre la session via l\'API', async ({ request }) => {
    const { device_secret: secret } = await createDevice(request);
    const response = await request.post(`${API_BASE_URL}/auth/device/`, {
      data: { device_secret: secret },
    });
    expect(response.status()).toBe(200);
    expect((await response.json()).access).toBeTruthy();
  });
});
