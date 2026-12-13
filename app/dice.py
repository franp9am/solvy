"""Dice glued into a solid: how many dots can be on its surface."""

from dataclasses import dataclass

from app.cube_buildings import Cube

DOTS_ON_WHOLE_DIE = 21


@dataclass(frozen=True)
class Direction:
    x: int
    y: int
    z: int

    def turned_about_vertical_axis(self) -> "Direction":
        return Direction(-self.y, self.x, self.z)

    def turned_about_left_right_axis(self) -> "Direction":
        return Direction(self.x, -self.z, self.y)


UP = Direction(0, 0, 1)
DOWN = Direction(0, 0, -1)
FRONT = Direction(0, -1, 0)
BACK = Direction(0, 1, 0)
LEFT = Direction(-1, 0, 0)
RIGHT = Direction(1, 0, 0)

DieOrientation = dict[Direction, int]

STANDARD_DIE: DieOrientation = {UP: 1, DOWN: 6, FRONT: 2, BACK: 5, RIGHT: 3, LEFT: 4}


def turned_about_vertical_axis(die: DieOrientation) -> DieOrientation:
    return {direction.turned_about_vertical_axis(): dots for direction, dots in die.items()}


def turned_about_left_right_axis(die: DieOrientation) -> DieOrientation:
    return {direction.turned_about_left_right_axis(): dots for direction, dots in die.items()}


def every_orientation_of_die() -> list[DieOrientation]:
    """All 24 ways a die can lie, found by turning it until no new way appears."""
    found = [STANDARD_DIE]
    waiting = [STANDARD_DIE]
    while waiting:
        die = waiting.pop()
        for turned in (turned_about_vertical_axis(die), turned_about_left_right_axis(die)):
            if turned not in found:
                found.append(turned)
                waiting.append(turned)
    return found


EVERY_ORIENTATION_OF_DIE = every_orientation_of_die()


def glued_directions(die: Cube, solid: frozenset[Cube]) -> list[Direction]:
    return [
        direction
        for direction in STANDARD_DIE
        if Cube(die.x + direction.x, die.y + direction.y, die.z + direction.z) in solid
    ]


def dots_left_on_surface(orientation: DieOrientation, glued: list[Direction]) -> int:
    return DOTS_ON_WHOLE_DIE - sum(orientation[direction] for direction in glued)


def most_dots_on_surface(solid: frozenset[Cube]) -> int:
    return sum(
        max(dots_left_on_surface(orientation, glued_directions(die, solid)) for orientation in EVERY_ORIENTATION_OF_DIE)
        for die in solid
    )


def fewest_dots_on_surface(solid: frozenset[Cube]) -> int:
    return sum(
        min(dots_left_on_surface(orientation, glued_directions(die, solid)) for orientation in EVERY_ORIENTATION_OF_DIE)
        for die in solid
    )
