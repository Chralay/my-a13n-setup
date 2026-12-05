---
name: generate-commit-message
description: Read git staged changes and suggest a branch name plus a Chinese Conventional Commit message. Use when Codex is asked to draft, review, or improve a branch name or commit message from the staged index/diff, especially when the commit must be in Chinese, include header and body, use scope for larger changes, or explain background for substantial changes.
---

# Generate Commit Message

## Overview

Generate a suggested branch name and commit message from the git staging area only. Produce a concise branch name that reflects the staged intent and a message that follows Conventional Commits, uses English structural keywords, and includes Chinese content with at least a header and body.

Generate suggestions only; do not stage changes, commit, or push unless the user explicitly asks.

## Workflow

1. Inspect the current branch with `git branch --show-current` and staged changes with `git diff --cached --stat` and `git diff --cached`.
2. If no staged changes exist, state that the staging area is empty and stop. Do not generate a message from unstaged files unless the user explicitly asks.
3. Identify the commit type from intent:
   - `feat`: user-visible feature or new capability
   - `fix`: bug fix or incorrect behavior
   - `refactor`: internal restructure without behavior change
   - `perf`: performance improvement
   - `test`: tests only or test infrastructure
   - `docs`: documentation only
   - `style`: formatting, lint, naming, or non-behavioral style
   - `chore`: build, tooling, dependency, config, or maintenance
   - `ci`: CI/CD workflow changes
   - `revert`: revert a previous change
4. Suggest a branch name that represents the same primary intent as the commit type. Use a lowercase category prefix and a concise English kebab-case slug:
   - `feat` -> `feature/`
   - `fix` -> `fix/`
   - `refactor` -> `refactor/`
   - `perf` -> `perf/`
   - `test` -> `test/`
   - `docs` -> `docs/`
   - `style` -> `style/`
   - `chore` -> `chore/`
   - `ci` -> `ci/`
   - `revert` -> `revert/`
5. Prefer established repository branch conventions when they are visible locally and conflict with the default mapping. Do not run network commands merely to discover conventions. Do not switch, create, rename, or delete a branch.
6. Unless using an established issue-ID header convention, add a scope when the staged diff has a clear bounded area, especially for multi-file or larger changes. Prefer package, layer, component, feature, or subsystem names, for example `api`, `auth`, `router`, `service`, `db`, `docs`, `ci`.
7. Decide whether background is needed. Include a `Background:` section when the change is large, spans multiple areas, changes behavior or contracts, fixes a non-obvious issue, or depends on historical context. Omit background for small obvious edits.
8. Draft the final answer with the suggested branch first and the ready-to-use commit message second. If uncertainty matters, provide a brief note after both outputs instead of weakening them.

## Select Meaningful Changes

A commit message explains why the change exists, what changed compared with the previous behavior, and which consequences matter to a reviewer or future debugger. Be detailed about those decisions, not exhaustive about implementation branches.

- Compare the old and new staged code before writing each substantive bullet. Prefer “原先……，现在……” or an equivalent concise contrast over describing only the final implementation. For a bug fix, identify the old incorrect decision and its visible consequence before stating the correction. Do not invent a previous behavior or motivation absent from the diff or confirmed context.
- Select details by their value for understanding, reviewing, diagnosing, or reverting the change. Supporting safeguards and follow-up actions (such as stopping after a save failure, clearing cached fields, or restoring a path) normally do not need separate bullets when the main behavior already explains the fix. Include them when they are themselves the main change or a meaningful contract change. Do not turn the message into an execution trace or omit important failure behavior merely to shorten it.
- Use concrete method, file, or API names to locate the change, paired with a plain Chinese explanation of what changed and which problem it solves. Prefer the shortest unambiguous name, such as `updateTaskConfigById`; add the class name only when needed. Explain an unfamiliar key artifact on first mention, such as `taskSubmitConfig（提交配置文件）`. Express internal states and flags in business terms when their exact spelling is unnecessary: “取消排队后恢复为未计算” is easier to understand than `queued → wait`, and “默认显示的预处理阶段” explains more than `pre`. Keep exact identifiers when they are needed to distinguish behavior.
- Explain quantities in terms of the behavior that changed. For example, “由每组并发 3 次单任务查询，改为每次批量查询最多 20 个提交号” distinguishes request concurrency from batch size. Avoid a list of final constants such as “每批 20 个、每组 3 个、间隔 100ms” when it obscures that change. Verify the units and before/after meaning from the staged code.
- Give each bullet one distinct problem or review point. Combine mechanisms serving the same goal, such as sharing a file lock and checking the job ID to avoid deleting a new submission. Do not combine unrelated effects merely because they touch the same code: clearing submission information and correcting a computation-status inference are different points. Use short sentences to connect the change and its purpose instead of packing multiple actions behind semicolons.
- Lead with the main intent, then cover independently meaningful accompanying fixes and tests. “另外更新：” can distinguish an accompanying fix when useful or requested; it is not mandatory. Summarize tests by the business scenarios they cover rather than their fixtures, real-file writes, mocks, or lock orchestration, unless test infrastructure is the main change. Routine comment improvements can be mentioned briefly with the related work; do not give comment placement, wording, or deduplication a separate bullet unless documentation is the primary purpose. Never claim tests passed unless verified for the relevant version.
- Keep `Background:` focused on the original problem and motivation. Do not repeat the body or recount the conversation and abandoned approaches.

