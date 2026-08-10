import React, { useState } from 'react';

const AGENT_TYPES = ['code_review', 'documentation', 'dependency'];

export default function RepoInput({ onSubmit }: { onSubmit: (url: string, agents: string[]) => void }) {
  const [url, setUrl] = useState('');
  const [agents, setAgents] = useState<string[]>([...AGENT_TYPES]);

  const toggleAgent = (agent: string) => {
    setAgents((prev) =>
      prev.includes(agent) ? prev.filter((a) => a !== agent) : [...prev, agent]
    );
  };

  return (
    <div>
      <input
        type="text"
        placeholder="https://github.com/owner/repo"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        style={{ width: '400px', padding: '8px' }}
      />
      <button onClick={() => onSubmit(url, agents)} style={{ marginLeft: '8px', padding: '8px 16px' }}>
        Start Analysis
      </button>
      <div style={{ marginTop: '8px' }}>
        {AGENT_TYPES.map((agent) => (
          <label key={agent} style={{ marginRight: '16px' }}>
            <input
              type="checkbox"
              checked={agents.includes(agent)}
              onChange={() => toggleAgent(agent)}
            />
            {agent}
          </label>
        ))}
      </div>
    </div>
  );
}
