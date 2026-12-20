// Point d'entrée de l'application « Prière & Coran » (Vue 3 + Pinia + Vue Router).
import { createApp } from 'vue';
import { createPinia } from 'pinia';

// Styles : Bootstrap 5, icônes Bootstrap, puis notre thème Sass personnalisé.
import 'bootstrap/dist/css/bootstrap.min.css';
import 'bootstrap-icons/font/bootstrap-icons.css';
import './assets/styles/main.scss';

import App from './App.vue';
import router from './router';
import { useAuthStore } from './stores/auth';
import { captureInviteFromUrl } from './api/client';

// JavaScript de Bootstrap (collapse de la navbar, etc.) — bundle Popper inclus.
import 'bootstrap/dist/js/bootstrap.bundle.min.js';

const app = createApp(App);

// Pinia d'abord : le garde du routeur utilise le store « auth ».
app.use(createPinia());
app.use(router);

// Session de l'appareil (aucune connexion demandée) :
//  - premier lancement : on attend le compte anonyme avant de monter l'app,
//    pour que les pages chargent tout de suite les réglages du compte —
//    au plus quelques secondes, l'app reste utilisable hors ligne ;
//  - lancements suivants : montage immédiat, renouvellement en arrière-plan.
async function start() {
  // Lien d'invitation (QR code) : code gardé pour la création du compte.
  captureInviteFromUrl();
  const auth = useAuthStore();
  const session = auth.ensureSession().catch(() => null);
  // Profil (is_staff) : menu « Déconnexion » et QR des Réglages pour les admins.
  session.then((tokens) => tokens && auth.fetchMe()).catch(() => null);
  if (!auth.isAuthenticated) {
    await Promise.race([session, new Promise((resolve) => setTimeout(resolve, 5000))]);
  }

  app.mount('#app');

  // Le routeur a lu l'adresse avant captureInviteFromUrl : on retire le
  // code d'invitation de la barre d'adresse une fois la navigation prête.
  router.isReady().then(() => {
    const { invite, ...query } = router.currentRoute.value.query;
    if (invite !== undefined) router.replace({ query });
  });

  // Écran de démarrage (index.html) : masqué une fois l'application montée.
  window.__pcHideSplash?.();
}

start();
