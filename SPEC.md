# SPEC.md — AgentOS 多智能体工作台

> **项目类型**：AI4SE 期末项目 · B 类（非 harness 应用类项目）
> **规约版本**：1.0
> **状态**：已定稿

---

## 1. 问题陈述与产品概述

### 1.1 问题陈述

在软件工程实践中，**代码质量审查、技术文档维护、依赖安全审计**是三项高频且相互关联的工程活动，但当前工具链存在三个结构性痛点：

1. **工具碎片化**：开发者需要在 SonarQube 做代码扫描、在 Dependabot 查依赖漏洞、手动编写文档——三件事用三个工具，上下文反复切换，无法获得统一视图。
2. **静态规则 vs 语义理解**：传统 linter 只能匹配固定规则模式，无法理解代码意图与设计缺陷；文档生成工具（如 Sphinx、JSDoc）只能提取函数签名，无法生成解释性文档；依赖扫描只报 CVE 编号，不结合项目实际调用路径评估真实风险。
3. **多维度关联缺失**：代码质量问题可能源于依赖过时引入的 API 变更，文档缺失可能源于架构不清——三者本应交叉关联，但现有工具各自孤立，无法给出关联性洞察。

### 1.2 目标用户

| 用户画像 | 场景 | 核心诉求 |
|---------|------|---------|
| 独立开发者 / 开源维护者 | 维护 1-5 个仓库，无专职 QA/Sec 团队 | 快速全面了解项目健康度 |
| 小团队 Tech Lead | PR review 或周期性审计 | 获得结构化报告辅助决策 |
| 代码评审者 | review 前预分析 | 快速获得质量/文档/依赖三维预检 |

### 1.3 产品核心价值

**AgentOS 多智能体工作台**是一个面向软件工程知识工作的多智能体协作平台。用户输入一个公开 Git 仓库 URL，系统克隆仓库后由中枢调度器（AgentOrchestrator）并行派发三个专业 Sub-Agent——**代码审查 Agent、文档生成 Agent、依赖审计 Agent**——各自自主多轮调用工具（文件读取、代码搜索、包注册表查询、Web 搜索）完成分析，最终汇总为一份结构化综合报告。

核心价值主张：

- **一键全维度分析**：一个 URL → 代码质量 + 文档完整度 + 依赖安全三维度报告。
- **语义级理解**：基于 LLM 的 agent 能理解代码意图，而非仅匹配规则模式。
- **自主多轮决策**：agent 根据中间结果动态决定下一步操作（ReAct 循环），而非固定流水线。
- **工程闭环**：凭据安全存储 + Docker 分发 + 公网部署，可在全新机器上一键运行。

### 1.4 为什么值得做

30 秒电梯陈述：**"给一个 Git 仓库 URL，系统自动克隆并由三个 AI agent 自主分析——代码审查找坏味、文档生成补缺失、依赖审计查漏洞——最终汇总一份综合报告。三个 agent 并行工作、自主决策、交叉关联，替代你切换三个工具的手动流程。"**

本项目不接受纯 demo：它解决真实开发者的真实痛点，每个 agent 产出可直接用于工程改进的结构化报告。

---

## 2. 用户故事

> 严格遵循 INVEST 原则（Independent / Negotiable / Valuable / Estimable / Small / Testable）。

### US-01：提交仓库 URL 启动分析

> **作为**开发者，**我想**在 WebUI 输入一个公开 Git 仓库 URL 并选择要运行的 agent，**以便**系统自动克隆仓库并启动多智能体分析，无需手动下载代码。

- **Independent**：不依赖其他故事，可独立交付。
- **Negotiable**：agent 选择方式（全选/多选）可协商。
- **Valuable**：这是产品入口，无此则无产品。
- **Estimable**：涉及 1 个 API 端点 + 1 个前端页面，约 2-3 小时。
- **Small**：单一提交动作，不含分析逻辑。
- **Testable**：提交 URL 后返回 task_id，状态为 `pending`。

**验收标准**：
- [G] 输入合法公开 Git URL，点击"开始分析"，返回 task_id，页面跳转任务详情。
- [G] 输入非法 URL（非 Git、私有仓库、404），返回明确错误提示。
- [G] 未配置 API Key 时提交，引导至密钥配置入口。

### US-02：代码审查 Agent 自主分析

> **作为**开发者，**我想**代码审查 Agent 自主遍历代码文件、识别代码坏味和安全风险，**以便**获得超越传统 linter 的语义级审查报告。

- **Independent**：与文档/依赖 agent 逻辑独立，可并行开发。
- **Negotiable**：审查深度（文件数上限）可配置。
- **Valuable**：直接产出可操作的代码改进建议。
- **Estimable**：BaseAgent + 3 个工具 + prompt，约 4-5 小时。
- **Small**：单一 agent 的完整实现。
- **Testable**：Mock LLM 注入预设响应，断言 agent 调用了正确工具序列并产出结构化报告。

**验收标准**：
- [G] 给定仓库，agent 自主调用 `list_files` → `read_file` → `search_code` 至少各一次。
- [G] 产出报告包含：问题列表、严重级别（critical/warning/info）、改进建议、涉及文件路径。
- [G] 迭代次数不超过 `MAX_ITERATIONS`（默认 10），超时则标记 `timeout` 并返回已完成部分。
- [G] Mock LLM 下，工具调用序列与预期脚本一致。

### US-03：文档生成 Agent 补全文档

> **作为**开发者，**我想**文档生成 Agent 分析代码结构后生成 README 和 API 文档草稿，**以便**快速补全缺失文档。

- **Independent**：独立 agent，工具集与代码审查部分重叠但逻辑独立。
- **Negotiable**：文档类型（README/API/架构）可选择。
- **Valuable**：直接产出可用的文档草稿。
- **Estimable**：BaseAgent + 文档生成工具 + prompt，约 3-4 小时。
- **Small**：单一 agent 完整实现。
- **Testable**：Mock LLM 下断言产出文档结构包含必需章节。

**验收标准**：
- [G] agent 自主识别项目类型（Python/JS/Go 等）并定位入口文件。
- [G] 产出文档包含：项目概述、安装步骤、使用方法、API 说明（至少 4 个章节）。
- [G] 文档为 Markdown 格式，可直接保存为 .md 文件。
- [G] Mock LLM 下，产出文档结构符合预设模板。

### US-04：依赖审计 Agent 查询漏洞

> **作为**开发者，**我想**依赖审计 Agent 提取依赖清单并查询已知漏洞和过期版本，**以便**及时修复不安全依赖。

- **Independent**：独立 agent，工具集含独有的 `check_package`、`search_web`。
- **Negotiable**：漏洞数据库来源（OSV/NVD）可协商。
- **Valuable**：安全风险预警，直接可操作。
- **Estimable**：BaseAgent + 2 个独有工具 + prompt，约 4-5 小时。
- **Small**：单一 agent 完整实现。
- **Testable**：Mock LLM + Mock 工具返回，断言漏洞报告结构。

