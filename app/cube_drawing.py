"""Draws cube buildings in oblique projection, like the pictures in the entrance exams, and their plans."""

from dataclasses import dataclass

from app.cube_buildings import Cube, CuboidSize, HeightPlan

EDGE_PX = 40
DEPTH_SHIFT = 0.4
MARGIN_PX = 6
STROKE_WIDTH_PX = 1.5
FONT_SIZE_PX = 20
PLAN_SQUARE_PX = 48
PLAN_FONT_SIZE_PX = 24
GAP_BETWEEN_PICTURES_PX = 40
CAPTION_GAP_PX = 12
BALL_RADIUS_PX = 4.5
WALL_OVERHANG = 1
LABEL_DISTANCE_PX = 8


@dataclass(frozen=True)
class FaceColors:
    front: str
    top: str
    side: str


PLAIN_FACES = FaceColors(front="#ffffff", top="#e8e8e8", side="#c8c8c8")
PAINTED_FACES = FaceColors(front="#f6a8a0", top="#f9c9c3", side="#e2867c")
WALL_COLOR = "#dfe8f1"
HOLE_COLOR = "#6b6b6b"


@dataclass(frozen=True)
class ScreenPoint:
    x: float
    y: float

    def moved(self, by: "ScreenPoint") -> "ScreenPoint":
        return ScreenPoint(self.x + by.x, self.y + by.y)


@dataclass(frozen=True)
class Polygon:
    corners: list[ScreenPoint]
    color: str

    def extreme_points(self) -> list[ScreenPoint]:
        return self.corners

    def moved(self, by: ScreenPoint) -> "Polygon":
        return Polygon([corner.moved(by) for corner in self.corners], self.color)

    def svg_element(self) -> str:
        points = " ".join(f"{corner.x:.1f},{corner.y:.1f}" for corner in self.corners)
        return f'<polygon points="{points}" fill="{self.color}"/>'


@dataclass(frozen=True)
class Segment:
    start: ScreenPoint
    end: ScreenPoint

    def extreme_points(self) -> list[ScreenPoint]:
        return [self.start, self.end]

    def moved(self, by: ScreenPoint) -> "Segment":
        return Segment(self.start.moved(by), self.end.moved(by))

    def svg_element(self) -> str:
        return f'<line x1="{self.start.x:.1f}" y1="{self.start.y:.1f}" x2="{self.end.x:.1f}" y2="{self.end.y:.1f}"/>'


@dataclass(frozen=True)
class Ball:
    center: ScreenPoint

    def extreme_points(self) -> list[ScreenPoint]:
        return [
            self.center.moved(ScreenPoint(-BALL_RADIUS_PX, -BALL_RADIUS_PX)),
            self.center.moved(ScreenPoint(BALL_RADIUS_PX, BALL_RADIUS_PX)),
        ]

    def moved(self, by: ScreenPoint) -> "Ball":
        return Ball(self.center.moved(by))

    def svg_element(self) -> str:
        return f'<circle cx="{self.center.x:.1f}" cy="{self.center.y:.1f}" r="{BALL_RADIUS_PX}" fill="#333333"/>'


@dataclass(frozen=True)
class Label:
    """The text is centred on its position, horizontally and vertically."""

    center: ScreenPoint
    text: str
    font_size_px: float = FONT_SIZE_PX

    def half_size(self) -> ScreenPoint:
        return ScreenPoint(0.3 * self.font_size_px * len(self.text), 0.5 * self.font_size_px)

    def extreme_points(self) -> list[ScreenPoint]:
        half = self.half_size()
        return [self.center.moved(ScreenPoint(-half.x, -half.y)), self.center.moved(half)]

    def moved(self, by: ScreenPoint) -> "Label":
        return Label(self.center.moved(by), self.text, self.font_size_px)

    def svg_element(self) -> str:
        baseline_y = self.center.y + 0.35 * self.font_size_px
        return (
            f'<text x="{self.center.x:.1f}" y="{baseline_y:.1f}" font-family="sans-serif" '
            f'font-size="{self.font_size_px}" text-anchor="middle" stroke="none" fill="black">{self.text}</text>'
        )


Shape = Polygon | Segment | Ball | Label


@dataclass(frozen=True)
class Picture:
    """Shapes are drawn in the listed order, so a later shape covers an earlier one."""

    shapes: list[Shape]

    def top_left(self) -> ScreenPoint:
        points = [point for shape in self.shapes for point in shape.extreme_points()]
        return ScreenPoint(min(point.x for point in points), min(point.y for point in points))

    def bottom_right(self) -> ScreenPoint:
        points = [point for shape in self.shapes for point in shape.extreme_points()]
        return ScreenPoint(max(point.x for point in points), max(point.y for point in points))

    def width(self) -> float:
        return self.bottom_right().x - self.top_left().x

    def moved(self, by: ScreenPoint) -> "Picture":
        return Picture([shape.moved(by) for shape in self.shapes])

    def with_top_left_at(self, position: ScreenPoint) -> "Picture":
        top_left = self.top_left()
        return self.moved(ScreenPoint(position.x - top_left.x, position.y - top_left.y))

    def svg(self) -> str:
        placed = self.with_top_left_at(ScreenPoint(MARGIN_PX, MARGIN_PX))
        bottom_right = placed.bottom_right()
        width = bottom_right.x + MARGIN_PX
        height = bottom_right.y + MARGIN_PX
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
            f'viewBox="0 0 {width:.0f} {height:.0f}">'
            f'<g stroke="black" stroke-width="{STROKE_WIDTH_PX}" stroke-linejoin="round">'
            + "".join(shape.svg_element() for shape in placed.shapes)
            + "</g></svg>\n"
        )


