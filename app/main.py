import hmac
import os
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.accounts import (
    Child,
    Parent,
    add_child,
    child_name_fault,
    children_of_parent,
    create_parent,
    find_child_by_id,
    find_child_by_login_link_token,
    find_child_of_parent,
    find_parent_by_credentials,
    registration_faults,
    replace_login_link_token,
    reset_points,
)
from app.database import create_tables, database_connection
from app.exercise import Exercise
from app.practice import (
    CorrectAnswerNote,
    TopicProgress,
    answer_is_correct,
    first_unsolved_exercise,
    progress_in_all_topics,
    record_answer,
    rejected_answer_is_right_but_incomplete,
    progress_in_group_of_exercise,
    solved_exercise_ids,
)
from app.login_sessions import (
    child_of_login_session,
    end_login_session,
    parent_of_login_session,
    set_login_session_cookie,
    start_login_session_of_child,
    start_login_session_of_parent,
)
from app.secret_tokens import new_secret_token
from app.topics import TOPICS, TOPICS_BY_ID, Subject, Topic

APP_DIRECTORY = Path(__file__).parent
INVITE_CODE_ENVIRONMENT_VARIABLE = "SOLVY_INVITE_CODE"
SESSION_CORRECT_ANSWER_KEY = "correct_answer"
SESSION_CHILD_NAME_FAULT_KEY = "child_name_fault"


class LoginRequired(Exception):
    pass


@dataclass(frozen=True)
class ChildWithProgress:
    child: Child
    progress_in_topics: list[TopicProgress]


@dataclass(frozen=True)
class ChildWithLoginLink:
    child: Child
    login_link_url: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_tables()
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=os.environ["SOLVY_SESSION_SECRET"])
app.mount("/static", StaticFiles(directory=APP_DIRECTORY / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIRECTORY / "templates")


def static_url_changing_with_file(static_path: str) -> str:
    """Browsers cache static files; the modification time in the URL makes them fetch a changed file."""
    modified_at = int((APP_DIRECTORY / "static" / static_path).stat().st_mtime)
    return f"/static/{static_path}?v={modified_at}"


templates.env.globals["static_url"] = static_url_changing_with_file

Connection = Annotated[sqlite3.Connection, Depends(database_connection)]


@app.exception_handler(LoginRequired)
def redirect_to_home_of_whoever_is_logged_in(request: Request, error: LoginRequired) -> RedirectResponse:
    return RedirectResponse("/", status_code=303)


def logged_in_child(request: Request, connection: Connection) -> Child:
    child = child_of_login_session(connection, request)
    if child is None:
        raise LoginRequired
    return child


def logged_in_parent(request: Request, connection: Connection) -> Parent:
    parent = parent_of_login_session(connection, request)
    if parent is None:
        raise LoginRequired
    return parent


def child_of_logged_in_parent(
    child_id: int, connection: Connection, parent: Annotated[Parent, Depends(logged_in_parent)]
) -> Child:
    child = find_child_of_parent(connection, child_id, parent.id)
    if child is None:
        raise HTTPException(status_code=404)
    return child


def requested_topic(topic_id: str) -> Topic:
    topic = TOPICS_BY_ID.get(topic_id)
    if topic is None:
        raise HTTPException(status_code=404)
    return topic


def requested_exercise(exercise_id: str, topic: Annotated[Topic, Depends(requested_topic)]) -> Exercise:
    exercise = topic.find_exercise(exercise_id)
    if exercise is None:
        raise HTTPException(status_code=404)
    return exercise


LoggedInChild = Annotated[Child, Depends(logged_in_child)]
LoggedInParent = Annotated[Parent, Depends(logged_in_parent)]
ChildOfLoggedInParent = Annotated[Child, Depends(child_of_logged_in_parent)]
RequestedTopic = Annotated[Topic, Depends(requested_topic)]
RequestedExercise = Annotated[Exercise, Depends(requested_exercise)]


@app.get("/")
def home(request: Request, connection: Connection) -> RedirectResponse:
    if parent_of_login_session(connection, request):
        return RedirectResponse("/progress", status_code=303)
    if child_of_login_session(connection, request):
        return RedirectResponse("/topics", status_code=303)
    return RedirectResponse("/login", status_code=303)


def redirect_with_new_login_session(request: Request, path: str, session_token: str) -> RedirectResponse:
    response = RedirectResponse(path, status_code=303)
    set_login_session_cookie(response, request, session_token)
    return response


@app.get("/login", response_class=HTMLResponse)
def show_login(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "login.html", {})


@app.post("/login", response_class=HTMLResponse)
def log_in_parent(
    request: Request,
    connection: Connection,
    login: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    parent = find_parent_by_credentials(connection, login.strip(), password)
    if parent is None:
        return templates.TemplateResponse(
            request, "login.html", {"fault": "Špatné jméno nebo heslo."}, status_code=401
        )
    session_token = start_login_session_of_parent(connection, parent.id)
    return redirect_with_new_login_session(request, "/progress", session_token)


@app.get("/child-login/{login_link_token}", response_class=HTMLResponse)
def log_in_child_by_link(request: Request, connection: Connection, login_link_token: str):
    child = find_child_by_login_link_token(connection, login_link_token)
    if child is None:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"fault": "Tenhle odkaz už neplatí. Popros rodiče o nový."},
            status_code=404,
        )
    session_token = start_login_session_of_child(connection, child.id)
    return redirect_with_new_login_session(request, "/topics", session_token)