**验收标准**：
- [G] agent 自主识别依赖清单文件（requirements.txt / package.json / go.mod 等）。
- [G] 对每个依赖调用 `check_package` 查询版本与漏洞信息。
- [G] 产出报告包含：依赖名、当前版本、最新版本、已知漏洞（CVE 编号）、升级建议、风险级别。
- [G] 无依赖清单文件时，返回"未检测到依赖文件"提示而非崩溃。

### US-05：实时查看分析进度

> **作为**开发者，**我想**在 WebUI 实时查看三个 Agent 的分析进度和中间工具调用，**以便**了解分析状态而非黑盒等待。

- **Independent**：依赖任务持久化模块，但前端展示逻辑独立。
- **Negotiable**：更新方式（WebSocket 实时 / 轮询）可协商，默认 WebSocket。
- **Valuable**：提升用户信任度与等待体验。
- **Estimable**：WebSocket 端点 + 前端进度组件，约 3 小时。
- **Small**：单一展示功能。
- **Testable**：提交任务后，前端在 2 秒内收到状态更新事件。

**验收标准**：
- [G] 任务详情页显示三个 agent 卡片，各含状态标签（pending/running/done/failed/timeout）。
- [G] agent 运行中时，实时显示当前工具调用名称与输入摘要。
- [G] agent 完成后，卡片展开显示该 agent 的结构化报告。
- [G] 全部完成后，顶部显示汇总报告。

### US-06：安全录入与管理 API Key

> **作为**开发者，**我想**首次运行时通过隐藏输入安全录入 OpenAI API Key，并支持查看状态/更新/清空，**以便**密钥绝不泄露。

- **Independent**：独立模块，不依赖 agent 逻辑。
- **Negotiable**：存储后端（.env / keyring / 双存储）已定为双存储。
- **Valuable**：安全合规，无此则无法调用 LLM。
- **Estimable**：CredentialManager 类 + CLI 交互，约 3 小时。
- **Small**：单一凭据管理模块。
- **Testable**：录入后 `status` 显示 `configured`（不回显明文），`clear` 后显示 `not_configured`。

**验收标准**：
- [G] 首次运行检测到无 key 时，引导隐藏输入（getpass），录入后写入 .env + keyring 双存储。
- [G] `status` 命令显示 `configured` 或 `not_configured`，绝不回显明文，仅显示前 4 位 + `****`。
- [G] `update` 命令先验证旧 key 再录入新 key。
- [G] `clear` 命令同时清除 .env 和 keyring 中的 key。
- [G] 日志中绝不出现 key 明文，仅出现 masked 形式。

### US-07：Docker 一键构建运行

> **作为**开发者，**我想**通过单条 `docker build` + `docker run` 在全新机器上启动整个工作台，**以便**零配置体验产品。

- **Independent**：独立交付物，依赖源码完成。
- **Negotiable**：镜像大小优化策略可协商。
- **Valuable**：分发与可复现运行。
- **Estimable**：Dockerfile + docker-compose，约 2 小时。
- **Small**：单一 Dockerfile。
- **Testable**：在干净 Docker 环境中 `docker build` 成功，`docker run` 后 WebUI 可访问。

**验收标准**：
- [G] `docker build -t agentos .` 成功，无构建错误。
- [G] `docker run -p 8000:8000 agentos` 后，浏览器访问 `http://localhost:8000` 显示 WebUI。
- [G] 容器内通过环境变量或交互式引导配置 API Key。
- [G] README 写明全新机器的前置依赖（仅 Docker）。

---

## 3. 功能规约

> 按系统模块拆分，每项定义输入 / 行为 / 输出 / 边界条件 / 错误处理。

### 3.1 模块总览

| 模块 | 职责 | 关键类/文件 |
|------|------|------------|
| **Agent 内核** | BaseAgent ReAct 主循环、AgentOrchestrator 并行调度、ToolRegistry 工具分发、Guardrails 安全护栏 | `agentos/core/` |
| **CodeReviewAgent** | 代码质量审查、坏味识别、改进建议 | `agentos/agents/code_review.py` |
| **DocumentationAgent** | 技术文档生成与补全 | `agentos/agents/documentation.py` |
| **DependencyAgent** | 依赖清单提取、漏洞查询、升级建议 | `agentos/agents/dependency.py` |
| **CredentialManager** | API Key 双存储、录入/查看/更新/清除 | `agentos/credentials/` |
| **API 层** | FastAPI REST + WebSocket 端点 | `agentos/api/` |
| **WebUI** | React + Open Design 前端 | `frontend/` |
| **任务持久化** | SQLite 存储任务/消息/工具调用/结果 | `agentos/storage/` |

### 3.2 Agent 内核（`agentos/core/`）

#### 3.2.1 BaseAgent（ReAct 主循环基类）

- **输入**：`task: TaskContext`（含 repo_path、agent_type、工具集配置）
- **行为**：
  1. 初始化：加载 system prompt、注册可用工具、初始化消息历史。
  2. **ReAct 循环**（核心）：
     ```
     while not done and iteration < MAX_ITERATIONS:
         response = llm.chat(messages, tools=tool_schemas)     # Reason
         if response.has_tool_call:
             tool_call = parse_tool_call(response)               # Act
             guardrail_check(tool_call)                           # 护栏
             result = tool_registry.execute(tool_call)            # Execute
             messages.append(tool_result_message(result))          # Observe
         else:
             final_report = response.content
             done = True
     ```
  3. 每次迭代后将 `Message` 和 `ToolCall` 持久化到 SQLite。
  4. 循环结束后返回 `AgentResult`。
- **输出**：`AgentResult`（含 final_report: str, iterations: int, status: str, tool_calls: list）
- **边界条件**：
  - `MAX_ITERATIONS = 10`：超过则标记 `status=timeout`，返回已完成部分。
  - `MAX_TOKENS_PER_CALL = 4096`：单次 LLM 调用 token 上限。
  - `TIMEOUT_SECONDS = 120`：单 agent 总超时。
  - 仓库文件数 > 500 时，agent 仅分析入口文件 + 随机采样，避免全量遍历。
- **错误处理**：
  - LLM 调用失败：重试 3 次（指数退避），仍失败则 `status=failed`，记录错误到 `AgentRun.error`。
  - 工具执行失败：记录错误结果到消息历史，agent 可自主决定重试或跳过。
  - 护栏触发：终止循环，`status=guardrail_violation`，记录违规类型。

#### 3.2.2 AgentOrchestrator（中枢调度器）

- **输入**：`repo_url: str`, `agent_types: list[str]`（默认全部三个）
- **行为**：
  1. 创建 `Task` 记录，状态 `pending`。
  2. `git clone` 仓库到临时目录 `./tmp/<task_id>/`。
  3. 克隆失败 → `Task.status = failed`，返回错误。
  4. 克隆成功 → `Task.status = running`，并行（`asyncio.gather`）派发选中的 agent。
  5. 每个 agent 运行在独立 `AgentRun` 记录中。
  6. 全部完成后，汇总三个 `AgentResult` 为 `TaskResult`。
  7. 清理临时目录，`Task.status = completed`。
