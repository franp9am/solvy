from app.exercise import Exercise, RewardPicture
from app.practice import progress_in_group_of_exercise
from app.topics import EXERCISES_PER_GROUP, Subject, Topic

PICTURE = RewardPicture(
    static_path="illustrations/picture.jpg",
    caption="Caption",
    credit="Credit",
    source_url="https://example.org/picture",
)
EXERCISES_IN_SHORTER_LAST_GROUP = 2


def topic_with_one_full_group_with_picture_and_a_shorter_group() -> Topic:
    exercise_count = EXERCISES_PER_GROUP + EXERCISES_IN_SHORTER_LAST_GROUP
    exercises = [
        Exercise(id=f"exercise-{number}", prompt="1 + 1", correct_answer="2", points=1)
        for number in range(exercise_count)
    ]
    return Topic(
        "topic", Subject.MATH, "Topic", "číslo", exercises, reward_pictures=[PICTURE], is_practised_in_groups=True
    )


def test_only_solved_exercises_of_the_group_are_counted():
    topic = topic_with_one_full_group_with_picture_and_a_shorter_group()
    first_group = topic.exercises[:EXERCISES_PER_GROUP]
    solved_ids = {first_group[0].id, first_group[2].id, topic.exercises[-1].id}
    progress = progress_in_group_of_exercise(topic, first_group[-1], solved_ids)
    assert [member.number_in_group for member in progress.exercises] == list(range(1, EXERCISES_PER_GROUP + 1))
    assert progress.solved_exercise_count == 2
    assert not progress.is_complete
    assert progress.first_unsolved_exercise == first_group[1]
    assert progress.reward_picture == PICTURE


def test_neighbouring_exercises_stay_inside_the_group():
    topic = topic_with_one_full_group_with_picture_and_a_shorter_group()
    first_group = topic.exercises[:EXERCISES_PER_GROUP]
    progress = progress_in_group_of_exercise(topic, first_group[0], solved_ids=set())
    assert progress.exercise_before(first_group[0]) is None
    assert progress.exercise_after(first_group[0]) == first_group[1]
    assert progress.exercise_before(first_group[-1]) == first_group[-2]
    assert progress.exercise_after(first_group[-1]) is None


def test_complete_group_leads_to_the_next_group():
    topic = topic_with_one_full_group_with_picture_and_a_shorter_group()
    first_group = topic.exercises[:EXERCISES_PER_GROUP]
    solved_ids = {exercise.id for exercise in first_group}
    progress = progress_in_group_of_exercise(topic, first_group[0], solved_ids)
    assert progress.is_complete
    assert progress.first_unsolved_exercise is None
    assert progress.previous_group_exercises == []
    assert progress.next_group_exercises == topic.exercises[EXERCISES_PER_GROUP:]


def test_last_group_is_shorter_and_has_neither_picture_nor_next_group():
    topic = topic_with_one_full_group_with_picture_and_a_shorter_group()
    progress = progress_in_group_of_exercise(topic, topic.exercises[-1], solved_ids=set())
    assert len(progress.exercises) == EXERCISES_IN_SHORTER_LAST_GROUP
    assert progress.reward_picture is None
    assert progress.previous_group_exercises == topic.exercises[:EXERCISES_PER_GROUP]
    assert progress.next_group_exercises == []



def test_topic_practised_without_groups_is_one_group_of_all_exercises():
    exercises = [
        Exercise(id=f"exercise-{number}", prompt="1 + 1", correct_answer="2", points=1)
        for number in range(EXERCISES_PER_GROUP + 2)
    ]
    topic = Topic("topic", Subject.MATH, "Topic", "číslo", exercises, reward_pictures=[])
    progress = progress_in_group_of_exercise(topic, exercises[-1], solved_ids={exercises[0].id})
    assert [member.exercise for member in progress.exercises] == exercises
    assert progress.first_unsolved_exercise == exercises[1]
    assert progress.previous_group_exercises == []
    assert progress.next_group_exercises == []
