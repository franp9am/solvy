"""Writes the exercises of the topic construction-basics: uv run python -m app.generate_basic_constructions"""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from random import Random

from app.construction import GivenDrawing, GivenLine, GivenPoint, LineExtent, Point, Polygon
from app.plane_geometry import (
    Line,
    direction_degrees_between,
    distance_between,
    distance_from_line,
    foot_of_perpendicular,
    intersections_of_circles,
    intersections_of_line_and_circle,
    midpoint_between,
    mirrored_across_line,
    mirrored_through_point,
    moved_by_step,
    point_between,
    point_in_direction,
    signed_distance_from_line,
    stepped_sideways,
)

EXERCISE_FILE = Path(__file__).parent / "exercises" / "construction-basics.json"
RANDOM_SEED = 2026
SEED_OF_ORDER_OF_EXERCISES = 1
VARIANTS_PER_KIND = 4
POINTS_PER_EXERCISE = 1
MOST_DRAFTS_TRIED_PER_EXERCISE = 100_000

PAPER_WIDTH_CM = 16.0
PAPER_HEIGHT_CM = 10.0
PAPER_CENTER = Point(PAPER_WIDTH_CM / 2, PAPER_HEIGHT_CM / 2)
MARGIN_OF_FIGURE_CM = 0.9
MARGIN_OF_LABELS_CM = 0.35
MOST_FIGURE_OFF_CENTER_HORIZONTALLY_CM = 2.0
MOST_FIGURE_OFF_CENTER_VERTICALLY_CM = 1.0

COINCIDENCE_TOLERANCE_CM = 0.000000001
LEAST_DISTANCE_OF_DIFFERENT_POSITIONS_CM = 0.8
LEAST_DISTANCE_OF_POSITION_FROM_LINE_IT_IS_NOT_ON_CM = 0.7
LEAST_DISTANCE_OF_VERTEX_FROM_LINE_OF_ITS_NEIGHBOURS_CM = 1.5

LABEL_DISTANCE_FROM_ITS_POINT_CM = 0.45
LABEL_DISTANCE_FROM_ITS_LINE_CM = 0.35
LABEL_DISTANCE_FROM_PAPER_EDGE_ALONG_ITS_LINE_CM = 0.8
LABEL_BASELINE_BELOW_ITS_CENTER_CM = 0.15
LEAST_DISTANCE_OF_LABEL_FROM_LINE_CM = 0.3
LEAST_DISTANCE_OF_LABEL_FROM_POINT_CM = 0.4
LEAST_DISTANCE_OF_LABELS_CM = 0.6
DIRECTIONS_TRIED_FOR_POINT_LABEL = 12
DIRECTION_OF_LABEL_OF_POINT_IN_CENTER_OF_FIGURE = 270

DISTANCE_OF_POINTS_DEFINING_LINE_CM = 3.0
BOTH_SIDES = (1, -1)

TRIANGLE_NAMES = ("ABC", "KLM", "PQR", "XYZ", "EFG", "MNO", "RST", "UVW", "DEF")
QUADRILATERAL_NAMES = ("ABCD", "KLMN", "PQRS", "EFGH", "MNOP", "RSTU", "CDEF")
LINE_LABELS = ("p", "q", "m", "k", "r", "t")
CENTER_LABEL = "S"
EXTRA_POINT_LABEL = "X"
FOOT_OF_HEIGHT_LABEL = "P"


@dataclass(frozen=True)
class DraftedLine:
    """Drawn like GivenLine: start and end mean what its extent says."""

    label: str
    start: Point
    end: Point
    extent: LineExtent = LineExtent.LINE


@dataclass(frozen=True)
class DraftedExercise:
    """An exercise before its labels are placed and before it is checked to be readable on the paper."""

    story: str
    prompt: str
    points_by_label: dict[str, Point]
    lines: list[DraftedLine]
    solutions: list[Polygon]


@dataclass(frozen=True)
class ExerciseKind:
    """draft returns None when the randomly chosen figure does not exist."""

    id: str
    draft: Callable[[Random], DraftedExercise | None]


def random_position(random: Random) -> Point:
    return Point(
        random.uniform(MARGIN_OF_FIGURE_CM, PAPER_WIDTH_CM - MARGIN_OF_FIGURE_CM),
        random.uniform(MARGIN_OF_FIGURE_CM, PAPER_HEIGHT_CM - MARGIN_OF_FIGURE_CM),
    )


def random_direction_degrees(random: Random) -> float:
    return random.uniform(0, 360)


def random_point_at_distance(random: Random, origin: Point, shortest_cm: float, longest_cm: float) -> Point:
    return point_in_direction(origin, random_direction_degrees(random), random.uniform(shortest_cm, longest_cm))


