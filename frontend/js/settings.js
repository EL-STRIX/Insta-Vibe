// InstaVibe — Local Settings & Preference Manager — UI/UX v2.1 §10.5

import { STORAGE_KEYS, THEMES, TONES } from './constants.js';

const DEFAULT_SETTINGS = {
  theme: THEMES.DARK,
  tone: TONES.WHOLESOME,
  haptics: true,
  sound: false,
  reducedMotion: 'auto',
};

export class SettingsManager {
  constructor() {
    this.settings = this.load();
    this.applyTheme(this.settings.theme);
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
    this.applyTheme(this.settings.theme);
  }

  applyTheme(theme) {
    const root = document.documentElement;
    if (theme === THEMES.PAPER) {
      root.setAttribute('data-theme', 'paper');
    } else if (theme === THEMES.DARK) {
      root.removeAttribute('data-theme');
    } else {
      root.setAttribute('data-theme', 'auto');
    }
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
