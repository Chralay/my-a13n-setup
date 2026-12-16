---
name: write-client-service-spec
description: Write, review, or refine implementation-ready desktop and local client-service Specs covering local HTTP/IPC interfaces, main-process orchestration, local storage persistence ordering, child processes or OS tools, concurrency boundaries, and remote backend coordination. Use when a client feature involves its own local backend/service layer rather than pure web frontend UI, when client-owned architecture must be designed before external backend contracts freeze, or when a client-service Spec needs architecture alignment, defense-mechanism pruning, or review-driven updates.
---

# Write Client Service Spec

## Goal

Produce a concise, evidence-backed client-service Spec that locks local architecture, local interface contracts, persistence ordering, concurrency boundaries, and approved protective mechanisms before coding begins, so developers stay in control and downstream implementation does not silently invent extra architecture. Default to plain Chinese unless the user requests another language.

## Scope and Document Mode

- Use this skill when a feature touches a desktop or local client's own service layer: local HTTP or IPC routes, main-process/worker orchestration, local files/config/SQLite persistence, child processes or OS tools, offline/cache coordination, or cross-client state isolation.
- Do not use this skill as the primary workflow for pure web frontend projects, UI-only changes, or UI-heavy features whose local-service change is only a simple remote pass-through or single-key config read/write (use `write-frontend-spec` as the primary skill and document the simple local endpoint in its interface section).
- Default to **single-file partitioned mode** when the local service has substantive complexity (multi-step persistence ordering, child processes/OS tools, write concurrency, context-switch isolation, or a local state machine): keep local-service design and paired UI interaction/display rules in one Spec file, clearly separated by section, locking local-service boundaries first so UI and service never drift apart. When UI interaction is also complex, add an `入口与交互矩阵` in section 0 as needed without mixing two full Spec templates.
- Switch to **two-file decoupled mode** only when the user explicitly asks to split the documents during discussion, or when the task is purely local-service work with no UI changes.
- Never hardcode project-specific field names, endpoints, or business rules from another repository. Every contract item must come from the current project.

## Source Priority and Contract Separation

Resolve conflicts in this order:

1. Confirmed user decisions from the current discussion.
2. Latest requirement, API, or protocol contract.
3. Current repository code and actual runtime behavior.
4. Older plans, comments, and assumptions.

Mark every individual mandatory rule, default, status set, timeout, lock scope, or error action with an item-level source:

- `用户已确认`
- `需求或接口已定义`
- `当前代码已验证`
- `待远端确认`
- `Skill 建议，待确认`

Never let one confirmation id cover a section that mixes sources. Never claim code was inspected unless it was actually read. Never turn an omitted behavior into an exclusion, default, or accepted trade-off.

**Separate client-owned design from external remote dependencies.** When an external backend contract is not yet frozen (for example sync vs async mode, batch limits, or error codes are pending), mark the pending boundary as `待远端确认` with its affected sections and continue designing and reviewing client-owned local routes, persistence ordering, and concurrency boundaries. Backfill the affected sections once the remote contract freezes.

## Workflow

### Architecture Reconnaissance Gate

Treat the task as complex when any of the following holds and inspecting a few files is not enough to establish the real runtime path:

- the local service coordinates two or more persistence or external execution boundaries (such as local index/config/SQLite, disk directories, child processes/OS tools, and remote APIs), or the change spans multiple existing entry points and consumers;
- current state sources of truth are unclear (for example memory cache, index records, disk directories, and remote state coexist);
- the feature involves long-running async flows, partial batch failures, child-process lifecycle, write mutual exclusion, or crash recovery.

Skip this gate for single-entry, straightforward changes (such as `UI -> local service -> single known config/table read/write` or simple remote pass-through), greenfield isolated modules, or already-verified current behavior.

When reconnaissance is required:

1. Check whether `$feature-architecture-recon` is available in the current session.
2. If available, run it first to map real entry points, sources of truth, storage boundaries, child processes, and failure paths.
3. If unavailable, ask the user whether to introduce it and wait for the answer before tracing code or drafting section 0. Do not install, link, or copy the skill silently.
4. If the user declines, run minimal direct repository tracing covering affected routes/IPC, storage writers/readers, child processes, and concurrency points, and state evidence limits and unknowns explicitly.

