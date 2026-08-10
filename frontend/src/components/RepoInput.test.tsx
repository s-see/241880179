import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import RepoInput from './RepoInput';

describe('RepoInput', () => {
  it('renders input and button', () => {
    render(<RepoInput onSubmit={() => {}} />);
    expect(screen.getByPlaceholderText(/github\.com/)).toBeTruthy();
    expect(screen.getByText(/Start Analysis/i)).toBeTruthy();
  });
});
