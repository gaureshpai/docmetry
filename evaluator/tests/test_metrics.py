from docmetry.metrics import bbox_iou, normalize, token_precision_recall, word_error_rate


def test_normalize_handles_pdf_line_wrapping():
    assert normalize("saturated\nclays") == "saturated clays"


def test_token_precision_recall_is_multiset_aware():
    precision, recall = token_precision_recall(
        "$84,150 over-excavation", "$84,150 over-excavation extra"
    )
    assert precision < 1
    assert recall == 1


def test_bbox_iou():
    assert bbox_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1


def test_word_error_rate():
    assert word_error_rate("one two three", "one two") == 1 / 3
