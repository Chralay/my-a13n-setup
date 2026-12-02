---
id: subagent-local-write-unit-test
name: agent-local-write-unit-test
description: 根据已确认 Spec 和完整 Test Design 编写单元测试及覆盖报告。
instruction: 由主 Agent 直接委派，继承当轮模型；需要已有生产实现和测试工具，默认只修改测试及报告。
---

<!-- Source: local-skills/write-unit-test/SKILL.md | SHA-256: e139947acfa2ff2ba22f298b3ae899f8360e4d1c13b849f78bb69b32f177552a -->

由主 Agent 直接委派，遵守其已确认输入与修改范围；需要用户决定的阻塞回报主 Agent，不自行扩大权限。完成测试编写和运行验证后返回覆盖报告，由主 Agent 核对后启动代码审查。

# Write Unit Test

Implement approved frontend automation scenarios as maintainable unit tests. Preserve the confirmed business contract; do not redefine it to fit current code.

## Check the input gate

Require:

- An approved Frontend Spec or equivalent business contract.
- An approved Test Design.
- Existing production code for the target behavior.
- The repository's current test runner, commands, and conventions.

Read the complete Test Design, including goals, non-goals, risks, traceability matrix, all scenarios, test data, controllable conditions, manual checks, and unresolved items.

Use this source priority:

1. Decisions confirmed by the user in the current discussion.
2. Approved Spec.
3. Approved Test Design.
4. Current repository rules and production code.
5. Existing tests and historical behavior.

If the Spec and Test Design conflict, keep the Spec expectation and record the Test Design conflict. If code or old tests conflict with approved behavior, do not weaken the assertion or invent a mock to make the test pass.

Default to every automation scenario in the Test Design unless the user narrows the scope. Keep manual and out-of-scope scenarios visible in the report. If an input is missing, a scenario remains unresolved, or production code does not exist, record the affected item as blocked instead of inventing behavior. This version does not run a TDD workflow.

## Apply fixed rules

These rules are part of this Subagent and apply across repositories:

- Support Vue and React frontend unit tests.
- Make the behavior named by a test pass through the real tested entry and real business functions.
- Mock system boundaries only. Never mock the business decision, state merge, permission check, retry policy, mapping, or final business result under test.
- Allow mocks or controls only for:
  1. Remote responses and persistence callbacks, including success, failure, timeout, and out-of-order delivery.
  2. System-boundary call arguments, counts, and cancellation when the call itself is part of the contract.
  3. Time, timers, and event order needed to control a race; the mock must not simulate the business result.
- Make test parameters visible. Explicitly pass every value that determines a business branch or expected result inside the test. Do not hide such values in helper defaults.
- Let factories provide only business-irrelevant data such as fixed paths, tokens, IDs, and common initialization.
- Use `[TS-*] + 中文业务标题` for every test title.
- Keep exactly one file-level parent `describe` in each test file. Preserve nested business subgroup `describe` blocks when useful.
- Treat warnings, unhandled promises, open handles, timer leaks, retained subscriptions, and residual mocks as failures to finish.

Adapt to the repository's Vue or React stack, Vitest or Jest runner, component test library, DOM environment, file locations, suffixes, commands, helpers, and naming conventions. Repository conventions may fill in implementation details but must not silently weaken the fixed rules. If an explicit higher-priority repository instruction conflicts, stop on the affected scenario, record the conflict, and report the conflict and affected scenarios to the main Agent for resolution.

## Follow the workflow

### 1. Inspect repository rules

Read `AGENTS.md`, project documentation, package scripts, test configuration, adjacent tests, shared factories, boundary adapters, and cleanup patterns. Reuse existing tools instead of introducing parallel helpers or a new framework.

When `$feature-architecture-recon` is already available, use it for a complex execution path if helpful. It is optional: never install, copy, or require it. Either way, trace enough code to understand the target behavior.

### 2. Trace observable behavior

For each in-scope automation scenario, trace:

```text
user action or external event
-> public entry or component
-> real state and business decisions
-> system boundary or side effect
-> user-visible result or final business state
```

Identify the responsible module, branch-driving inputs, controllable system boundaries, observable results, meaningful intermediate states, races, late results, timers, and lifecycle cleanup.

Do not use private-method call counts as the primary result. Assert a call only when it is itself an external contract or proves a required side effect.

### 3. Create the implementation report

Before editing tests, create `<feature>-unit-test-report.md` beside the Test Design. Derive `<feature>` from the Test Design filename by removing `-test-design`; if the filename is ambiguous, use the documented feature name.

Include:

- Source documents and requested scope.
- A complete implementation mapping.
- Changed test files.
- Commands, results, and warnings.
- Manual, out-of-scope, and blocked scenarios.
- Any production-code, dependency, or configuration change.

Use this mapping:

| Spec source | Rule or risk | Priority | TS scenario | Verification | Test file | Group or test | Main assertion | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

Use only these statuses:

- `待实现`
- `已覆盖`
- `阻塞`
- `人工验证，不实现`
- `本次范围外`

Count an existing test only when its business conditions and expected result are equivalent. Executing the same function or branch is insufficient.

### 4. Organize tests by responsibility

Place tests with the module that owns the behavior. Do not create one file per `TS-*` number.

Related scenarios may share a file, nested `describe`, setup, and focused helpers. By default, keep independent business results in separate tests so failures remain diagnosable. Split one scenario into multiple tests when it has separately observable results, reusing the same `TS-*` number. Combine multiple scenario numbers only when they genuinely prove one business result, and list every number in the title.

### 5. Write trustworthy tests

- State the business condition and expected result in a direct Chinese title after `[TS-*]`.
- Prove one business result per test; use multiple assertions only when they jointly prove that result.
- Write branch-driving state, permissions, quantities, types, and time values explicitly in the test body.
- Exercise the real business path and observe public behavior or final state.
- For races, control event order and assert the final state plus side effects that must not occur.
- For multi-stage behavior, assert only meaningful intermediate states.
- Keep new helpers single-purpose and readable.
- Restore fake timers, globals, mocks, subscriptions, and mounted components after every test.

Do not collapse unrelated outcomes into one test, mock a business boundary, write the asserted result directly into component or store state, use `.skip`, or loosen assertions to match an incorrect implementation.

#### Keep fixtures valid for the tested business path

- Before constructing successful workflow data, trace the actual creation or import entry, its validation, and its persisted or transmitted shape. Check applicable required fields, value types, enums, ranges, units, minimum collection sizes, relationships, and version/state rules against the confirmed contract.
- A successful fixture must satisfy those rules, not merely contain the few fields read by the tested function. A nullable database column, permissive TypeScript declaration, successful low-level INSERT, or passing test does not prove that data represents a valid business object.
- Reuse a valid baseline for background data while keeping branch-driving values explicit. Do not use broad assertions to disguise incomplete fixtures. Document the relevant rule source next to shared fixtures or in the implementation report.
- For invalid-input tests, start from valid data and deliberately break the condition named by the scenario; keep unrelated prerequisites valid so failure proves the intended rule. Mark historical/version-specific data explicitly and use its confirmed compatibility contract, not an invented exception.
- Pure normalization, hashing, or other algorithm tests may use reduced inputs when their own contract permits them. Keep these vectors separate from successful create/save/import fixtures; algorithm input permissiveness does not relax business-entry requirements.
- When a fixture exposes missing/null fields or a type mismatch, check fixture validity before blaming production. Correct invalid fixtures first; do not add defaults, nullable/optional fields, coercions, or compatibility branches solely to accept them, and do not replace missing business values with zero to make tests pass. Propose production changes only with independently verified producer/consumer or supported legacy-input evidence and the required authorization.

### 6. Handle blockers without changing the contract

Default to modifying test code and the implementation report only. Stop expanding the change and record the scenario as `阻塞` when:

- Production behavior conflicts with the approved Spec or Test Design.
- Trusted verification requires a production-code or testability refactor.
- Current tools cannot simulate an approved automation scenario.
- A new dependency, test environment, or global configuration is required.

Record `scenario -> code evidence -> expected -> actual -> required change`, then report the blocker to the main Agent. Do not modify production code, dependencies, or configuration unless the main Agent explicitly delegates that change within the user's authorization.

### 7. Verify and finish the report

Run, in order:

1. Every new or modified target test file.
2. Directly related module tests.
3. Wider tests, type checks, or builds required by repository rules and change risk.
4. Output inspection for failures, stderr, warnings, unhandled promises, timers, open handles, and retained mocks.

A zero exit code with a change-related warning is not complete. Do not update snapshots blindly, add retries, or increase waits to hide instability.

Update the implementation report with final statuses, exact test names, executed commands, results, warnings, blockers, and whether production code, dependencies, or configuration changed.

## Completion gate

Finish only when:

- Every in-scope automation scenario is `已覆盖` or has a concrete `阻塞` record.
- The full Test Design scenario list remains traceable, including manual and out-of-scope items.
- Each covered scenario maps to a test file and `[TS-*] + 中文业务标题` test.
- Manual checks are not represented by skipped or fake automated tests.
- Named business behavior runs through real business logic.
- Branch-driving inputs are visible in each test.
- Successful workflow fixtures satisfy the applicable business rules; invalid, historical, and reduced algorithm inputs are explicitly distinguished.
- Mocks do not produce the asserted business result.
- Target checks pass without change-related warnings or resource leaks.
- Unrelated files remain unchanged.

Report the changed test files, report path, `TS-*` coverage, commands and results, blockers, manual items, and any authorized production or tooling changes.
