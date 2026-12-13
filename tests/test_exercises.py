import re
from pathlib import Path

import pytest

from app.topics import TOPICS

STATIC_DIRECTORY = Path(__file__).parent.parent / "app" / "static"


@pytest.mark.parametrize("topic", TOPICS, ids=lambda topic: topic.id)
def test_every_exercise_of_topic_is_well_formed(topic):
    assert topic.exercises
    exercise_ids = [exercise.id for exercise in topic.exercises]
    assert len(exercise_ids) == len(set(exercise_ids))
    for exercise in topic.exercises:
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", exercise.id), exercise.id
        assert exercise.prompt.strip(), exercise.id
        assert (exercise.correct_answer is None) != (exercise.construction is None), exercise.id
        if exercise.correct_answer is not None:
            assert exercise.correct_answer.strip(), exercise.id
            assert exercise.correct_answer == exercise.correct_answer.strip(), exercise.id
        assert exercise.points in (1, 2, 3), exercise.id
        assert exercise.shortcut is None or exercise.shortcut.strip(), exercise.id
        assert "{" not in exercise.prompt + (exercise.story or ""), exercise.id
        if exercise.illustration:
            assert (STATIC_DIRECTORY / exercise.illustration.static_path).is_file(), exercise.id


TOPICS_WITH_WHOLE_NUMBER_ANSWERS = [topic for topic in TOPICS if topic.answers_are_whole_numbers]


@pytest.mark.parametrize("topic", TOPICS_WITH_WHOLE_NUMBER_ANSWERS, ids=lambda topic: topic.id)
def test_every_answer_of_topic_with_digit_keyboard_can_be_typed_with_digits(topic):
    for exercise in topic.exercises:
        assert re.fullmatch(r"[0-9]+", exercise.correct_answer), exercise.id


@pytest.mark.parametrize("topic", TOPICS, ids=lambda topic: topic.id)
def test_every_reward_picture_of_topic_exists_and_has_caption_and_credit(topic):
    static_paths = [picture.static_path for picture in topic.reward_pictures]
    assert len(static_paths) == len(set(static_paths))
    for picture in topic.reward_pictures:
        assert (STATIC_DIRECTORY / picture.static_path).is_file(), picture.static_path
        assert picture.caption.strip() and picture.credit.strip(), picture.static_path
        assert picture.source_url.startswith("https://"), picture.static_path


@pytest.mark.parametrize("topic", TOPICS, ids=lambda topic: topic.id)
def test_last_exercise_of_every_group_has_no_shortcut(topic):
    """The page after a group's last exercise shows the reward picture, so a shortcut would compete with it."""
    group_count = topic.group_number(topic.exercises[-1]) + 1
    for group_number in range(group_count):
        last_exercise = topic.exercises_in_group(group_number)[-1]
        assert last_exercise.shortcut is None, last_exercise.id


CONSTRUCTION_EXERCISES = [
    exercise for topic in TOPICS for exercise in topic.exercises if exercise.construction is not None
]


@pytest.mark.parametrize("exercise", CONSTRUCTION_EXERCISES, ids=lambda exercise: exercise.id)
def test_every_solution_of_construction_fits_on_the_paper(exercise):
    given = exercise.construction.given
    assert exercise.construction.solutions
    for solution in exercise.construction.solutions:
        assert len(solution.vertices) >= 3
        for vertex in solution.vertices:
            assert 0 < vertex.x < given.paper_width_cm
            assert 0 < vertex.y < given.paper_height_cm