- **输出**：`TaskResult`（含三个 agent 的报告 + 汇总摘要）
- **边界条件**：
  - 部分 agent 失败：仍汇总成功的 agent 结果，失败 agent 标记 `failed`。
  - 全部 agent 失败：`Task.status = failed`，返回错误摘要。
  - 仓库过大（> 50MB）：拒绝克隆，提示用户。
- **错误处理**：
  - 克隆超时（60s）：标记失败，提示"仓库不可达或过大"。
  - 并行调度中某 agent 异常：不影响其他 agent，异常 agent 标记 `failed`。

#### 3.2.3 ToolRegistry（工具注册与分发管理器）

- **输入**：工具注册（`register_tool(name: str, func: Callable, schema: dict)`）
- **行为**：
  1. 维护 `tools: dict[str, ToolDef]` 注册表。
  2. `execute(tool_call: ToolCall) -> ToolResult`：按名称查找工具，校验入参 schema，执行，返回结果。
  3. `get_schemas() -> list[dict]`：导出 OpenAI function calling 格式的工具 schema。
  4. 工具执行有独立超时（30s）和错误捕获。
- **输出**：`ToolResult`（含 success: bool, output: str, error: str | None）
- **边界条件**：
  - 未知工具名：返回 `ToolResult(success=False, error="unknown tool")`。
  - 入参 schema 校验失败：返回错误，不执行。
  - 工具执行超时：返回超时错误。
- **错误处理**：所有工具异常被捕获，转为 `ToolResult` 返回，不向上抛出（保证 agent 循环不中断）。

#### 3.2.4 Guardrails（安全护栏）

- **输入**：`tool_call: ToolCall`, `iteration: int`, `context: AgentContext`
- **行为**：在每次工具调用前执行检查：
  1. **迭代上限护栏**：`iteration >= MAX_ITERATIONS` → 终止。
  2. **工具白名单护栏**：`tool_call.name not in allowed_tools` → 拒绝。
  3. **路径越界护栏**：工具参数中的路径不得超出 `repo_path`（防 `../` 穿越）。
  4. **输出长度护栏**：单次工具输出 > 10000 字符 → 截断并标记。
  5. **Token 预算护栏**：累计 token > `MAX_TOTAL_TOKENS` → 终止。
- **输出**：`GuardrailResult`（含 allowed: bool, reason: str, violation_type: str | None）
- **边界条件**：护栏检查本身不得抛异常（否则护栏失效）；内部 try-except 后默认放行。
- **错误处理**：护栏触发时记录到 `AgentRun.guardrail_log`。

### 3.3 CodeReviewAgent（`agentos/agents/code_review.py`）

- **输入**：`TaskContext`（含 `repo_path`）
- **行为**：
  1. 调用 `list_files` 获取文件树，识别源码文件（.py/.js/.ts/.go/.java/.rs）。
  2. 调用 `analyze_structure` 获取项目结构概览。
  3. 对关键文件调用 `read_file` 读取内容。
  4. 使用 `search_code` 搜索常见坏味模式（长函数、重复代码、复杂条件）。
  5. LLM 综合分析，产出结构化审查报告。
- **输出**：
  ```json
  {
    "summary": "整体代码质量评估摘要",
    "issues": [
      {
        "severity": "critical|warning|info",
        "file": "path/to/file.py",
        "line": 42,
        "category": "complexity|duplication|security|style",
        "description": "问题描述",
        "suggestion": "改进建议"
      }
    ],
    "metrics": {"files_analyzed": 12, "issues_found": 5}
  }
  ```
- **边界条件**：无源码文件时返回"未检测到可分析的源码文件"。
- **错误处理**：文件读取失败跳过该文件，不中断分析。

### 3.4 DocumentationAgent（`agentos/agents/documentation.py`）

- **输入**：`TaskContext`（含 `repo_path`）
- **行为**：
  1. 调用 `list_files` 识别项目类型（通过依赖文件/入口文件特征）。
  2. 调用 `read_file` 读取入口文件、配置文件、关键模块。
  3. 调用 `search_code` 查找公开 API（export/public/def 等模式）。
  4. LLM 生成文档草稿，包含：项目概述、安装步骤、使用方法、API 说明。
- **输出**：Markdown 格式文档草稿（字符串）。
- **边界条件**：项目类型无法识别时，生成通用模板文档并标注"请手动补充项目特定信息"。
- **错误处理**：入口文件读取失败时，基于文件树结构生成最小文档。

### 3.5 DependencyAgent（`agentos/agents/dependency.py`）

- **输入**：`TaskContext`（含 `repo_path`）
- **行为**：
  1. 调用 `list_files` 查找依赖清单文件（requirements.txt / package.json / go.mod / Cargo.toml / pom.xml）。
  2. 调用 `read_file` 读取依赖清单。
  3. 对每个依赖调用 `check_package(name, version)` 查询最新版本与已知漏洞。
  4. 对高风险依赖调用 `search_web` 搜索漏洞详情与修复方案。
  5. LLM 综合产出依赖审计报告。
- **输出**：
  ```json
  {
    "summary": "依赖安全状况摘要",
    "dependencies": [
      {
        "name": "requests",
        "current_version": "2.20.0",
        "latest_version": "2.31.0",
        "vulnerabilities": [{"cve": "CVE-2023-XXXX", "severity": "high"}],
        "risk_level": "high|medium|low|none",
        "recommendation": "升级至 2.31.0"
      }
    ],
    "metrics": {"total_deps": 15, "vulnerable": 3, "outdated": 7}
  }
  ```
- **边界条件**：无依赖清单文件时返回"未检测到依赖文件"。
- **错误处理**：`check_package` 查询失败（网络错误/API 限流）时标记该依赖为"查询失败"，不中断整体分析。

### 3.6 CredentialManager（`agentos/credentials/`）

- **输入**：CLI 命令（`setup` / `status` / `update` / `clear`）
- **行为**：
  - `setup`：检测无 key 时，`getpass.getpass()` 隐藏输入，校验格式（`sk-` 前缀 + 长度），写入 .env（`OPENAI_API_KEY=...`）+ keyring（`agentos/openai_key`）。
  - `status`：从 keyring 读取，存在则显示 `configured (sk-****1234)`，不存在显示 `not_configured`。
  - `update`：先验证旧 key（调用 OpenAI models 端点），再录入新 key，双存储更新。
  - `clear`：删除 .env 中的 key 行 + keyring 条目。
  - `get_key()`：供内部模块调用，优先从 keyring 读取，回退到 .env。
- **输出**：CLI 文本反馈 / 内部返回 key 字符串。
- **边界条件**：
  - keyring 后端不可用（如 Linux 无 Secret Service）：回退到仅 .env 存储，警告用户。
  - .env 文件不存在：`setup` 时创建并设置权限 600。
