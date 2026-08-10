import { describe, it, expect } from 'vitest';
import { apiClient } from './client';

describe('apiClient', () => {
  it('has createTask method', () => {
    expect(typeof apiClient.createTask).toBe('function');
  });
  it('has getTask method', () => {
    expect(typeof apiClient.getTask).toBe('function');
  });
  it('has getCredentialsStatus method', () => {
    expect(typeof apiClient.getCredentialsStatus).toBe('function');
  });
});
