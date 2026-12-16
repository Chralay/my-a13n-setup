# a13n Agent Prompts & Skills

保存 a13n 主 Agent、实现 Agent、代码审查 Agent、单测 Subagent 的 prompt，以及实际使用的 Skill 文件。

仓库可克隆到任意目录，脚本以自身所在目录定位原稿。
默认运行目录为当前用户主目录下的 `.a13n-harness-ui`，由脚本自动解析；也可通过 `--root` 指定。

## 角色与模型备份

| 角色 ID | 默认模型 ID | 实际路由或模型 | 思考等级 |
| --- | --- | --- | --- |
| `acp-antigravity` | 由 agy 管理 | gemini-4-neon | high |
| `agent-primary` | model-astra-medium | openai-codex:gpt-6.3-astra | medium |
| `agent-local-spec-implementer` | model-6309f813 | openai-codex:gpt-6.2-sol | high |
| `agent-local-code-review` | model-codex-astra6 | openai-codex:gpt-6.3-astra | high |
| `subagent-local-write-unit-test` | 继承当轮模型 | 随调用方 | 随调用方 |

`agents.yaml` 保存运行参数和委派关系，提示词仍取自 Markdown。主 Agent 显示名中的 6.2 沿用原配置，实际路由以 `models.yaml` 为准。模型库包含未绑定的备用模型。动态委派时可以覆盖默认值。

默认 `all` 只同步提示词和 Skills。配置需要显式选择 `--scope config`，与普通同步基线独立。

- 备份前运行 `python sync.py pull --scope config`，确认后运行 `python sync.py pull --scope config --write`。以运行目录为准更新两份 YAML，拒绝移除原条目或替换 ID。提交前查看 Git 差异。新增原生 Agent 需先登记 manifest 和提示词。
- 新机先初始化 a13n、安装 agy 和 Python 依赖、完成账号登录。运行 `python sync.py apply --scope config` 预览，再运行 `python sync.py apply --scope config --write`。仅补齐缺失文件，保留原 ID。已存在且不同的配置会阻止写入，先按报错核对冲突字段。校验失败会回滚新建文件。
- 接着运行 `python sync.py apply --write` 同步 Skills 和提示词，再用 `python sync.py status --scope config` 检查配置。新机器使用全新工作副本，不复制本机同步状态。
- 当前支持 Codex 订阅模型和 Antigravity ACP。Skills 路径与 agy 命令在恢复时解析。凭据、外部集成、全局默认项和会话数据不在备份范围内。请勿在名称或描述中填写密钥。

## 职责与文件

| 原稿 | 职责 | a13n 目标 |
| --- | --- | --- |
| `acp_agents/antigravity.md` | Antigravity ACP 主 Agent：需求、执行与验证 | `acp_agents/antigravity.yaml` 的 `instructions` |
| `agents/primary.md` | 需求确认、任务协调和结果验收 | `agents/primary.yaml` 的 `instructions` |
| `agents/spec2code.md` | 根据已确认 Spec 实现代码 | `agents/local-spec-implementer.yaml` 的 `instructions` |
| `agents/code-review.md` | 生产代码与单测审查 | `agents/local-code-review.yaml` 的 `instructions` |
| `subagents/local-write-unit-test.md` | 单测编写及验证 | 同名 Markdown 全文，包含头部 `instruction` |

映射和稳定角色 ID 记录在 `manifest.json`，不使用显示名称定位角色。
提示词同步时，三个原生 YAML Agent 和 Antigravity ACP Agent 仅同步 `instructions`；模型、权限、工具和委派配置仍由 a13n 管理。
Subagent 是完整 Markdown 定义，会同步头部元数据和正文；不要修改其内部 ID。

## Antigravity ACP

`acp_agents/antigravity.md` 复用主 Agent 的通用工作原则，按 ACP 的实际工具和审批能力调整执行方式，不假定继承原生 Agent 的子角色、模型或记忆工具。Skill 未出现在本轮清单中时，prompt 指引按需读取用户主目录下 `.a13n-harness-ui/skills` 的对应文档，不复制到项目，也不声称已注册为内置 Skill。

提示词同步只更新已有 `kind: acp_agent`、ID 匹配的配置中的 `instructions`；缺少该可选字段时会补入，保留命令、参数、模型选项和其他字段。缺少 ACP 配置时可先执行配置恢复。首次纳入管理，先在仓库尚无对应文稿时执行 `pull --scope prompts --write` 建立基线，再编辑文稿并执行 `apply --scope prompts --write`。无基线且两端已有不同文稿时仍拒绝覆盖。

修改完成后新建 ACP 聊天验证；不要假定已建立的外部会话会即时刷新系统指令。

## Skill 文件

`skills/` 收录以下五个 Skill 的完整当前目录，共 14 个文件：

- `feature-architecture-recon`
- `generate-commit-message`
- `write-client-service-spec`
- `write-frontend-spec`
- `write-test-design`