Example of a useful bug-fix bullet:

```text
- updateTaskConfigById 方法新增“取消排队”后删除当前 taskSubmitConfig 的逻辑。解决后台只更新状态、没有删除提交配置文件的问题。
```

The example illustrates the level of explanation, not a rule to copy project-specific behavior into other commits.

## Issue IDs and User Revisions

Preserve issue IDs explicitly supplied in the current task or clearly established by the staged changes. When the repository or user uses headers such as `feat#713648903: 中文摘要` or `fix#713648903: 中文摘要`, follow that convention instead of forcing a scope into the header. Otherwise use the normal `type(scope):` format and include a confirmed issue reference where appropriate. Never infer an issue number from an unrelated historical commit.

When revising a draft, retain accepted wording and structure and apply the user's corrections to the affected bullets. Recheck the staged diff if the factual basis may have changed. Do not silently restore details the user removed or repeat the same change in a new bullet.

## Output Format

Always output separate fenced `text` blocks for the suggested branch and commit message.

Use this structure:

Suggested branch:

```text
category/concise-english-slug
```

Commit message:

```text
type(scope): 中文摘要

- 中文正文第一行，说明做了什么。
- 中文正文第二行，说明为什么这么做或影响是什么。

Background:
- 中文背景说明，仅在较大或上下文复杂的修改中包含。
```

Rules:

- Derive both outputs from staged changes only; do not incorporate unstaged or untracked work.
- Use a lowercase branch category and an English kebab-case slug without spaces, underscores, issue numbers, or personal names unless the user or repository convention requires them.
- Keep the branch name concise while retaining the affected capability and intent; avoid mechanically copying every touched path.
- Suggest a new branch name even when the current branch is `main`, `master`, `develop`, detached, or already a topic branch. If the current topic branch already accurately represents the staged intent, it may be returned as the suggestion.
- Use English for Conventional Commit structure and labels, including `feat`, `fix`, optional `scope`, and `Background:`.
- Write the summary, body bullet text, and background bullet text in Chinese unless the codebase terminology is normally English.
- Keep the header concise, normally no more than 72 characters.
- Use imperative or result-oriented Chinese in the header, for example `fix(api): 修复文件上传校验失败`.
- The body must be present and explain the meaningful behavior, implementation, or review impact.
- Do not add a `Body:` label by default; the unlabeled bullet section after the header is the commit body.
- Format every body line as a bullet starting with `- `. If the body has multiple points, use one bullet per line.
- When `Background:` is included, format each background line as a bullet starting with `- `.
- Do not mention files mechanically unless the file names are important to understand the change.
- Do not include unstaged changes, untracked files, or speculative future work.
- If the user asks for multiple options, provide 2-3 branch-and-message pairs and mark the recommended pair.

## Quality Checks

Before finalizing:

- Verify the branch category matches the commit type or an established repository convention.
- Verify the branch slug is concise, English, lowercase kebab-case, and faithful to the staged intent.
- Verify the header type matches the actual staged intent.
- Verify scope is present for larger or clearly localized changes, unless the confirmed issue-ID header convention replaces it.
- Verify each substantive bullet explains a distinct change and its consequence, with an accurate before/after comparison when useful.
- Verify a reader can understand each problem and resulting behavior without decoding internal states or reading the implementation. Keep useful locating identifiers, distinguish concurrency from batch size, and remove supporting details that obscure the main change.
- Verify confirmed issue IDs and accepted user revisions are preserved.
- Verify `Background:` appears when the staged change is broad, risky, or non-obvious.
- Verify no private secrets or sensitive values from the diff are copied into the message.
