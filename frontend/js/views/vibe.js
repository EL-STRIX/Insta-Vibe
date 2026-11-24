// InstaVibe — Vibe Result View Placeholder (Phase 11 Foundation) — UI/UX v2.1 §9

export function renderVibe(container, router, vibeId) {
  container.innerHTML = `
    <header class="app-header">
      <button id="btn-back" class="theme-pill-btn">← Back</button>
      <span class="wordmark">The Roll</span>
    </header>
    <main style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:20px; text-align:center; gap:16px;">
      <div class="print-frame" style="width:100%; max-width:320px; padding:24px;">
        <h2 style="font-size:24px; margin-bottom:8px;">Vibe Result</h2>
        <p class="mono" style="font-size:13px; color:var(--muted);">Roll ID: ${vibeId}</p>
      </div>
    </main>
  `;

  const backBtn = container.querySelector('#btn-back');
  if (backBtn) {
    backBtn.addEventListener('click', () => router.navigate('/'));
  }

  return {
    destroy: () => {},
  };
}