Treat reconnaissance output as current-state evidence, not authority for target product decisions.

### 1. Establish Scope, Runtime Topology, and Evidence

- Identify target repositories, output path, document status, document mode (default single-file partitioned), requirement source, and external contract readiness.
- Verify the client's real runtime topology from code or user confirmation (for example single-instance single-window vs multi-window, local server/IPC architecture, shared disk/workspace root switching). Do not design compatibility defenses for window or deployment topologies that do not exist in the target client.
- Trace real paths end-to-end: `entry/IPC/route -> local service -> storage/child process/remote API -> consumer -> observable effect`.
- Preserve unrelated files. Default to delivering the Spec only; do not start coding unless separately authorized.

### 2. Write Prerequisite Confirmation in Section 0 (Same Target File)

For complex or medium-to-large changes, generate only metadata and section 0 in the target Spec first. Skip section 0 only for small, single-path changes with unambiguous local contracts, and state why skipping is safe.

```markdown
# <功能名称> Spec

> 状态：需求确认中，不可作为实施依据

## 0. Spec 前置确认

### 0.1 实施范围、文档模式与外部依赖状态
### 0.2 参与者与事实源矩阵
### 0.3 本地自有接口与操作生命周期矩阵
### 0.4 持久化顺序与异常落点矩阵
### 0.5 桌面端 4 类并发与隔离自检矩阵
### 0.6 防御机制裁剪表（Skill 建议 vs 用户拍板）
### 0.7 待确认问题
### 0.8 确认记录
```

Select only the matrices relevant to the feature and explain why any omitted matrix does not apply:

1. **参与者与事实源矩阵**：list actual participants—rendering layer (matching real window topology), local service, local persistence (index/config/SQLite/disk directories), child processes or OS tools, remote backend, and external client instances or management consoles—and specify the single source of truth for each data item (who writes, who reads, when caches invalidate).
2. **本地自有接口与操作生命周期矩阵**：define client-owned local HTTP/IPC boundaries (such as validate/preview, execute, query, cancel), operation identity (such as `operationId` or stateless call), sync wait vs async polling/push, and how local calls map to remote calls (marking unsettled remote pieces as `待远端确认`).
3. **持久化顺序与异常落点矩阵**：specify exact write ordering across remote calls, disk/recycle operations, local index/DB updates, and child-process launches, plus the exact resulting state after failure, timeout, or crash at each step (rollback, leave intact, or explicit follow-up state).
4. **桌面端 4 类并发与隔离自检矩阵**（mandatory verdict on every row—never skip silently）：
   - **同进程写互斥**：concurrent mutations on the same object or parent container (create, edit, copy, rename, submit, child-process launch); specify lock granularity (object/container/global) and rejection behavior.
   - **多实例 / 多入口并发**：multiple client processes, shared directories/accounts, or external consoles acting on the same target; check real client runtime topology first—if a single client only supports one page/window, explicitly mark single-instance multi-page as `本需求不适用` instead of inventing multi-window compatibility.
   - **上下文切换与路径隔离**：workspace/root-directory switch, account switch, app exit, or re-submission of the same target while an async step is in flight; specify whether completion binds original context and submission identity.
   - **异步迟到与乱序回包**：stale polling, batched, or post-cancel responses arriving after newer state; specify discard condition (request sequence, version, or session check).

   Each row must conclude with exactly one of: `纳入本期处理`, `明确不做（写清接受的后果）`, or `本需求不适用（写明原因）`.

5. **防御机制裁剪表（Skill 建议 vs 用户拍板）**：list every protective mechanism not explicitly demanded by the requirement (such as resume markers, dual-writes, file locks, custom timeouts, batch throttling, log sanitization, lazy cache invalidation) using this compact comparison:

```text
现有逻辑：<当前触发条件、当前处理和可观察结果>
计划逻辑：<新增机制后的处理和可观察差别；如有更简方案一并列出>
涉及边界：<直接受影响的模块/文件:方法及新增字段或状态>
收益与代价：<防住什么真实风险、增加多少复杂度；不做的后果及推荐结论>
```

**Hard constraint:** Only mechanisms explicitly approved by the user enter the formal Spec. Pruned or deferred mechanisms are recorded under Trade-off as explicit exclusions and must not be added silently during implementation.