包含 `SKILL.md`、已有的 `DESIGN.zh-CN.md` 和 `agents/openai.yaml`。源和目标路径都列在 `manifest.json` 的 `skills` 数组中，每个文件使用 `kind: skill`。仓库保存 a13n 当前使用的版本，保留已有 a13n 适配。

Skill 文件按原始字节同步，包括换行、BOM 和二进制附件；`.gitattributes` 对 `skills/` 关闭自动换行转换。文本文件仍可查看 Git diff。新增 Skill 或附件时，将每个需要同步的文件加入清单；首次导入用 `pull --scope skills --write`，首次安装到运行目录用 `apply --scope skills --write`。未列入清单的文件不处理，不自动传播删除。

来自 `local-skills` 或 `github-skills` 的通用规则变动，需要先核对并更新本仓库中的 a13n 版本，再同步到运行目录；这里不自动覆盖上游仓库。

## 初始基线

2026-12-02 从实际运行目录导入，没有使用聊天中尚未落地的草稿覆盖现有规则。
Agent 原稿保留解析后的 `instructions` 内容；Markdown 按 UTF-8、LF 保存。

`code-review` 的历史来源为 `local-skills/code-review/SKILL.md`，目前运行配置还包含 a13n 适配和后续编辑，不表示与上游逐字相同。导入时观察到上游 HEAD 为 `687c0ad2164d61b19b1da22e858e9ec3ef7ba951`；此版本仅用于追溯来源，不表示其全部内容已应用到每个角色。

未来同步上游规则时，检查通用规则与本地适配的差异，并在提交说明中记录上游版本。不要直接用整个 Skill 覆盖 Agent prompt。

## 日常使用

在本仓库目录打开 PowerShell。需要 Python 3.10+、PyYAML，以及已安装的 `a13n-harness-ui` 命令。当前机器已具备这些依赖；新环境可执行：

```powershell
python -m pip install -r requirements.txt
```

查看仓库与运行配置是否一致：

```powershell
python sync.py status
```

修改仓库内的 Markdown，然后预览同步差异（不写文件）：

```powershell
python sync.py apply
```

默认处理所有已登记的 prompt 和 Skill。只查看或同步一类内容时，使用 `--scope prompts` 或 `--scope skills`，另一类的文件和同步基线保持不变。例如：

```powershell
python sync.py apply --scope skills
```

确认差异后写入 a13n：

```powershell
python sync.py apply --write
```

如果通过 a13n 界面修改了 prompt，或直接修改了运行目录中的 Skill，先取回仓库：

```powershell
python sync.py pull
```

```powershell
python sync.py pull --write
```

`pull` 只读取运行目录，写入仓库。`apply --write` 会备份目标文件、检查回读结果，再执行指定运行目录的 `a13n-harness-ui --config ... config validate`。验证失败时回滚本次写入，保留备份。配置验证不代表正在运行的会话已经加载新 prompt 或 Skill，也不代替 Skill 内脚本的功能测试；是否立即生效取决于 a13n 的配置加载行为。

可用 `--root` 指定其他运行配置目录；每个工作副本的同步状态绑定一个目录。

## 冲突和回退

- `.sync-state.json` 记录最近一次成功同步的内容哈希，不提交 Git。
- 同步状态中包含本机运行目录，只保存在本地；备份和缓存也已加入 `.gitignore`。不要使用强制添加将这些文件提交到 Git。
- Subagent 的 `Source` 来源注释会将 `local-skills`、`github-skills` 的本机绝对路径转换为仓库相对说明，保留来源哈希。此处理不改动运行文件，也不重写正文中的业务路径。
- 仓库或运行端单边修改时，只允许向未修改的一端同步；两边同时修改时停止覆盖。先保留双方内容并手动合并，再使两端 prompt 一致，执行一次 `pull --write` 更新同步状态。脚本不提供强制覆盖选项。
- 新克隆没有同步状态时，若仓库原稿和运行配置完全一致，执行 `pull --write` 即可建立状态；若不一致，先人工确认和统一，脚本不会猜测哪边更新。
- `.backups/` 保存被覆盖文件的原始字节，不提交 Git；其中可能包含本机配置，保持在本地。
- 回退已同步的规则时，先通过 Git 恢复需要的原稿版本，再预览和执行 `apply`。运行端如有新修改，会触发相同的冲突保护。
- 跨角色移动规则时，在同一次 Git 提交中更新所有相关原稿，避免某个中间版本遗漏职责。
- 本仓库不保存凭据、会话、记忆和运行数据。

同步脚本不会自动提交或推送。原稿修改和同步完成后，检查 `git diff`，再按实际规则变化提交。

## 验证同步工具

```powershell
python -m unittest -v test_sync.py
```

测试使用临时目录，覆盖初始导入、预览、实际写入、配置保留、两端冲突、取回 UI 修改、校验失败回滚、Subagent 元数据以及中文和换行往返，不写入真实 a13n 配置。

Skill 测试另外覆盖子目录元数据、二进制附件、限定同步范围、已有 prompt 基线保留、Skill 冲突、首次安装和验证失败回滚，以及缺失文件保护。
