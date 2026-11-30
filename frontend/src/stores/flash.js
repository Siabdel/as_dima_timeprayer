// Store Pinia « flash » : message de confirmation affiché une fois, en haut de
// page (ex. après l'inscription), qui se ferme seul après quelques secondes.
import { defineStore } from 'pinia';

let timer = null;

export const useFlashStore = defineStore('flash', {
  state: () => ({
    /** { type: 'success' | 'info' | 'danger', text: string } ou null */
    message: null,
  }),
  actions: {
    show(text, type = 'success', durationMs = 8000) {
      this.message = { text, type };
      clearTimeout(timer);
      timer = setTimeout(() => this.clear(), durationMs);
    },
    clear() {
      clearTimeout(timer);
      this.message = null;
    },
  },
});
