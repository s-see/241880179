const BASE = '/api';

export const apiClient = {
  async createTask(repoUrl: string, agentTypes: string[] = ['code_review', 'documentation', 'dependency']) {
    const resp = await fetch(`${BASE}/tasks`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_url: repoUrl, agent_types: agentTypes }),
    });
    if (!resp.ok) throw new Error(await resp.text());
    return resp.json();
  },
  async getTask(taskId: string) {
    const resp = await fetch(`${BASE}/tasks/${taskId}`);
    return resp.json();
  },
  async getTaskResult(taskId: string) {
    const resp = await fetch(`${BASE}/tasks/${taskId}/result`);
    return resp.json();
  },
  async getCredentialsStatus() {
    const resp = await fetch(`${BASE}/credentials/status`);
    return resp.json();
  },
  async setupCredential(apiKey: string) {
    const resp = await fetch(`${BASE}/credentials/setup`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: apiKey }),
    });
    return resp.json();
  },
};
