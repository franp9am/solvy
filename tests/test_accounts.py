import re

import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app
from app.topics import TOPICS

GOOD_PASSWORD = "tři zelené lampy u rybníka"
INVITE_CODE = "pozvánka-do-solvy"


@pytest.fixture(autouse=True)
def empty_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "solvy.sqlite3"))
    monkeypatch.setenv("SOLVY_INVITE_CODE", INVITE_CODE)
    database.create_tables()


def new_browser() -> TestClient:
    return TestClient(app, follow_redirects=True)


def register(browser: TestClient, login: str, password: str = GOOD_PASSWORD, invite_code: str = INVITE_CODE):
    return browser.post(
        "/register",
        data={"login": login, "password": password, "password_again": password, "invite_code": invite_code},
    )


def login_link_on_parent_page(parent_browser: TestClient) -> str:
    page = parent_browser.get("/account").text
    return re.search(r'value="(http[^"]+/child-login/[^"]+)"', page).group(1)


def add_child_and_read_login_link(parent_browser: TestClient, name: str) -> str:
    parent_browser.post("/children", data={"name": name})
    return login_link_on_parent_page(parent_browser)


def child_id_on_parent_page(parent_browser: TestClient) -> int:
    page = parent_browser.get("/progress").text
    return int(re.search(r"/children/(\d+)/points/reset", page).group(1))


def solve_first_exercise_of_first_topic(child_browser: TestClient) -> int:
    """Returns the points the exercise is worth."""
    topic = TOPICS[0]
    exercise = topic.exercises[0]
    child_browser.post(
        f"/topics/{topic.id}/exercises/{exercise.id}/answer", data={"answer": exercise.correct_answer}
    )
    return exercise.points


def test_registered_parent_lands_on_account_page_to_add_child_and_stays_logged_in():
    browser = new_browser()
    response = register(browser, "tata")
    assert response.url.path == "/account"
    assert browser.get("/").url.path == "/progress"


def test_registration_form_is_shown_only_with_invite_code_and_passes_it_on():
    browser = new_browser()
    assert browser.get("/register").status_code == 403
    assert browser.get("/register", params={"invite_code": "uhodnutá"}).status_code == 403
    form = browser.get("/register", params={"invite_code": INVITE_CODE})
    assert form.status_code == 200
    assert f'name="invite_code" value="{INVITE_CODE}"' in form.text


@pytest.mark.parametrize("wrong_invite_code", ["", "uhodnutá"])
def test_registration_without_right_invite_code_is_refused(wrong_invite_code):
    browser = new_browser()
    assert register(browser, "tata", invite_code=wrong_invite_code).status_code == 403
    assert browser.get("/").url.path == "/login"


def test_nobody_registers_while_server_has_no_invite_code(monkeypatch):
    monkeypatch.delenv("SOLVY_INVITE_CODE")
    assert register(new_browser(), "tata", invite_code="").status_code == 403


@pytest.mark.parametrize("weak_password", ["kratke", "12345678", "heslo123", "tata1985"])
def test_registration_refuses_weak_password(weak_password):
    browser = new_browser()
    response = register(browser, "tata", weak_password)
    assert response.status_code == 400
    assert browser.get("/").url.path == "/login"


def test_registration_refuses_differing_passwords_and_taken_login():
    register(new_browser(), "tata")
    response = new_browser().post(
        "/register",
        data={
            "login": "Tata",
            "password": GOOD_PASSWORD,
            "password_again": GOOD_PASSWORD + "x",
            "invite_code": INVITE_CODE,
        },
    )
    assert response.status_code == 400
    assert "už někdo používá" in response.text
    assert "Hesla se liší" in response.text


def test_parent_logs_in_again_after_logout_and_wrong_password_is_refused():
    browser = new_browser()
    register(browser, "tata")
    browser.post("/logout")
    assert browser.get("/progress").url.path == "/login"
    assert browser.post("/login", data={"login": "tata", "password": "něco jiného"}).status_code == 401
    assert browser.post("/login", data={"login": "TATA", "password": GOOD_PASSWORD}).url.path == "/progress"


