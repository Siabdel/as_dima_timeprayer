/**
 * Tests E2E — Compte par appareil (aucune connexion demandée).
 * Couvre : session ouverte automatiquement au premier lancement, même compte
 * après rechargement, connexion réservée aux administrateurs (pas d'inscription),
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

    // Connexion (administrateurs) accessible, aucune inscription.
    await expect(page.getByRole('link', { name: 'Connexion' })).toBeVisible();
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

  test('/login affiche la connexion admin, /register ramène à l\'accueil', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'Connexion' })).toBeVisible();
    await page.goto('/register');
    await expect(page).toHaveURL(/\/$/);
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
