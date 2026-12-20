<script setup>
// Composant racine : navbar Bootstrap, zone de contenu (router-view) et footer sobre.
// Le lecteur audio du Coran est monté ICI (une seule fois, jamais démonté en
// naviguant) : l'état vit dans le store Pinia « quranPlayer ».
import { onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useFlashStore } from './stores/flash';
import { useAuthStore } from './stores/auth';
import { useQuranPlayerStore } from './stores/quranPlayer';
import {
  initAdhanPushListener,
  pendingAdhan,
  playPendingAdhan,
  dismissPendingAdhan,
} from './services/adhanAudio';
import { initPwaInstall } from './services/pwaInstall';
import InstallPrompt from './components/InstallPrompt.vue';
import AudioPlayer from './components/AudioPlayer.vue';

const route = useRoute();
const router = useRouter();
const flash = useFlashStore();
const auth = useAuthStore();
const quranPlayer = useQuranPlayerStore();

const currentYear = new Date().getFullYear();

// Déconnexion admin : retour au compte anonyme de l'appareil, puis accueil.
async function handleLogout() {
  await auth.logout();
  flash.show('Déconnecté : l’appareil reprend son compte habituel.', 'info');
  router.push('/');
}

// Élément <audio> unique de l'application : rendu au niveau racine, il
// persiste en naviguant. Le store s'y attache une fois au montage.
const audioEl = ref(null);
onMounted(() => {
  quranPlayer.attachAudioElement(audioEl.value);
  // Notifications push : le service worker transmet { type: 'PLAY_ADHAN',
  // soundUrl } — on joue le son d'Adhan dans cette fenêtre (un SW ne peut
  // pas jouer d'audio lui-même). Aucun effet hors notifications Adhan.
  initAdhanPushListener();
  initPwaInstall();
});
</script>

