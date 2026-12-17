// In-browser fake backend. Serves the fixture named in `?fixture=` (05-app-and-ui-spec.md section 4).
import type { AppState } from './types';
import firstRun from '../fixtures/first-run.json';

const fixtures: Record<string, AppState> = {
  'first-run': firstRun,
};

export const DEFAULT_FIXTURE = 'first-run';

export function fixtureNames(): string[] {
  return Object.keys(fixtures);
}

export function loadFixture(name: string | null): AppState {
  const key = name ?? DEFAULT_FIXTURE;
  const state = fixtures[key];
  if (!state) {
    throw new Error(`Unknown fixture "${key}". Known: ${fixtureNames().join(', ')}`);
  }
  return structuredClone(state);
}

export async function mockGetState(): Promise<AppState> {
  const params = new URLSearchParams(window.location.search);
  return loadFixture(params.get('fixture'));
}
