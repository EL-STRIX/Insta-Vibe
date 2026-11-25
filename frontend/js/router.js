// InstaVibe — Hash Router — TRD §10, UI/UX v2.1 §14

export class Router {
  constructor(routes) {
    this.routes = routes;
    this.currentView = null;
    window.addEventListener('hashchange', () => this.handleRoute());
  }

  init() {
    this.handleRoute();
  }

  navigate(hash) {
    const targetHash = hash.startsWith('#') ? hash : `#${hash}`;
    if (window.location.hash === targetHash) {
      this.handleRoute();
    } else {
      window.location.hash = targetHash;
    }
  }

  handleRoute() {
    const hash = window.location.hash.slice(1) || '/';
    for (const [pattern, viewFactory] of Object.entries(this.routes)) {
      const regexPattern = pattern.replace(/:([a-zA-Z0-9_]+)/g, '([^/]+)');
      const match = hash.match(new RegExp(`^${regexPattern}$`));
      if (match) {
        const params = match.slice(1);
        if (this.currentView && typeof this.currentView.destroy === 'function') {
          this.currentView.destroy();
        }
        this.currentView = viewFactory(...params);
        return;
      }
    }
    // Default fallback to landing
    if (hash !== '/') {
      this.navigate('/');
    }
  }
}
