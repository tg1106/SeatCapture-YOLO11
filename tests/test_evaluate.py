from evaluate import evaluate


def test_counts_both_error_types():
    truth = [dict(spot="1", start_s="0", end_s="10", state="occupied"),
             dict(spot="1", start_s="10", end_s="20", state="free")]
    samples = [dict(t="2", spot="1", counted_free="True"),
               dict(t="12", spot="1", counted_free="False"),
               dict(t="14", spot="1", counted_free="True"),
               dict(t="99", spot="1", counted_free="True"),
               dict(t="14", spot="2", counted_free="True")]
    assert evaluate(truth, samples) == {"checks": 3, "false_free": 1, "missed_free": 1,
                                        "unmatched_free": 1}
