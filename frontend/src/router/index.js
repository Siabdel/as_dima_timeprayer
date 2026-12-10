// Configuration du routeur (Vue Router 4, mode history).
import { createRouter, createWebHistory } from 'vue-router';

import PrayerTimesView from '../views/PrayerTimesView.vue';
import QuranView from '../views/QuranView.vue';
import SurahView from '../views/SurahView.vue';
import ToolsView from '../views/ToolsView.vue';
import CalendarView from '../views/CalendarView.vue';
import RamadanView from '../views/RamadanView.vue';
import LibraryView from '../views/LibraryView.vue';
import SettingsView from '../views/SettingsView.vue';

const routes = [
  { path: '/', name: 'prayer-times', component: PrayerTimesView },
  { path: '/quran', name: 'quran', component: QuranView },
  // Lecture d'une sourate : /quran/1, /quran/2, ... (étapes 4-5, Coran)
  { path: '/quran/:number', name: 'surah', component: SurahView },
  { path: '/tools', name: 'tools', component: ToolsView },
  // Calendrier des fêtes islamiques et marocaines (public)
  { path: '/calendar', name: 'calendar', component: CalendarView },
  // Ramadan : horaires jour par jour, Imsak, rupture, dates clés (public)
  { path: '/ramadan', name: 'ramadan', component: RamadanView },
  // Cahier de douâas et hadiths du Prophète ﷺ (public)
  { path: '/library', name: 'library', component: LibraryView },
  {
    path: '/settings',
    name: 'settings',
    component: SettingsView,
  },
  // Plus de connexion ni d'inscription : chaque appareil a son compte
  // anonyme. Les anciens liens ramènent à l'accueil.
  { path: '/login', redirect: '/' },
  { path: '/register', redirect: '/' },
  // Route inconnue : retour à l'accueil
  { path: '/:pathMatch(.*)*', redirect: '/' },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

export default router;
