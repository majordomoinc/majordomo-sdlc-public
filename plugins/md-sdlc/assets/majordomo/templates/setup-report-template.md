# Sandbox Setup Report

**Date**: [DATE]

**Repository**: [REPO NAME / PATH]

## Detected Stack

| Dimension | Detected Value |
|---|---|
| Language(s) | [e.g. TypeScript, Python] |
| Package Manager | [e.g. pnpm 9.x, uv 0.4.x] |
| Framework | [e.g. Next.js 14, FastAPI, none] |
| Test Framework | [e.g. Vitest, pytest] |
| Coverage Tool | [e.g. c8, pytest-cov] |
| Linter | [e.g. ESLint, Ruff] |
| Formatter | [e.g. Prettier, Black] |
| Type Checker | [e.g. tsc, mypy, none] |
| Build Tooling | [e.g. Vite, tsc, go build, none] |
| CI Configuration | [e.g. .github/workflows/ci.yml, none] |
| Runtime Version (pinned) | [e.g. Node 22.x from .nvmrc, Python 3.12 from pyproject.toml] |

## Best Practices Applied

<!-- Record which language/framework best-practice steps were executed. -->

| Step | Status | Notes |
|---|---|---|
| Runtime version verified / switched | [OK / WARN / BLOCKED] | [e.g. switched to Node 22 via nvm] |
| Lockfile-aware install used | [OK / SKIPPED] | [e.g. npm ci] |
| Virtual environment created/activated | [OK / N/A] | [Python only] |
| Project compiles / type-checks cleanly | [OK / WARN / BLOCKED] | [e.g. tsc --noEmit passed] |
| Linter passes with zero errors | [OK / WARN / BLOCKED] | [command run and result] |
| go mod tidy / cargo fetch executed | [OK / N/A] | [Go / Rust only] |
| .env presence checked | [OK / WARN / N/A] | [warn if .env.example exists but .env absent] |
| CI setup steps reviewed | [OK / N/A] | [surface if CI YAML present] |

## Installed Dependencies

<!-- List packages or modules installed, grouped by package manager. -->

- [package manager]: [summary of what was installed, e.g. "1423 packages from package-lock.json"]

## Service Scope

<!-- Record the resolved context.service_paths scope, so later stages in the
     same session can read it from this file instead of it being re-sent. -->

| Field | Value |
|---|---|
| Mode | [`include` / `exclude` / `all`] |
| Paths | [list of repo-relative paths, or "(none — whole repository)"] |

## Majordomo Readiness

| Check | Status | Notes |
|---|---|---|
| `.majordomo/skills/` readable | [OK / BLOCKED] | |
| `.majordomo/templates/` readable | [OK / BLOCKED] | |
| `.majordomo/memory/` writable | [OK / BLOCKED] | |
| All canonical skill files present | [OK / BLOCKED] | [list any missing] |
| All template files present | [OK / BLOCKED] | [list any missing] |

## Toolchain Verification

| Tool | Version | Command Run | Status |
|---|---|---|---|
| Language runtime | [version] | [command] | [OK / BLOCKED] |
| Package manager | [version] | [command] | [OK / BLOCKED] |
| Test runner | [version] | [dry-run command] | [OK / BLOCKED] |
| Linter | [version] | [command] | [OK / WARN / BLOCKED] |
| Formatter | [version] | [command] | [OK / WARN / BLOCKED] |
| Type checker | [version] | [command] | [OK / WARN / N/A] |

## Assumptions

- [Each assumption made during setup that cannot be verified from the repository alone]

## Blockers

<!-- Leave empty if setup completed successfully. -->

- [Description of blocker, the step that failed, the error output, and the recommended remediation]
