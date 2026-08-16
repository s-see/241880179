# SPEC_PROCESS.md

> 本文按“可核对证据优先”的原则整理：它依据当前仓库中的实现、测试、README、配置与要求文档来说明设计是如何落地的，并明确保留未发生的过程事实为空白，而不是伪造“已完成”的历史。

## 1. 设计落地核对

### 1.1 方案确立：三类专业 agent，而非单一大 prompt

从 `SPEC.md` 与 `PLAN.md` 可以确认，项目的核心设计不是把“代码分析”作为一个大而全的 prompt，而是拆成三个相对独立的专业 agent：

- `agentos/agents/code_review.py`：承担代码审查职责，围绕问题发现、风险识别和建议输出。
- `agentos/agents/documentation.py`：承担文档生成职责，负责整理项目结构和说明文档。
- `agentos/agents/dependency.py`：承担依赖审核职责，检查依赖清单、版本和漏洞风险。

这个决策与当前代码一致：三个 agent 在 `agentos/agents/` 下分别存在，并拥有各自的测试文件，说明职责边界已经编码进实现，而不是只停留在设计文档。

### 1.2 核心实现：手写 ReAct 循环 + 工具注册 + 护栏

`SPEC.md` 明确要求用手写的 agent 内核，而不是直接依赖成熟的框架。代码实现验证了这一点：

- `agentos/core/base_agent.py` 实现了 ReAct 循环，负责 LLM 响应、工具调用、状态更新、超时与失败处理。
- `agentos/core/tool_registry.py` 提供工具注册、schema 校验、输出截断和超时处理。
- `agentos/core/guardrails.py` 完成路径安全检查、工具允许列表、迭代上限和 token 上限检查。
- `tests/core/` 下的测试文件证明这些核心机制可被确定性测试覆盖。

这与“必须移除真实 LLM 后仍能通过 MockLLM 做单元测试”的要求相符：`MockLLM` 不是文档上的口号，而是核心测试逻辑的一部分。

### 1.3 凭据管理：双存储并明确明文风险

项目的安全设计遵循通用要求与 B 类项目要求：

- `agentos/credentials/manager.py` 要求 `sk-` 形式的 API Key，并在 keyring 和 `.env` 中写入。
- `status()` 只返回脱敏值，不回显明文。
- `.gitignore` 排除了 `.env`，从源代码层面降低泄露风险。
- `agentos/api/app.py` 还处理了日志中 API key 的脱敏替换。

这里最重要的事实是：该实现把“安全存储”和“明文回退”都写进了系统设计，严格符合课程要求。它也说明 `.env` 并不是安全方案的终点，而是回退方案；keyring 才是优先方案。

### 1.4 交付方式：Web API + React 前端 + Docker / CI

工程交付已经覆盖了通用要求中的主要交付面：

- `agentos/api/app.py` 提供任务、结果和凭据相关 API，以及 WebSocket 实时状态推送。
- `frontend/src/` 下的组件与 API 客户端搭建了 WebUI。
- `Dockerfile` 和 `.gitlab-ci.yml` 说明容器与 CI 已经纳入设计。
- `README.md` 说明了运行方式、安全约束和分发方式。

这说明产品已经从原型阶段走到“可运行的一体化工程”，尽管还存在真实部署和过程证据缺失的部分。

## 2. 关键迭代补录（可由代码事实支撑）

### 迭代 1：从“单个大 agent”到“三类专业 agent”

- 触发背景：`SPEC.md` 中明确提到“一键分析代码质量、文档和依赖”，但如果都放入一个 prompt，后果是职责不可见、工具边界漂移，且难以做确定性测试。
- 决策：使用 `code_review`、`documentation`、`dependency` 三个独立 agent。
- 证据：`agentos/agents/` 中有三个独立模块；测试文件也按类型拆分存放。
- 结论：这个取舍提高了可测试性和职责分离，且更符合工程实践。

### 迭代 2：从“只用 API Key”到“双存储 + 脱敏策略”

- 触发背景：课程要求要求安全处理凭据，且禁止明文写入源码/log。
- 决策：强制 `CredentialManager` 先写入 keyring，再写入 `.env` 作为回退；同时严格脱敏输出。
- 证据：`agentos/credentials/manager.py` 中的 `_mask()`、`status()`、`clear()` 与 `setup()` 都可验证。
- 结论：这是“看起来安全、并在实现中真正有约束”的设计，并非仅停留在说明文字。

### 迭代 3：从“后端分析”到“WebUI + 实时状态”

- 触发背景：单靠后端结果不够，用户需要看到任务状态、agent 状态和汇总结果。
- 决策：引入 FastAPI WebSocket，并用 React 前端显示各 agent 卡片和实时进度。
- 证据：`agentos/api/app.py`、`frontend/src/App.tsx`、`frontend/src/hooks/useWebSocket.ts`。
- 结论：这使产品真正从“批处理工具”变成“可对话的工程工作台”。

## 3. 冷启动验证：已要求、但当前仓库未完成

课程要求要求“第二个 agent 在不共享上下文的前提下，仅凭 SPEC + PLAN 实现 1–2 个任务”，并记录它停下来的地方。当前仓库没有任何真实的 cold-start 会话记录、任务日志、提交 diff 或分支说明，因此不能声称这一流程已经完成。

这并不是对项目的否定，而是对过程证据的诚实保留：

1. 没有第二个 agent 的真实对话记录。
2. 没有 SPEC / PLAN 的修订前后 diff。
3. 没有独立 worktree / PR / 提交 hash 来证明“子 agent 自主推进”已发生。

因此本仓库应把这部分作为“待补录工件”，而不是默认为已完成。

## 4. 与要求文件的核对结论

- 通用要求中关于“凭据安全、分发、TDD、过程文档、冷启动验证、CI、反思”的要求，当前代码和文档已经覆盖大部分，但“真实的 agent 冷启动记录”和“PR / worktree 过程证明”仍缺失。
- AI4SE B 类项目要求强调的是“真实、有规模、可运行、可分发的应用”，而不仅是 demo；从代码结构和 README 来看，这个目标已经基本落地。
- 这份 `SPEC_PROCESS.md` 的意义是把“设计意图”和“代码证据”连起来，避免把过程文档写成只有模板、没有可核实事实的空话。

## 5. 下一步建议

在真实提交前，最好补齐以下证据：

- 第二个 agent 的冷启动对话截图或日志；
- 其暂停时的具体问题和对应的 `SPEC.md` / `PLAN.md` 修订；
- 每个 task 的红绿测试输出；
- worktree、分支和 PR 的真实链接；
- 反思报告中对 Superpowers 过程的批判性判断。

这样，SPEC_PROCESS 和 AGENT_LOG 就能真正成为“项目事实的工程档案”，而非仅仅是交付文档。