- **错误处理**：
  - key 格式不合法：提示重新输入，不写入。
  - keyring 写入失败：回退 .env，警告"系统凭据管理器不可用，仅使用 .env 明文存储"。
  - `update` 时旧 key 验证失败：拒绝更新，提示"当前 key 无效"。

### 3.7 API 层（`agentos/api/`）

- **输入**：HTTP 请求
- **行为**：
  - `POST /api/tasks`：接收 `{"repo_url": "...", "agent_types": [...]}`，创建 Task，异步启动 Orchestrator，返回 `{"task_id": "..."}`。
  - `GET /api/tasks/{id}`：返回 Task 状态与各 AgentRun 进度。
  - `GET /api/tasks/{id}/result`：返回 TaskResult（含三份报告）。
  - `WS /api/tasks/{id}/stream`：WebSocket 推送实时状态更新（agent 状态变化、工具调用事件）。
  - `POST /api/credentials/setup`：触发凭据录入流程。
  - `GET /api/credentials/status`：返回凭据配置状态（masked）。
- **输出**：JSON 响应 / WebSocket 事件。
- **边界条件**：
  - 未配置 key 时 `POST /api/tasks` 返回 400 + 引导信息。
  - 重复提交相同 URL：创建新 Task（不缓存，每次独立分析）。
- **错误处理**：所有端点统一异常处理，返回 `{"error": "msg", "code": "..."}`。

### 3.8 WebUI（`frontend/`）

- **输入**：用户交互
- **行为**：
  - **首页**：仓库 URL 输入框 + agent 选择（默认全选）+ "开始分析"按钮 + 凭据状态指示器。
  - **任务详情页**：三个 agent 卡片（状态/进度/中间结果）+ WebSocket 实时更新 + 完成后展开报告。
  - **汇总报告页**：三份报告 tab 切换 + 顶部汇总摘要 + 导出 Markdown 按钮。
  - **凭据管理页**：状态显示 + 录入/更新/清空表单。
- **输出**：渲染的 Web 页面。
- **边界条件**：WebSocket 断线自动重连（指数退避，最多 5 次）。
- **错误处理**：API 错误时显示友好提示，不白屏。

### 3.9 任务持久化（`agentos/storage/`）

- **输入**：内部模块调用
- **行为**：SQLite 存储 Task / AgentRun / Message / ToolCall 四张表（见 §6 数据模型）。
- **输出**：持久化记录 / 查询结果。
- **边界条件**：数据库文件不存在时自动建表。
- **错误处理**：写入失败记录日志，不阻塞 agent 执行（agent 结果优先返回用户）。

### 3.10 多智能体协作与工具链式调用规则

- **并行调度**：Orchestrator 使用 `asyncio.gather` 并行派发三个 agent，互不阻塞。
- **工具共享**：三个 agent 共享同一 `ToolRegistry` 实例，但各自有独立的工具白名单（由 Guardrails 控制）。
- **无直接通信**：agent 之间不直接通信，各自独立分析；汇总由 Orchestrator 在全部完成后统一进行。
- **工具链式调用**：单个 agent 内部可链式调用工具（如 `list_files` → `read_file` → `search_code`），由 ReAct 循环自主决定调用顺序。
- **结果汇总规则**：Orchestrator 收集三个 `AgentResult`，按 agent_type 分组，生成汇总摘要（LLM 生成一段总结性文字 + 三份报告原文）。

---

## 4. 非功能性需求

### 4.1 性能

| 指标 | 目标值 | 说明 |
|------|--------|------|
| 单 agent 完成时间 | ≤ 120s | 含 LLM 调用 + 工具执行 |
| 三 agent 并行总时间 | ≤ 180s | 并行调度，取最慢 agent + 汇总 |
| API 响应延迟（非分析） | ≤ 200ms | 任务创建/查询/凭据管理 |
| WebSocket 事件推送延迟 | ≤ 2s | agent 状态变化到前端更新 |
| 并发任务数 | ≥ 3 | 同时运行多个仓库分析 |
| 内存占用（单任务） | ≤ 512MB | 含仓库克隆 + agent 上下文 |

### 4.2 可测试性

- **Mock LLM 确定性测试**：`MockLLM` 类实现 `chat(messages, tools) -> response` 接口，按预设脚本（输入模式匹配 → 预定义响应）返回响应。所有 agent 主循环、工具分发、护栏触发均可在无真实 LLM 下确定性测试。
- **Mock 工具测试**：每个工具可被 Mock 替换，返回预设 `ToolResult`，测试 agent 对不同工具结果的决策路径。
- **单元测试覆盖率**：核心模块（agent 内核、工具注册、护栏、凭据管理）≥ 80%。
- **测试命令**：`make test` 或 `pytest --cov=agentos --cov-report=term-missing`。
- **测试分层**：
  - 单元测试：Mock LLM + Mock 工具，测 agent 主循环逻辑、护栏触发、凭据管理。
  - 集成测试：Mock LLM + 真实工具（文件读取等），测 agent 与工具交互。
  - 端到端测试（可选）：真实 LLM，测完整流程（需 API Key，CI 中跳过）。

### 4.3 可扩展性

- **新增 Sub-Agent**：继承 `BaseAgent`，实现 `build_system_prompt()` 和 `get_allowed_tools()`，注册到 Orchestrator 即可。无需修改内核代码。
- **新增工具**：实现函数 + schema，注册到 `ToolRegistry`，agent prompt 中声明即可使用。
- **新增 LLM 供应商**：实现 `LLMClient` 接口（`chat` 方法），替换注入即可。
- **配置驱动**：`MAX_ITERATIONS`、`TIMEOUT_SECONDS`、工具白名单等通过配置文件/环境变量可调。

### 4.4 可观测性

- **结构化日志**：使用 `structlog`，所有日志含 `task_id`、`agent_run_id`、`iteration` 字段。日志中 key 仅以 `sk-****1234` masked 形式出现。
- **指标**：记录每 agent 的迭代次数、工具调用次数、LLM token 消耗、总耗时。
- **持久化轨迹**：每条 LLM 消息、工具调用入参出参均持久化到 SQLite，可回溯。
- **健康检查**：`GET /api/health` 返回服务状态 + 凭据配置状态 + 数据库连通性。

### 4.5 凭据安全威胁模型与防御方案

#### 威胁模型（STRIDE 简化版）

| 威胁 | 场景 | 风险等级 | 防御措施 |
|------|------|---------|---------|
| **信息泄露-源码** | API Key 硬编码在源码中 | 高 | 代码审查 + `.gitignore` 排除 .env + pre-commit hook 扫描 `sk-` 前缀 |
| **信息泄露-Git 历史** | Key 曾提交后删除但留在 history | 高 | 提交前自查 + `.gitignore` + 文档强调"不得提交" |
| **信息泄露-日志** | 日志/终端打印 key 明文 | 高 | 日志框架统一 mask + `getpass` 隐藏输入 + 代码审查 |
| **信息泄露-进程环境** | `export OPENAI_API_KEY=...` 进入 shell history | 中 | 使用 .env 文件加载（python-dotenv）而非命令行 export + 文档说明风险 |
| **信息泄露-.env 明文** | .env 文件被未授权读取 | 中 | 文件权限 600 + keyring 双存储 + 文档说明 .env 明文风险 |
| **篡改-配置文件** | .env 被恶意修改注入错误 key | 中 | keyring 作为权威源 + `update` 时验证旧 key |
| **拒绝服务-Key 耗尽** | Key 泄露后被滥用消耗额度 | 高 | key 不回显 + 定期 `status` 检查 + 文档建议设置 OpenAI 用量上限 |

