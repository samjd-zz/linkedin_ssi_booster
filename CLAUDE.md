# Claude Code Guidance

Use the repository-wide development rules in [`AGENTS.md`](AGENTS.md) for
project architecture, coding conventions, grounding and privacy boundaries,
verification, and Docker workflows. Keep those rules as the shared source of
truth; do not create a conflicting second set here.

The canonical project version is `services.shared.__version__`; follow
[`AGENTS.md`](AGENTS.md) when updating versioned documentation for a release.

Before editing, inspect the relevant implementation, tests, and docs. Prefer a
small focused change, preserve existing public interfaces, and summarize the
files changed plus the verification performed when finished.