def screen_point(x: float, y: float, z: float, unit_px: float = EDGE_PX) -> ScreenPoint:
    """x grows to the right, y away from the viewer, z upwards; the back appears shifted to the right and up."""
    return ScreenPoint(x=(x + DEPTH_SHIFT * y) * unit_px, y=-(z + DEPTH_SHIFT * y) * unit_px)


def visible_faces_of_box(
    corner: Cube, size: CuboidSize, colors: FaceColors, unit_px: float = EDGE_PX
) -> list[Polygon]:
    """The box spans from its corner nearest to the viewer, bottom left, by its size."""
    left, front, bottom = corner.x, corner.y, corner.z
    right, back, top = left + size.width, front + size.depth, bottom + size.height

    def point(x: float, y: float, z: float) -> ScreenPoint:
        return screen_point(x, y, z, unit_px)

    front_face = [point(left, front, bottom), point(right, front, bottom), point(right, front, top), point(left, front, top)]
    top_face = [point(left, front, top), point(right, front, top), point(right, back, top), point(left, back, top)]
    side_face = [point(right, front, bottom), point(right, back, bottom), point(right, back, top), point(right, front, top)]
    return [Polygon(front_face, colors.front), Polygon(top_face, colors.top), Polygon(side_face, colors.side)]


def distance_from_viewer(cube: Cube) -> float:
    """Of two overlapping cubes, the one farther from the viewer has the larger distance."""
    return cube.y - DEPTH_SHIFT * (cube.x + cube.z)


def colors_of_cube(cube: Cube, colors: FaceColors, holes: frozenset[Cube]) -> FaceColors:
    """A face that looks into a hole is dark, so that the hole stands out."""
    return FaceColors(
        front=HOLE_COLOR if Cube(cube.x, cube.y - 1, cube.z) in holes else colors.front,
        top=HOLE_COLOR if Cube(cube.x, cube.y, cube.z + 1) in holes else colors.top,
        side=HOLE_COLOR if Cube(cube.x + 1, cube.y, cube.z) in holes else colors.side,
    )


def building_picture(
    cubes: frozenset[Cube], colors: FaceColors = PLAIN_FACES, holes: frozenset[Cube] = frozenset()
) -> Picture:
    unit_cube = CuboidSize(1, 1, 1)
    shapes: list[Shape] = []
    for cube in sorted(cubes, key=distance_from_viewer, reverse=True):
        shapes.extend(visible_faces_of_box(cube, unit_cube, colors_of_cube(cube, colors, holes)))
    return Picture(shapes)


def building_svg(
    cubes: frozenset[Cube], colors: FaceColors = PLAIN_FACES, holes: frozenset[Cube] = frozenset()
) -> str:
    return building_picture(cubes, colors, holes).svg()


def building_in_corner_svg(cubes: frozenset[Cube]) -> str:
    """The walls of the room stand behind the building and on its left."""
    depth = max(cube.y for cube in cubes) + 1
    wall_width = max(cube.x for cube in cubes) + 1 + WALL_OVERHANG
    wall_height = max(cube.z for cube in cubes) + 1 + WALL_OVERHANG
    front_of_left_wall = -WALL_OVERHANG
    back_wall = Polygon(
        [
            screen_point(0, depth, 0),
            screen_point(wall_width, depth, 0),
            screen_point(wall_width, depth, wall_height),
            screen_point(0, depth, wall_height),
        ],
        WALL_COLOR,
    )
    left_wall = Polygon(
        [
            screen_point(0, front_of_left_wall, 0),
            screen_point(0, depth, 0),
            screen_point(0, depth, wall_height),
            screen_point(0, front_of_left_wall, wall_height),
        ],
        WALL_COLOR,
    )
    return Picture([back_wall, left_wall, *building_picture(cubes).shapes]).svg()


def captioned(picture: Picture, caption: str) -> Picture:
    top_left = picture.top_left()
    bottom_right = picture.bottom_right()
    center = ScreenPoint((top_left.x + bottom_right.x) / 2, bottom_right.y + CAPTION_GAP_PX + FONT_SIZE_PX / 2)
    return Picture([*picture.shapes, Label(center, caption)])