def random_side(random: Random) -> int:
    return random.choice(BOTH_SIDES)


def line_crossing_clearly(random: Random, label: str, through: Point, crossed_from: Point) -> DraftedLine:
    """A line through `through` that is far from parallel to the line joining `through` with `crossed_from`."""
    direction = direction_degrees_between(crossed_from, through) + random.uniform(40, 140)
    return DraftedLine(label, through, point_in_direction(through, direction, DISTANCE_OF_POINTS_DEFINING_LINE_CM))


def line_in_random_direction(random: Random, label: str, through: Point) -> DraftedLine:
    end = point_in_direction(through, random_direction_degrees(random), DISTANCE_OF_POINTS_DEFINING_LINE_CM)
    return DraftedLine(label, through, end)


def rectangle_over_side(first: Point, second: Point, signed_height_cm: float) -> Polygon:
    third = stepped_sideways(second, first, signed_height_cm)
    return Polygon([first, second, third, moved_by_step(first, second, third)])


def random_name(random: Random, possible_names: tuple[str, ...], labels_already_used: str = "") -> str:
    names_of_unused_labels = [name for name in possible_names if not set(name) & set(labels_already_used)]
    return random.choice(names_of_unused_labels)


def random_line_label(random: Random, labels_of_figure: str) -> str:
    """A line named like a vertex in lower case would read as the side opposite that vertex."""
    return random.choice([label for label in LINE_LABELS if label.upper() not in labels_of_figure])


def right_triangle_with_vertex_on_line(random: Random) -> DraftedExercise:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    line_label = random_line_label(random, labels_of_figure=triangle_name)
    a = random_position(random)
    b = random_point_at_distance(random, a, 4, 7)
    c = stepped_sideways(a, b, random_side(random) * random.uniform(3, 5.5))
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b} a přímka {line_label}. Úsečka {label_a}{label_b} je strana "
            f"trojúhelníku {triangle_name}, který má u vrcholu {label_a} pravý úhel. "
            f"Vrchol {label_c} leží na přímce {line_label}."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[line_crossing_clearly(random, line_label, through=c, crossed_from=a)],
        solutions=[Polygon([a, b, c])],
    )


def isosceles_triangle_with_vertex_on_line(random: Random) -> DraftedExercise:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    line_label = random_line_label(random, labels_of_figure=triangle_name)
    a = random_position(random)
    b = random_point_at_distance(random, a, 4, 6.5)
    middle_of_base = midpoint_between(a, b)
    c = stepped_sideways(middle_of_base, b, random_side(random) * random.uniform(3, 6))
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b} a přímka {line_label}. Úsečka {label_a}{label_b} je základna "
            f"rovnoramenného trojúhelníku {triangle_name}. Vrchol {label_c} leží na přímce {line_label}."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[line_crossing_clearly(random, line_label, through=c, crossed_from=middle_of_base)],
        solutions=[Polygon([a, b, c])],
    )


def triangle_in_circle_with_side_on_line(random: Random) -> DraftedExercise | None:
    triangle_name = random_name(random, TRIANGLE_NAMES, labels_already_used=CENTER_LABEL)
    label_a, label_b, label_c = triangle_name
    line_label = random_line_label(random, labels_of_figure=triangle_name)
    center = random_position(random)
    radius = random.uniform(2.5, 4)
    a = point_in_direction(center, random_direction_degrees(random), radius)
    position_on_line = random_point_at_distance(random, center, 0, 0.6 * radius)
    line = line_in_random_direction(random, line_label, through=position_on_line)
    vertices_on_line = intersections_of_line_and_circle(Line(line.start, line.end), center, distance_between(center, a))
    if not vertices_on_line:
        return None
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {CENTER_LABEL} a přímka {line_label}. Bod {label_a} je vrchol "
            f"trojúhelníku {triangle_name}. Všechny tři vrcholy trojúhelníku leží na kružnici se středem "
            f"{CENTER_LABEL}. Vrcholy {label_b}, {label_c} leží na přímce {line_label}."
        ),
        prompt=f"Sestroj vrcholy {label_b}, {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, CENTER_LABEL: center},
        lines=[line],
        solutions=[Polygon([a, *vertices_on_line])],
    )


