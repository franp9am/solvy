import math
from dataclasses import dataclass

from app.construction import Point

SMALLEST_USABLE_LENGTH_CM = 0.000001


@dataclass(frozen=True)
class Line:
    """The whole line through start and end."""

    start: Point
    end: Point


def distance_between(first: Point, second: Point) -> float:
    return math.hypot(second.x - first.x, second.y - first.y)


def midpoint_between(first: Point, second: Point) -> Point:
    return Point((first.x + second.x) / 2, (first.y + second.y) / 2)


def point_in_direction(origin: Point, direction_degrees: float, distance: float) -> Point:
    direction = math.radians(direction_degrees)
    return Point(origin.x + distance * math.cos(direction), origin.y + distance * math.sin(direction))


def direction_degrees_between(origin: Point, target: Point) -> float:
    return math.degrees(math.atan2(target.y - origin.y, target.x - origin.x))


def point_between(first: Point, second: Point, share_of_the_way: float) -> Point:
    return Point(
        first.x + (second.x - first.x) * share_of_the_way,
        first.y + (second.y - first.y) * share_of_the_way,
    )


def moved_by_step(point: Point, step_start: Point, step_end: Point) -> Point:
    return Point(point.x + step_end.x - step_start.x, point.y + step_end.y - step_start.y)


def mirrored_through_point(point: Point, center: Point) -> Point:
    return Point(2 * center.x - point.x, 2 * center.y - point.y)


def stepped_sideways(origin: Point, facing: Point, distance: float) -> Point:
    """The position reached from origin by a step perpendicular to the direction towards facing.

    A negative distance steps to the other side.
    """
    return point_in_direction(origin, direction_degrees_between(origin, facing) + 90, distance)


def signed_distance_from_line(point: Point, line: Line) -> float:
    """Points on opposite sides of the line have distances of opposite signs."""
    length = distance_between(line.start, line.end)
    return (
        (line.end.x - line.start.x) * (point.y - line.start.y)
        - (line.end.y - line.start.y) * (point.x - line.start.x)
    ) / length


def distance_from_line(point: Point, line: Line) -> float:
    return abs(signed_distance_from_line(point, line))


def foot_of_perpendicular(point: Point, line: Line) -> Point:
    return stepped_sideways(point, moved_by_step(point, line.start, line.end), -signed_distance_from_line(point, line))


def mirrored_across_line(point: Point, line: Line) -> Point:
    return mirrored_through_point(point, foot_of_perpendicular(point, line))


def intersections_of_line_and_circle(line: Line, center: Point, radius: float) -> list[Point]:
    foot = foot_of_perpendicular(center, line)
    distance_of_line_from_center = distance_between(center, foot)
    if distance_of_line_from_center >= radius - SMALLEST_USABLE_LENGTH_CM:
        return []
    half_chord = math.sqrt(radius**2 - distance_of_line_from_center**2)
    direction_of_line = direction_degrees_between(line.start, line.end)
    return [
        point_in_direction(foot, direction_of_line, half_chord),
        point_in_direction(foot, direction_of_line, -half_chord),
    ]


def intersections_of_circles(
    first_center: Point, first_radius: float, second_center: Point, second_radius: float
) -> list[Point]:
    distance_of_centers = distance_between(first_center, second_center)
    circles_are_too_far_apart = distance_of_centers >= first_radius + second_radius - SMALLEST_USABLE_LENGTH_CM
    one_circle_is_inside_the_other = (
        distance_of_centers <= abs(first_radius - second_radius) + SMALLEST_USABLE_LENGTH_CM
    )
    if circles_are_too_far_apart or one_circle_is_inside_the_other:
        return []
    distance_of_chord_from_first_center = (
        distance_of_centers**2 + first_radius**2 - second_radius**2
    ) / (2 * distance_of_centers)
    half_chord = math.sqrt(first_radius**2 - distance_of_chord_from_first_center**2)
    direction_of_centers = direction_degrees_between(first_center, second_center)
    middle_of_chord = point_in_direction(first_center, direction_of_centers, distance_of_chord_from_first_center)
    return [
        point_in_direction(middle_of_chord, direction_of_centers + 90, half_chord),
        point_in_direction(middle_of_chord, direction_of_centers + 90, -half_chord),
    ]
