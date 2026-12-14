<script setup>
// ===========================================================================
// InstallAppCard : section « Installer l'application » des Réglages.
// Toujours accessible, même après « Plus tard » sur la bannière d'accueil :
// - app déjà installée : simple confirmation ;
// - installation possible (Android natif ou étapes iPhone) : InstallPrompt ;
// - sinon (boîte native déjà refusée, navigateur sans support) : indication
//   générale par le menu du navigateur.
// ===========================================================================
import { installState, installAvailable } from '../services/pwaInstall';
import InstallPrompt from './InstallPrompt.vue';
</script>

<template>
  <div class="card shadow-sm mb-4" data-testid="install-app-card">
    <div class="card-body p-4">
      <h2 class="h6 text-uppercase text-muted mb-3">
        <i class="bi bi-phone me-1" aria-hidden="true"></i>Installer l'application
      </h2>
      <p v-if="installState.isStandalone" class="mb-0">
        <i class="bi bi-check-circle-fill text-success me-1" aria-hidden="true"></i>
        Salawat est installée sur cet appareil.
      </p>
      <InstallPrompt v-else-if="installAvailable()" inline />
      <p v-else class="small text-muted mb-0">
        Ouvrez le menu du navigateur (<strong>⋮</strong> ou <strong>⋯</strong>), puis
        <strong>« Installer l'application »</strong> ou <strong>« Ajouter à l'écran d'accueil »</strong>.
        Sur iPhone, utilisez Safari : <strong>Partager</strong> → <strong>« Sur l'écran d'accueil »</strong>.
      </p>
    </div>
  </div>
</template>