def invite_code_is_valid(invite_code: str) -> bool:
    """Without SOLVY_INVITE_CODE set on the server nobody can register."""
    wanted_invite_code = os.environ.get(INVITE_CODE_ENVIRONMENT_VARIABLE)
    if not wanted_invite_code:
        return False
    return hmac.compare_digest(invite_code.encode(), wanted_invite_code.encode())


def registration_by_invitation_only_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "registration_by_invitation_only.html", {}, status_code=403)


@app.get("/register", response_class=HTMLResponse)
def show_registration(request: Request, invite_code: str = "") -> HTMLResponse:
    if not invite_code_is_valid(invite_code):
        return registration_by_invitation_only_page(request)
    return templates.TemplateResponse(
        request, "register.html", {"faults": [], "login": "", "invite_code": invite_code}
    )


@app.post("/register", response_class=HTMLResponse)
def register_parent(
    request: Request,
    connection: Connection,
    login: Annotated[str, Form()],
    password: Annotated[str, Form()],
    password_again: Annotated[str, Form()],
    invite_code: Annotated[str, Form()] = "",
):
    if not invite_code_is_valid(invite_code):
        return registration_by_invitation_only_page(request)
    login = login.strip()
    faults = registration_faults(connection, login, password, password_again)
    if faults:
        return templates.TemplateResponse(
            request,
            "register.html",
            {"faults": faults, "login": login, "invite_code": invite_code},
            status_code=400,
        )
    parent_id = create_parent(connection, login, password)
    session_token = start_login_session_of_parent(connection, parent_id)
    return redirect_with_new_login_session(request, "/account", session_token)


@app.post("/logout")
def log_out(request: Request, connection: Connection) -> RedirectResponse:
    response = RedirectResponse("/login", status_code=303)
    end_login_session(connection, request, response)
    request.session.clear()
    return response


@app.get("/topics", response_class=HTMLResponse)
def show_topics(request: Request, child: LoggedInChild) -> HTMLResponse:
    topics_by_subject = {
        subject: [topic for topic in TOPICS if topic.subject == subject] for subject in Subject
    }
    return templates.TemplateResponse(
        request, "topics.html", {"child": child, "topics_by_subject": topics_by_subject}
    )


@app.get("/my-progress", response_class=HTMLResponse)
def show_child_overview(request: Request, connection: Connection, child: LoggedInChild) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "child_overview.html",
        {"child": child, "progress_in_topics": progress_in_all_topics(connection, child.id)},
    )


def exercise_url(topic: Topic, exercise: Exercise) -> str:
    return f"/topics/{topic.id}/exercises/{exercise.id}"


@app.get("/topics/{topic_id}/exercise")
def open_first_unsolved_exercise(connection: Connection, child: LoggedInChild, topic: RequestedTopic) -> RedirectResponse:
    exercise = first_unsolved_exercise(connection, child.id, topic) or topic.exercises[0]
    return RedirectResponse(exercise_url(topic, exercise), status_code=303)


def exercise_page(
    request: Request,
    connection: Connection,
    child: Child,
    topic: Topic,
    exercise: Exercise,
    rejected_answer: str | None,
    correct_answer_note: CorrectAnswerNote | None,
) -> HTMLResponse:
    solved_ids = solved_exercise_ids(connection, child.id, topic)
    return templates.TemplateResponse(
        request,
        "exercise.html",
        {
            "child": child,
            "topic": topic,
            "exercise": exercise,
            "group_progress": progress_in_group_of_exercise(topic, exercise, solved_ids),
            "rejected_answer": rejected_answer,
            "rejected_answer_is_right_but_incomplete": rejected_answer_is_right_but_incomplete(
                rejected_answer, exercise
            ),
            "correct_answer_note": correct_answer_note,
        },
    )


def note_about_answer_stored_in_session(request: Request, topic: Topic) -> CorrectAnswerNote | None:
    stored_answer = request.session.pop(SESSION_CORRECT_ANSWER_KEY, None)
    if stored_answer is None:
        return None
    answered_exercise = topic.find_exercise(stored_answer["exercise_id"])
    if answered_exercise is None:
        return None
    return CorrectAnswerNote(earned_points=stored_answer["earned_points"], answered_exercise=answered_exercise)


