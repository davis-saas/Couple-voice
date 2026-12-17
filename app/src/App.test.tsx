import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { cleanup } from '@testing-library/react';
import { Home } from './App';
import { loadFixture } from './ipc/mock';

afterEach(cleanup);

describe('Home', () => {
  it('shows the name and the version from the fixture', () => {
    render(<Home state={loadFixture('first-run')} />);
    expect(screen.getByRole('heading', { name: 'Couple Voice' })).toBeTruthy();
    expect(screen.getByText('Version 0.1.0')).toBeTruthy();
  });

  it('rejects an unknown fixture', () => {
    expect(() => loadFixture('nope')).toThrow(/Unknown fixture/);
  });
});
