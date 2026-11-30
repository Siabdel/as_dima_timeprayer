<script setup>
// Composant racine : navbar Bootstrap, zone de contenu (router-view) et footer sobre.
// Le lecteur audio du Coran est monté ICI (une seule fois, jamais démonté en
// naviguant) : l'état vit dans le store Pinia « quranPlayer ».
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from './stores/auth';
import { useFlashStore } from './stores/flash';
import { useQuranPlayerStore } from './stores/quranPlayer';
import { initAdhanPushListener } from './services/adhanAudio';
import { initPwaInstall } from './services/pwaInstall';
import InstallPrompt from './components/InstallPrompt.vue';
import AudioPlayer from './components/AudioPlayer.vue';

const router = useRouter();
const auth = useAuthStore();
const flash = useFlashStore();
const quranPlayer = useQuranPlayerStore();

const currentYear = new Date().getFullYear();

// Vrai si des tokens sont présents (session considérée active).
const isAuthenticated = computed(() => auth.isAuthenticated);

// Déconnexion : purge du store puis retour à la page de connexion.
function handleLogout() {
  auth.logout();
  router.push({ name: 'login' });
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
            <!-- Réglages : toujours visible (redirige vers la connexion si besoin) -->
            <li class="nav-item">
              <router-link class="nav-link" to="/settings">Réglages</router-link>
            </li>
          </ul>

          <!-- Zone de session -->
          <ul class="navbar-nav align-items-xl-center">
            <template v-if="!isAuthenticated">
              <li class="nav-item">
                <router-link class="nav-link" to="/login">Connexion</router-link>
              </li>
              <li class="nav-item">
                <router-link class="nav-link" to="/register">Inscription</router-link>
              </li>
            </template>
            <template v-else>
              <li class="nav-item">
                <span class="navbar-text pc-nav-email me-xl-2" :title="auth.user?.email">
                  {{ auth.user?.email }}
                </span>
              </li>
              <li class="nav-item mt-2 mt-xl-0">
                <button class="btn btn-outline-light btn-sm" type="button" @click="handleLogout">
                  Déconnexion
                </button>
              </li>
            </template>
          </ul>
        </div>
      </div>
    </nav>

    <!-- Contenu des pages -->
    <main class="container py-4 flex-grow-1">
      <!-- Confirmation d'une action (ex. compte créé) : annoncée aux lecteurs d'écran -->
      <div
        v-if="flash.message"
        class="alert d-flex align-items-start gap-2"
        :class="`alert-${flash.message.type}`"
        role="status"
      >
        <span class="flex-grow-1">{{ flash.message.text }}</span>
        <button type="button" class="btn-close" aria-label="Fermer" @click="flash.clear()"></button>
      </div>
      <InstallPrompt />
      <router-view />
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

    <!-- Élément <audio> UNIQUE de l'application : invisible, rendu au niveau
         racine (jamais démonté en naviguant), piloté par le store. -->
    <audio ref="audioEl" preload="metadata" crossorigin="anonymous" class="d-none"></audio>
  </div>
</template>

<style scoped>
.pc-brand { display: flex; align-items: center; }
.pc-brand-text { display: flex; flex-direction: column; line-height: 1.05; }
.pc-brand-name { font-family: 'Amiri', serif; font-weight: 700; font-size: 1.55rem; letter-spacing: 0.01em; }
.pc-brand img { filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.25)); }
.pc-brand-company { font-size: 0.72rem; font-weight: 400; letter-spacing: 0.02em; opacity: 0.95; }
</style>
