export interface TaskStatus { task_id: string; status: string; agents: AgentInfo[]; }
export interface AgentInfo { agent_type: string; status: string; iterations: number; }
export interface TaskResult { task_id: string; status: string; results: Record<string, string>; summary: string; }