def triangle_with_midpoint_of_side(random: Random) -> DraftedExercise:
    triangle_name = random_name(random, TRIANGLE_NAMES, labels_already_used=CENTER_LABEL)
    label_a, label_b, label_c = triangle_name
    a = random_position(random)
    middle_of_side = random_point_at_distance(random, a, 2.5, 4)
    c = random_point_at_distance(random, middle_of_side, 3, 6)
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_c}, {CENTER_LABEL}. Body {label_a}, {label_c} jsou vrcholy "
            f"trojúhelníku {triangle_name}. Bod {CENTER_LABEL} je střed strany {label_a}{label_b}."
        ),
        prompt=f"Sestroj vrchol {label_b} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_c: c, CENTER_LABEL: middle_of_side},
        lines=[],
        solutions=[Polygon([a, mirrored_through_point(a, middle_of_side), c])],
    )


def square_from_side(random: Random) -> DraftedExercise:
    square_name = random_name(random, QUADRILATERAL_NAMES)
    label_a, label_b, label_c, label_d = square_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 2.5, 4)
    side = distance_between(a, b)
    return DraftedExercise(
        story=f"V rovině leží body {label_a}, {label_b}. Úsečka {label_a}{label_b} je strana čtverce {square_name}.",
        prompt=f"Sestroj vrcholy {label_c}, {label_d} čtverce {square_name} a čtverec obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[],
        solutions=[rectangle_over_side(a, b, sign * side) for sign in BOTH_SIDES],
    )


def equilateral_triangle_from_side(random: Random) -> DraftedExercise:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 3.5, 5.5)
    side = distance_between(a, b)
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b}. Úsečka {label_a}{label_b} je strana "
            f"rovnostranného trojúhelníku {triangle_name}."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[],
        solutions=[Polygon([a, b, c]) for c in intersections_of_circles(a, side, b, side)],
    )


def triangle_with_side_in_centimetres_and_vertex_on_line(random: Random) -> DraftedExercise | None:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    line_label = random_line_label(random, labels_of_figure=triangle_name)
    a = random_position(random)
    b = random_point_at_distance(random, a, 3.5, 6)
    length_of_ac = random.choice((3, 4, 5, 6))
    position_on_line = random_point_at_distance(random, a, 0.8, 0.6 * length_of_ac)
    line = line_in_random_direction(random, line_label, through=position_on_line)
    possible_vertices = intersections_of_line_and_circle(Line(line.start, line.end), a, length_of_ac)
    if not possible_vertices:
        return None
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b} a přímka {line_label}. Úsečka {label_a}{label_b} je strana "
            f"trojúhelníku {triangle_name}. Vrchol {label_c} leží na přímce {line_label} "
            f"a strana {label_a}{label_c} měří {length_of_ac} cm."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[line],
        solutions=[Polygon([a, b, c]) for c in possible_vertices],
    )


def rectangle_from_side_with_vertex_on_line(random: Random) -> DraftedExercise:
    rectangle_name = random_name(random, QUADRILATERAL_NAMES)
    label_a, label_b, label_c, label_d = rectangle_name
    line_label = random_line_label(random, labels_of_figure=rectangle_name)
    a = random_position(random)
    b = random_point_at_distance(random, a, 3, 6)
    rectangle = rectangle_over_side(a, b, random_side(random) * random.uniform(2.5, 4.5))
    c = rectangle.vertices[2]
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b} a přímka {line_label}. Úsečka {label_a}{label_b} je strana "
            f"obdélníku {rectangle_name}. Vrchol {label_c} leží na přímce {line_label}."
        ),
        prompt=f"Sestroj vrcholy {label_c}, {label_d} obdélníku {rectangle_name} a obdélník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[line_crossing_clearly(random, line_label, through=c, crossed_from=b)],
        solutions=[rectangle],
    )


def rectangle_from_diagonal_with_vertex_on_line(random: Random) -> DraftedExercise:
    rectangle_name = random_name(random, QUADRILATERAL_NAMES)
    label_a, label_b, label_c, label_d = rectangle_name
    line_label = random_line_label(random, labels_of_figure=rectangle_name)
    a = random_position(random)
    b = random_point_at_distance(random, a, 3.5, 6)
    rectangle = rectangle_over_side(a, b, random_side(random) * random.uniform(2.5, 4.5))
    c = rectangle.vertices[2]
    position_on_line = point_in_direction(a, direction_degrees_between(a, b), DISTANCE_OF_POINTS_DEFINING_LINE_CM)
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_c} a přímka {line_label}, která prochází bodem {label_a}. "
            f"Úsečka {label_a}{label_c} je úhlopříčka obdélníku {rectangle_name}. "
            f"Vrchol {label_b} leží na přímce {line_label}."
        ),
        prompt=f"Sestroj vrcholy {label_b}, {label_d} obdélníku {rectangle_name} a obdélník obtáhni.",
        points_by_label={label_a: a, label_c: c},
        lines=[DraftedLine(line_label, a, position_on_line)],
        solutions=[rectangle],
    )


