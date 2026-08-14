"""Tests for the consolidated `docmetry-eval` skill and related documentation.

This PR replaced two per-agent skill copies (`integrations/codex/docmetry-eval`
and `integrations/claude-code/docmetry-eval`) and a separate shared workflow
document (`integrations/shared/docmetry-workflow.md`) with a single shared
skill at `integrations/shared/docmetry-eval/`. These tests verify the new
skill's structure and content, that the old copies were removed, that the
workflow file was turned into a short compatibility pointer, and that the
top-level docs (`README.md`, `docs/README.md`, `integrations/INSTALL.md`)
were updated to reference the single shared skill.
"""

from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]

SHARED_SKILL_DIR = REPO_ROOT / "integrations" / "shared" / "docmetry-eval"
SHARED_SKILL_MD = SHARED_SKILL_DIR / "SKILL.md"
SHARED_AGENT_YAML = SHARED_SKILL_DIR / "agents" / "openai.yaml"
WORKFLOW_MD = REPO_ROOT / "integrations" / "shared" / "docmetry-workflow.md"
INSTALL_MD = REPO_ROOT / "integrations" / "INSTALL.md"
README_MD = REPO_ROOT / "README.md"
DOCS_README_MD = REPO_ROOT / "docs" / "README.md"


def _split_frontmatter(text: str) -> tuple[dict, str]:
    """Split a markdown file that starts with a YAML frontmatter block.

    Returns a tuple of (parsed_frontmatter, remaining_body).
    """
    assert text.startswith("---\n"), "expected file to start with YAML frontmatter"
    _, frontmatter, body = text.split("---\n", 2)
    return yaml.safe_load(frontmatter), body


def _relative_link_targets(markdown_text: str) -> list[str]:
    """Return every non-http(s) markdown link target in the given text."""
    import re

    targets = re.findall(r"\]\(([^)]+)\)", markdown_text)
    return [t for t in targets if not t.startswith(("http://", "https://"))]


# --- Consolidated skill directory layout ---------------------------------------


def test_shared_skill_directory_exists_with_expected_files():
    assert SHARED_SKILL_DIR.is_dir()
    assert SHARED_SKILL_MD.is_file()
    assert SHARED_AGENT_YAML.is_file()


def test_old_per_agent_skill_directories_were_removed():
    assert not (REPO_ROOT / "integrations" / "claude-code").exists()
    assert not (REPO_ROOT / "integrations" / "codex").exists()


# --- integrations/shared/docmetry-eval/SKILL.md ---------------------------------


def test_shared_skill_frontmatter_is_valid_yaml_with_required_fields():
    metadata, _ = _split_frontmatter(SHARED_SKILL_MD.read_text())
    assert metadata["name"] == "docmetry-eval"
    assert isinstance(metadata["description"], str)
    assert metadata["description"].strip()


def test_shared_skill_description_covers_both_agents():
    metadata, _ = _split_frontmatter(SHARED_SKILL_MD.read_text())
    description = metadata["description"]
    assert "Codex" in description
    assert "Claude Code" in description


def test_shared_skill_body_documents_agent_owned_question_generation():
    _, body = _split_frontmatter(SHARED_SKILL_MD.read_text())
    assert "The active agent writes the questions" in body
    assert "docmetry generate-questions" in body


def test_shared_skill_uses_python3_for_benchmark_invocation():
    text = SHARED_SKILL_MD.read_text()
    assert "python3 scripts/benchmark_providers.py" in text
    assert "\npython scripts/benchmark_providers.py" not in text


def test_shared_skill_documents_all_semantic_judge_providers():
    text = SHARED_SKILL_MD.read_text()
    for provider in ("gemini", "openai", "anthropic"):
        assert provider in text


def test_shared_skill_is_self_contained_and_does_not_reference_removed_workflow_doc():
    text = SHARED_SKILL_MD.read_text()
    assert "docmetry-workflow" not in text


def test_shared_skill_documents_question_jsonl_schema_fields():
    text = SHARED_SKILL_MD.read_text()
    for field in ("id", "question", "answerable", "expected_answer",
                  "required_evidence", "source_pages"):
        assert f'"{field}"' in text


# --- integrations/shared/docmetry-eval/agents/openai.yaml -----------------------


