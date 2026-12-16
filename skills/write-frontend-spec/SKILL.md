---
name: write-frontend-spec
description: Write, review, or refine implementation-ready frontend Specs from requirements, current repository code, API or WebSocket contracts, and confirmed user decisions. Use when Codex needs to create or restructure a frontend Spec or technical plan, clarify ambiguous product behavior before designing implementation details, audit a Spec against current code, apply review decisions consistently across affected sections, or prepare a cross-surface frontend change for implementation and acceptance.
---

# Write Frontend Spec

## Goal

Produce a concise, evidence-backed frontend Spec that another engineer can implement and verify without rediscovering key decisions. Default to plain Chinese unless the user requests another language.

## Source Priority

Resolve conflicts in this order:

1. Confirmed user decisions from the current discussion.
2. Latest requirement, API, backend, or protocol contract.
3. Current repository code and runtime behavior.
4. Older plans, comments, and assumptions.

State overrides explicitly, for example `确认结果优先于需求原文`. Do not invent fields, fallback logic, migrations, or future scope. Ask focused questions when the answers materially change the contract; otherwise state the smallest safe assumption.

Mark every individual decision as one of `用户已确认`, `需求或接口已定义`, `当前代码已验证`, `参考项目行为，仅供参考`, or `Skill 建议，待确认`. Never use one confirmation id to cover a section that mixes sources. Split mixed decisions or mark each table row separately. Never claim code was inspected unless it was actually read. Do not turn an omitted state or behavior into an exclusion, default, or accepted trade-off.

When evidence is incomplete, separate `已确认`, `建议默认值（待确认）`, and `待确认`. Common UX practice is only a proposal, not evidence. Do not write proposed defaults as final requirements or acceptance criteria.

## Workflow

### Architecture Reconnaissance Gate

Before locking the Spec, decide whether the existing implementation needs deeper reconnaissance. Treat the feature as complex when any of these conditions apply:

- the flow crosses several frontend, service, backend, or persistence boundaries;
- state ownership, identities, sources of truth, or active runtime paths are unclear;
- the design depends on asynchronous jobs, WebSockets, retries, concurrency, recovery, or cleanup;
- focused repository tracing cannot establish the current behavior with sufficient evidence.

For a complex feature:

1. Check whether `$feature-architecture-recon` is available to the current Codex session. A shared folder existing on disk does not by itself make the skill available.
2. If available, use it first to establish the current flow, sources of truth, invariants, failure paths, and evidence chains.
3. If unavailable, ask the user whether to introduce it, then stop and wait for the answer before tracing code or drafting section 0. Do not install, link, or copy the skill without the user's approval.
4. If the user approves, use the user-approved installation or project-association workflow, then run the reconnaissance before continuing the Spec.
5. If the user declines, continue with this skill's minimal repository tracing and state the evidence limits and remaining unknowns explicitly.

Skip this gate for simple, greenfield, or already-verified behavior. The user does not need to mention both skills in the original prompt. Treat reconnaissance output as current-state evidence, not as authority for target business decisions.

### 1. Establish Scope and Evidence

- Identify the target project, output path, document status, requirement source, and client/service boundary.
- Inspect the real implementation path. Trace `file -> field or state -> consumer -> user-visible effect` instead of stopping at the first definition.
- Separate current behavior, target behavior, confirmed decisions, and unresolved points.
- Keep a compact evidence ledger for material rules. If code or runtime evidence is unavailable, say so instead of reconstructing it from habit.
- Preserve unrelated files. Do not implement the feature unless the user also asks for code changes.

### 2. Decide Whether Product Confirmation Is Required

Default to a prerequisite confirmation phase when any of these conditions apply:

- business terms, reference-project concepts, or similar interactions are easy to confuse;
- the UI has multiple states such as enabled, disabled, editing, read-only, or replay;
- lifecycle decisions include start, finish, cancel, switch, exit, or failure recovery;
- the same state or data has several consumers;
- user-visible behavior is not yet fully defined.

Skip the phase only for simple, single-path behavior whose requirements are already explicit, and state why it is safe to skip.

#### Clarify Observable Trade-offs Before Choosing Mechanisms

Prefer resolving meaningful behavior choices during Spec preparation, after inspecting the relevant code and contracts. Do not leave discoverable choices to implementation or review by default.