<template>
  <div class="d-flex flex-column min-vh-100">
    <!-- Navigation principale -->
    <nav
      class="navbar navbar-expand-xl navbar-dark bg-ma-red shadow-sm"
      aria-label="Navigation principale"
    >
      <div class="container">
        <router-link class="navbar-brand pc-brand" to="/">
          <img src="/icons/dimatlas-logo.svg" alt="" width="36" height="36" class="me-2" />
          <span class="pc-brand-text">
            <span class="pc-brand-name">Salawat</span>
            <small class="pc-brand-company">DimAtlas Digital Solutions</small>
          </span>
        </router-link>

        <!-- Bouton burger (mobile), piloté par le JS de Bootstrap -->
        <button
          class="navbar-toggler"
          type="button"
          data-bs-toggle="collapse"
          data-bs-target="#main-nav"
          aria-controls="main-nav"
          aria-expanded="false"
          aria-label="Basculer la navigation"
        >
          <span class="navbar-toggler-icon"></span>
        </button>

        <div id="main-nav" class="collapse navbar-collapse">
          <!-- Liens principaux -->
          <ul class="navbar-nav me-auto">
            <li class="nav-item">
              <router-link class="nav-link" to="/">Horaires</router-link>
            </li>
            <li class="nav-item">
              <router-link class="nav-link" to="/quran">Coran</router-link>
            </li>
            <li class="nav-item">
              <router-link class="nav-link" to="/tools">Outils</router-link>
            </li>
            <li class="nav-item">
              <router-link class="nav-link" to="/calendar">Calendrier</router-link>
            </li>
            <li class="nav-item">
              <router-link class="nav-link" to="/ramadan">Ramadan</router-link>
            </li>
            <li class="nav-item">
              <router-link class="nav-link" to="/library">Douâa &amp; Hadiths</router-link>
            </li>
            <!-- Réglages : toujours visible (compte de l'appareil, sans connexion) -->
            <li class="nav-item">
              <router-link class="nav-link" to="/settings">Réglages</router-link>
            </li>
          </ul>

          <!-- Session : connexion réservée aux administrateurs -->
          <ul class="navbar-nav align-items-xl-center">
            <template v-if="auth.isStaff">
              <li class="nav-item">
                <router-link class="nav-link" to="/invite">
                  <i class="bi bi-qr-code me-1" aria-hidden="true"></i>Inviter
                </router-link>
              </li>
              <li class="nav-item mt-2 mt-xl-0 ms-xl-2">
                <button class="btn btn-outline-light btn-sm" type="button" @click="handleLogout">
                  Déconnexion
                </button>
              </li>
            </template>
            <li v-else class="nav-item">
              <router-link class="nav-link" to="/login">Connexion</router-link>
            </li>
          </ul>
        </div>
      </div>
    </nav>

    <!-- Contenu des pages -->
    <main class="container py-4 flex-grow-1">
      <!-- Confirmation d'une action : annoncée aux lecteurs d'écran -->
      <div
        v-if="flash.message"
        class="alert d-flex align-items-start gap-2"
        :class="`alert-${flash.message.type}`"
        role="status"
      >
        <span class="flex-grow-1">{{ flash.message.text }}</span>
        <button type="button" class="btn-close" aria-label="Fermer" @click="flash.clear()"></button>
      </div>
      <!-- Application sur invitation : nouvel appareil sans code valide -->
      <div v-if="auth.inviteRequired && !auth.isAuthenticated && route.name !== 'login'"
           class="card shadow-sm mx-auto text-center pc-invite-gate" role="alert">
        <div class="card-body p-4">
          <i class="bi bi-envelope-paper-heart fs-1 text-success" aria-hidden="true"></i>
          <h1 class="h4 mt-2">Application sur invitation</h1>
          <p class="mb-2">
            Pour utiliser Salawat sur cet appareil, scannez le QR code d'invitation
            ou ouvrez le lien qu'on vous a partagé.
          </p>
          <p class="small text-muted mb-0">
            Un lien d'invitation n'est valable que quelques jours : s'il a expiré,
            demandez-en un nouveau à la personne qui vous l'a envoyé.
          </p>
          <router-link class="d-inline-block small mt-3" to="/login">
            Administrateur ? Se connecter
          </router-link>
        </div>
      </div>
      <template v-else>
        <!-- Bannière masquée dans les Réglages, qui ont leur propre section -->
        <InstallPrompt v-if="route.name !== 'settings'" />
        <router-view />
      </template>
    </main>

    <!-- Footer : éditeur, auteur ; aucun suivi, aucune publicité -->
    <footer class="pc-footer py-3 text-center">
      <small class="d-block">
        © {{ currentYear }} DimAtlas Digital Solutions ·
        <a href="https://dimatlas.com" target="_blank" rel="noopener">dimatlas.com</a>
      </small>
      <small class="d-block">Auteur : Abdelaziz Sadquaoui</small>
      <small class="d-block mt-1">Salawat · Prière &amp; Coran — sans publicité, respectueux de votre vie privée</small>
    </footer>

    <!-- Lecteur audio du Coran : barre fixe en bas, visible pendant la lecture.
         L'état vit dans le store → la lecture continue d'une page à l'autre. -->
    <AudioPlayer v-if="quranPlayer.audioUrl" />

    <!-- Adhan refusé par le navigateur (aucun geste récent) : un toucher suffit -->
    <div v-if="pendingAdhan" class="pc-adhan-pending shadow" role="alertdialog"
         aria-label="Heure de la prière">
      <button type="button" class="btn btn-lg pc-adhan-play" @click="playPendingAdhan">
        <i class="bi bi-volume-up-fill me-2" aria-hidden="true"></i>Écouter l'Adhan
      </button>
      <button type="button" class="btn-close btn-close-white ms-2" aria-label="Fermer"
              @click="dismissPendingAdhan"></button>
    </div>

    <!-- Élément <audio> UNIQUE de l'application : invisible, rendu au niveau
         racine (jamais démonté en naviguant), piloté par le store. -->
    <audio ref="audioEl" preload="metadata" crossorigin="anonymous" class="d-none"></audio>
  </div>
</template>

<style scoped>
.pc-invite-gate {
  max-width: 32rem;
}
.pc-adhan-pending {
  position: fixed;
  left: 50%;
  bottom: 6rem;
  transform: translateX(-50%);
  z-index: 1080;
  display: flex;
  align-items: center;
  padding: 0.6rem 0.9rem;
  border-radius: 999px;
  background: #075A33;
  border: 2px solid #C9A14A;
  max-width: calc(100vw - 32px);
}

.pc-adhan-play {
  color: #fff;
  font-weight: 600;
  white-space: nowrap;
}

.pc-adhan-play:hover,
.pc-adhan-play:focus {
  color: #F3D98B;
}

.pc-brand { display: flex; align-items: center; }
.pc-brand-text { display: flex; flex-direction: column; line-height: 1.05; }
.pc-brand-name { font-family: 'Amiri', serif; font-weight: 700; font-size: 1.55rem; letter-spacing: 0.01em; }
.pc-brand img { filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.25)); }
.pc-brand-company { font-size: 0.72rem; font-weight: 400; letter-spacing: 0.02em; opacity: 0.95; }
</style>
