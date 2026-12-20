<script setup>
// Connexion administrateur (e-mail + mot de passe). Le grand public n'en a
// pas besoin : chaque appareil a son compte anonyme. Après connexion, l'admin
// voit dans les Réglages les réglages avancés et le QR code d'invitation.
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import { useFlashStore } from '../stores/flash';

const router = useRouter();
const auth = useAuthStore();
const flash = useFlashStore();

const email = ref('');
const password = ref('');
const loading = ref(false);
const error = ref('');

async function submit() {
  error.value = '';
  loading.value = true;
  try {
    await auth.login(email.value.trim(), password.value);
    password.value = '';
    flash.show('Connecté en tant qu’administrateur.');
    router.push({ name: 'settings', hash: '#invitation' });
  } catch (e) {
    const status = e?.response?.status;
    if (!e?.response) error.value = 'Serveur injoignable. Vérifiez votre connexion.';
    else if (status === 401 || status === 400) {
      // Message du backend, en français (« réservée aux administrateurs »
      // ou identifiants refusés) ; le code d'erreur reste générique.
      const message = e.response.data?.error?.message || '';
      error.value = /administrateur/i.test(message)
        ? 'La connexion est réservée aux administrateurs.'
        : 'E-mail ou mot de passe incorrect.';
    } else if (status === 429) error.value = 'Trop de tentatives, réessayez dans un moment.';
    else error.value = 'Connexion impossible pour le moment.';
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="card shadow-sm mx-auto pc-login">
    <div class="card-body p-4">
      <template v-if="auth.isStaff">
        <h1 class="h4 mb-3">Connecté</h1>
        <p class="mb-3">Vous êtes connecté en tant qu’administrateur ({{ auth.user?.email }}).</p>
        <div class="d-flex flex-wrap gap-2">
          <router-link class="btn btn-success" :to="{ name: 'settings', hash: '#invitation' }">
            <i class="bi bi-qr-code me-1" aria-hidden="true"></i>QR code d’invitation (Réglages)
          </router-link>
          <button class="btn btn-outline-secondary" type="button" @click="auth.logout()">
            Déconnexion
          </button>
        </div>
      </template>
      <template v-else>
        <h1 class="h4 mb-1">Connexion</h1>
        <p class="small text-muted mb-3">
          Réservée aux administrateurs. Sans compte, l’application fonctionne
          normalement sur cet appareil.
        </p>
        <form novalidate @submit.prevent="submit">
          <div class="mb-3">
            <label for="login-email" class="form-label">E-mail</label>
            <input id="login-email" v-model="email" type="email" class="form-control"
                   autocomplete="username" required />
          </div>
          <div class="mb-3">
            <label for="login-password" class="form-label">Mot de passe</label>
            <input id="login-password" v-model="password" type="password" class="form-control"
                   autocomplete="current-password" required />
          </div>
          <div v-if="error" class="alert alert-danger py-2" role="alert">{{ error }}</div>
          <button class="btn btn-success w-100" type="submit"
                  :disabled="loading || !email || !password">
            <span v-if="loading" class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>
            Se connecter
          </button>
        </form>
      </template>
    </div>
  </div>
</template>

<style scoped>
.pc-login {
  max-width: 26rem;
}
</style>
