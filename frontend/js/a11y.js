// InstaVibe — Accessibility & Haptic Feedback Utilities — UI/UX v2.1 §5, §13

import { settingsManager } from './settings.js';

export function vibrate(pattern) {
  if (!settingsManager.settings.haptics) return;
  if ('vibrate' in navigator) {
    try {
      navigator.vibrate(pattern);
    } catch {}
  }
}

export const haptics = {
  tap: () => vibrate(10),
  success: () => vibrate([12, 40, 12]),
  error: () => vibrate([30, 60, 30]),
};

export function announceLiveRegion(message, assertive = false) {
  let live = document.getElementById('a11y-live-region');
  if (!live) {
    live = document.createElement('div');
    live.id = 'a11y-live-region';
    live.className = 'sr-only';
    live.setAttribute('aria-live', assertive ? 'assertive' : 'polite');
    live.setAttribute('aria-atomic', 'true');
    document.body.appendChild(live);
  }
  // Clear and update to trigger reader announcement
  live.textContent = '';
  setTimeout(() => {
    live.textContent = message;
  }, 50);
}
