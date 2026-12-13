import json

from app.construction import (
    ConstructionTask,
    GivenDrawing,
    Point,
    Polygon,
    drawn_polygons_are_exactly_the_solutions,
    drawn_polygons_are_only_some_of_the_solutions,
    polygons_drawn_in_widget,
)

TRIANGLE = Polygon([Point(1, 1), Point(4, 1), Point(1, 5)])
OTHER_TRIANGLE = Polygon([Point(1, 1), Point(4, 1), Point(4, 5)])
EMPTY_PAPER = GivenDrawing(paper_width_cm=10, paper_height_cm=10, points=[], lines=[], circles=[])
TASK_WITH_TWO_SOLUTIONS = ConstructionTask(given=EMPTY_PAPER, solutions=[TRIANGLE, OTHER_TRIANGLE])


def test_polygon_drawn_from_another_vertex_in_the_opposite_direction_is_the_same_polygon():
    redrawn_triangle = Polygon([Point(4, 1), Point(1, 1), Point(1, 5)])
    redrawn_other_triangle = Polygon([Point(4, 5), Point(1, 1), Point(4, 1)])
    assert drawn_polygons_are_exactly_the_solutions([redrawn_other_triangle, redrawn_triangle], TASK_WITH_TWO_SOLUTIONS)


def test_missing_solution_is_rejected():
    assert not drawn_polygons_are_exactly_the_solutions([TRIANGLE], TASK_WITH_TWO_SOLUTIONS)


def test_solution_drawn_twice_does_not_replace_the_other_solution():
    assert not drawn_polygons_are_exactly_the_solutions([TRIANGLE, TRIANGLE], TASK_WITH_TWO_SOLUTIONS)


def test_extra_polygon_is_rejected():
    extra = Polygon([Point(2, 2), Point(3, 2), Point(2, 3)])
    assert not drawn_polygons_are_exactly_the_solutions([TRIANGLE, OTHER_TRIANGLE, extra], TASK_WITH_TWO_SOLUTIONS)


def test_vertex_placed_by_eye_is_rejected():
    estimated_triangle = Polygon([Point(1, 1), Point(4, 1), Point(1.01, 5)])
    assert not drawn_polygons_are_exactly_the_solutions([estimated_triangle, OTHER_TRIANGLE], TASK_WITH_TWO_SOLUTIONS)


def test_polygons_are_read_from_the_answer_of_the_widget():
    answer = json.dumps([{"vertices": [{"x": 1, "y": 1}, {"x": 4, "y": 1}, {"x": 1, "y": 5}]}])
    assert polygons_drawn_in_widget(answer) == [TRIANGLE]


def test_answer_the_widget_could_not_have_sent_counts_as_nothing_drawn():
    assert polygons_drawn_in_widget("") == []
    assert polygons_drawn_in_widget('[{"corners": []}]') == []


def test_one_of_two_solutions_is_right_but_incomplete():
    assert drawn_polygons_are_only_some_of_the_solutions([TRIANGLE], TASK_WITH_TWO_SOLUTIONS)


def test_wrong_polygon_next_to_a_solution_is_not_just_incomplete():
    wrong = Polygon([Point(2, 2), Point(3, 2), Point(2, 3)])
    assert not drawn_polygons_are_only_some_of_the_solutions([TRIANGLE, wrong], TASK_WITH_TWO_SOLUTIONS)


def test_all_solutions_or_nothing_drawn_is_not_incomplete():
    assert not drawn_polygons_are_only_some_of_the_solutions([TRIANGLE, OTHER_TRIANGLE], TASK_WITH_TWO_SOLUTIONS)
    assert not drawn_polygons_are_only_some_of_the_solutions([], TASK_WITH_TWO_SOLUTIONS)