Do not expand full TypeScript/JSON schemas, complete acceptance lists, or implementation details before section 0 passes confirmation.

### 3. Pass the Confirmation Gate

Consolidate blocking questions in one pass across:

1. scope, runtime topology, and pending remote assumptions;
2. local interface boundaries and operation lifecycle;
3. persistence ordering and failure/crash outcomes;
4. the 4 desktop concurrency/isolation verdicts;
5. defense-mechanism pruning decisions;
6. delivery scope and whether to stay in default single-file partitioned mode.

Review only section 0 during this gate. Advance to the formal Spec only after applicable matrices are complete, all 4 concurrency rows have explicit verdicts, defense mechanisms are pruned/approved, blocking questions are resolved, and the user explicitly confirms approval. Record approval in `0.8 确认记录`.

### 4. Convert the Same File into the Formal Spec

After explicit approval:

1. Change the status to `需求已澄清，待实现`.
2. Initialize `## 修改记录` after the metadata block and before section 0 (establishing the delivery baseline once finalized before coding).
3. Shrink section 0 into `## 0. 已确认决策索引` (decision id, short conclusion, source, canonical rule link, affected sections) so section 0 is a lookup index, not a second source of truth.
4. Expand the ten formal sections in the same file.

```markdown
## 0. 已确认决策索引

| 编号 | 已确认结论 | 来源 | 正式规则 | 影响章节 |
| ---- | ---------- | ---- | -------- | -------- |
| C1   | <简短结论> | <来源> | [R1](#r1) | <章节> |
```

### 5. Use the Ten-Section Outline

Keep sections concise; omit a section only when genuinely irrelevant and explain why. Never omit sections to hide unresolved decisions.

```text
1. 目标 / 非目标（含文档模式、外部远端契约依赖状态）
2. 现状与问题（基于仓库证据：现有入口、存储事实源、并发与落盘隐患）
3. 架构图与角色时序图（模块边界 + 主流程 sequenceDiagram + 并发/失败 sequenceDiagram）
4. 关键数据结构与持久化边界（存储位置、事实源、写入顺序、新增字段白名单）
5. 上下游依赖与调用链（渲染层 / 本地服务 / 子进程与OS能力 / 外部远端后端）
6. 关键假设、约束与并发矩阵（单一事实源：不变量、4类并发规则、超时与恢复边界）
7. 接口契约
   7.1 客户端自有本地接口（HTTP / IPC 路由、入出参、错误语义、操作生命周期）
   7.2 外部远端接口依赖（已定稿契约 + 待远端确认占位项）
   （单文件分区模式下，在 7.3 或明确分区承接前端页面交互与字段消费映射）
8. Trade-off 与防御机制裁剪记录（保留项理由 + 明确不做项及接受的代价）
9. 验收标准（可观察、可测试：主路径、部分失败、已承诺的并发边界、关键反例）
10. 风险、兼容性与分步实施清单（兼容影响 + 编码前白名单 + 中大型需求小闭环拆分建议）
```

### 6. Mandatory Role-Flow and Sequence Diagrams (Section 3)

- **Main flow MUST use `sequenceDiagram`**: explicitly separate participating lifelines (such as `渲染层`, `本地服务`, `本地存储/磁盘`, `子进程/系统工具`, `远端后端`, and external instances/consoles when relevant) and show request order, state/disk write timing, and failure return paths.
- **Committed concurrency or partial-failure scenarios MUST include a dedicated `sequenceDiagram`**: illustrate interleaved events (for example request 2 or context switch arriving while request 1 waits on a remote call or OS tool).
- Use `flowchart` only as a supplement for an intra-module decision tree; never let a single-track `flowchart` replace cross-role sequence diagrams.

### 7. Pre-Coding Control List and Small-Loop Rollout (Section 10)

To prevent uncontrolled large diffs or unapproved architecture additions during implementation, include in section 10:

1. **变更边界白名单**：explicit list of permitted new/changed local endpoints/IPC channels, persisted file/DB fields, and user-approved protective mechanisms. Any architecture-level mechanism outside this whitelist requires re-confirmation before coding.
2. **分步实施闭环建议**（for medium/large multi-layer changes）：propose 2–4 small, independently verifiable implementation/review loops (for example read-only query & state isolation -> core write path & persistence ordering -> concurrency mutex & failure cleanup), noting each loop's scope and acceptance check. Do not prescribe ordinary internal variable names or helper decomposition.