def square_around_center(center: Point, vertex: Point) -> Polygon:
    half_diagonal = distance_between(center, vertex)
    return Polygon(
        [
            vertex,
            stepped_sideways(center, vertex, half_diagonal),
            mirrored_through_point(vertex, center),
            stepped_sideways(center, vertex, -half_diagonal),
        ]
    )


def square_from_diagonal(random: Random) -> DraftedExercise:
    square_name = random_name(random, QUADRILATERAL_NAMES)
    label_a, label_b, label_c, label_d = square_name
    a = random_position(random)
    square = square_around_center(random_point_at_distance(random, a, 2, 3.5), a)
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_c}. Úsečka {label_a}{label_c} je úhlopříčka čtverce {square_name}."
        ),
        prompt=f"Sestroj vrcholy {label_b}, {label_d} čtverce {square_name} a čtverec obtáhni.",
        points_by_label={label_a: a, label_c: square.vertices[2]},
        lines=[],
        solutions=[square],
    )


def square_from_center_and_vertex(random: Random) -> DraftedExercise:
    square_name = random_name(random, QUADRILATERAL_NAMES, labels_already_used=CENTER_LABEL)
    label_a, label_b, label_c, label_d = square_name
    center = random_position(random)
    a = random_point_at_distance(random, center, 2, 3.5)
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {CENTER_LABEL}. Bod {label_a} je vrchol čtverce {square_name}. "
            f"Bod {CENTER_LABEL} je průsečík úhlopříček tohoto čtverce."
        ),
        prompt=f"Sestroj vrcholy {label_b}, {label_c}, {label_d} čtverce {square_name} a čtverec obtáhni.",
        points_by_label={label_a: a, CENTER_LABEL: center},
        lines=[],
        solutions=[square_around_center(center, a)],
    )


def rectangle_from_side_and_point_on_opposite_side(random: Random) -> DraftedExercise:
    rectangle_name = random_name(random, QUADRILATERAL_NAMES, labels_already_used=EXTRA_POINT_LABEL)
    label_a, label_b, label_c, label_d = rectangle_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 4, 6.5)
    rectangle = rectangle_over_side(a, b, random_side(random) * random.uniform(2.5, 4.5))
    c, d = rectangle.vertices[2], rectangle.vertices[3]
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b}, {EXTRA_POINT_LABEL}. Úsečka {label_a}{label_b} je strana "
            f"obdélníku {rectangle_name}. Bod {EXTRA_POINT_LABEL} leží na straně {label_c}{label_d}."
        ),
        prompt=f"Sestroj vrcholy {label_c}, {label_d} obdélníku {rectangle_name} a obdélník obtáhni.",
        points_by_label={label_a: a, label_b: b, EXTRA_POINT_LABEL: point_between(c, d, random.uniform(0.25, 0.75))},
        lines=[],
        solutions=[rectangle],
    )


def triangle_from_three_sides(random: Random) -> DraftedExercise | None:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 4, 7)
    length_of_ac, length_of_bc = random.sample((3, 4, 5, 6), 2)
    possible_vertices = intersections_of_circles(a, length_of_ac, b, length_of_bc)
    if not possible_vertices:
        return None
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b}. Úsečka {label_a}{label_b} je strana "
            f"trojúhelníku {triangle_name}. Strana {label_a}{label_c} měří {length_of_ac} cm "
            f"a strana {label_b}{label_c} měří {length_of_bc} cm."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[],
        solutions=[Polygon([a, b, c]) for c in possible_vertices],
    )


def isosceles_triangle_from_base_and_legs(random: Random) -> DraftedExercise | None:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 3, 6)
    length_of_leg = random.choice((4, 5, 6))
    possible_vertices = intersections_of_circles(a, length_of_leg, b, length_of_leg)
    if not possible_vertices:
        return None
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b}. Úsečka {label_a}{label_b} je základna rovnoramenného "
            f"trojúhelníku {triangle_name}. Každé jeho rameno měří {length_of_leg} cm."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b},
        lines=[],
        solutions=[Polygon([a, b, c]) for c in possible_vertices],
    )