#### 防御措施汇总

1. **绝不硬编码**：源码中无任何 key 字面量，pre-commit hook 扫描。
2. **绝不提交 Git**：`.env` 在 `.gitignore` 中，README 强调。
3. **绝不打印明文**：日志框架 mask，`status` 仅显示 `sk-****1234`。
4. **双存储**：keyring（Windows Credential Manager）为权威源，.env 为回退。
5. **隐藏录入**：`getpass.getpass()` 隐藏终端输入。
6. **文件权限**：.env 文件权限设为 600（仅 owner 可读）。
7. **.env 明文风险说明**：.env 为明文文件，进程环境可见，文档明确告知用户此风险，推荐优先使用 keyring。

---

## 5. 系统架构设计

### 5.1 分层架构

```
┌─────────────────────────────────────────────────────────────┐
│                     表现层 (Presentation)                      │
│         React + Open Design WebUI (TypeScript)               │
│   首页 / 任务详情 / 报告展示 / 凭据管理                          │
└──────────────────────────┬──────────────────────────────────┘
                           │ REST API + WebSocket
┌──────────────────────────▼──────────────────────────────────┐
│                     接口层 (API Gateway)                      │
│              FastAPI (Python async)                          │
│   POST /tasks · GET /tasks/{id} · WS /tasks/{id}/stream     │
│   POST /credentials/* · GET /health                          │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    业务逻辑层 (Business)                       │
│  ┌──────────────────────────────────────────────────────┐   │
│  │            AgentOrchestrator (中枢调度)               │   │
│  │   clone repo → asyncio.gather(并行派发) → 汇总结果     │   │
│  └──┬───────────────┬───────────────┬──────────────────┘   │
│     │               │               │                        │
│  ┌──▼────────┐  ┌──▼────────┐  ┌──▼────────┐               │
│  │CodeReview │  │Documenta- │  │Dependency │  ← Sub-Agent   │
│  │  Agent    │  │tion Agent │  │  Agent    │    层          │
│  └──┬────────┘  └──┬────────┘  └──┬────────┘               │
│     │              │              │                          │
│  ┌──▼──────────────▼──────────────▼──────┐                 │
│  │          Agent 内核 (core)              │                 │
│  │  BaseAgent(ReAct循环) · ToolRegistry    │                 │
│  │  Guardrails · MockLLM(test)             │                 │
│  └──────────────────┬─────────────────────┘                 │
│  ┌──────────────────▼─────────────────────┐                 │
│  │       CredentialManager (凭据管理)       │                 │
│  │   keyring + python-dotenv 双存储         │                 │
│  └────────────────────────────────────────┘                 │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    数据持久层 (Persistence)                   │
│              SQLite (Task / AgentRun / Message / ToolCall)    │
└─────────────────────────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    外部依赖 (External)                         │
│   OpenAI API · Git · OSV/NVD API · npm/PyPI registry         │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 中枢调度核心（AgentOrchestrator）设计

AgentOrchestrator 是系统的中枢，职责：

1. **任务接收**：从 API 层接收 `repo_url` 和 `agent_types`，创建 Task 记录。
2. **仓库克隆**：`git clone --depth 1` 到临时目录（浅克隆，减少体积）。
3. **并行派发**：`asyncio.gather(*[agent.run(task_context) for agent in selected_agents])`。
4. **状态推送**：每个 agent 的状态变化通过 WebSocket 推送到前端。
5. **结果汇总**：全部 agent 完成后，收集 `AgentResult` 列表，生成 `TaskResult`。
6. **清理**：删除临时目录，更新 Task 状态。

### 5.3 三个 Sub-Agent 分工

| Sub-Agent | 系统提示词定位 | 工具白名单 | 输出格式 |
|-----------|--------------|-----------|---------|
| CodeReviewAgent | "你是代码审查专家，识别代码坏味、安全风险、改进机会" | list_files, read_file, search_code, analyze_structure | JSON（issues + metrics） |
| DocumentationAgent | "你是技术文档工程师，生成清晰准确的项目文档" | list_files, read_file, search_code | Markdown 文档 |
| DependencyAgent | "你是依赖安全审计员，检查漏洞和过期版本" | list_files, read_file, check_package, search_web | JSON（dependencies + metrics） |

### 5.4 模块依赖关系

```
WebUI ──depends on──→ API Layer
API Layer ──depends on──→ AgentOrchestrator
AgentOrchestrator ──depends on──→ BaseAgent (×3 SubAgents)
BaseAgent ──depends on──→ ToolRegistry, Guardrails, LLMClient
BaseAgent ──depends on──→ Storage (Message/ToolCall 持久化)
CredentialManager ──depends on──→ keyring, python-dotenv
LLMClient ──depends on──→ CredentialManager (获取 key)
ToolRegistry ──depends on──→ 工具实现 (file ops, web, package API)
```

依赖方向严格自上而下，无循环依赖。CredentialManager 和 Storage 是叶子模块，被上层依赖。

### 5.5 完整数据流

1. **用户提交**：WebUI → `POST /api/tasks` → API Layer 创建 Task → 返回 task_id。
2. **克隆仓库**：Orchestrator `git clone` → 临时目录 → Task.status = running。
3. **并行分析**：Orchestrator `asyncio.gather` 派发三个 agent。
4. **Agent 循环**（每个 agent 独立）：
   - LLM 生成 thought + tool_call → Guardrails 检查 → ToolRegistry 执行 → 结果回填消息历史 → 持久化 Message + ToolCall → WebSocket 推送事件 → 下一轮。
5. **汇总**：三个 agent 完成 → Orchestrator 收集结果 → 生成 TaskResult → 持久化 → Task.status = completed → WebSocket 推送完成事件。
6. **展示**：WebUI 收到完成事件 → `GET /api/tasks/{id}/result` → 渲染三份报告 + 汇总摘要。

---

## 6. 核心数据模型

### 6.1 实体关系概览

```
Task (1) ──has many──→ AgentRun (N)
AgentRun (1) ──has many──→ Message (N)
Message (1) ──has many──→ ToolCall (N, optional)
```

### 6.2 Task（任务结构体）

```python
@dataclass
class Task:
    id: str               # UUID
    repo_url: str         # Git 仓库 URL
    agent_types: list[str]  # 选中的 agent 类型列表
    status: str           # pending | running | completed | failed
    created_at: datetime
    completed_at: datetime | None
    error: str | None     # 失败时的错误信息
    result: str | None    # 汇总结果 JSON（完成后）
