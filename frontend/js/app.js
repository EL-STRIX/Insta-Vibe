// InstaVibe — Main Application Entry Point — UI/UX v2.1 §14, TRD §10

import { Router } from './router.js';
import { renderLanding } from './views/landing.js';
import { renderScan } from './views/scan.js';
import { renderVibe } from './views/vibe.js';
import { renderBattle } from './views/battle.js';

function bootstrap() {
  const appContainer = document.getElementById('app');
  if (!appContainer) {
    console.error('InstaVibe: #app container element not found');
    return;
  }

  const routes = {
    '/': () => renderLanding(appContainer, router),
    '/scan/:id': (id) => renderScan(appContainer, router, id),
    '/vibe/:id': (id) => renderVibe(appContainer, router, id),
    '/battle/:vibeA/:vibeB': (vibeA, vibeB) => renderBattle(appContainer, router, vibeA, vibeB),
  };

  const router = new Router(routes);
  router.init();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', bootstrap);
} else {
  bootstrap();
}