### 8. Keep One Source of Truth

- Define each rule completely in one canonical section (`4`, `6`, or `7`); link to it via stable anchors from other sections.
- Keep `现状与问题` strictly factual; never mix target design into it.
- Keep `验收标准` focused on externally observable or testable outcomes; do not invent new rules there.
- At every cross-reference, state the one-line conclusion needed locally before linking to the canonical rule.

### 9. Handle Reviews, Remote Contract Backfills, and Reopened Decisions

Classify post-delivery updates before editing:

- **Explanation, typo, or wording-only fix**: edit directly with focused checks; do not create a review column.
- **Confirmed business update or frozen remote contract backfill**: update canonical rules, dependent contracts, trade-offs, acceptance criteria, and risks in one pass using the decision index.
- **Unresolved behavioral or architectural fork**: switch status to `需求重新确认中，不可作为实施依据`, log options and affected sections in section 0, pause dependent formal edits until confirmed, then update affected sections together and restore `需求已澄清，待实现`.

Match verification scope to impact:

1. Prerequisite confirmation: check section 0, applicable matrices, concurrency verdicts, defense pruning table, and confirmation record.
2. First formal completion: perform one whole-document consistency pass.
3. Subsequent edits: check the decision index, affected sections, acceptance criteria, and risks; recheck the whole document only when scope, core sources of truth, persistence structure, main lifecycle, or three or more core sections change.

#### Record Spec Logic Changes During Code Review

At formal delivery, keep `## 修改记录` directly after metadata with the pre-coding delivery baseline fixed for the cycle:

```markdown
## 修改记录

> 交付基线：<日期 / 版本标识>；本轮编码与 Review 期间保持不变。

| 规则 / 涉及方法 | 原 Spec 逻辑（交付基线） | Review 1（日期） | Review 2（日期） |
| --- | --- | --- | --- |
| <规则链接> / <文件:方法> | <交付时的简短逻辑> | <本轮修改后的逻辑及简短原因> | <当前逻辑；未变时沿用上一列摘要> |
```

- Before the first logic change, state `交付后暂无逻辑修改`.
- Add one column per review round that changes Spec behavior, contracts, or acceptance rules; keep prior columns and carry forward concise summaries so baseline vs latest is immediately readable.
- Mark genuinely new rules as `原 Spec 未定义` and unverifiable history as `基线待核实`; never infer baseline rules from current code.

## Writing Style

- Use clear, direct Chinese with exact technical names (files, routes/IPC channels, persisted keys, statuses, error codes, user messages).
- Use explicit rules (`必须`, `只`, `不得`, `失败时保留`) rather than vague phrasing (`适当处理`, `按需同步`).
- Explain triggers, actions, and observable consequences concretely; avoid abstract buzzwords in place of actual behavior.
- Use tables for matrices, mappings, dependencies, errors, and trade-offs; use TypeScript/JSON blocks for exact contracts.

## Completion Gate

Before finalizing, verify:

- Every mandatory rule, default, lock scope, timeout, and error action has an item-level source or stays marked `待确认` / `待远端确认`.
- Complex features do not expand past section 0 before explicit user approval, and draft status clearly states `不可作为实施依据`.
- Runtime topology matches the real client (no defenses invented for non-existent multi-window/multi-page modes).
- All 4 desktop concurrency/isolation dimensions have explicit verdicts (`纳入本期处理` / `明确不做` / `本需求不适用`).
- All extra defense mechanisms were explicitly approved or pruned by the user; pruned items appear only as exclusions in Trade-off and never in formal rules or acceptance criteria.
- Section 3 includes a cross-role main `sequenceDiagram` and, where concurrency or partial failure is committed, a dedicated concurrency/failure `sequenceDiagram`.
- Local service contracts (`7.1`) and external remote dependencies (`7.2`) are clearly separated; pending remote items do not leak into confirmed acceptance criteria.
- Section 10 includes the pre-coding change boundary whitelist and, for medium/large changes, small-loop rollout guidance.
- Single source of truth, cross-reference local summaries, `修改记录` baseline rules, and `git diff --check` (when inside a repo) all pass.
- Report the output path, key confirmed boundaries, validation performed, and any remaining decision blocking implementation.
