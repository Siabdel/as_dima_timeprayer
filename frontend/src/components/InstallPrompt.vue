<script setup>
// Invitation à installer l'application (écran d'accueil du téléphone).
// Android / Chrome : bouton « Installer » (boîte native). iPhone : étapes Safari.
// Prop « inline » : version affichée dans les Réglages, toujours visible (même
// après « Plus tard ») et sans bouton « Plus tard ».
import { computed } from 'vue';
import { installState, installAvailable, promptInstall, dismissInstall } from '../services/pwaInstall';

const props = defineProps({ inline: { type: Boolean, default: false } });

const visible = computed(() => installAvailable() && (props.inline || !installState.dismissed));
const showIosSteps = computed(() => installState.isIos && !installState.canPrompt);
const openInSafari = computed(() => showIosSteps.value && installState.iosBrowser === 'inapp');

async function install() {
  const result = await promptInstall();
  if (result === 'dismissed' && !props.inline) dismissInstall();
}
</script>

<template>
  <div v-if="visible" class="pc-install alert d-flex align-items-start gap-3 mb-3" role="region"
       aria-label="Installer l'application">
    <img src="/icons/icon-192.png" alt="" class="pc-install-icon" width="48" height="48" />
    <div class="flex-grow-1">
      <p class="fw-semibold mb-1">Installer Salawat sur votre téléphone</p>
      <p v-if="!showIosSteps" class="small mb-2">
        Accès direct depuis l'écran d'accueil, plein écran et rappels de prière.
      </p>
      <p v-else-if="openInSafari" class="small mb-2">
        Ce navigateur intégré ne permet pas d'installer l'application. Touchez le menu
        <strong>⋯</strong> (ou l'icône boussole), puis <strong>« Ouvrir dans Safari »</strong> ;
        vous pourrez ensuite l'installer.
      </p>
      <template v-else>
        <ol class="small mb-2 ps-3">
          <li>
            Touchez <i class="bi bi-box-arrow-up" aria-hidden="true"></i>
            <strong>Partager</strong> (en bas de Safari, ou en haut selon le navigateur).
          </li>
          <li>Faites défiler, puis touchez <strong>« Sur l'écran d'accueil »</strong>.</li>
          <li>Touchez <strong>Ajouter</strong>, puis ouvrez Salawat depuis son icône.</li>
        </ol>
        <p class="small mb-2">
          Les rappels de prière sur iPhone ne fonctionnent qu'avec l'application installée
          (iOS 16.4 ou plus récent).
        </p>
      </template>
      <div class="d-flex gap-2">
        <button v-if="!showIosSteps" type="button" class="btn btn-sm btn-pc-green" @click="install">
          <i class="bi bi-download me-1" aria-hidden="true"></i>Installer
        </button>
        <button v-if="!inline" type="button" class="btn btn-sm btn-outline-secondary" @click="dismissInstall">
          Plus tard
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pc-install {
  background: rgba(20, 116, 111, 0.1);
  border: 1px solid rgba(20, 116, 111, 0.3);
  color: #0e4f4b;
}
.pc-install-icon {
  border-radius: 12px;
  flex: 0 0 auto;
}
</style>