```

**SQLite 表定义**：
```sql
CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    repo_url TEXT NOT NULL,
    agent_types TEXT NOT NULL,  -- JSON array
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    completed_at TEXT,
    error TEXT,
    result TEXT
);
```

### 6.3 AgentRun（Agent 执行记录）

```python
@dataclass
class AgentRun:
    id: str               # UUID
    task_id: str          # 关联 Task
    agent_type: str       # code_review | documentation | dependency
    status: str           # pending | running | done | failed | timeout | guardrail_violation
    iterations: int       # 实际迭代次数
    started_at: datetime
    completed_at: datetime | None
    final_report: str | None  # agent 最终输出
    error: str | None
    guardrail_log: str | None  # 护栏触发记录 JSON
```

**SQLite 表定义**：
```sql
CREATE TABLE agent_runs (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id),
    agent_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    iterations INTEGER DEFAULT 0,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    final_report TEXT,
    error TEXT,
    guardrail_log TEXT
);
```

### 6.4 Message（Agent 消息结构体）

```python
@dataclass
class Message:
    id: str               # UUID
    agent_run_id: str     # 关联 AgentRun
    role: str             # system | user | assistant | tool
    content: str          # 消息内容
    iteration: int        # 第几轮迭代
    created_at: datetime
    # assistant 消息可能携带 tool_call
```

**SQLite 表定义**：
```sql
CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    agent_run_id TEXT NOT NULL REFERENCES agent_runs(id),
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    iteration INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
```

### 6.5 ToolCall（工具调用入参出参）

```python
@dataclass
class ToolCall:
    id: str               # UUID
    message_id: str       # 关联 Message（触发此调用的 assistant 消息）
    tool_name: str        # 工具名称
    input: dict           # 工具入参 JSON
    output: str           # 工具输出
    success: bool         # 执行是否成功
    error: str | None     # 错误信息
    duration_ms: int      # 执行耗时
    created_at: datetime
```

**SQLite 表定义**：
```sql
CREATE TABLE tool_calls (
    id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL REFERENCES messages(id),
    tool_name TEXT NOT NULL,
    input TEXT NOT NULL,    -- JSON
    output TEXT,
    success BOOLEAN NOT NULL,
    error TEXT,
    duration_ms INTEGER,
    created_at TEXT NOT NULL
);
```

### 6.6 工具调用入参出参 schema

| 工具 | 入参 | 出参 |
|------|------|------|
| `list_files` | `{"path": str}` | `{"files": [{"path": str, "type": "file\|dir", "size": int}]}` |
| `read_file` | `{"path": str, "max_lines": int=200}` | `{"content": str, "total_lines": int, "truncated": bool}` |
| `search_code` | `{"pattern": str, "file_glob": str="*"}` | `{"matches": [{"file": str, "line": int, "content": str}]}` |
| `analyze_structure` | `{"path": str}` | `{"entry_files": [str], "directories": [str], "languages": [str]}` |
| `check_package` | `{"name": str, "version": str, "ecosystem": str}` | `{"latest_version": str, "vulnerabilities": [{"cve": str, "severity": str}], "outdated": bool}` |
| `search_web` | `{"query": str}` | `{"results": [{"title": str, "url": str, "snippet": str}]}` |

### 6.7 持久化存储结构

- **数据库文件**：`./data/agentos.db`（SQLite，文件级，Docker 中挂载 volume）。
- **临时仓库目录**：`./tmp/<task_id>/`（任务完成后清理）。
- **.env 文件**：`./.env`（仅含 `OPENAI_API_KEY=...`，权限 600，.gitignore 排除）。
- **日志目录**：`./logs/agentos.log`（轮转，单文件 10MB，保留 3 个）。

---

## 7. 凭据安全 + 分发完整设计

### 7.1 密钥双存储方案

#### 7.1.1 存储架构

```
CredentialManager
    ├── keyring (Windows Credential Manager)  ← 权威源（优先读取）
    └── .env 文件 (python-dotenv 加载)         ← 回退源
