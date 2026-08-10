import React from 'react';
import type { AgentInfo } from '../types';

export default function AgentCard({ agent }: { agent: AgentInfo }) {
  const colors: Record<string, string> = {
    pending: '#999', running: '#2196F3', done: '#4CAF50',
    failed: '#F44336', timeout: '#FF9800', guardrail_violation: '#9C27B0',
  };
  return (
    <div style={{ border: '1px solid #ddd', borderRadius: '8px', padding: '16px', margin: '8px' }}>
      <h3>{agent.agent_type}</h3>
      <span style={{ color: colors[agent.status] || '#999', fontWeight: 'bold' }}>{agent.status}</span>
      <p>Iterations: {agent.iterations}</p>
    </div>
  );
}
