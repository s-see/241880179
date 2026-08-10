import React, { useState, useEffect } from 'react';
import { apiClient } from '../api/client';

export default function CredentialManager() {
  const [status, setStatus] = useState('');
  const [key, setKey] = useState('');

  useEffect(() => { apiClient.getCredentialsStatus().then((r) => setStatus(r.status)); }, []);

  return (
    <div>
      <h2>Credential Management</h2>
      <p>Status: {status}</p>
      <input type="password" placeholder="sk-..." value={key} onChange={(e) => setKey(e.target.value)} />
      <button onClick={async () => { await apiClient.setupCredential(key); alert('Saved'); }}>Save Key</button>
    </div>
  );
}