@app.get("/topics/{topic_id}/exercises/{exercise_id}", response_class=HTMLResponse)
def show_exercise(
    request: Request, connection: Connection, child: LoggedInChild, topic: RequestedTopic, exercise: RequestedExercise
) -> HTMLResponse:
    return exercise_page(
        request,
        connection,
        child,
        topic,
        exercise,
        rejected_answer=None,
        correct_answer_note=note_about_answer_stored_in_session(request, topic),
    )


@app.post("/topics/{topic_id}/exercises/{exercise_id}/answer", response_class=HTMLResponse)
def check_answer(
    request: Request,
    connection: Connection,
    child: LoggedInChild,
    topic: RequestedTopic,
    exercise: RequestedExercise,
    answer: Annotated[str, Form()],
):
    """A correct answer leads straight to the next unsolved exercise of the group.

    The child stays on a result page only when there is something to read: a shortcut or a finished group.
    """
    is_correct = answer_is_correct(answer, exercise)
    earned_points = record_answer(connection, child.id, topic, exercise, is_correct)
    if not is_correct:
        return exercise_page(
            request, connection, child, topic, exercise, rejected_answer=answer, correct_answer_note=None
        )
    solved_ids = solved_exercise_ids(connection, child.id, topic)
    group_progress = progress_in_group_of_exercise(topic, exercise, solved_ids)
    if group_progress.first_unsolved_exercise is not None and exercise.shortcut is None:
        request.session[SESSION_CORRECT_ANSWER_KEY] = {"exercise_id": exercise.id, "earned_points": earned_points}
        return RedirectResponse(exercise_url(topic, group_progress.first_unsolved_exercise), status_code=303)
    return templates.TemplateResponse(
        request,
        "result.html",
        {
            "child": find_child_by_id(connection, child.id),
            "topic": topic,
            "exercise": exercise,
            "correct_answer_note": CorrectAnswerNote(earned_points=earned_points, answered_exercise=exercise),
            "group_progress": group_progress,
        },
    )


@app.get("/prehled", response_class=HTMLResponse)
def show_reward_pictures_overview(request: Request, parent: LoggedInParent) -> HTMLResponse:
    topics_with_reward_pictures = [topic for topic in TOPICS if topic.reward_pictures]
    return templates.TemplateResponse(
        request,
        "reward_pictures_overview.html",
        {"parent": parent, "topics_with_reward_pictures": topics_with_reward_pictures},
    )


def login_link_url(request: Request, child: Child) -> str:
    return str(request.url_for("log_in_child_by_link", login_link_token=child.login_link_token))


@app.get("/progress", response_class=HTMLResponse)
def show_progress(request: Request, connection: Connection, parent: LoggedInParent) -> HTMLResponse:
    children_with_progress = [
        ChildWithProgress(child=child, progress_in_topics=progress_in_all_topics(connection, child.id))
        for child in children_of_parent(connection, parent.id)
    ]
    return templates.TemplateResponse(
        request, "progress.html", {"parent": parent, "children_with_progress": children_with_progress}
    )


@app.get("/account", response_class=HTMLResponse)
def show_parent_account(request: Request, connection: Connection, parent: LoggedInParent) -> HTMLResponse:
    children_with_login_links = [
        ChildWithLoginLink(child=child, login_link_url=login_link_url(request, child))
        for child in children_of_parent(connection, parent.id)
    ]
    return templates.TemplateResponse(
        request,
        "parent_account.html",
        {
            "parent": parent,
            "children_with_login_links": children_with_login_links,
            "child_name_fault": request.session.pop(SESSION_CHILD_NAME_FAULT_KEY, None),
        },
    )


@app.post("/children")
def add_child_of_parent(
    request: Request, connection: Connection, parent: LoggedInParent, name: Annotated[str, Form()]
) -> RedirectResponse:
    name = name.strip()
    fault = child_name_fault(connection, parent.id, name)
    if fault:
        request.session[SESSION_CHILD_NAME_FAULT_KEY] = fault
        return RedirectResponse("/account", status_code=303)
    add_child(connection, parent.id, name, new_secret_token())
    return RedirectResponse("/account", status_code=303)


@app.post("/children/{child_id}/login-link")
def make_new_login_link(connection: Connection, child: ChildOfLoggedInParent) -> RedirectResponse:
    replace_login_link_token(connection, child.id, new_secret_token())
    return RedirectResponse("/account", status_code=303)


@app.post("/children/{child_id}/points/reset")
def reset_points_of_child(connection: Connection, child: ChildOfLoggedInParent) -> RedirectResponse:
    reset_points(connection, child.id)
    return RedirectResponse("/progress", status_code=303)
