// InstaVibe — Scan Developing View Placeholder (Phase 10 Foundation) — UI/UX v2.1 §7

export function renderScan(container, router, vibeId) {
  container.innerHTML = `
    <header class="app-header">
      <button id="btn-back" class="theme-pill-btn">← Back</button>
      <span class="mono" style="font-size:13px; color:var(--muted)">Developing</span>
    </header>
    <main style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:20px; text-align:center; gap:16px;">
      <div style="width:140px; height:140px; border-radius:10px; background:var(--surface-2); display:flex; align-items:center; justify-content:center; border:1px solid var(--line);">
        <span class="mono" style="color:var(--muted); font-size:12px;">PHOTO</span>
      </div>
      <div class="mono" style="font-size:15px; color:var(--ink);">Reading the grid...</div>
      <div class="mono" style="font-size:13px; color:var(--stamp);">1 / 7</div>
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