- Avoid benefit-only questions such as "要不要统一", "要不要最新状态", or "是否保持一致". Agreement with that goal does not by itself confirm the strongest timing or consistency guarantee.
- For an unresolved choice, lead with a concise comparison: current logic, proposed logic, directly affected methods, and the benefit/cost that needs a decision. Explain the verified trigger and user-visible difference; name inspected files and methods and summarize each intended change, without expanding into a full call graph or code listing. Mark uncertain impact as unverified; do not invent methods, race scenarios, or precise cost estimates.
- Specify the affected data, fields, consumers, and timing. For example, protecting saved data from stale writes and requiring every current UI response to show the latest data are separate decisions.
- Recommend the simplest alternative that meets the confirmed requirements, with its accepted delay or limitation made explicit. Let the user decide that behavioral trade-off; do not ask them to choose getters, cache references, extra parameters, or helper structure when those choices preserve the same contract.
- Record the confirmed behavior and accepted trade-off in the Spec, including the consistency scope or update timing when relevant. Do not turn an abstract preference into an unconfirmed strict guarantee, or use an accepted display delay to relax independent persistence or submission protections.

Use this compact comparison for each material choice; keep each item brief and expand only where the decision requires it:

```text
现有逻辑：<触发条件、当前处理和用户看到的结果>
计划逻辑：<改后的处理和用户可见差别；有多个方案时分别简述>
涉及方法：<文件:方法> — <改什么；其他直接受影响的方法同样简述>
收益与代价：<收益、维护成本或行为限制；推荐方案及理由>
```

Method names make the proposed scope reviewable; they are not a request for the user to design internal implementation details.

### 3. Write the Prerequisite Confirmation in the Target Spec

For the first draft of a feature that requires confirmation, write only metadata and section 0 in the target Spec. Do not expand the full implementation Spec yet:

```markdown
# <功能名称> Spec

> 状态：需求确认中，不可作为实施依据

## 0. Spec 前置确认

### 0.1 实施阶段
### 0.2 术语与参考项目差异
### 0.3 入口与交互矩阵
### 0.4 生命周期矩阵
### 0.5 状态归属与消费边界
### 0.6 Skill 建议方案
### 0.7 待确认问题
### 0.8 确认记录
```

Use user-visible language. Prefer state and behavior matrices that show what the user does in each state, what appears, and what is retained or cleared. Define each ambiguous term with both `用户看到什么` and `不代表什么`.

Select only the matrices the feature needs, and state why an omitted matrix is irrelevant:

- reference-project differences: reference behavior, keep/remove/change decision, source, and open point;
- entry and interaction: page state, control visibility and availability, action, visible result, retention or cleanup, confirmation, and source;
- lifecycle: event, prior state, entry action, active restrictions, normal exit, failure or cancellation rollback, final retained state, and source;
- state ownership: data, source of truth, purpose, creation and release timing, and persistence;
- consumer boundary: whether each view or runtime consumer reads the data, presentation, failure cleanup, and source.

Keep invented entries, switches, defaults, copy, exit semantics, recovery behavior, and delivery phases under `Skill 建议方案` or `待确认问题`. Do not turn reference behavior or common UX into project requirements.

Do not define complete TypeScript interfaces, internal adapters, async identities, concurrency mechanisms, acceptance criteria, or risk lists during this phase. Raise a technical choice in section 0 only when it changes user behavior or a system boundary.

### 4. Pass the Confirmation Gate

Consolidate all blocking questions in one pass under these themes:

1. terms and scope;
2. entry points, controls, and interactions;
3. lifecycle;
4. persistence, historical compatibility, and failure handling;
5. presentation boundaries across pages and runtime consumers;
6. delivery phase and acceptance scope.

Review only section 0 during this gate. Continue to the formal Spec only when the applicable matrices are complete, blocking questions are resolved, Skill proposals remain separated from confirmed decisions, and the user explicitly says the prerequisite confirmation is approved or communicates the same meaning. Record that approval in `0.8 确认记录`. Never infer approval or fill remaining product behavior silently.

Keep prerequisite confirmation review focused on product meaning, interaction, and scope. Reserve formal Spec review for technical feasibility, rule completeness, and consistency.

### 5. Convert the Same File into the Formal Spec

After explicit approval:

1. Change the status to `需求已澄清，待实现`.
2. Expand the ten formal sections in the same file.
3. Reduce section 0 to an `已确认决策索引` containing only decision ids, concise conclusions, sources, links to canonical rules, and affected sections.
4. Put full logic only in the formal sections; rely on Git history for discarded alternatives.
5. At formal Spec delivery, initialize the `修改记录` described in section 9. Keep the last delivery before this coding/review cycle as its baseline.

```markdown
## 0. 已确认决策索引

| 编号 | 已确认结论 | 来源 | 正式规则 | 影响章节 |
| ---- | ---------- | ---- | -------- | -------- |
| C1   | <简短结论> | <来源> | [R1](#r1) | <章节> |
```

