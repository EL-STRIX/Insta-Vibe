// InstaVibe — Local Settings & Preference Manager — UI/UX v2.1 §10.5

import { STORAGE_KEYS, THEMES, TONES } from './constants.js';

const DEFAULT_SETTINGS = {
  theme: THEMES.DARK,
  tone: TONES.WHOLESOME,
  haptics: true,
  sound: false,
  reducedMotion: 'auto', // 'auto' | 'reduce'
};

export class SettingsManager {
  constructor() {
    this.settings = this.load();
    this.applyTheme(this.settings.theme);
    this.applyReducedMotion(this.settings.reducedMotion);
  }

  load() {
    try {
      const raw = localStorage.getItem(STORAGE_KEYS.SETTINGS);
      if (raw) {
        return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) };
      }
    } catch {
      // Fallback on privacy-restricted storage
    }
    return { ...DEFAULT_SETTINGS };
  }

  save(newSettings) {
    this.settings = { ...this.settings, ...newSettings };
    try {
      localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(this.settings));
    } catch {}
    if (newSettings.theme !== undefined) {
      this.applyTheme(this.settings.theme);
    }
    if (newSettings.reducedMotion !== undefined) {
      this.applyReducedMotion(this.settings.reducedMotion);
    }
  }

  applyTheme(theme) {
    if (typeof document === 'undefined') return;
    const root = document.documentElement;
    if (theme === THEMES.PAPER) {
      root.setAttribute('data-theme', 'paper');
    } else if (theme === THEMES.DARK) {
      root.removeAttribute('data-theme');
    } else {
      root.setAttribute('data-theme', 'auto');
    }
  }

  applyReducedMotion(motion) {
    if (typeof document === 'undefined') return;
    const root = document.documentElement;
    if (motion === 'reduce') {
      root.setAttribute('data-reduced-motion', 'reduce');
    } else {
      root.removeAttribute('data-reduced-motion');
    }
  }

  isReducedMotion() {
    if (this.settings.reducedMotion === 'reduce') return true;
    if (typeof window !== 'undefined' && window.matchMedia) {
      return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }
    return false;
  }

  toggleTheme() {
    const current = this.settings.theme;
    let next = THEMES.PAPER;
    if (current === THEMES.PAPER) next = THEMES.DARK;
    else if (current === THEMES.DARK) next = THEMES.PAPER;
    this.save({ theme: next });
    return next;
  }
}

export const settingsManager = new SettingsManager();