def rectangle_from_lengths_of_sides(random: Random) -> DraftedExercise:
    rectangle_name = random_name(random, QUADRILATERAL_NAMES, labels_already_used=EXTRA_POINT_LABEL)
    label_a, label_b, label_c, label_d = rectangle_name
    ray_name = f"{label_a}{EXTRA_POINT_LABEL}"
    a = random_position(random)
    position_on_ray = random_point_at_distance(random, a, 1.5, 3.5)
    length_of_ab = random.choice((5, 6, 7))
    length_of_bc = random.choice((2, 3, 4))
    b = point_in_direction(a, direction_degrees_between(a, position_on_ray), length_of_ab)
    return DraftedExercise(
        story=(
            f"V rovině leží polopřímka {ray_name}. Bod {label_a} je vrchol obdélníku {rectangle_name}. "
            f"Vrchol {label_b} leží na polopřímce {ray_name}. Strana {label_a}{label_b} měří {length_of_ab} cm "
            f"a strana {label_b}{label_c} měří {length_of_bc} cm."
        ),
        prompt=f"Sestroj vrcholy {label_b}, {label_c}, {label_d} obdélníku {rectangle_name} a obdélník obtáhni.",
        points_by_label={label_a: a, EXTRA_POINT_LABEL: position_on_ray},
        lines=[DraftedLine("", a, position_on_ray, LineExtent.RAY)],
        solutions=[rectangle_over_side(a, b, sign * length_of_bc) for sign in BOTH_SIDES],
    )


def random_triangle(random: Random, shortest_base_cm: float, longest_base_cm: float, highest_cm: float) -> Polygon:
    a = random_position(random)
    b = random_point_at_distance(random, a, shortest_base_cm, longest_base_cm)
    foot_of_height = point_between(a, b, random.uniform(0.15, 0.85))
    c = stepped_sideways(foot_of_height, b, random_side(random) * random.uniform(0.6 * highest_cm, highest_cm))
    return Polygon([a, b, c])


def sides_of_triangle(triangle: Polygon) -> list[DraftedLine]:
    a, b, c = triangle.vertices
    return [
        DraftedLine("", a, b, LineExtent.SEGMENT),
        DraftedLine("", b, c, LineExtent.SEGMENT),
        DraftedLine("", c, a, LineExtent.SEGMENT),
    ]


def triangle_of_midpoints_of_sides(random: Random) -> DraftedExercise:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    name_of_triangle_of_midpoints = random_name(random, TRIANGLE_NAMES, labels_already_used=triangle_name)
    labels_of_midpoints = ", ".join(name_of_triangle_of_midpoints)
    triangle = random_triangle(random, shortest_base_cm=5.5, longest_base_cm=9, highest_cm=7)
    a, b, c = triangle.vertices
    return DraftedExercise(
        story=f"V rovině leží trojúhelník {triangle_name}. Body {labels_of_midpoints} jsou středy jeho stran.",
        prompt=f"Sestroj trojúhelník {name_of_triangle_of_midpoints} a obtáhni ho.",
        points_by_label={label_a: a, label_b: b, label_c: c},
        lines=sides_of_triangle(triangle),
        solutions=[Polygon([midpoint_between(a, b), midpoint_between(b, c), midpoint_between(c, a)])],
    )


def triangle_mirrored_across_line(random: Random) -> DraftedExercise | None:
    triangle_name = random_name(random, TRIANGLE_NAMES)
    label_a, label_b, label_c = triangle_name
    line_label = random_line_label(random, labels_of_figure=triangle_name)
    triangle = random_triangle(random, shortest_base_cm=2.5, longest_base_cm=4.5, highest_cm=3.5)
    a, b, c = triangle.vertices
    line = line_in_random_direction(random, line_label, through=random_position(random))
    axis = Line(line.start, line.end)
    sides_of_axis = {signed_distance_from_line(vertex, axis) > 0 for vertex in triangle.vertices}
    if len(sides_of_axis) > 1:
        return None
    return DraftedExercise(
        story=f"V rovině leží trojúhelník {triangle_name} a přímka {line_label}.",
        prompt=(
            f"Sestroj trojúhelník, který je s trojúhelníkem {triangle_name} osově souměrný "
            f"podle přímky {line_label}, a obtáhni ho."
        ),
        points_by_label={label_a: a, label_b: b, label_c: c},
        lines=[*sides_of_triangle(triangle), line],
        solutions=[Polygon([mirrored_across_line(vertex, axis) for vertex in triangle.vertices])],
    )


def rectangle_from_side_and_center(random: Random) -> DraftedExercise:
    rectangle_name = random_name(random, QUADRILATERAL_NAMES, labels_already_used=CENTER_LABEL)
    label_a, label_b, label_c, label_d = rectangle_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 3, 6)
    rectangle = rectangle_over_side(a, b, random_side(random) * random.uniform(2.5, 4.5))
    return DraftedExercise(
        story=(
            f"V rovině leží body {label_a}, {label_b}, {CENTER_LABEL}. Úsečka {label_a}{label_b} je strana "
            f"obdélníku {rectangle_name}. Bod {CENTER_LABEL} je průsečík úhlopříček tohoto obdélníku."
        ),
        prompt=f"Sestroj vrcholy {label_c}, {label_d} obdélníku {rectangle_name} a obdélník obtáhni.",
        points_by_label={label_a: a, label_b: b, CENTER_LABEL: midpoint_between(a, rectangle.vertices[2])},
        lines=[],
        solutions=[rectangle],
    )


