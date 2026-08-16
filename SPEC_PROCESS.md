# SPEC_PROCESS.md - AgentOS 规约与计划的证据化补录

> 本文从当前 `SPEC.md`、`PLAN.md` 与已实现文件提取可核对的设计结果。它不把无法验证的聊天内容、冷启动会话或修改历史表述为已发生事实。课程要求的原始 brainstorming 节选与冷启动记录，需要项目作者据真实记录补充。

## 1. 已落地的规约决策

### 决策一：按软件工程任务拆分三类 agent

`SPEC.md` 将产品定义为对公开 Git 仓库执行代码审查、文档生成与依赖审计；`PLAN.md` 将三者拆为 T11、T12、T13。该决定已落在三个独立类中：

- `agentos/agents/code_review.py` 要求输出包含 `summary`、`issues`、`metrics` 的 JSON 报告。
- `agentos/agents/documentation.py` 限定文档分析可使用的工具。
- `agentos/agents/dependency.py` 限定依赖检查工具并生成依赖审计结果。
- 三个实现均有对应的 `tests/agents/` 测试文件。

这说明最终代码不是单一大 prompt，而是具有独立职责和工具边界的三个 agent。是否曾在 brainstorming 中讨论过其他方案，当前仓库无法证明，需作者补录原始对话。

### 决策二：手写、可确定性测试的 agent 内核

`SPEC.md` 与 `PLAN.md` 规定使用 ReAct 循环、ToolRegistry、Guardrails 与 MockLLM；该设计可由以下实现核对：

- `agentos/core/base_agent.py` 在循环中调用 LLM、执行工具、持久化消息和工具调用，并处理完成、超时、失败及违规状态。
- `agentos/core/tool_registry.py` 提供注册、schema 必填字段检查、超时和输出截断。
- `agentos/core/guardrails.py` 用 `realpath` 防止路径越界，并校验允许工具、迭代和 token 预算。
- `tests/core/test_base_agent.py` 使用 `MockLLM` 复现完成、超时和工具异常后的恢复。

### 决策三：安全管理 OpenAI API Key

规约选择 keyring 和 `.env` 双存储。`agentos/credentials/manager.py` 证明系统会校验 `sk-` 前缀、写入两个后端、对状态进行掩码、支持更新/清除并优先从 keyring 读取。`tests/credentials/test_manager.py` 覆盖这些行为；`.gitignore` 排除了 `.env`。API 层还对日志文本中的匹配 key 做替换，见 `agentos/api/app.py`。

需要如实注明的限制：`.env` 是明文回退存储；`CredentialManager.setup()` 会将 key 同时写入 keyring 与 `.env`，不是“仅在 keyring 中保存”。

### 决策四：通过 Web API、前端与容器交付

`agentos/api/app.py` 有任务、结果、凭据与 WebSocket 路由；WebSocket 每 2 秒读取数据库并发送状态。`frontend/src/App.tsx` 组合仓库输入、凭据管理、任务详情和报告组件。`.gitlab-ci.yml` 包含名为 `unit-test` 的 job，Dockerfile 提供容器构建入口，README 提供使用和安全说明。

## 2. PLAN 与现有文件的对应关系

| PLAN 任务段 | 当前对应实现 |
|---|---|
| T1-T3：配置、模型、SQLite | `agentos/config.py`、`agentos/storage/models.py`、`agentos/storage/database.py` 与 `tests/storage/` |
| T4：CredentialManager | `agentos/credentials/manager.py` 与 `tests/credentials/test_manager.py` |
| T5-T8：LLM、工具注册、护栏、主循环 | `agentos/core/llm_client.py`、`tool_registry.py`、`guardrails.py`、`base_agent.py` 与 `tests/core/` |
| T9-T10：文件、包、Web 工具 | `agentos/tools/` 与 `tests/tools/` |
| T11-T13：三个专责 agent | `agentos/agents/` 与 `tests/agents/` |
| T14-T16：编排、REST、WebSocket | `agentos/core/orchestrator.py`、`agentos/api/app.py` 与对应测试 |
| T17：React 前端 | `frontend/src/`、`frontend/src/api/client.test.ts`、`frontend/src/components/RepoInput.test.tsx` |
| T18-T21：Docker、CI、README、部署 | `Dockerfile`、`.gitlab-ci.yml`、`README.md`；未在仓库中找到可验证的部署配置或执行记录。 |

## 3. 冷启动验证：待真实记录补充

课程要求由不同类型的全新 agent，仅凭 SPEC 和 PLAN 实现 1-2 个任务，并记录其问题与后续修订。当前仓库没有该会话、对应分支、提交或 SPEC/PLAN 历史 diff，因此不能声称已经完成。

作者应补充以下真实内容：

1. 第二个 agent 的类型、启动日期与不共享上下文的证据。
2. 分配的具体 task，以及其暂停询问的原文。
3. 每个问题对应的 SPEC/PLAN 修订前后 diff。
4. 该 agent 的产出、测试结果、commit hash 或 PR URL。

## 4. 可由作者完成的三轮过程补录

请依据真实会话记录填写，不要凭当前代码倒推：

| 轮次 | 智能体提出的问题或建议 | 作者的接受 / 拒绝理由 | 修改的 SPEC / PLAN 部分 | 证据链接或截图说明 |
|---|---|---|---|---|
| 1 | 待补录 | 待补录 | 待补录 | 待补录 |
| 2 | 待补录 | 待补录 | 待补录 | 待补录 |
| 3 | 待补录 | 待补录 | 待补录 | 待补录 |
