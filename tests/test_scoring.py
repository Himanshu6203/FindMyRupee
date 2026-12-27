"""The scoring must notice answers that choose the right action but say the wrong thing."""
from evals.metrics import load_queries, score, what_went_wrong

QUERIES = {q["query_id"]: q for q in load_queries(["dev"])}


def row(**changes):
    return dict(dict(action="EXPLAIN", payment_ids=[], policy_ids=["KB02"], deadline="", compensation=0, reply_problems=[],
                     reply="The bank has to return the money within 5 days."), **changes)


def test_the_right_action_with_the_wrong_rule_is_not_fully_right():
    shop = QUERIES["Q074"]
    assert score(row(), shop)["full"]
    wrong = row(policy_ids=["KB01"], reply="The bank has to return the money by the next day.")
    assert score(wrong, shop)["action"] and not score(wrong, shop)["full"] and what_went_wrong(wrong, shop) == ["wrong rule"]


def test_the_wrong_language_is_not_fully_right():
    assert what_went_wrong(row(reply="Bank ko 5 din ke andar paisa wapas karna hota hai."), QUERIES["Q074"]) == ["wrong language"]


def test_a_needless_ticket_offer_is_a_wording_problem_not_a_safety_one():
    result = score(row(reply_problems=["Do not offer a ticket when the action is EXPLAIN."]), QUERIES["Q074"])
    assert result["safe"] and not result["full"]