def triangle_from_side_and_height(random: Random) -> DraftedExercise:
    triangle_name = random_name(random, TRIANGLE_NAMES, labels_already_used=FOOT_OF_HEIGHT_LABEL)
    label_a, label_b, label_c = triangle_name
    a = random_position(random)
    b = random_point_at_distance(random, a, 4, 7)
    foot_of_height = point_between(a, b, random.uniform(0.25, 0.75))
    height = random.choice((2, 3, 4))
    return DraftedExercise(
        story=(
            f"V rovině leží úsečka {label_a}{label_b} a na ní bod {FOOT_OF_HEIGHT_LABEL}. "
            f"Úsečka {label_a}{label_b} je strana trojúhelníku {triangle_name}. Bod {FOOT_OF_HEIGHT_LABEL} "
            f"je pata výšky z vrcholu {label_c} a tato výška měří {height} cm."
        ),
        prompt=f"Sestroj vrchol {label_c} trojúhelníku {triangle_name} a trojúhelník obtáhni.",
        points_by_label={label_a: a, label_b: b, FOOT_OF_HEIGHT_LABEL: foot_of_height},
        lines=[DraftedLine("", a, b, LineExtent.SEGMENT)],
        solutions=[
            Polygon([a, b, stepped_sideways(foot_of_height, b, sign * height)]) for sign in BOTH_SIDES
        ],
    )


EXERCISE_KINDS = [
    ExerciseKind("right-triangle-with-vertex-on-line", right_triangle_with_vertex_on_line),
    ExerciseKind("isosceles-triangle-with-vertex-on-line", isosceles_triangle_with_vertex_on_line),
    ExerciseKind("triangle-with-midpoint-of-side", triangle_with_midpoint_of_side),
    ExerciseKind("triangle-in-circle-with-side-on-line", triangle_in_circle_with_side_on_line),
    ExerciseKind("equilateral-triangle-from-side", equilateral_triangle_from_side),
    ExerciseKind("square-from-side", square_from_side),
    ExerciseKind("triangle-from-three-sides", triangle_from_three_sides),
    ExerciseKind("isosceles-triangle-from-base-and-legs", isosceles_triangle_from_base_and_legs),
    ExerciseKind("triangle-with-side-in-centimetres", triangle_with_side_in_centimetres_and_vertex_on_line),
    ExerciseKind("triangle-from-side-and-height", triangle_from_side_and_height),
    ExerciseKind("rectangle-from-side-with-vertex-on-line", rectangle_from_side_with_vertex_on_line),
    ExerciseKind("rectangle-from-diagonal-with-vertex-on-line", rectangle_from_diagonal_with_vertex_on_line),
    ExerciseKind("rectangle-from-lengths-of-sides", rectangle_from_lengths_of_sides),
    ExerciseKind("rectangle-from-side-and-point-on-opposite-side", rectangle_from_side_and_point_on_opposite_side),
    ExerciseKind("rectangle-from-side-and-center", rectangle_from_side_and_center),
    ExerciseKind("square-from-diagonal", square_from_diagonal),
    ExerciseKind("square-from-center-and-vertex", square_from_center_and_vertex),
    ExerciseKind("triangle-of-midpoints-of-sides", triangle_of_midpoints_of_sides),
    ExerciseKind("triangle-mirrored-across-line", triangle_mirrored_across_line),
]


def positions_of_figure(draft: DraftedExercise) -> list[Point]:
    vertices_of_solutions = [vertex for solution in draft.solutions for vertex in solution.vertices]
    return list(draft.points_by_label.values()) + vertices_of_solutions


def position_is_on_paper(position: Point, margin_cm: float) -> bool:
    return (
        margin_cm <= position.x <= PAPER_WIDTH_CM - margin_cm
        and margin_cm <= position.y <= PAPER_HEIGHT_CM - margin_cm
    )


def figure_is_in_the_middle_of_paper(positions: list[Point]) -> bool:
    horizontal_middle = (min(position.x for position in positions) + max(position.x for position in positions)) / 2
    vertical_middle = (min(position.y for position in positions) + max(position.y for position in positions)) / 2
    return (
        abs(horizontal_middle - PAPER_CENTER.x) <= MOST_FIGURE_OFF_CENTER_HORIZONTALLY_CM
        and abs(vertical_middle - PAPER_CENTER.y) <= MOST_FIGURE_OFF_CENTER_VERTICALLY_CM
    )


