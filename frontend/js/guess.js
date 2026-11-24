// InstaVibe — Guess Game Component (Local Only) — UI/UX v2.1 §7.2

export const GUESS_OPTIONS = {
  peakHour: ['Morning (6-11 AM)', 'Afternoon (12-5 PM)', 'Prime (6-9 PM)', 'Late Night (10 PM-2 AM)'],
  hashtags: ['None (0)', 'Minimal (1-3)', 'Balanced (4-10)', 'Hoarder (11+)'],
  topEmoji: ['Sparkles', 'Heart', 'Fire', 'Laugh', 'Skull', 'Camera'],
};

export class GuessGame {
  constructor(vibeId, onSave) {
    this.vibeId = vibeId;
    this.storageKey = `guess:${vibeId}`;
    this.onSave = onSave;
    this.guesses = this.load() || {
      peakHour: null,
      hashtags: null,
      topEmoji: null,
    };
    this.dismissed = false;
  }

  load() {
    try {
      const raw = localStorage.getItem(this.storageKey);
      if (raw) return JSON.parse(raw);
    } catch {}
    return null;
  }

  save() {
    try {
      localStorage.setItem(this.storageKey, JSON.stringify(this.guesses));
      if (typeof this.onSave === 'function') {
        this.onSave(this.guesses);
      }
    } catch {}
  }

  render(container) {
    if (this.dismissed) {
      container.innerHTML = '';
      return;
    }

    container.innerHTML = `
      <div class="print-frame" style="width:100%; max-width:340px; margin:0 auto; padding:14px; background:var(--surface); border:1px solid var(--line); border-radius:10px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
          <span style="font-family:var(--font-mono); font-size:11px; letter-spacing:0.06em; color:var(--stamp); text-transform:uppercase;">
            Guess while you wait
          </span>
          <button id="btn-dismiss-guess" style="font-size:14px; color:var(--muted); padding:2px;" aria-label="Dismiss guess game">✕</button>
        </div>

        <!-- Question 1: Peak hour -->
        <div style="margin-bottom:12px;">
          <div style="font-size:12px; color:var(--muted); margin-bottom:6px;">Peak drop time</div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px;">
            ${GUESS_OPTIONS.peakHour
              .map(
                (h) => `
              <button class="guess-chip-btn ${this.guesses.peakHour === h ? 'active' : ''}" data-category="peakHour" data-value="${h}">
                ${h.split(' ')[0]}
              </button>
            `
              )
              .join('')}
          </div>
        </div>

        <!-- Question 2: Hashtag count -->
        <div style="margin-bottom:12px;">
          <div style="font-size:12px; color:var(--muted); margin-bottom:6px;">Hashtag stack</div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px;">
            ${GUESS_OPTIONS.hashtags
              .map(
                (ht) => `
              <button class="guess-chip-btn ${this.guesses.hashtags === ht ? 'active' : ''}" data-category="hashtags" data-value="${ht}">
                ${ht}
              </button>
            `
              )
              .join('')}
          </div>
        </div>

        <!-- Question 3: Emoji -->
        <div>
          <div style="font-size:12px; color:var(--muted); margin-bottom:6px;">Go-to emoji</div>
          <div style="display:flex; justify-content:space-between; gap:4px;">
            ${GUESS_OPTIONS.topEmoji
              .map(
                (em) => `
              <button class="guess-emoji-btn ${this.guesses.topEmoji === em ? 'active' : ''}" data-category="topEmoji" data-value="${em}">
                ${em}
              </button>
            `
              )
              .join('')}
          </div>
        </div>
      </div>
    `;

    // Chip styling & click events
    container.querySelectorAll('.guess-chip-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const cat = btn.getAttribute('data-category');
        const val = btn.getAttribute('data-value');
        this.guesses[cat] = val;
        this.save();
        this.render(container);
      });
    });

    container.querySelectorAll('.guess-emoji-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const cat = btn.getAttribute('data-category');
        const val = btn.getAttribute('data-value');
        this.guesses[cat] = val;
        this.save();
        this.render(container);
      });
    });

    const dismissBtn = container.querySelector('#btn-dismiss-guess');
    if (dismissBtn) {
      dismissBtn.addEventListener('click', () => {
        this.dismissed = true;
        container.innerHTML = '';
      });
    }
  }
}