def test_child_logs_in_by_link_and_parent_sees_points_and_solved_count():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    login_link = add_child_and_read_login_link(parent_browser, "Anička")

    child_browser = new_browser()
    assert child_browser.get(login_link).url.path == "/topics"
    earned_points = solve_first_exercise_of_first_topic(child_browser)

    parent_page = parent_browser.get("/progress").text
    assert f"Anička · ⭐ {earned_points}" in parent_page
    assert f"1 z {len(TOPICS[0].exercises)}" in parent_page
    assert "/child-login/" not in parent_page


def test_reset_points_keeps_solved_exercises():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    child_browser = new_browser()
    child_browser.get(add_child_and_read_login_link(parent_browser, "Anička"))
    solve_first_exercise_of_first_topic(child_browser)

    child_id = child_id_on_parent_page(parent_browser)
    parent_page = parent_browser.post(f"/children/{child_id}/points/reset").text
    assert "Anička · ⭐ 0" in parent_page
    assert f"1 z {len(TOPICS[0].exercises)}" in parent_page

    solve_first_exercise_of_first_topic(child_browser)
    assert "Anička · ⭐ 0" in parent_browser.get("/progress").text


def test_new_login_link_replaces_old_one_but_keeps_logged_in_browser():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    old_link = add_child_and_read_login_link(parent_browser, "Anička")
    logged_in_child_browser = new_browser()
    logged_in_child_browser.get(old_link)

    child_id = child_id_on_parent_page(parent_browser)
    parent_browser.post(f"/children/{child_id}/login-link")
    new_link = login_link_on_parent_page(parent_browser)
    assert new_link != old_link

    assert new_browser().get(old_link).status_code == 404
    assert new_browser().get(new_link).url.path == "/topics"
    assert logged_in_child_browser.get("/topics").url.path == "/topics"


def test_parent_cannot_see_or_change_child_of_another_parent():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    add_child_and_read_login_link(parent_browser, "Anička")
    child_id = child_id_on_parent_page(parent_browser)

    other_parent_browser = new_browser()
    register(other_parent_browser, "soused")
    assert "Anička" not in other_parent_browser.get("/progress").text
    assert "Anička" not in other_parent_browser.get("/account").text
    assert other_parent_browser.post(f"/children/{child_id}/points/reset").status_code == 404
    assert other_parent_browser.post(f"/children/{child_id}/login-link").status_code == 404


def test_child_cannot_open_parent_page_and_parent_cannot_practise():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    child_browser = new_browser()
    child_browser.get(add_child_and_read_login_link(parent_browser, "Anička"))

    assert child_browser.get("/progress").url.path == "/topics"
    assert parent_browser.get("/topics").url.path == "/progress"


def test_child_sees_own_overview_and_logs_out_from_it():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    child_browser = new_browser()
    child_browser.get(add_child_and_read_login_link(parent_browser, "Anička"))
    earned_points = solve_first_exercise_of_first_topic(child_browser)

    overview = child_browser.get("/my-progress").text
    assert f"Anička · ⭐ {earned_points}" in overview
    assert f"1 z {len(TOPICS[0].exercises)}" in overview
    assert "/child-login/" not in overview

    child_browser.post("/logout")
    assert child_browser.get("/my-progress").url.path == "/login"


def test_same_child_name_twice_is_refused():
    parent_browser = new_browser()
    register(parent_browser, "tata")
    add_child_and_read_login_link(parent_browser, "Anička")
    assert "už máte" in parent_browser.post("/children", data={"name": "Anička"}).text


@pytest.mark.parametrize("topic", TOPICS, ids=lambda topic: topic.id)
def test_exercise_page_shows_points_the_exercise_is_worth(topic):
    parent_browser = new_browser()
    register(parent_browser, "tata")
    child_browser = new_browser()
    child_browser.get(add_child_and_read_login_link(parent_browser, "Anička"))
    exercise = topic.exercises[0]
    page = child_browser.get(f"/topics/{topic.id}/exercises/{exercise.id}").text
    if topic.is_practised_in_groups:
        assert f"{exercise.points} ⭐" in page
    else:
        assert f"1 / {len(topic.exercises)} ({exercise.points} ⭐)" in page