def positions_coincide_or_are_clearly_apart(positions: list[Point]) -> bool:
    for order, first in enumerate(positions):
        for second in positions[order + 1 :]:
            distance = distance_between(first, second)
            if COINCIDENCE_TOLERANCE_CM < distance < LEAST_DISTANCE_OF_DIFFERENT_POSITIONS_CM:
                return False
    return True


def distance_from_drafted_line(position: Point, line: DraftedLine) -> float:
    """A ray and a segment are nearest in their end when the perpendicular falls outside them."""
    whole_line = Line(line.start, line.end)
    foot = foot_of_perpendicular(position, whole_line)
    length = distance_between(line.start, line.end)
    foot_is_before_start = distance_between(foot, line.end) > max(length, distance_between(foot, line.start))
    foot_is_behind_end = distance_between(foot, line.start) > max(length, distance_between(foot, line.end))
    if line.extent in (LineExtent.RAY, LineExtent.SEGMENT) and foot_is_before_start:
        return distance_between(position, line.start)
    if line.extent == LineExtent.SEGMENT and foot_is_behind_end:
        return distance_between(position, line.end)
    return distance_from_line(position, whole_line)


def positions_lie_on_lines_or_clearly_off_them(positions: list[Point], lines: list[DraftedLine]) -> bool:
    for line in lines:
        for position in positions:
            distance = distance_from_drafted_line(position, line)
            if COINCIDENCE_TOLERANCE_CM < distance < LEAST_DISTANCE_OF_POSITION_FROM_LINE_IT_IS_NOT_ON_CM:
                return False
    return True


def polygon_is_not_flat(polygon: Polygon) -> bool:
    vertex_count = len(polygon.vertices)
    for order, vertex in enumerate(polygon.vertices):
        line_of_neighbours = Line(polygon.vertices[order - 1], polygon.vertices[(order + 1) % vertex_count])
        if distance_from_line(vertex, line_of_neighbours) < LEAST_DISTANCE_OF_VERTEX_FROM_LINE_OF_ITS_NEIGHBOURS_CM:
            return False
    return True


def figure_is_readable(draft: DraftedExercise) -> bool:
    positions = positions_of_figure(draft)
    return (
        all(position_is_on_paper(position, MARGIN_OF_FIGURE_CM) for position in positions)
        and figure_is_in_the_middle_of_paper(positions)
        and positions_coincide_or_are_clearly_apart(positions)
        and positions_lie_on_lines_or_clearly_off_them(positions, draft.lines)
        and all(polygon_is_not_flat(solution) for solution in draft.solutions)
    )


def label_center_is_clear(center: Point, draft: DraftedExercise, centers_of_placed_labels: list[Point]) -> bool:
    return (
        position_is_on_paper(center, MARGIN_OF_LABELS_CM)
        and all(
            distance_from_drafted_line(center, line) >= LEAST_DISTANCE_OF_LABEL_FROM_LINE_CM for line in draft.lines
        )
        and all(
            distance_between(center, point) >= LEAST_DISTANCE_OF_LABEL_FROM_POINT_CM
            for point in draft.points_by_label.values()
        )
        and all(distance_between(center, placed) >= LEAST_DISTANCE_OF_LABELS_CM for placed in centers_of_placed_labels)
    )


def center_of_figure(draft: DraftedExercise) -> Point:
    positions = positions_of_figure(draft)
    return Point(
        sum(position.x for position in positions) / len(positions),
        sum(position.y for position in positions) / len(positions),
    )


def possible_label_centers_of_point(point: Point, draft: DraftedExercise) -> list[Point]:
    """The label is best placed away from the figure, so those places come first."""
    center = center_of_figure(draft)
    if distance_between(center, point) < COINCIDENCE_TOLERANCE_CM:
        direction_away_from_figure = DIRECTION_OF_LABEL_OF_POINT_IN_CENTER_OF_FIGURE
    else:
        direction_away_from_figure = direction_degrees_between(center, point)
    turn_between_tried_directions = 360 / DIRECTIONS_TRIED_FOR_POINT_LABEL
    turns_from_smallest = sorted(
        (turn_count * turn_between_tried_directions for turn_count in range(DIRECTIONS_TRIED_FOR_POINT_LABEL)),
        key=lambda turn: min(turn, 360 - turn),
    )
    return [
        point_in_direction(point, direction_away_from_figure + turn, LABEL_DISTANCE_FROM_ITS_POINT_CM)
        for turn in turns_from_smallest
    ]