def test_shared_agent_yaml_is_valid_and_has_expected_interface_keys():
    data = yaml.safe_load(SHARED_AGENT_YAML.read_text())
    assert isinstance(data, dict)
    assert "interface" in data
    interface = data["interface"]
    assert interface["display_name"] == "Docmetry PDF Evaluation"
    assert isinstance(interface.get("short_description"), str)
    assert interface["short_description"].strip()
    assert isinstance(interface.get("default_prompt"), str)
    assert interface["default_prompt"].strip()


def test_shared_agent_yaml_default_prompt_references_skill_name():
    data = yaml.safe_load(SHARED_AGENT_YAML.read_text())
    assert "$docmetry-eval" in data["interface"]["default_prompt"]


# --- integrations/shared/docmetry-workflow.md (now a compat pointer) -----------


def test_workflow_compat_note_points_to_shared_skill():
    text = WORKFLOW_MD.read_text()
    assert "docmetry-eval/SKILL.md" in text


def test_workflow_compat_note_does_not_duplicate_full_workflow_content():
    text = WORKFLOW_MD.read_text()
    # The full workflow (question schema, provider matrix, judge env vars) now
    # lives only in the shared skill; the compat note must not re-duplicate it.
    assert "GEMINI_API_KEY" not in text
    assert "required_evidence" not in text
    assert "benchmark_providers.py" not in text
    assert len(text.splitlines()) < 20


def test_workflow_compat_note_relative_link_resolves():
    links = _relative_link_targets(WORKFLOW_MD.read_text())
    assert links, "expected at least one relative link in the compatibility note"
    for link in links:
        resolved = (WORKFLOW_MD.parent / link).resolve()
        assert resolved.is_file(), f"broken link in docmetry-workflow.md: {link}"


# --- integrations/INSTALL.md -----------------------------------------------------


def test_install_md_codex_snippet_copies_shared_skill():
    text = INSTALL_MD.read_text()
    assert "cp -R integrations/shared/docmetry-eval ~/.codex/skills/" in text


def test_install_md_claude_code_snippet_copies_shared_skill():
    text = INSTALL_MD.read_text()
    assert "cp -R integrations/shared/docmetry-eval .claude/skills/" in text


def test_install_md_no_longer_references_removed_per_agent_directories():
    text = INSTALL_MD.read_text()
    assert "integrations/codex/docmetry-eval" not in text
    assert "integrations/claude-code/docmetry-eval" not in text


# --- README.md -------------------------------------------------------------------


def test_readme_agent_skills_section_links_to_shared_skill():
    text = README_MD.read_text()
    assert "integrations/shared/docmetry-eval/SKILL.md" in text


def test_readme_no_longer_references_removed_workflow_doc():
    text = README_MD.read_text()
    assert "docmetry-workflow.md" not in text


def test_readme_install_snippet_copies_shared_skill_not_old_codex_copy():
    text = README_MD.read_text()
    assert "cp -R integrations/shared/docmetry-eval ~/.codex/skills/" in text
    assert "cp -R integrations/codex/docmetry-eval ~/.codex/skills/" not in text
    assert "integrations/claude-code" not in text


def test_readme_uses_python3_for_benchmark_invocation():
    text = README_MD.read_text()
    assert "python3 scripts/benchmark_providers.py" in text


# --- docs/README.md ---------------------------------------------------------------


def test_docs_readme_links_to_shared_skill():
    text = DOCS_README_MD.read_text()
    assert "../integrations/shared/docmetry-eval/SKILL.md" in text


def test_docs_readme_no_longer_references_removed_workflow_doc():
    text = DOCS_README_MD.read_text()
    assert "docmetry-workflow.md" not in text


# --- Cross-document link integrity ------------------------------------------------


@pytest.mark.parametrize(
    "doc_path", [README_MD, DOCS_README_MD, INSTALL_MD, WORKFLOW_MD]
)
def test_relative_markdown_links_resolve_to_existing_files(doc_path: Path):
    links = _relative_link_targets(doc_path.read_text())
    for link in links:
        target = link.split("#", 1)[0]
        if not target:
            continue
        resolved = (doc_path.parent / target).resolve()
        assert resolved.is_file(), f"{doc_path.name}: broken relative link {link!r}"