from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from app.exercise import Exercise, RewardPicture, load_exercises, load_reward_pictures

EXERCISE_DIRECTORY = Path(__file__).parent / "exercises"
EXERCISES_PER_GROUP = 4


class Subject(StrEnum):
    MATH = "Matematika"
    CZECH = "Čeština"


@dataclass(frozen=True)
class Topic:
    """The exercises are practised in the listed order, in groups of group_size.

    The reward pictures belong to the groups in the same order; later groups have none.
    """

    id: str
    subject: Subject
    title: str
    answer_placeholder: str | None
    exercises: list[Exercise]
    reward_pictures: list[RewardPicture]
    is_practised_in_groups: bool = False
    answers_are_whole_numbers: bool = False

    @property
    def group_size(self) -> int:
        """A topic practised without groups is one group of all its exercises."""
        return EXERCISES_PER_GROUP if self.is_practised_in_groups else len(self.exercises)

    def find_exercise(self, exercise_id: str) -> Exercise | None:
        for exercise in self.exercises:
            if exercise.id == exercise_id:
                return exercise
        return None

    def group_number(self, exercise: Exercise) -> int:
        return self.exercises.index(exercise) // self.group_size

    def exercises_in_group(self, group_number: int) -> list[Exercise]:
        first_position = group_number * self.group_size
        return self.exercises[first_position : first_position + self.group_size]

    def reward_picture_of_group(self, group_number: int) -> RewardPicture | None:
        if group_number < len(self.reward_pictures):
            return self.reward_pictures[group_number]
        return None


def load_topic(
    topic_id: str,
    subject: Subject,
    title: str,
    answer_placeholder: str | None,
    is_practised_in_groups: bool = False,
    answers_are_whole_numbers: bool = False,
) -> Topic:
    topic_file = EXERCISE_DIRECTORY / f"{topic_id}.json"
    return Topic(
        id=topic_id,
        subject=subject,
        title=title,
        answer_placeholder=answer_placeholder,
        exercises=load_exercises(topic_file),
        reward_pictures=load_reward_pictures(topic_file),
        is_practised_in_groups=is_practised_in_groups,
        answers_are_whole_numbers=answers_are_whole_numbers,
    )


TOPICS = [
    load_topic(
        "proportionality", Subject.MATH, "Úměrnost", answer_placeholder="číslo", answers_are_whole_numbers=True
    ),
    load_topic(
        "arithmetic",
        Subject.MATH,
        "Počty",
        answer_placeholder="číslo",
        is_practised_in_groups=True,
        answers_are_whole_numbers=True,
    ),
    load_topic("construction-basics", Subject.MATH, "Geometrie – základy", answer_placeholder=None),
    load_topic("construction", Subject.MATH, "Geometrie – naostro", answer_placeholder=None),
    load_topic(
        "cube-buildings",
        Subject.MATH,
        "Krychlové stavby",
        answer_placeholder="číslo",
        answers_are_whole_numbers=True,
    ),
    load_topic("i-or-y", Subject.CZECH, "Vyjmenovaná slova", answer_placeholder="i, í, y nebo ý"),
]

TOPICS_BY_ID = {topic.id: topic for topic in TOPICS}
