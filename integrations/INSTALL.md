# Local agent integrations

These integrations teach Codex and Claude Code how to use the local `docmetry`
workflow. They generate the runtime question file, run extraction and
deterministic evaluation, and interpret results. They do not host extraction or
evaluation and do not make API calls unless a semantic answer adapter is
explicitly selected.

## Codex

For a personal Codex installation, copy the skill into the local skill folder:

```bash
cp -R integrations/codex/docmetry-eval ~/.codex/skills/
```

For repository-local distribution, keep the source under `integrations/` and
copy it into the target machine's Codex skills directory when needed.

## Claude Code

For a project-local Claude Code skill:

```bash
mkdir -p .claude/skills
cp -R integrations/claude-code/docmetry-eval .claude/skills/
```

The skill can also be copied into the user's Claude Code skills directory when
the installed Claude Code version supports user-scoped skills.

## Dependencies

Install extraction providers locally from the `docmetry` extras. Install only
the semantic adapter needed:

```bash
pip install -e ".[all-providers]"
pip install -e ".[gemini]"     # optional
pip install -e ".[openai]"     # optional
pip install -e ".[anthropic]"  # optional
```