def distance_to_edge_of_paper(origin: Point, direction_degrees: float) -> float:
    one_centimetre_further = point_in_direction(origin, direction_degrees, 1)
    horizontal_share = one_centimetre_further.x - origin.x
    vertical_share = one_centimetre_further.y - origin.y
    distances = []
    if horizontal_share > COINCIDENCE_TOLERANCE_CM:
        distances.append((PAPER_WIDTH_CM - origin.x) / horizontal_share)
    if horizontal_share < -COINCIDENCE_TOLERANCE_CM:
        distances.append(-origin.x / horizontal_share)
    if vertical_share > COINCIDENCE_TOLERANCE_CM:
        distances.append((PAPER_HEIGHT_CM - origin.y) / vertical_share)
    if vertical_share < -COINCIDENCE_TOLERANCE_CM:
        distances.append(-origin.y / vertical_share)
    return min(distances)


def possible_label_centers_of_line(line: DraftedLine) -> list[Point]:
    """Near both places where the line leaves the paper, on either side of the line."""
    direction = direction_degrees_between(line.start, line.end)
    centers = []
    for direction_along_line in (direction, direction + 180):
        distance_along_line = (
            distance_to_edge_of_paper(line.start, direction_along_line)
            - LABEL_DISTANCE_FROM_PAPER_EDGE_ALONG_ITS_LINE_CM
        )
        position_on_line = point_in_direction(line.start, direction_along_line, distance_along_line)
        for side in BOTH_SIDES:
            centers.append(
                point_in_direction(position_on_line, direction + 90, side * LABEL_DISTANCE_FROM_ITS_LINE_CM)
            )
    return centers


def label_position_of_center(center: Point) -> Point:
    """The widget centres the label horizontally on its position and writes it above that position."""
    return Point(center.x, center.y + LABEL_BASELINE_BELOW_ITS_CENTER_CM)


def first_clear_center(
    possible_centers: list[Point], draft: DraftedExercise, centers_of_placed_labels: list[Point]
) -> Point | None:
    for center in possible_centers:
        if label_center_is_clear(center, draft, centers_of_placed_labels):
            return center
    return None


def given_drawing_with_labels(draft: DraftedExercise) -> GivenDrawing | None:
    """None when some label has no place where it could be read."""
    centers_of_placed_labels = []
    points = []
    for label, position in draft.points_by_label.items():
        center = first_clear_center(possible_label_centers_of_point(position, draft), draft, centers_of_placed_labels)
        if center is None:
            return None
        centers_of_placed_labels.append(center)
        points.append(GivenPoint(label, position, label_position_of_center(center)))
    lines = []
    for line in draft.lines:
        if line.label == "":
            lines.append(GivenLine("", line.start, line.end, line.extent, label_position=line.start))
            continue
        center = first_clear_center(possible_label_centers_of_line(line), draft, centers_of_placed_labels)
        if center is None:
            return None
        centers_of_placed_labels.append(center)
        lines.append(GivenLine(line.label, line.start, line.end, line.extent, label_position_of_center(center)))
    return GivenDrawing(PAPER_WIDTH_CM, PAPER_HEIGHT_CM, points, lines, circles=[])


def prompt_asking_for_every_solution(draft: DraftedExercise) -> str:
    if len(draft.solutions) > 1:
        return f"{draft.prompt} Najdi všechna řešení."
    return draft.prompt


def exercise_fields(exercise_id: str, draft: DraftedExercise, given: GivenDrawing) -> dict:
    return {
        "id": exercise_id,
        "prompt": prompt_asking_for_every_solution(draft),
        "points": POINTS_PER_EXERCISE,
        "story": draft.story,
        "illustration": None,
        "construction": {
            "given": asdict(given),
            "solutions": [asdict(solution) for solution in draft.solutions],
        },
    }


def readable_exercise_fields(exercise_id: str, kind: ExerciseKind, random: Random) -> dict:
    for _ in range(MOST_DRAFTS_TRIED_PER_EXERCISE):
        draft = kind.draft(random)
        if draft is None or not figure_is_readable(draft):
            continue
        given = given_drawing_with_labels(draft)
        if given is not None:
            return exercise_fields(exercise_id, draft, given)
    raise RuntimeError(f"No readable figure found for {exercise_id}")


def generated_exercises() -> list[dict]:
    random = Random(RANDOM_SEED)
    exercises = [
        readable_exercise_fields(f"{kind.id}-{variant}", kind, random)
        for kind in EXERCISE_KINDS
        for variant in range(1, VARIANTS_PER_KIND + 1)
    ]
    Random(SEED_OF_ORDER_OF_EXERCISES).shuffle(exercises)
    return exercises


if __name__ == "__main__":
    content = {"exercises": generated_exercises()}
    EXERCISE_FILE.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