Treat section 0 as a lookup index, not a second source of truth.

### 6. Lock the Contract

Define the smallest complete set of rules needed for implementation:

- user entry, visible behavior, messages, and permission boundaries;
- state source of truth, identifiers, mappings, and transitions;
- request, response, event, and error semantics;
- loading, disabled, empty, failure, retry, concurrency, and cleanup behavior;
- compatibility and rollout constraints that are actually required.

For async or multi-client flows, also define ordering, idempotency, stale-data handling, reconnect or fallback behavior, and which side makes the final decision.

Do not choose missing batch semantics, eligibility states, partial-failure behavior, refresh timing, selection retention, retry policy, or request shape. List the confirmed portion first, then ask for the decisions that block a complete contract. Do not finalize dependent interfaces or acceptance criteria until those decisions are settled.

Confirm user behavior and product boundaries before designing state, interfaces, or internal mechanisms. Do not freeze adapters, internal identities, snapshots, or concurrency mechanisms while entry points, exit behavior, normal completion, or failure rollback remain unresolved.

### 7. Use the Default Outline

Lightweight Specs shorten the content within the existing outline; they do not replace it with a reduced structure that omits necessary design. Keep applicable sections concise. Omit a section only when it is genuinely irrelevant and briefly explain why; a simple feature or the label "lightweight" is not by itself a reason to skip necessary design.

Use the following order:

1. `目标 / 非目标`: Fix delivery scope and exclusions.
2. `现状与问题`: Cite exact current files, behavior, and gaps.
3. `架构图与流程图`: Show component ownership, system boundary, and complex sequences.
4. `关键数据结构`: Define shared states, records, identifiers, and mappings.
5. `上下游依赖`: State guarantees required from upstream and impact on downstream surfaces.
6. `关键假设与约束`: Record invariants and decisions that implementation must not reinterpret.
7. `接口`: Define exact paths, parameters, payloads, responses, events, and errors.
8. `Trade-off`: Explain each chosen decision, benefit, and accepted cost.
9. `验收标准`: Express observable, testable outcomes derived from the contract.
10. `风险、兼容性`: Cover rollout order, historical data, fallback limits, and known failure modes.

Before these sections, add a short metadata block when useful:

```markdown
> 状态：需求已澄清，待实现
>
> 需求依据：<latest source>
>
> 适用项目：`<project>`
```

### 8. Keep One Source of Truth

- Describe each process or rule completely in one canonical section.
- Add stable anchors for rules referenced from several places; link back instead of restating them.
- Let `关键假设与约束` and `接口` own contract rules. Let `验收标准` test those rules rather than redefine them.
- Keep current-state facts in `现状与问题`; do not mix them with the target design.
- If a confirmed decision replaces old wording, name the replacement once near the beginning and link to its canonical rule.
- At each reference, state the one result the local reader needs before linking to the full rule. Do not force readers to follow an id just to understand the basic outcome. Acceptance criteria may restate scenario, action, and observable result, but not duplicate internal mechanisms.

### 9. Handle Reviews and Reopened Decisions

Use the same observable trade-off questions for behavioral gaps discovered during implementation or review. Ordinary implementation choices that preserve the confirmed contract do not reopen product confirmation.

Classify review follow-up before editing:

- For an explanation, typo, or isolated sentence change, edit directly and run only focused checks.
- For a new business conclusion already confirmed by the user, record its affected sections and update the canonical rule, dependent interfaces, trade-offs, acceptance criteria, and risks together.
- For an unresolved business question, change the status to `需求重新确认中，不可作为实施依据`, record the decision, alternatives, and affected sections in section 0, and pause dependent formal-section edits until the user confirms it.

After reconfirmation, update all affected sections in one pass and restore `需求已澄清，待实现`.

Match review scope to impact:

1. During prerequisite confirmation, check only section 0, applicable matrices, and the confirmation record.
2. When the formal Spec is first completed, check the whole document once for scope, data, interfaces, lifecycle, acceptance, and risk consistency.
3. For later changes, check the decision index, affected sections, and corresponding acceptance criteria and risks. Recheck the whole document only when the change affects scope, core state ownership, persistence structure, the main lifecycle, or at least three core sections.

#### Record Spec Logic Changes During Code Review

At formal delivery, add a `修改记录` section after the metadata and before the decision index/body. Identify the last delivered Spec before the current coding/review cycle by its known date/version or commit; keep that baseline fixed throughout the cycle. Prerequisite drafts do not establish a delivery baseline. Do not silently replace it with the latest revision or invent a missing baseline from current code.

When code review changes Spec behavior, contracts, or acceptance rules, update the canonical text and this table together:

- Add one column per review round that changes Spec logic, labeled with the round and date; consolidate that round's edits in the same column.
- Use one row per affected rule, with its rule link and directly affected `file:method` names. Summarize the original delivered logic in the baseline column and the resulting logic in each review column, adding a short reason where useful.
- Retain previous columns. Carry unchanged short summaries forward so the baseline and rightmost column directly show the cumulative difference, without requiring readers to reconstruct intermediate changes.
- For a rule first changed in a later round, recover its baseline from the delivered Spec; mark genuinely new rules as `原 Spec 未定义`. If history cannot be verified, mark it `基线待核实` rather than guessing. If a rule returns to its baseline behavior, say so.
- Before the first logic change, state `交付后暂无逻辑修改`; do not fill the table with unchanged rules. Code-only fixes and wording/formatting changes without a logic change do not create review columns.
- This is a concise history of delivered rule changes, not a second implementation contract or a record of unconfirmed proposals. Keep full logic in the canonical sections and synchronize affected acceptance rules; distinguish Spec changes from fixes that merely bring code into compliance.

Table shape, not actual project history:

```markdown
## 修改记录

> 交付基线：<日期 / 版本标识>；本轮编码与 Review 期间保持不变。

| 规则 / 涉及方法 | 原 Spec 逻辑（交付基线） | Review 1（日期） | Review 2（日期） |
| --- | --- | --- | --- |
| <规则链接> / <文件:方法> | <交付时的简短逻辑> | <本轮修改后的逻辑及简短原因> | <当前逻辑；未变时沿用上一列摘要> |
```

## Writing Style

- Use short, direct Chinese sentences and precise technical names.
- Name exact files, components, fields, endpoints, event types, statuses, and user messages when known.
- Use tables for mappings, ownership, dependencies, errors, and trade-offs.
- Use Mermaid when a focused diagram makes the flow, important branches, state transitions, or cross-component ordering easier to understand than prose alone. Apply this equally to lightweight Specs. When the flow involves cross-tab state/credential changes, WebSocket or polling races, or multi-step async interleaving, prefer `sequenceDiagram` to show participant ordering and failure branches instead of using only a single-track `flowchart`. Prefer short text or a table when it is clearer; do not draw diagrams merely to fill a section or translate every code-level condition into nodes. Keep diagrams focused on decisions and outcomes the reader needs to review.
- Use TypeScript, JSON, or text blocks for exact contracts; keep examples internally consistent.
- State user-visible behavior before implementation detail.
- Distinguish public contract fields from internal backend states.
- Prefer explicit rules such as `必须`, `只`, `不得`, and `失败时保留` over vague wording such as `适当处理` or `按需刷新`.
- Avoid implementation diaries, speculative abstractions, repeated background, and code listings that do not clarify a contract.

## Completion Gate

Before finalizing, verify:

- Every target behavior is supported by a requirement, confirmed decision, or inspected code path.
- Every `必须`, `只`, `不得`, default, status set, timeout, and error action has an item-level source or remains marked `待确认`.
- A complex feature does not expand beyond section 0 before explicit user approval, and its draft status says it is not an implementation basis.
- Applicable confirmation matrices and `0.8 确认记录` are complete without requiring readers to reconstruct decisions from the whole document.
- Material choices briefly compare current logic, proposed logic, affected files/methods, and benefits/costs; confirmed rules identify scope, timing, and accepted limitations instead of strengthening an abstract goal.
- After code-review-driven Spec changes, `修改记录` preserves the delivered baseline and prior review columns; its latest summaries agree with the canonical rules and acceptance criteria.
- Skill proposals, reference behavior, and common UX remain proposals until the user confirms them.
- The prerequisite confirmation and formal Spec remain in one file; after approval, section 0 is only a decision index.
- Goals, constraints, data structures, interfaces, acceptance criteria, and risks do not contradict one another.
- Each complex flow covers success, failure, loading or disabled state, concurrency, and cleanup where applicable.
- Acceptance criteria are externally observable or mechanically testable and include important negative cases.
- No acceptance item depends on an unresolved decision; keep it pending until the contract is confirmed.
- Cross-references include the necessary local result summary; anchors, code fences, tables, identifiers, and examples are valid.
- The first formal draft received a whole-document consistency check; later review changes received the impact-appropriate focused or full check.
- The document does not add unused fields, unrequested migration, or speculative future scope.
- The document never claims a file, branch, endpoint, or runtime result was checked when it was not.
- Relevant document checks and `git diff --check` pass when the Spec is written into a repository.

Report the output path, key confirmed boundaries, validation performed, and any remaining decision that blocks implementation.
