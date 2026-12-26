"""Clicks through the real app without a browser."""
import pytest
from streamlit.testing.v1 import AppTest

from views import ask as ask_page


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    ask_page.get_service.clear()
    return AppTest.from_file("../app.py", default_timeout=20).run()


def html(app) -> str:
    return " ".join(str(e.proto.body) for e in app.get("html"))


def test_the_page_opens_with_the_customers_payments(app):
    assert not app.exception
    assert "Aarav’s payments" in html(app) and "Ritu Shah" in html(app)


def test_ask_then_raise_a_ticket(app):
    app.chat_input[0].set_value("My 2400 payment to Ritu failed a week ago").run()
    page = html(app)
    assert not app.exception
    assert "₹2,400 is stuck between the banks" in page and "₹600" in page
    next(b for b in app.button if b.label == "Raise this ticket").click().run()
    assert "Ticket FMR-1001 is raised" in html(app)


def test_typing_yes_raises_the_ticket(app):
    app.chat_input[0].set_value("My 2400 payment to Ritu failed a week ago").run()
    app.chat_input[0].set_value("haan kar do").run()
    assert "Ticket FMR-1001 is raised" in html(app)
    app.chat_input[0].set_value("yes").run()          # a second yes does not raise another one
    assert "FMR-1002" not in html(app) and not app.exception


def test_html_typed_by_a_visitor_is_shown_as_text(app):
    app.chat_input[0].set_value('<img src=x onerror=alert(1)> my payment failed').run()
    assert "<img" not in html(app) and "&lt;img" in html(app)


def test_switching_customer_clears_the_conversation(app):
    app.chat_input[0].set_value("My 2400 payment to Ritu failed").run()
    app.selectbox(key="user_id").set_value("U02").run()
    assert "Priya’s payments" in html(app) and "₹2,400" not in html(app)


def test_example_buttons_work_for_every_customer(app):
    for user in ask_page.get_service().store.customers:
        app.selectbox(key="user_id").set_value(user).run()
        app.button(key="example0").click().run()
        assert not app.exception, user
        app.session_state["turns"] = []


def test_the_results_page(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")

    def results():
        from views.results import page
        page()

    page = AppTest.from_function(results, default_timeout=20).run()
    assert not page.exception
    assert "88 of 100" in html(page)
