import React, { useState, useEffect } from 'react';
import { apiClient } from '../api/client';

export default function ReportView({ taskId }: { taskId: string }) {
  const [result, setResult] = useState<any>(null);
  const [activeTab, setActiveTab] = useState('code_review');

  useEffect(() => {
    apiClient.getTaskResult(taskId).then(setResult);
  }, [taskId]);

  if (!result) return <div>Loading report...</div>;
  const types = Object.keys(result.results || {});

  const exportMarkdown = () => {
    const lines: string[] = ['# Analysis Report', '', result.summary, ''];
    for (const [type, content] of Object.entries(result.results || {})) {
      lines.push(`## ${type}`, '', String(content), '');
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `report-${taskId}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      <h2>Analysis Report</h2>
      <button onClick={exportMarkdown} style={{ marginBottom: '16px', padding: '8px 16px' }}>
        Export Markdown
      </button>
      <p>{result.summary}</p>
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px' }}>
        {types.map((t) => (
          <button key={t} onClick={() => setActiveTab(t)}
            style={{ fontWeight: activeTab === t ? 'bold' : 'normal' }}>{t}</button>
        ))}
      </div>
      <pre style={{ background: '#f5f5f5', padding: '16px', overflow: 'auto', maxHeight: '500px' }}>
        {result.results?.[activeTab] || 'No report available'}
      </pre>
    </div>
  );
}
