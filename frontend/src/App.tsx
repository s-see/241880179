import React, { useState } from 'react';
import RepoInput from './components/RepoInput';
import TaskDetail from './components/TaskDetail';
import ReportView from './components/ReportView';
import CredentialManager from './components/CredentialManager';
import { apiClient } from './api/client';

export default function App() {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [view, setView] = useState<'home' | 'task' | 'report' | 'credentials'>('home');

  const handleSubmit = async (url: string, agents: string[]) => {
    const result = await apiClient.createTask(url, agents);
    setTaskId(result.task_id);
    setView('task');
  };

  return (
    <div style={{ maxWidth: '900px', margin: '0 auto', padding: '20px' }}>
      <h1>AgentOS</h1>
      <nav style={{ marginBottom: '20px' }}>
        <button onClick={() => setView('home')}>Home</button>
        <button onClick={() => setView('credentials')}>Credentials</button>
      </nav>
      {view === 'home' && <RepoInput onSubmit={handleSubmit} />}
      {view === 'task' && taskId && <TaskDetail taskId={taskId} />}
      {view === 'report' && taskId && <ReportView taskId={taskId} />}
      {view === 'credentials' && <CredentialManager />}
    </div>
  );
}
