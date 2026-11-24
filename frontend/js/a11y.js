// InstaVibe — Accessibility, Sound, & Haptic Feedback Utilities — UI/UX v2.1 §5, §13

import { settingsManager } from './settings.js';

export function vibrate(pattern) {
  if (!settingsManager.settings.haptics) return;
  if (typeof navigator !== 'undefined' && 'vibrate' in navigator) {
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

// Zero-dependency Web Audio API synthesizer for optional tactile clicks & chimes
// Sound is OFF by default per UI/UX §5 ("Sound: Off by default. Optional shutter click, paper tick, soft chime; one mute control")
class SoundSynthesizer {
  constructor() {
    this.ctx = null;
  }

  _init() {
    if (!this.ctx && typeof window !== 'undefined') {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        this.ctx = new AudioCtx();
      }
    }
  }

  shutter() {
    if (!settingsManager.settings.sound) return;
    try {
      this._init();
      if (!this.ctx) return;
      if (this.ctx.state === 'suspended') this.ctx.resume();

      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      const now = this.ctx.currentTime;

      osc.type = 'triangle';
      osc.frequency.setValueAtTime(140, now);
      osc.frequency.exponentialRampToValueAtTime(35, now + 0.045);

      gain.gain.setValueAtTime(0.28, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.045);

      osc.connect(gain);
      gain.connect(this.ctx.destination);

      osc.start(now);
      osc.stop(now + 0.045);
    } catch {}
  }

  tick() {
    if (!settingsManager.settings.sound) return;
    try {
      this._init();
      if (!this.ctx) return;
      if (this.ctx.state === 'suspended') this.ctx.resume();

      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      const now = this.ctx.currentTime;

      osc.type = 'sine';
      osc.frequency.setValueAtTime(750, now);

      gain.gain.setValueAtTime(0.12, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.015);

      osc.connect(gain);
      gain.connect(this.ctx.destination);

      osc.start(now);
      osc.stop(now + 0.015);
    } catch {}
  }

  chime() {
    if (!settingsManager.settings.sound) return;
    try {
      this._init();
      if (!this.ctx) return;
      if (this.ctx.state === 'suspended') this.ctx.resume();

      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      const now = this.ctx.currentTime;

      osc.type = 'sine';
      osc.frequency.setValueAtTime(587.33, now); // D5 pitch

      gain.gain.setValueAtTime(0.2, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);

      osc.connect(gain);
      gain.connect(this.ctx.destination);

      osc.start(now);
      osc.stop(now + 0.35);
    } catch {}
  }
}

export const sound = new SoundSynthesizer();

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
