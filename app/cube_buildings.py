from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Cube:
    """x grows to the right, y away from the viewer, z upwards; a cube lying on the table has z = 0."""

    x: int
    y: int
    z: int

    def neighbours(self) -> list["Cube"]:
        return [
            Cube(self.x - 1, self.y, self.z),
            Cube(self.x + 1, self.y, self.z),
            Cube(self.x, self.y - 1, self.z),
            Cube(self.x, self.y + 1, self.z),
            Cube(self.x, self.y, self.z - 1),
            Cube(self.x, self.y, self.z + 1),
        ]


@dataclass(frozen=True)
class HeightPlan:
    """The building seen from above: rows go from the back to the front, columns from left to right."""

    heights_by_row: list[list[int]]

    def cubes(self) -> frozenset[Cube]:
        row_count = len(self.heights_by_row)
        return frozenset(
            Cube(x=column, y=row_count - 1 - row, z=level)
            for row, heights in enumerate(self.heights_by_row)
            for column, height in enumerate(heights)
            for level in range(height)
        )

    def cube_count(self) -> int:
        return sum(sum(heights) for heights in self.heights_by_row)

    def occupies_every_row_and_column(self) -> bool:
        every_row_occupied = all(any(heights) for heights in self.heights_by_row)
        every_column_occupied = all(any(column) for column in zip(*self.heights_by_row))
        return every_row_occupied and every_column_occupied

    def count_of_different_heights(self) -> int:
        return len({height for heights in self.heights_by_row for height in heights if height > 0})

    def squares_seen_from_front(self) -> int:
        return sum(max(column) for column in zip(*self.heights_by_row))

    def squares_seen_from_right(self) -> int:
        return sum(max(heights) for heights in self.heights_by_row)

    def cubes_not_touching_table(self) -> int:
        return sum(height - 1 for heights in self.heights_by_row for height in heights if height > 0)


def surface_square_count(cubes: frozenset[Cube]) -> int:
    return sum(1 for cube in cubes for neighbour in cube.neighbours() if neighbour not in cubes)


def touches_left_wall(cube: Cube) -> bool:
    """The building stands in a corner of a room: the left wall is at x = 0, the back wall behind the farthest row."""
    return cube.x == 0


def touches_back_wall(cube: Cube, building: frozenset[Cube]) -> bool:
    return cube.y == max(other.y for other in building)


def edge_of_smallest_enclosing_cube(cubes: frozenset[Cube]) -> int:
    width = max(cube.x for cube in cubes) - min(cube.x for cube in cubes) + 1
    depth = max(cube.y for cube in cubes) - min(cube.y for cube in cubes) + 1
    height = max(cube.z for cube in cubes) + 1
    return max(width, depth, height)


@dataclass(frozen=True)
class CuboidSize:
    """Every dimension is at least 2, so that each small cube touches each outer face at most once."""

    width: int
    depth: int
    height: int

    def is_cube(self) -> bool:
        return self.width == self.depth == self.height


def cuboid(size: CuboidSize) -> frozenset[Cube]:
    return frozenset(
        Cube(x, y, z) for x in range(size.width) for y in range(size.depth) for z in range(size.height)
    )


def painted_face_count(cube: Cube, size: CuboidSize) -> int:
    return sum(
        1
        for coordinate, dimension in ((cube.x, size.width), (cube.y, size.depth), (cube.z, size.height))
        if coordinate in (0, dimension - 1)
    )


def count_of_cubes_with_painted_faces(size: CuboidSize, painted_faces: int) -> int:
    return sum(1 for cube in cuboid(size) if painted_face_count(cube, size) == painted_faces)


def ball_count_of_model(size: CuboidSize) -> int:
    """A model made of balls in the corners of its small cubes and rods along their edges."""
    return (size.width + 1) * (size.depth + 1) * (size.height + 1)


def rod_count_of_model(size: CuboidSize) -> int:
    rods_along_width = size.width * (size.depth + 1) * (size.height + 1)
    rods_along_depth = size.depth * (size.width + 1) * (size.height + 1)
    rods_along_height = size.height * (size.width + 1) * (size.depth + 1)
    return rods_along_width + rods_along_depth + rods_along_height


def most_cubes_for_views(seen_from_front: list[int], seen_from_right: list[int]) -> int:
    """The views give the tallest column of every column and of every row of the plan."""
    return sum(min(front, right) for front in seen_from_front for right in seen_from_right)


def fewest_cubes_for_views(seen_from_front: list[int], seen_from_right: list[int]) -> int:
    """One column of a given height can serve one column of the front view and one row of the right view at once."""
    total = 0
    for height in set(seen_from_front) | set(seen_from_right):
        columns_of_height = seen_from_front.count(height)
        rows_of_height = seen_from_right.count(height)
        total += height * max(columns_of_height, rows_of_height)
    return total


class Axis(Enum):
    LEFT_TO_RIGHT = "x"
    FRONT_TO_BACK = "y"
    BOTTOM_TO_TOP = "z"


@dataclass(frozen=True)
class Hole:
    """A straight hole through the whole solid along its axis; the two positions are the other coordinates in order."""

    axis: Axis
    first_position: int
    second_position: int

    def goes_through(self, cube: Cube) -> bool:
        if self.axis == Axis.LEFT_TO_RIGHT:
            return (cube.y, cube.z) == (self.first_position, self.second_position)
        if self.axis == Axis.FRONT_TO_BACK:
            return (cube.x, cube.z) == (self.first_position, self.second_position)
        return (cube.x, cube.y) == (self.first_position, self.second_position)


def cuboid_with_holes(size: CuboidSize, holes: list[Hole]) -> frozenset[Cube]:
    return frozenset(cube for cube in cuboid(size) if not any(hole.goes_through(cube) for hole in holes))


def cuboid_without_corners(size: CuboidSize) -> frozenset[Cube]:
    return frozenset(cube for cube in cuboid(size) if painted_face_count(cube, size) < 3)


def stepped_pyramid(bottom_width: int, bottom_depth: int) -> frozenset[Cube]:
    """Every floor is one cube shorter on each side than the floor below, up to a floor one cube wide or deep."""
    cubes = set()
    level = 0
    while bottom_width - 2 * level >= 1 and bottom_depth - 2 * level >= 1:
        for x in range(level, bottom_width - level):
            for y in range(level, bottom_depth - level):
                cubes.add(Cube(x, y, level))
        level += 1
    return frozenset(cubes)


def cubes_hidden_inside(cubes: frozenset[Cube]) -> int:
    """A hidden cube has a neighbour on each of its four sides and on top; its bottom stands on the table or a cube."""
    return sum(
        1
        for cube in cubes
        if all(
            neighbour in cubes
            for neighbour in cube.neighbours()
            if neighbour.z >= cube.z
        )
    )


def cubes_touching_exactly_one_other(cubes: frozenset[Cube]) -> int:
    return sum(1 for cube in cubes if sum(1 for neighbour in cube.neighbours() if neighbour in cubes) == 1)


def volume_of_smallest_enclosing_cuboid(cubes: frozenset[Cube]) -> int:
    width = max(cube.x for cube in cubes) - min(cube.x for cube in cubes) + 1
    depth = max(cube.y for cube in cubes) - min(cube.y for cube in cubes) + 1
    height = max(cube.z for cube in cubes) + 1
    return width * depth * height
