# Project-wide guidance

These instructions apply throughout the repository. Follow more specific `AGENTS.md` instructions when working in a subdirectory.

## Changes and verification

Keep changes focused and consistent with existing patterns. Run the relevant tests and checks for the affected backend or frontend, and report any checks that could not be run. When changing shared behavior or APIs, consider both applications and update relevant documentation. Preserve tenant isolation and role-based access when handling project or task data; never commit secrets or credentials.

### Always Use Brackets with Control Statements

Use docs/rules/code-style.rule.md

### Comments

Use docs/rules/comment.rule.md

## When creating a commit

Use docs/rules/commit.rule.md

## Before fixing a bug or creating a feature

Use docs/rules/github_flow.rule.md

## When adding a regular expression

Use docs/rules/no-inline-re.rule.md
