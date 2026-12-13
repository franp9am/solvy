import sqlite3
from dataclasses import dataclass

from app.construction import (
    drawn_polygons_are_exactly_the_solutions,
    drawn_polygons_are_only_some_of_the_solutions,
    polygons_drawn_in_widget,
)
from app.exercise import Exercise, RewardPicture
from app.topics import TOPICS, Topic


@dataclass(frozen=True)
class TopicProgress:
    topic: Topic
    solved_exercise_count: int
    correct_answer_count: int
    wrong_answer_count: int


@dataclass(frozen=True)
class CorrectAnswerNote:
    """Shown right after a correct answer, usually above the next exercise, so it names the answered one."""

    earned_points: int
    answered_exercise: Exercise


@dataclass(frozen=True)
class ExerciseInGroup:
    exercise: Exercise
    number_in_group: int
    is_solved: bool


@dataclass(frozen=True)
class GroupProgress:
    """Every solved exercise of the group sharpens the group's blurred reward picture."""

    exercises: list[ExerciseInGroup]
    reward_picture: RewardPicture | None
    previous_group_exercises: list[Exercise]
    next_group_exercises: list[Exercise]

    @property
    def solved_exercise_count(self) -> int:
        return len([member for member in self.exercises if member.is_solved])

    @property
    def is_complete(self) -> bool:
        return self.solved_exercise_count == len(self.exercises)

    @property
    def first_unsolved_exercise(self) -> Exercise | None:
        for member in self.exercises:
            if not member.is_solved:
                return member.exercise
        return None

    def exercise_before(self, exercise: Exercise) -> Exercise | None:
        position = self._position_in_group(exercise)
        return self.exercises[position - 1].exercise if position > 0 else None

    def exercise_after(self, exercise: Exercise) -> Exercise | None:
        position = self._position_in_group(exercise)
        return self.exercises[position + 1].exercise if position + 1 < len(self.exercises) else None

    def _position_in_group(self, exercise: Exercise) -> int:
        return [member.exercise for member in self.exercises].index(exercise)


def progress_in_group_of_exercise(topic: Topic, exercise: Exercise, solved_ids: set[str]) -> GroupProgress:
    group_number = topic.group_number(exercise)
    members = [
        ExerciseInGroup(exercise=member, number_in_group=number, is_solved=member.id in solved_ids)
        for number, member in enumerate(topic.exercises_in_group(group_number), start=1)
    ]
    return GroupProgress(
        exercises=members,
        reward_picture=topic.reward_picture_of_group(group_number),
        previous_group_exercises=topic.exercises_in_group(group_number - 1) if group_number > 0 else [],
        next_group_exercises=topic.exercises_in_group(group_number + 1),
    )


def solved_exercise_ids(connection: sqlite3.Connection, child_id: int, topic: Topic) -> set[str]:
    rows = connection.execute(
        "SELECT exercise_id FROM solved_exercises WHERE child_id = ? AND topic_id = ?",
        (child_id, topic.id),
    ).fetchall()
    return {row["exercise_id"] for row in rows}


def first_unsolved_exercise(connection: sqlite3.Connection, child_id: int, topic: Topic) -> Exercise | None:
    solved_ids = solved_exercise_ids(connection, child_id, topic)
    for exercise in topic.exercises:
        if exercise.id not in solved_ids:
            return exercise
    return None


def answer_is_correct(answer: str, exercise: Exercise) -> bool:
    if exercise.construction is not None:
        return drawn_polygons_are_exactly_the_solutions(polygons_drawn_in_widget(answer), exercise.construction)
    return answer.strip().casefold() == exercise.correct_answer.casefold()


def rejected_answer_is_right_but_incomplete(rejected_answer: str | None, exercise: Exercise) -> bool:
    if rejected_answer is None or exercise.construction is None:
        return False
    return drawn_polygons_are_only_some_of_the_solutions(
        polygons_drawn_in_widget(rejected_answer), exercise.construction
    )


def record_answer(
    connection: sqlite3.Connection, child_id: int, topic: Topic, exercise: Exercise, is_correct: bool
) -> int:
    """Returns the points earned: an exercise earns points only the first time it is solved."""
    counted_column = "correct_count" if is_correct else "wrong_count"
    connection.execute(
        f"""
        INSERT INTO topic_progress (child_id, topic_id, {counted_column}) VALUES (?, ?, 1)
        ON CONFLICT (child_id, topic_id) DO UPDATE SET {counted_column} = {counted_column} + 1
        """,
        (child_id, topic.id),
    )
    earned_points = 0
    if is_correct and exercise.id not in solved_exercise_ids(connection, child_id, topic):
        earned_points = exercise.points
        connection.execute(
            "INSERT INTO solved_exercises (child_id, topic_id, exercise_id) VALUES (?, ?, ?)",
            (child_id, topic.id, exercise.id),
        )
        connection.execute("UPDATE children SET points = points + ? WHERE id = ?", (earned_points, child_id))
    connection.commit()
    return earned_points


def progress_in_all_topics(connection: sqlite3.Connection, child_id: int) -> list[TopicProgress]:
    rows = connection.execute(
        "SELECT topic_id, correct_count, wrong_count FROM topic_progress WHERE child_id = ?",
        (child_id,),
    ).fetchall()
    rows_by_topic_id = {row["topic_id"]: row for row in rows}
    progress = []
    for topic in TOPICS:
        row = rows_by_topic_id.get(topic.id)
        solved_ids = solved_exercise_ids(connection, child_id, topic)
        progress.append(
            TopicProgress(
                topic=topic,
                solved_exercise_count=len([exercise for exercise in topic.exercises if exercise.id in solved_ids]),
                correct_answer_count=row["correct_count"] if row else 0,
                wrong_answer_count=row["wrong_count"] if row else 0,
            )
        )
    return progress
