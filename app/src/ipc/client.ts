// The only way the interface talks to the back end. Uses the mock outside Tauri.
import type { AppState } from './types';
import { mockGetState } from './mock';

declare global {
  interface Window {
    __TAURI_INTERNALS__?: unknown;
  }
}

export function inTauri(): boolean {
  return typeof window !== 'undefined' && window.__TAURI_INTERNALS__ !== undefined;
}

export async function getState(): Promise<AppState> {
  if (inTauri()) {
    const { invoke } = await import('@tauri-apps/api/core');
    return invoke<AppState>('cv_get_state');
  }
  return mockGetState();
}
