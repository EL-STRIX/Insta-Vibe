// InstaVibe — API Client Wrapper (Device ID, Envelope Handling, Timeouts) — TRD §10, API §2

import { API_BASE, STORAGE_KEYS } from './constants.js';

function getOrCreateDeviceId() {
  let devId = null;
  try {
    devId = localStorage.getItem(STORAGE_KEYS.DEVICE_ID);
    if (!devId || !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(devId)) {
      devId = crypto.randomUUID();
      localStorage.setItem(STORAGE_KEYS.DEVICE_ID, devId);
    }
  } catch {
    devId = crypto.randomUUID();
  }
  return devId;
}

export const DEVICE_ID = getOrCreateDeviceId();

export class ApiError extends Error {
  constructor(code, message, details = {}, status = 400) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.details = details;
    this.status = status;
  }
}

export async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const headers = {
    'Accept': 'application/json',
    'X-Device-Id': DEVICE_ID,
    ...(options.headers || {}),
  };

  if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.body);
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), options.timeoutMs || 15000);

  try {
    const res = await fetch(url, {
      ...options,
      headers,
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    const json = await res.json().catch(() => null);

    if (!res.ok || (json && json.success === false)) {
      const errData = json?.error || {};
      throw new ApiError(
        errData.code || 'HTTP_ERROR',
        errData.message || `Request failed with status ${res.status}`,
        errData.details || {},
        res.status
      );
    }

    return json ? json.data : null;
  } catch (err) {
    clearTimeout(timeoutId);
    if (err.name === 'AbortError') {
      throw new ApiError('TIMEOUT', 'Request timed out. Please try again.', {}, 408);
    }
    if (err instanceof ApiError) {
      throw err;
    }
    throw new ApiError('NETWORK_ERROR', 'Network connection error. Check your connection.', {}, 0);
  }
}

export const api = {
  // Scans & Vibes
  createVibe: (profile, depth, tone) =>
    request('/vibes', {
      method: 'POST',
      body: { profile, depth, tone },
    }),

  getVibe: (vibeId) => request(`/vibes/${vibeId}`),

  listVibes: () => request('/vibes'),

  // Metadata / Demo Rolls
  getMeta: () => request('/meta'),

  // Profile data opt-out removal
  deleteProfileData: (username) =>
    request(`/profiles/${encodeURIComponent(username)}/data`, {
      method: 'DELETE',
    }),
};
