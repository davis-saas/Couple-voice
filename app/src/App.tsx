import { useEffect, useState } from 'react';
import type { AppState } from './ipc/types';
import { getState } from './ipc/client';

export function Home({ state }: { state: AppState }) {
  return (
    <main>
      <h1>Couple Voice</h1>
      <p className="version">Version {state.app_version}</p>
    </main>
  );
}

export default function App() {
  const [state, setState] = useState<AppState | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    getState().then(setState, (e: unknown) => setError(String(e)));
  }, []);
  if (error) return <main role="alert">{error}</main>;
  if (!state) return <main>Loading…</main>;
  return <Home state={state} />;
}