def side_by_side_svg(pictures: list[Picture]) -> str:
    """The pictures stand next to each other, aligned at their bottoms."""
    lowest_bottom = max(picture.bottom_right().y for picture in pictures)
    shapes: list[Shape] = []
    left = 0.0
    for picture in pictures:
        moved = picture.moved(ScreenPoint(left - picture.top_left().x, lowest_bottom - picture.bottom_right().y))
        shapes.extend(moved.shapes)
        left += picture.width() + GAP_BETWEEN_PICTURES_PX
    return Picture(shapes).svg()


def numbered_buildings_svg(buildings: list[frozenset[Cube]]) -> str:
    return side_by_side_svg(
        [captioned(building_picture(cubes), f"{number}. stavba") for number, cubes in enumerate(buildings, start=1)]
    )


def dimension_labels_of_box(size: CuboidSize, unit_px: float) -> list[Label]:
    def point(x: float, y: float, z: float) -> ScreenPoint:
        return screen_point(x, y, z, unit_px)

    below_front_edge = point(size.width / 2, 0, 0).moved(ScreenPoint(0, LABEL_DISTANCE_PX + FONT_SIZE_PX / 2))
    right_of_depth_edge = point(size.width, size.depth / 2, 0).moved(ScreenPoint(LABEL_DISTANCE_PX + FONT_SIZE_PX, 0))
    left_of_front_edge = point(0, 0, size.height / 2).moved(ScreenPoint(-LABEL_DISTANCE_PX - FONT_SIZE_PX, 0))
    return [
        Label(below_front_edge, f"{size.width} cm"),
        Label(right_of_depth_edge, f"{size.depth} cm"),
        Label(left_of_front_edge, f"{size.height} cm"),
    ]


def box_with_dimensions_picture(size: CuboidSize, unit_px: float) -> Picture:
    faces = visible_faces_of_box(Cube(0, 0, 0), size, PLAIN_FACES, unit_px)
    return Picture([*faces, *dimension_labels_of_box(size, unit_px)])


def ball_and_rod_model_picture(size: CuboidSize) -> Picture:
    """Rods are drawn first and balls over them; hidden rods stay visible, as in a model made of wire."""
    rods: list[Shape] = []
    balls: list[Shape] = []
    for x in range(size.width + 1):
        for y in range(size.depth + 1):
            for z in range(size.height + 1):
                here = screen_point(x, y, z)
                balls.append(Ball(here))
                if x < size.width:
                    rods.append(Segment(here, screen_point(x + 1, y, z)))
                if y < size.depth:
                    rods.append(Segment(here, screen_point(x, y + 1, z)))
                if z < size.height:
                    rods.append(Segment(here, screen_point(x, y, z + 1)))
    return Picture(rods + balls)


def square_shapes(left: float, top: float, size_px: float, text: str | None) -> list[Shape]:
    square = Polygon(
        [
            ScreenPoint(left, top),
            ScreenPoint(left + size_px, top),
            ScreenPoint(left + size_px, top + size_px),
            ScreenPoint(left, top + size_px),
        ],
        "#ffffff",
    )
    if text is None:
        return [square]
    center = ScreenPoint(left + size_px / 2, top + size_px / 2)
    return [square, Label(center, text, PLAN_FONT_SIZE_PX)]


@dataclass(frozen=True)
class PlanPlace:
    row: int
    column: int


HIDDEN_NUMBER_MARK = "?"


def height_plan_picture(plan: HeightPlan, hidden_places: frozenset[PlanPlace] = frozenset()) -> Picture:
    """An empty place of the plan is left out; a hidden place shows a question mark instead of its number."""
    shapes: list[Shape] = []
    for row, heights in enumerate(plan.heights_by_row):
        for column, height in enumerate(heights):
            if height > 0:
                text = HIDDEN_NUMBER_MARK if PlanPlace(row, column) in hidden_places else str(height)
                shapes.extend(square_shapes(column * PLAN_SQUARE_PX, row * PLAN_SQUARE_PX, PLAN_SQUARE_PX, text))
    return Picture(shapes)


def height_plan_svg(plan: HeightPlan, hidden_places: frozenset[PlanPlace] = frozenset()) -> str:
    return height_plan_picture(plan, hidden_places).svg()


def height_plan_with_front_svg(plan: HeightPlan) -> str:
    return captioned(height_plan_picture(plan), "předek").svg()


def view_picture(heights_from_left: list[int]) -> Picture:
    """What the building looks like from one side: a column of squares for every tallest column in the line of sight."""
    shapes: list[Shape] = []
    for column, height in enumerate(heights_from_left):
        for level in range(height):
            shapes.extend(square_shapes(column * EDGE_PX, -(level + 1) * EDGE_PX, EDGE_PX, None))
    return Picture(shapes)


def front_and_right_views_svg(seen_from_front: list[int], seen_from_right: list[int]) -> str:
    return side_by_side_svg(
        [captioned(view_picture(seen_from_front), "zepředu"), captioned(view_picture(seen_from_right), "zprava")]
    )