```

- **keyring**：通过 Python `keyring` 库写入 Windows Credential Manager，service name = `agentos`，username = `openai_key`。操作系统级加密存储，进程隔离。
- **.env**：通过 `python-dotenv` 加载，文件含 `OPENAI_API_KEY=sk-...`。明文存储，文件权限 600。

#### 7.1.2 录入流程（`setup`）

1. 检测 keyring 中是否已有 key → 已有则提示"已配置，如需更新请用 update"。
2. `getpass.getpass("请输入 OpenAI API Key: ")` 隐藏输入。
3. 校验格式：以 `sk-` 开头，长度 ≥ 20。
4. 校验失败 → 提示重新输入（最多 3 次）。
5. 校验通过 → 写入 keyring + 写入 .env（文件权限 600）。
6. 输出"配置成功"。

#### 7.1.3 查看状态流程（`status`）

1. 从 keyring 读取 key。
2. 存在 → 显示 `OpenAI API Key: configured (sk-****1234)`（仅显示前 3 + 后 4 位）。
3. 不存在 → 检查 .env → 存在则同上显示 + 警告"仅 .env 存储，建议迁移至 keyring"。
4. 均不存在 → 显示 `OpenAI API Key: not_configured`。

#### 7.1.4 更新流程（`update`）

1. 读取当前 key，调用 OpenAI `GET /v1/models` 验证旧 key 有效。
2. 验证失败 → 拒绝更新，提示"当前 key 无效或已失效"。
3. 验证通过 → `getpass` 录入新 key，校验格式。
4. 写入 keyring + .env（覆盖旧值）。
5. 输出"更新成功"。

#### 7.1.5 清空流程（`clear`）

1. 确认提示"确定要清除 API Key 吗？(y/n)"。
2. 删除 keyring 条目。
3. 删除 .env 中的 `OPENAI_API_KEY` 行（保留其他变量）。
4. 输出"已清除"。

#### 7.1.6 明文风险说明

- **.env 为明文文件**：任何有文件读权限的进程/用户均可读取 key。文档明确告知此风险。
- **进程环境可见**：通过 .env 加载后，key 进入进程环境变量，同机器其他进程理论上可通过 `/proc` 或进程枚举读取。文档说明此风险。
- **推荐优先使用 keyring**：Windows Credential Manager 提供操作系统级加密，安全性高于 .env。.env 仅作为 keyring 不可用时的回退。
- **不得使用命令行 `export`**：`export OPENAI_API_KEY=...` 会进入 shell history，文档明确禁止。

### 7.2 Docker 容器分发设计

#### 7.2.1 Dockerfile（多阶段构建）

```dockerfile
# Stage 1: 前端构建
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: 后端 + 前端产物
FROM python:3.12-slim
WORKDIR /app
# 安装系统依赖（git for clone）
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# 复制后端代码
COPY agentos/ ./agentos/
# 复制前端构建产物
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist
# 数据目录
RUN mkdir -p /app/data /app/tmp /app/logs
# 暴露端口
EXPOSE 8000
# 启动命令
CMD ["uvicorn", "agentos.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### 7.2.2 全新机器一键运行

```bash
# 1. 构建镜像
docker build -t agentos .

# 2. 运行容器（交互式配置 key）
docker run -it -p 8000:8000 \
  -v agentos_data:/app/data \
  agentos

# 或：通过环境变量配置 key（明文，仅用于 CI/测试）
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=sk-... \
  -v agentos_data:/app/data \
  agentos

# 3. 浏览器访问
open http://localhost:8000
```

#### 7.2.3 容器内密钥安全配置

- **推荐方式**：容器启动后通过 WebUI 凭据管理页面录入 key，写入容器内 keyring（注意：容器内 keyring 需挂载 volume 持久化，否则容器重建后丢失）。
- **CI/测试方式**：通过 `-e OPENAI_API_KEY=...` 环境变量传入（文档说明此为明文风险，仅用于测试）。
- **生产部署方式**：Render 平台通过 Dashboard 设置环境变量（加密存储），文档说明此方式。

### 7.3 公网部署架构

```
用户浏览器
    │
    ▼ HTTPS
Render (agentos.onrender.com)
    │
    ├── WebUI (静态文件, 由 FastAPI 托管)
    ├── FastAPI 后端 (uvicorn)
    ├── SQLite (持久卷 /app/data)
    ├── 临时仓库 (/app/tmp, 任务后清理)
    └── OpenAI API (出站调用)
```

- **平台**：Render（免费 tier，支持 Docker 部署、WebSocket、自动 HTTPS、持久磁盘）。
- **部署方式**：连接 GitLab 仓库，push 后自动构建 Docker 镜像并部署。
- **环境变量**：在 Render Dashboard 设置 `OPENAI_API_KEY`（加密存储，不进入代码）。
- **持久化**：Render 持久磁盘挂载到 `/app/data`，SQLite 数据库跨重启保留。
- **已知限制**：免费 tier 15 分钟无活动后休眠，首次请求需冷启动（约 30s）。

### 7.4 目标环境依赖约束

| 依赖 | 本地 Docker | Render 部署 |
|------|------------|-------------|
| Docker | 必需 | 不需要（Render 自管） |
| Git | 容器内已安装 | 容器内已安装 |
| Python 3.12 | 容器内已安装 | 容器内已安装 |
| Node.js 20 | 仅构建时 | 不需要（构建时已产出） |
| OpenAI API Key | 用户配置 | Render 环境变量 |
| 公网访问 | localhost:8000 | agentos.onrender.com |

---

## 8. 技术栈选型及详细理由

### 8.1 后端

| 组件 | 选型 | 理由 |
|------|------|------|
| **语言** | Python 3.12 | LLM SDK 生态最成熟（openai 官方库）；async/await 原生支持并行调度；agent 内核手写时 Python 表达力强、可读性好；课程评审对 Python 接受度高 |
| **Web 框架** | FastAPI | 原生 async 支持（asyncio.gather 并行 agent）；自动生成 OpenAPI 文档（前端对接方便）；WebSocket 内置支持（实时进度推送）；性能优于 Flask |
| **LLM SDK** | openai (Python) | 官方维护，function calling 原生支持（agent 工具调用核心）；接口稳定，Mock 友好（只需 Mock `chat` 方法） |
| **数据库** | SQLite | 文件级零配置，Docker 友好（挂载 volume 即可）；单机够用（本项目无多节点需求）；Python 标准库 sqlite3 无额外依赖 |
| **凭据存储** | keyring + python-dotenv | keyring 跨平台接入 Windows Credential Manager（满足安全要求）；python-dotenv 加载 .env（回退方案）；两者组合满足"双存储"要求 |
| **日志** | structlog | 结构化日志（JSON 输出），便于过滤 task_id/agent_run_id；可配置 mask 过滤器，防止 key 泄露 |
| **测试** | pytest + pytest-asyncio + pytest-cov | pytest 是 Python 测试事实标准；pytest-asyncio 支持异步测试（agent 主循环是 async）；pytest-cov 覆盖率报告 |

### 8.2 前端

| 组件 | 选型 | 理由 |
|------|------|------|
| **框架** | React 18 + Vite | React 生态成熟，组件复用性好；Vite 构建快，开发体验好；Open Design 对 React 支持最好 |
| **设计系统** | Open Design | 课程要求前端使用 Open Design（通用要求 §3.6）；提供完整组件库与设计 token，减少手写 CSS |
| **语言** | TypeScript | 类型安全，与后端 API schema 对齐；减少运行时错误 |
| **实时通信** | WebSocket（原生） | FastAPI WebSocket 原生支持；无需引入 Socket.IO 等额外库 |

### 8.3 LLM 服务商

| 组件 | 选型 | 理由 |
|------|------|------|
| **LLM** | OpenAI GPT-4o-mini | function calling 支持成熟（agent 工具调用核心能力）；价格低（适合学生项目）；响应速度快；Mock 接口简单（只需实现 chat 方法） |

### 8.4 容器与部署

| 组件 | 选型 | 理由 |
|------|------|------|
| **容器** | Docker（多阶段构建） | 前端构建与后端运行分离，镜像体积小；单条 build + run 可启动；Render 原生支持 Docker 部署 |
| **部署平台** | Render | 免费 tier 支持 Docker + WebSocket + 持久磁盘 + 自动 HTTPS；学生友好；push 自动部署 |

### 8.5 CI 流水线

| 组件 | 选型 | 理由 |
|------|------|------|
| **CI** | GitLab CI（.gitlab-ci.yml） | 交付要求指定 .gitlab-ci.yml；NJU Git 原生支持；必须含 `unit-test` job |
| **CI 任务** | unit-test（pytest）+ build（Docker） | unit-test 跑 pytest（Mock LLM，无需真实 key）；build 构建 Docker 镜像验证可打包 |

### 8.6 前端 Open Design 设计系统说明

- **设计系统**：Open Design（[github.com/nexu-io/open-design](https://github.com/nexu-io/open-design)）
- **使用范围**：全部 WebUI 页面（首页、任务详情、报告展示、凭据管理）
- **组件**：使用 Open Design 的 Button、Input、Card、Tabs、Badge、Progress、Layout 等基础组件
- **设计 token**：使用 Open Design 的颜色、间距、字体 token，确保视觉一致性

---

## 9. 全维度验收标准

### 9.1 功能验收

| 验收项 | 客观判定标准 |
|--------|-------------|
| 仓库提交 | 输入合法公开 Git URL → 返回 task_id → 任务状态变为 running |
| 仓库克隆 | 克隆成功 → 临时目录有仓库文件；非法 URL → 明确错误提示 |
| 代码审查 | 产出 JSON 报告，含 issues 列表（severity + file + description + suggestion） |
| 文档生成 | 产出 Markdown 文档，含至少 4 个章节（概述/安装/使用/API） |
| 依赖审计 | 产出 JSON 报告，含 dependencies 列表（name + version + vulnerabilities + recommendation） |
| 并行调度 | 三 agent 并行执行，总时间 ≤ 180s |
| 结果汇总 | 三份报告 + 汇总摘要均可通过 API 和 WebUI 获取 |
| 实时进度 | WebSocket 推送 agent 状态变化，前端 2s 内更新 |
| 凭据录入 | 首次运行引导录入 → status 显示 configured（masked） |
| 凭据管理 | update / clear 命令均正常工作，status 反映变化 |
| Docker 运行 | `docker build` + `docker run` 后 WebUI 可访问 |
| 公网部署 | Render URL 可访问，完整流程可运行 |

### 9.2 单元测试覆盖率

| 模块 | 覆盖率目标 | 测试方式 |
|------|-----------|---------|
| BaseAgent (ReAct 循环) | ≥ 90% | MockLLM + Mock 工具，测正常循环、超时、护栏触发、LLM 失败 |
| AgentOrchestrator | ≥ 80% | Mock agent，测并行调度、部分失败、全部失败 |
| ToolRegistry | ≥ 90% | 测注册、执行、未知工具、schema 校验、超时 |
| Guardrails | ≥ 95% | 测每个护栏规则触发与放行 |
| CredentialManager | ≥ 85% | Mock keyring，测 setup/status/update/clear、格式校验、回退 |
| 工具实现 | ≥ 80% | 测 list_files/read_file/search_code/check_package 正常与异常 |
| **总体** | **≥ 80%** | `pytest --cov=agentos --cov-report=term-missing` |

### 9.3 CI 自动测试流水线

- `.gitlab-ci.yml` 含 `unit-test` job：`pytest --cov=agentos --cov-report=term-missing --cov-fail-under=80`
- `.gitlab-ci.yml` 含 `build` job：`docker build -t agentos .`（验证可打包）
- 每次 push 自动触发 CI
- 最后一次 CI/CD 执行必须为 pass 状态
- CI 中不使用真实 API Key（全部 Mock LLM 测试）

### 9.4 文档完整性

| 文档 | 验收标准 |
|------|---------|
| SPEC.md | 覆盖全部 10 个章节，无 TBD/TODO |
| PLAN.md | 每个 task 含目标/文件/验证步骤，标注依赖与并行 |
| SPEC_PROCESS.md | 含设计关键节点、3 轮迭代节选、验证记录 |
| AGENT_LOG.md | 时间序，每条含时间戳/task编号/技能/prompt配置/commit hash/人工干预 |
| REFLECTION.md | 1500-2500 字，本人撰写，回答建议问题 |
| README.md | 含项目简介/安装/运行/分发命令/目录结构/安全边界章节 |

### 9.5 部署可用性

- Render URL 可访问，WebUI 正常渲染
- 提交公开 Git URL → 完整分析流程跑通 → 获得三份报告
- 凭据在 Render 通过环境变量配置
- README 写明获取、运行、key 安全配置、已知限制

---

## 10. 项目风险点与规避预案

### 10.1 开发过程风险

| 风险 | 影响 | 概率 | 规避预案 |
|------|------|------|---------|
| agent 内核复杂度超预期 | 开发延期 | 中 | 先实现 BaseAgent + MockLLM 单测，验证主循环正确后再接真实 LLM；TDD 保证每步可验证 |
| 三 agent 并行调度调试困难 | 集成阶段阻塞 | 中 | 每个 agent 独立开发+测试（worktree 隔离）；Orchestrator 先用 Mock agent 测并行逻辑 |
| 前端 WebSocket 实时更新实现复杂 | 前端延期 | 中 | 先实现轮询版本（GET 轮询），再升级 WebSocket；降级方案保底 |

### 10.2 智能体执行风险

| 风险 | 影响 | 概率 | 规避预案 |
|------|------|------|---------|
| agent 陷入死循环（反复调用同一工具） | token 消耗爆炸、超时 | 中 | Guardrails 迭代上限（MAX_ITERATIONS=10）+ 重复检测（连续 3 次相同 tool_call 则终止） |
| agent 调用工具参数错误 | 工具执行失败 | 高 | ToolRegistry schema 校验 + 工具内部 try-except + 错误结果回填让 agent 自修正 |
| LLM 返回非预期格式（无 tool_call 也无 final_report） | agent 卡住 | 中 | BaseAgent 解析失败时追加"请决定下一步操作或输出最终报告"提示，重试 3 次后强制终止 |
| agent 路径越界（读取仓库外文件） | 安全风险 | 低 | Guardrails 路径越界检查（所有路径参数 resolve 后必须在 repo_path 内） |
| 仓库过大导致克隆/遍历超时 | 任务失败 | 中 | 浅克隆（--depth 1）+ 文件数上限（500）+ 超时（60s 克隆 / 120s agent） |

### 10.3 凭据安全风险

| 风险 | 影响 | 概率 | 规避预案 |
|------|------|------|---------|
| .env 误提交到 Git | Key 泄露 | 中 | .gitignore 排除 .env + pre-commit hook 扫描 `sk-` 前缀 + 提交前自查 |
| 日志打印 key 明文 | Key 泄露 | 中 | structlog mask 过滤器 + 代码审查 + 测试断言日志中无 `sk-` 明文 |
| keyring 在容器中不可用 | 凭据管理降级 | 高 | 回退 .env 存储 + 警告用户 + 文档说明容器内推荐用环境变量 |
| key 失效或过期 | LLM 调用失败 | 低 | `update` 时验证旧 key + API 层捕获 401 错误并引导更新 |

### 10.4 容器部署风险

| 风险 | 影响 | 概率 | 规避预案 |
|------|------|------|---------|
| Docker 镜像体积过大 | 构建慢、部署慢 | 中 | 多阶段构建（前端构建产物仅复制 dist）+ slim 基础镜像 + .dockerignore 排除不必要文件 |
| Render 免费 tier 休眠 | 首次访问慢 | 高 | 文档说明冷启动延迟（约 30s）+ 可选升级付费 tier |
| Render 持久磁盘丢失 | 数据丢失 | 低 | SQLite 数据可重建（任务历史非关键）+ 文档说明免费 tier 限制 |
| 容器内 git clone 失败（网络） | 任务失败 | 中 | 克隆超时 60s + 明确错误提示 + 重试 1 次 |

### 10.5 歧义风险

| 风险 | 影响 | 概率 | 规避预案 |
|------|------|------|---------|
| "agent 自主决策"边界不清（何时停止？） | 实现分歧 | 中 | SPEC 明确：LLM 返回无 tool_call 的纯文本即视为最终报告，循环终止 |
| 工具 schema 格式不明确 | 前后端对接困难 | 中 | SPEC §6.6 明确定义每个工具的入参出参 JSON schema |
| "汇总报告"格式不明确 | 实现分歧 | 低 | SPEC 明确：汇总 = LLM 生成一段总结 + 三份报告原文，非重新生成 |
| 验证 agent 解读偏差 | 暴露 spec 缺陷 | 高 | 这是预期行为——验证的目的就是暴露歧义，记录到 SPEC_PROCESS.md 并修订 |

---
