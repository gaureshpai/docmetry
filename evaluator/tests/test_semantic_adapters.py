from types import SimpleNamespace

import pytest

from docmetry.semantic import AnthropicJudge, OpenAIJudge, get_semantic_judge


def test_openai_adapter_reads_response_text():
    judge = OpenAIJudge.__new__(OpenAIJudge)
    judge._model = "test"
    judge._client = SimpleNamespace(
        responses=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(output_text='{"answer":"ok"}')
        )
    )

    assert judge.answer_from_artifact(question="Q", artifact_text="A") == "ok"


def test_anthropic_adapter_reads_first_text_block():
    judge = AnthropicJudge.__new__(AnthropicJudge)
    judge._model = "test"
    judge._client = SimpleNamespace(
        messages=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                content=[SimpleNamespace(text='{"answer":"ok"}')]
            )
        )
    )

    assert judge.answer_from_artifact(question="Q", artifact_text="A") == "ok"


def test_semantic_provider_aliases_are_explicit():
    assert get_semantic_judge.__name__ == "get_semantic_judge"
    with pytest.raises(ValueError, match="semantic provider"):
        get_semantic_judge("local-unknown")
