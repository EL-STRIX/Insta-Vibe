// InstaVibe — Main Application Entry Point — UI/UX v2.1 §14, TRD §10

import { Router } from './router.js';
import { renderLanding } from './views/landing.js';
import { renderScan } from './views/scan.js';
import { renderVibe } from './views/vibe.js';

document.addEventListener('DOMContentLoaded', () => {
  const appContainer = document.getElementById('app');

  const routes = {
    '/': () => renderLanding(appContainer, router),
    '/scan/:id': (id) => renderScan(appContainer, router, id),
    '/vibe/:id': (id) => renderVibe(appContainer, router, id),
  };

  const router = new Router(routes);
  router.init();
});
