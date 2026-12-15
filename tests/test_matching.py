from eval.matching import contains, element_scores


def test_whole_number_matching():
    assert contains("The pass is $12 per day.", "12")
    assert not contains("Up to 120 GB.", "12")
    assert not contains("Costs 3.12 per MB.", "12")
    assert contains("It ends with 12.", "12")


def test_french_number_formats():
    assert contains("Les frais sont de 1,50 $ par minute.", "1.50")
    assert contains("des frais de 2 % du montant", "2%")
    assert contains("12 $ par jour", "12 $")


def test_text_elements_are_case_insensitive_substrings():
    assert contains("Waived when you order ONLINE.", "online")
    assert contains("No 30 days’ notice is needed", "30 days' notice")


def test_element_scores():
    s = element_scores("US pass: $12/day (was $10).", "12", "10")
    assert s["completeness"] == 1.0
    assert s["forbidden_found"] == ["10"]
