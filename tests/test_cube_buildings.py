import pytest

from app.cube_buildings import (
    Axis,
    Cube,
    CuboidSize,
    HeightPlan,
    Hole,
    ball_count_of_model,
    count_of_cubes_with_painted_faces,
    cubes_hidden_inside,
    cuboid,
    cuboid_with_holes,
    cuboid_without_corners,
    edge_of_smallest_enclosing_cube,
    fewest_cubes_for_views,
    most_cubes_for_views,
    rod_count_of_model,
    stepped_pyramid,
    surface_square_count,
    touches_back_wall,
    touches_left_wall,
)


def test_single_cube_has_six_surface_squares():
    assert surface_square_count(frozenset({Cube(0, 0, 0)})) == 6


def test_block_two_by_one_by_two_has_sixteen_surface_squares():
    plan = HeightPlan([[2], [2]])
    assert surface_square_count(plan.cubes()) == 16


def test_plan_counts_cubes_and_cubes_not_touching_table():
    plan = HeightPlan([[3, 0], [1, 2]])
    assert plan.cube_count() == 6
    assert len(plan.cubes()) == 6
    assert plan.cubes_not_touching_table() == 3


def test_back_row_of_plan_is_farthest_from_viewer():
    plan = HeightPlan([[1, 0], [0, 0]])
    assert plan.cubes() == frozenset({Cube(x=0, y=1, z=0)})


def test_smallest_enclosing_cube_is_given_by_largest_extent():
    plan = HeightPlan([[1, 1, 1, 1], [2, 0, 0, 0]])
    assert edge_of_smallest_enclosing_cube(plan.cubes()) == 4


@pytest.mark.parametrize("edge", [3, 4, 5])
def test_counts_of_painted_cubes_match_formulas(edge):
    size = CuboidSize(edge, edge, edge)
    inner = edge - 2
    assert count_of_cubes_with_painted_faces(size, painted_faces=3) == 8
    assert count_of_cubes_with_painted_faces(size, painted_faces=2) == 12 * inner
    assert count_of_cubes_with_painted_faces(size, painted_faces=1) == 6 * inner**2
    assert count_of_cubes_with_painted_faces(size, painted_faces=0) == inner**3


def test_painted_cuboid_three_by_four_by_five():
    size = CuboidSize(width=3, depth=4, height=5)
    assert count_of_cubes_with_painted_faces(size, painted_faces=0) == 1 * 2 * 3
    assert count_of_cubes_with_painted_faces(size, painted_faces=2) == 4 * (1 + 2 + 3)


def test_views_of_plan_take_tallest_column_in_each_line_of_sight():
    plan = HeightPlan([[1, 3], [2, 0]])
    assert plan.squares_seen_from_front() == 2 + 3
    assert plan.squares_seen_from_right() == 3 + 2


def test_walls_of_corner_are_on_the_left_and_behind_the_farthest_row():
    building = HeightPlan([[1, 1], [1, 0]]).cubes()
    touching_some_wall = [cube for cube in building if touches_left_wall(cube) or touches_back_wall(cube, building)]
    assert len(touching_some_wall) == 3
    assert sum(1 for cube in building if touches_back_wall(cube, building)) == 2


def test_ball_and_rod_model_of_one_cube_and_of_cube_two_by_two_by_two():
    assert ball_count_of_model(CuboidSize(1, 1, 1)) == 8
    assert rod_count_of_model(CuboidSize(1, 1, 1)) == 12
    assert ball_count_of_model(CuboidSize(2, 2, 2)) == 27
    assert rod_count_of_model(CuboidSize(2, 2, 2)) == 54


def views_of_every_plan(rows: int, columns: int, highest: int):
    """Yields the front view, the right view and the cube count of every plan of the given size."""
    place_count = rows * columns
    for code in range((highest + 1) ** place_count):
        heights = []
        for _ in range(place_count):
            heights.append(code % (highest + 1))
            code //= highest + 1
        heights_by_row = [heights[row * columns : (row + 1) * columns] for row in range(rows)]
        seen_from_front = [max(column) for column in zip(*heights_by_row)]
        seen_from_right = [max(row) for row in heights_by_row]
        yield seen_from_front, seen_from_right, sum(heights)


def test_fewest_and_most_cubes_for_two_views_agree_with_trying_every_plan():
    counts_by_views: dict[tuple, list[int]] = {}
    for seen_from_front, seen_from_right, cube_count in views_of_every_plan(rows=2, columns=3, highest=3):
        counts_by_views.setdefault((tuple(seen_from_front), tuple(seen_from_right)), []).append(cube_count)
    for (seen_from_front, seen_from_right), cube_counts in counts_by_views.items():
        assert fewest_cubes_for_views(list(seen_from_front), list(seen_from_right)) == min(cube_counts)
        assert most_cubes_for_views(list(seen_from_front), list(seen_from_right)) == max(cube_counts)


def test_crossing_holes_share_the_cube_where_they_meet():
    size = CuboidSize(3, 3, 3)
    holes = [Hole(Axis.FRONT_TO_BACK, 1, 1), Hole(Axis.LEFT_TO_RIGHT, 1, 1)]
    assert len(cuboid_with_holes(size, holes)) == 27 - 3 - 3 + 1


def test_removing_corners_keeps_the_surface():
    size = CuboidSize(4, 3, 3)
    assert len(cuboid_without_corners(size)) == 36 - 8
    assert surface_square_count(cuboid_without_corners(size)) == surface_square_count(cuboid(size))


def test_pyramid_five_by_five_has_ten_hidden_cubes():
    pyramid = stepped_pyramid(bottom_width=5, bottom_depth=5)
    assert len(pyramid) == 25 + 9 + 1
    assert cubes_hidden_inside(pyramid) == 9 + 1
