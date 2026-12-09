// InstaVibe — Accessible Bottom Sheet / Modal Component — UI/UX v2.1 §10, §14

export class Sheet {
  constructor(id, title, contentRenderer) {
    this.id = id;
    this.title = title;
    this.contentRenderer = contentRenderer;
    this.isOpen = false;
    this.backdrop = null;
    this._handleKeyDown = this._handleKeyDown.bind(this);
  }

  render() {
    let el = document.getElementById(`sheet-${this.id}`);
    if (el) {
      if (el === this.backdrop) return el;
      // Remove stale sheet from an earlier instance so fresh props/content always render
      el.parentNode?.removeChild(el);
    }

    el = document.createElement('div');
    el.id = `sheet-${this.id}`;
    el.className = 'sheet-backdrop';
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', `sheet-title-${this.id}`);

    const container = document.createElement('div');
    container.className = 'sheet-container';

    // Drag handle
    const handle = document.createElement('div');
    handle.className = 'sheet-handle';
    container.appendChild(handle);

    // Header
    const header = document.createElement('div');
    header.className = 'sheet-header';

    const h2 = document.createElement('h2');
    h2.id = `sheet-title-${this.id}`;
    h2.className = 'sheet-title';
    h2.textContent = this.title;
    header.appendChild(h2);

    const closeBtn = document.createElement('button');
    closeBtn.className = 'sheet-close-btn';
    closeBtn.setAttribute('aria-label', 'Close sheet');
    closeBtn.textContent = '✕';
    closeBtn.addEventListener('click', () => this.close());
    header.appendChild(closeBtn);

    container.appendChild(header);

    // Body content
    const body = document.createElement('div');
    body.className = 'sheet-body';
    if (typeof this.contentRenderer === 'function') {
      this.contentRenderer(body, this);
    }
    container.appendChild(body);

    el.appendChild(container);

    // Click outside backdrop to close
    el.addEventListener('click', (e) => {
      if (e.target === el) {
        this.close();
      }
    });

    document.body.appendChild(el);
    this.backdrop = el;
    return el;
  }

  open() {
    const el = this.render();
    el.classList.add('active');
    this.isOpen = true;
    document.addEventListener('keydown', this._handleKeyDown);
  }

  close() {
    if (this.backdrop) {
      this.backdrop.classList.remove('active');
    }
    this.isOpen = false;
    document.removeEventListener('keydown', this._handleKeyDown);
    if (typeof this.onClose === 'function') {
      this.onClose();
    }
  }

  _handleKeyDown(e) {
    if (e.key === 'Escape' && this.isOpen) {
      this.close();
    }
  }

  destroy() {
    this.close();
    if (this.backdrop && this.backdrop.parentNode) {
      this.backdrop.parentNode.removeChild(this.backdrop);
    }
  }
}
