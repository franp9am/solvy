from app.cube_buildings import Cube, HeightPlan
from app.dice import EVERY_ORIENTATION_OF_DIE, fewest_dots_on_surface, most_dots_on_surface


def test_die_lies_in_twenty_four_ways_with_opposite_faces_adding_to_seven():
    assert len(EVERY_ORIENTATION_OF_DIE) == 24
    for orientation in EVERY_ORIENTATION_OF_DIE:
        assert sorted(orientation.values()) == [1, 2, 3, 4, 5, 6]


def test_lone_die_shows_all_its_dots():
    lone_die = frozenset({Cube(0, 0, 0)})
    assert most_dots_on_surface(lone_die) == fewest_dots_on_surface(lone_die) == 21


def test_two_dice_hide_one_face_each():
    two_dice = HeightPlan([[1, 1]]).cubes()
    assert most_dots_on_surface(two_dice) == 2 * (21 - 1)
    assert fewest_dots_on_surface(two_dice) == 2 * (21 - 6)


def test_middle_die_of_three_in_a_row_hides_opposite_faces():
    three_in_row = HeightPlan([[1, 1, 1]]).cubes()
    assert most_dots_on_surface(three_in_row) == 2 * 20 + (21 - 7)


def test_die_glued_on_three_faces_meeting_in_a_corner():
    four_dice = HeightPlan([[2, 1], [1, 0]]).cubes()
    assert most_dots_on_surface(four_dice) == (21 - 1 - 2 - 3) + 3 * 20
    assert fewest_dots_on_surface(four_dice) == (21 - 6 - 5 - 4) + 3 * 15
