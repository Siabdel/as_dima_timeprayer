<script setup>
// « Inviter » (administrateurs) : QR code du lien d'invitation courant, à
// faire scanner, copier ou partager. Le code vient de GET /auth/invitation/ ;
// le QR est généré dans le navigateur.
import { computed, onMounted, ref } from 'vue';
import QRCode from 'qrcode';
import * as authApi from '../api/auth';
import { useAuthStore } from '../stores/auth';

const auth = useAuthStore();

const invite = ref(null);
const qrDataUrl = ref('');
const error = ref('');
const copied = ref(false);
const canShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function';

const url = computed(() =>
  invite.value ? `${window.location.origin}/?invite=${invite.value.code}` : ''
);

const dateFmt = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
const fmt = (iso) => (iso ? dateFmt.format(new Date(iso)) : '');

onMounted(async () => {
  try {
    invite.value = await authApi.invitation();
    qrDataUrl.value = await QRCode.toDataURL(url.value, {
      width: 480,
      margin: 2,
      errorCorrectionLevel: 'M',
      color: { dark: '#14746F', light: '#ffffff' },
    });
  } catch (e) {
    error.value = e?.response?.status === 403 || e?.response?.status === 401
      ? 'Page réservée aux administrateurs : connectez-vous d’abord.'
      : 'Impossible de charger le code d’invitation (serveur injoignable ?).';
  }
});

async function share() {
  try {
    await navigator.share({
      title: 'Salawat — Prière & Coran',
      text: 'Assalamou alaykoum ! Voici ton invitation pour Salawat (Prière & Coran) :',
      url: url.value,
    });
  } catch {
    /* partage annulé */
  }
}

async function copy() {
  try {
    await navigator.clipboard.writeText(url.value);
    copied.value = true;
    setTimeout(() => (copied.value = false), 2500);
  } catch {
    window.prompt('Copiez ce lien :', url.value);
  }
}
</script>

<template>
  <div class="card shadow-sm mx-auto pc-invite">
    <div class="card-body p-4 text-center">
      <h1 class="h4 mb-2"><i class="bi bi-qr-code me-1" aria-hidden="true"></i>Inviter</h1>

      <div v-if="error" class="alert alert-warning text-start" role="alert">
        {{ error }}
        <router-link v-if="!auth.isStaff" class="d-block mt-2" :to="{ name: 'login' }">
          Se connecter
        </router-link>
      </div>

      <div v-else-if="!invite" class="py-4">
        <span class="spinner-border text-success" role="status" aria-label="Chargement"></span>
      </div>

      <template v-else>
        <p v-if="!invite.invite_required" class="alert alert-info small text-start">
          L’accès sur invitation est désactivé : l’application est ouverte à tous,
          ce code n’est pas exigé.
        </p>
        <p class="mb-3">
          Faites scanner ce QR code avec l’appareil photo du téléphone : il ouvre
          l’application et donne accès à un nouvel appareil.
        </p>
        <img v-if="qrDataUrl" :src="qrDataUrl" class="pc-invite-qr mb-3"
             alt="QR code du lien d'invitation" />
        <p class="pc-invite-url small">{{ url }}</p>
        <div class="d-flex flex-wrap justify-content-center gap-2 mb-3">
          <button v-if="canShare" class="btn btn-success" type="button" @click="share">
            <i class="bi bi-share me-1" aria-hidden="true"></i>Partager
          </button>
          <button class="btn btn-outline-success" type="button" @click="copy">
            <i class="bi bi-clipboard me-1" aria-hidden="true"></i>{{ copied ? 'Lien copié' : 'Copier le lien' }}
          </button>
          <a v-if="qrDataUrl" class="btn btn-outline-secondary" :href="qrDataUrl"
             download="salawat-invitation.png">
            <i class="bi bi-download me-1" aria-hidden="true"></i>Télécharger le QR
          </a>
        </div>
        <ul class="small text-muted text-start mb-0">
          <li>Prochain changement de code le <b>{{ fmt(invite.renewed_at) }}</b>.</li>
          <li>Ce lien reste accepté jusqu’au <b>{{ fmt(invite.valid_until) }}</b>.</li>
          <li>Les appareils déjà enregistrés gardent leur accès.</li>
        </ul>
      </template>
    </div>
  </div>
</template>

<style scoped>
.pc-invite {
  max-width: 32rem;
}
.pc-invite-qr {
  width: min(320px, 80vw);
  height: auto;
  border: 1px solid var(--bs-border-color);
  border-radius: 8px;
  background: #fff;
}
.pc-invite-url {
  font-family: monospace;
  word-break: break-all;
  background: var(--bs-tertiary-bg);
  padding: 0.5rem 0.75rem;
  border-radius: 4px;
}
</style>
