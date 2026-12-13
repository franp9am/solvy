import json
from dataclasses import asdict, dataclass
from enum import StrEnum

COINCIDENCE_TOLERANCE_CM = 0.0001


@dataclass(frozen=True)
class Point:
    """Centimetres from the top left corner of the paper, y grows downwards."""

    x: float
    y: float


@dataclass(frozen=True)
class GivenPoint:
    label: str
    position: Point
    label_position: Point


class LineExtent(StrEnum):
    LINE = "line"
    RAY = "ray"
    SEGMENT = "segment"


@dataclass(frozen=True)
class GivenLine:
    """A line passes through start and end, a ray begins in start and passes through end, a segment joins them."""

    label: str
    start: Point
    end: Point
    extent: LineExtent
    label_position: Point


@dataclass(frozen=True)
class GivenCircle:
    label: str
    center: Point
    radius_cm: float
    label_position: Point


@dataclass(frozen=True)
class GivenDrawing:
    paper_width_cm: float
    paper_height_cm: float
    points: list[GivenPoint]
    lines: list[GivenLine]
    circles: list[GivenCircle]

    def as_json_for_widget(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Polygon:
    vertices: list[Point]


@dataclass(frozen=True)
class ConstructionTask:
    """The child has to draw every polygon of the solutions and nothing else."""

    given: GivenDrawing
    solutions: list[Polygon]


def point_from_fields(fields: dict) -> Point:
    return Point(x=float(fields["x"]), y=float(fields["y"]))


def polygon_from_fields(fields: dict) -> Polygon:
    return Polygon(vertices=[point_from_fields(vertex) for vertex in fields["vertices"]])


def given_point_from_fields(fields: dict) -> GivenPoint:
    return GivenPoint(
        label=fields["label"],
        position=point_from_fields(fields["position"]),
        label_position=point_from_fields(fields["label_position"]),
    )


def given_line_from_fields(fields: dict) -> GivenLine:
    return GivenLine(
        label=fields["label"],
        start=point_from_fields(fields["start"]),
        end=point_from_fields(fields["end"]),
        extent=LineExtent(fields["extent"]),
        label_position=point_from_fields(fields["label_position"]),
    )


def given_circle_from_fields(fields: dict) -> GivenCircle:
    return GivenCircle(
        label=fields["label"],
        center=point_from_fields(fields["center"]),
        radius_cm=fields["radius_cm"],
        label_position=point_from_fields(fields["label_position"]),
    )


def construction_task_from_fields(fields: dict) -> ConstructionTask:
    given_fields = fields["given"]
    return ConstructionTask(
        given=GivenDrawing(
            paper_width_cm=given_fields["paper_width_cm"],
            paper_height_cm=given_fields["paper_height_cm"],
            points=[given_point_from_fields(point) for point in given_fields["points"]],
            lines=[given_line_from_fields(line) for line in given_fields["lines"]],
            circles=[given_circle_from_fields(circle) for circle in given_fields["circles"]],
        ),
        solutions=[polygon_from_fields(solution) for solution in fields["solutions"]],
    )


def polygons_drawn_in_widget(answer: str) -> list[Polygon]:
    """The widget sends the drawn polygons as JSON; an answer it could not have sent counts as nothing drawn."""
    try:
        return [polygon_from_fields(polygon) for polygon in json.loads(answer)]
    except (ValueError, TypeError, KeyError):
        return []


def points_coincide(first: Point, second: Point) -> bool:
    return (
        abs(first.x - second.x) <= COINCIDENCE_TOLERANCE_CM
        and abs(first.y - second.y) <= COINCIDENCE_TOLERANCE_CM
    )


def polygons_coincide(first: Polygon, second: Polygon) -> bool:
    """The same polygon can be drawn starting from any vertex and in either direction."""
    vertex_count = len(first.vertices)
    if vertex_count != len(second.vertices):
        return False
    for direction in (second.vertices, list(reversed(second.vertices))):
        for first_vertex_position in range(vertex_count):
            reordered = direction[first_vertex_position:] + direction[:first_vertex_position]
            if all(points_coincide(vertex, other) for vertex, other in zip(first.vertices, reordered)):
                return True
    return False


def drawn_polygons_are_exactly_the_solutions(drawn: list[Polygon], task: ConstructionTask) -> bool:
    if len(drawn) != len(task.solutions):
        return False
    for solution in task.solutions:
        if not any(polygons_coincide(polygon, solution) for polygon in drawn):
            return False
    return True


def drawn_polygons_are_only_some_of_the_solutions(drawn: list[Polygon], task: ConstructionTask) -> bool:
    if not drawn or drawn_polygons_are_exactly_the_solutions(drawn, task):
        return False
    for polygon in drawn:
        if not any(polygons_coincide(polygon, solution) for solution in task.solutions):
            return False
    return True
