import React from 'react';
import { useTaskWebSocket } from '../hooks/useWebSocket';
import AgentCard from './AgentCard';

export default function TaskDetail({ taskId }: { taskId: string }) {
  const status = useTaskWebSocket(taskId);
  if (!status) return <div>Connecting...</div>;
  return (
    <div>
      <h2>Task: {status.task_id}</h2>
      <p>Status: {status.status}</p>
      <div style={{ display: 'flex', flexWrap: 'wrap' }}>
        {status.agents.map((a) => <AgentCard key={a.agent_type} agent={a} />)}
      </div>
    </div>
  );
}
