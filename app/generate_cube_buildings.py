"""Writes the exercises of the topic cube-buildings and their pictures: uv run python -m app.generate_cube_buildings

Every kind of exercise comes in an easier and a harder version. The exercises taken over from the entrance
exams are kept in cermat_cube_exercises.json and are mixed in among the generated ones.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import partial
from math import lcm
from pathlib import Path
from random import Random

from app.cube_buildings import (
    Axis,
    Cube,
    CuboidSize,
    HeightPlan,
    Hole,
    ball_count_of_model,
    count_of_cubes_with_painted_faces,
    cuboid,
    cuboid_with_holes,
    cuboid_without_corners,
    cubes_hidden_inside,
    cubes_touching_exactly_one_other,
    edge_of_smallest_enclosing_cube,
    fewest_cubes_for_views,
    most_cubes_for_views,
    rod_count_of_model,
    stepped_pyramid,
    surface_square_count,
    touches_back_wall,
    touches_left_wall,
    volume_of_smallest_enclosing_cuboid,
)
from app.cube_drawing import (
    PAINTED_FACES,
    PlanPlace,
    ball_and_rod_model_picture,
    box_with_dimensions_picture,
    building_in_corner_svg,
    building_svg,
    captioned,
    front_and_right_views_svg,
    height_plan_svg,
    height_plan_with_front_svg,
    numbered_buildings_svg,
    side_by_side_svg,
)
from app.dice import fewest_dots_on_surface, most_dots_on_surface

EXERCISE_FILE = Path(__file__).parent / "exercises" / "cube-buildings.json"
CERMAT_EXERCISE_FILE = Path(__file__).parent / "cermat_cube_exercises.json"
PICTURE_DIRECTORY_IN_STATIC = "illustrations/cubes"
PICTURE_DIRECTORY = Path(__file__).parent / "static" / PICTURE_DIRECTORY_IN_STATIC
RANDOM_SEED = 2026
SEED_OF_ORDER_OF_EXERCISES = 1
MOST_DRAFTS_TRIED_PER_EXERCISE = 100_000

STORY_OF_BUILDING_ON_TABLE = "Stavba stojí na stole. Každá krychlička leží buď na stole, nebo na jiné krychličce."
STORY_OF_PLAN = (
    "Plánek ukazuje krychlovou stavbu shora. Číslo ve čtverečku říká, kolik krychliček na tom místě stojí na sobě."
)
LARGEST_BOX_DIMENSION_PX = 220
LARGEST_PIECE_DIMENSION_PX = 120


@dataclass(frozen=True)
class DraftedExercise:
    story: str
    prompt: str
    correct_answer: int
    picture_svg: str


@dataclass(frozen=True)
class ExerciseRecipe:
    """draft returns None when the random choice does not suit the exercise."""

    id: str
    points: int
    draft: Callable[[Random], DraftedExercise | None]


@dataclass(frozen=True)
class StaircaseSize:
    rows: int
    columns: int
    tallest: int


def random_staircase(random: Random, size: StaircaseSize) -> HeightPlan:
    """Columns get lower towards the front and towards the right, so that no column hides another."""
    heights_by_row: list[list[int]] = []
    for row in range(size.rows):
        heights: list[int] = []
        for column in range(size.columns):
            highest_allowed = size.tallest
            if row > 0:
                highest_allowed = min(highest_allowed, heights_by_row[row - 1][column])
            if column > 0:
                highest_allowed = min(highest_allowed, heights[column - 1])
            is_back_left_corner = row == 0 and column == 0
            heights.append(size.tallest if is_back_left_corner else random.randint(0, highest_allowed))
        heights_by_row.append(heights)
    return HeightPlan(heights_by_row)


def random_varied_staircase(
    random: Random, size: StaircaseSize, cube_counts: range, least_different_heights: int
) -> HeightPlan | None:
    plan = random_staircase(random, size)
    if not plan.occupies_every_row_and_column():
        return None
    if plan.count_of_different_heights() < least_different_heights or plan.cube_count() not in cube_counts:
        return None
    return plan


def staircase_lowered(random: Random, plan: HeightPlan) -> HeightPlan:
    """Some columns are made lower and the result is again a staircase."""
    lowered_by_row: list[list[int]] = []
    for row, heights in enumerate(plan.heights_by_row):
        lowered: list[int] = []
        for column, height in enumerate(heights):
            highest_allowed = max(0, height - random.choice([0, 0, 0, 1, 1, 2]))
            if row > 0:
                highest_allowed = min(highest_allowed, lowered_by_row[row - 1][column])
            if column > 0:
                highest_allowed = min(highest_allowed, lowered[column - 1])
            lowered.append(highest_allowed)
        lowered_by_row.append(lowered)
    return HeightPlan(lowered_by_row)


def random_plan(random: Random, rows: int, columns: int, highest: int, least_occupied: int) -> HeightPlan | None:
    heights_by_row = [[random.choice([0, *range(1, highest + 1)]) for _ in range(columns)] for _ in range(rows)]
    plan = HeightPlan(heights_by_row)
    occupied_places = sum(1 for heights in heights_by_row for height in heights if height > 0)
    if occupied_places < least_occupied or not plan.occupies_every_row_and_column():
        return None
    return plan


def count_cubes(random: Random, size: StaircaseSize, cube_counts: range) -> DraftedExercise | None:
    plan = random_varied_staircase(random, size, cube_counts, least_different_heights=3)
    if plan is None:
        return None
    return DraftedExercise(
        story=STORY_OF_BUILDING_ON_TABLE,
        prompt="Kolik krychliček je ve stavbě?",
        correct_answer=plan.cube_count(),
        picture_svg=building_svg(plan.cubes()),
    )


def complete_to_cube(random: Random, size: StaircaseSize, cube_counts: range) -> DraftedExercise | None:
    plan = random_varied_staircase(random, size, cube_counts, least_different_heights=2)
    if plan is None:
        return None
    edge = edge_of_smallest_enclosing_cube(plan.cubes())
    return DraftedExercise(
        story=STORY_OF_BUILDING_ON_TABLE,
        prompt="Kolik krychliček musíme ke stavbě nejméně přidat, aby vznikla krychle?",
        correct_answer=edge**3 - plan.cube_count(),
        picture_svg=building_svg(plan.cubes()),
    )


def complete_to_cuboid(random: Random, size: StaircaseSize, cube_counts: range) -> DraftedExercise | None:
    plan = random_varied_staircase(random, size, cube_counts, least_different_heights=3)
    if plan is None:
        return None
    cubes = plan.cubes()
    if volume_of_smallest_enclosing_cuboid(cubes) == edge_of_smallest_enclosing_cube(cubes) ** 3:
        return None
    return DraftedExercise(
        story=STORY_OF_BUILDING_ON_TABLE,
        prompt="Kolik krychliček musíme ke stavbě nejméně přidat, aby vznikl kvádr?",
        correct_answer=volume_of_smallest_enclosing_cuboid(cubes) - plan.cube_count(),
        picture_svg=building_svg(cubes),
    )


def cubes_with_one_neighbour(random: Random, size: StaircaseSize, cube_counts: range) -> DraftedExercise | None:
    plan = random_varied_staircase(random, size, cube_counts, least_different_heights=3)
    if plan is None:
        return None
    answer = cubes_touching_exactly_one_other(plan.cubes())
    if answer < 2:
        return None
    return DraftedExercise(
        story=STORY_OF_BUILDING_ON_TABLE,
        prompt="Kolik krychliček stavby se dotýká celou stěnou jen jedné jiné krychličky?",
        correct_answer=answer,
        picture_svg=building_svg(plan.cubes()),
    )


def cubes_not_touching_table(random: Random, rows: int, columns: int, highest: int) -> DraftedExercise | None:
    plan = random_plan(random, rows, columns, highest, least_occupied=rows * columns - 2)
    if plan is None:
        return None
    return DraftedExercise(
        story=STORY_OF_PLAN,
        prompt="Kolik krychliček stavby se nedotýká stolu?",
        correct_answer=plan.cubes_not_touching_table(),
        picture_svg=height_plan_svg(plan),
    )


def views_from_plan(random: Random, rows: int, columns: int, is_seen_from_front: bool) -> DraftedExercise | None:
    plan = random_plan(random, rows, columns, highest=4, least_occupied=rows * columns - 2)
    if plan is None:
        return None
    if is_seen_from_front:
        prompt = "Kolik čtverečků uvidíme, když se na stavbu podíváme zepředu?"
        answer = plan.squares_seen_from_front()
    else:
        prompt = "Kolik čtverečků uvidíme, když se na stavbu podíváme zprava?"
        answer = plan.squares_seen_from_right()
    return DraftedExercise(
        story=f"{STORY_OF_PLAN} Přední strana stavby je na plánku dole.",
        prompt=prompt,
        correct_answer=answer,
        picture_svg=height_plan_with_front_svg(plan),
    )


QUESTION_BY_PAINTED_FACES = {
    0: "Kolik malých krychliček nemá natřenou žádnou stěnu?",
    1: "Kolik malých krychliček má natřenou právě jednu stěnu?",
    2: "Kolik malých krychliček má natřené právě dvě stěny?",
    3: "Kolik malých krychliček má natřené tři stěny?",
}


def dimensions_text(size: CuboidSize) -> str:
    return f"{size.width} × {size.depth} × {size.height}"


def name_of_solid_in_accusative(size: CuboidSize) -> str:
    if size.is_cube():
        return f"Velkou krychli {dimensions_text(size)}"
    return f"Kvádr {dimensions_text(size)}"


def painted_solid(random: Random, sizes: list[CuboidSize], painted_faces: int) -> DraftedExercise:
    size = random.choice(sizes)
    return DraftedExercise(
        story=(
            f"{name_of_solid_in_accusative(size)} jsme slepili z malých krychliček. "
            "Pak jsme ho celý zvenku natřeli, i zespodu."
        ),
        prompt=QUESTION_BY_PAINTED_FACES[painted_faces],
        correct_answer=count_of_cubes_with_painted_faces(size, painted_faces),
        picture_svg=building_svg(cuboid(size), PAINTED_FACES),
    )


def dots_on_surface(random: Random, size: StaircaseSize, cube_counts: range) -> DraftedExercise | None:
    plan = random_varied_staircase(random, size, cube_counts, least_different_heights=2)
    if plan is None:
        return None
    return DraftedExercise(
        story=(
            "Krychličky stavby jsou k sobě slepené. Stavbu zvedneme ze stolu "
            "a na každý čtvereček jejího povrchu nalepíme jeden puntík, i zespodu."
        ),
        prompt="Kolik puntíků nalepíme?",
        correct_answer=surface_square_count(plan.cubes()),
        picture_svg=building_svg(plan.cubes()),
    )


def removed_cubes(random: Random, size: StaircaseSize, removed_counts: range) -> DraftedExercise | None:
    before = random_varied_staircase(random, size, range(6, 30), least_different_heights=2)
    if before is None:
        return None
    after = staircase_lowered(random, before)
    removed = before.cube_count() - after.cube_count()
    if removed not in removed_counts or after.cube_count() < 3:
        return None
    return DraftedExercise(
        story=f"{STORY_OF_BUILDING_ON_TABLE} Z první stavby jsme několik krychliček odebrali a vznikla druhá stavba.",
        prompt="Kolik krychliček jsme odebrali?",
        correct_answer=removed,
        picture_svg=numbered_buildings_svg([before.cubes(), after.cubes()]),
    )


class CornerQuestion(Enum):
    BACK_WALL = "Kolik krychliček se dotýká zadní stěny?"
    ANY_WALL = "Kolik krychliček se dotýká alespoň jedné stěny?"
    NOTHING = "Kolik krychliček se nedotýká žádné stěny ani podlahy?"


def answer_in_corner(question: CornerQuestion, building: frozenset[Cube]) -> int:
    if question == CornerQuestion.BACK_WALL:
        return sum(1 for cube in building if touches_back_wall(cube, building))
    if question == CornerQuestion.ANY_WALL:
        return sum(1 for cube in building if touches_left_wall(cube) or touches_back_wall(cube, building))
    return sum(
        1 for cube in building if not touches_left_wall(cube) and not touches_back_wall(cube, building) and cube.z > 0
    )


def building_in_corner(
    random: Random, size: StaircaseSize, cube_counts: range, question: CornerQuestion
) -> DraftedExercise | None:
    plan = random_varied_staircase(random, size, cube_counts, least_different_heights=3)
    if plan is None:
        return None
    answer = answer_in_corner(question, plan.cubes())
    if answer == 0:
        return None
    return DraftedExercise(
        story=(
            "Stavba stojí v rohu místnosti, přisunutá k zadní a k levé stěně. "
            "Každá krychlička leží buď na podlaze, nebo na jiné krychličce."
        ),
        prompt=question.value,
        correct_answer=answer,
        picture_svg=building_in_corner_svg(plan.cubes()),
    )


def dice_glued_together(
    random: Random, size: StaircaseSize, dice_counts: range, asks_for_most: bool
) -> DraftedExercise | None:
    plan = random_staircase(random, size)
    if not plan.occupies_every_row_and_column() or plan.cube_count() not in dice_counts:
        return None
    solid = plan.cubes()
    if asks_for_most:
        prompt = "Kolik teček může být na celém povrchu tělesa nejvíce, i zespodu?"
        answer = most_dots_on_surface(solid)
    else:
        prompt = "Kolik teček může být na celém povrchu tělesa nejméně, i zespodu?"
        answer = fewest_dots_on_surface(solid)
    return DraftedExercise(
        story=(
            "Těleso je slepené z hracích kostek. Na každé kostce mají protější stěny dohromady 7 teček "
            "(1 a 6, 2 a 5, 3 a 4). Před slepením můžeme každou kostku natočit, jak chceme."
        ),
        prompt=prompt,
        correct_answer=answer,
        picture_svg=building_svg(solid),
    )


def pieces_filling_box(random: Random) -> DraftedExercise | None:
    piece = CuboidSize(width=random.randint(1, 4), depth=random.randint(1, 3), height=random.randint(1, 3))
    pieces_along_width = random.randint(1, 4)
    pieces_along_depth = random.randint(1, 4)
    pieces_along_height = random.randint(1, 4)
    box = CuboidSize(
        width=piece.width * pieces_along_width,
        depth=piece.depth * pieces_along_depth,
        height=piece.height * pieces_along_height,
    )
    answer = pieces_along_width * pieces_along_depth * pieces_along_height
    if piece.is_cube() or not 6 <= answer <= 48 or max(box.width, box.depth, box.height) > 12:
        return None
    unit_px = LARGEST_BOX_DIMENSION_PX / max(box.width, box.depth, box.height)
    return DraftedExercise(
        story="Krabici tvaru kvádru chceme úplně zaplnit stejnými dílky tvaru kvádru.",
        prompt="Kolik dílků se do krabice vejde?",
        correct_answer=answer,
        picture_svg=side_by_side_svg(
            [
                captioned(box_with_dimensions_picture(piece, unit_px), "dílek"),
                captioned(box_with_dimensions_picture(box, unit_px), "krabice"),
            ]
        ),
    )


def pieces_making_smallest_cube(random: Random) -> DraftedExercise | None:
    piece = CuboidSize(width=random.randint(1, 6), depth=random.randint(1, 4), height=random.randint(1, 4))
    edge = lcm(piece.width, piece.depth, piece.height)
    answer = edge**3 // (piece.width * piece.depth * piece.height)
    if piece.is_cube() or not 8 <= answer <= 100:
        return None
    unit_px = LARGEST_PIECE_DIMENSION_PX / max(piece.width, piece.depth, piece.height)
    return DraftedExercise(
        story="Máme hodně stejných dílků tvaru kvádru. Dílky skládáme k sobě, žádný nerozřežeme.",
        prompt="Kolik dílků potřebujeme, abychom z nich složili co nejmenší krychli?",
        correct_answer=answer,
        picture_svg=side_by_side_svg([captioned(box_with_dimensions_picture(piece, unit_px), "dílek")]),
    )


def name_of_model(size: CuboidSize) -> str:
    solid = "krychle" if size.is_cube() else "kvádru"
    return f"{solid} {dimensions_text(size)}"


def ball_and_rod_models(random: Random, sizes: list[CuboidSize], asks_for_balls: bool) -> DraftedExercise:
    size = random.choice(sizes)
    if asks_for_balls:
        prompt = f"Kolik kuliček má model {name_of_model(size)}?"
        answer = ball_count_of_model(size)
    else:
        prompt = f"Kolik tyček má model {name_of_model(size)}?"
        answer = rod_count_of_model(size)
    examples = [CuboidSize(1, 1, 1), CuboidSize(2, 2, 2)]
    return DraftedExercise(
        story=(
            "Modely krychlí na obrázku jsou sestavené z kuliček a tyček. "
            "Kulička je v každém rohu každé malé krychličky a tyčka na každé její hraně."
        ),
        prompt=prompt,
        correct_answer=answer,
        picture_svg=side_by_side_svg(
            [captioned(ball_and_rod_model_picture(example), dimensions_text(example)) for example in examples]
        ),
    )


def building_from_two_views(random: Random, rows: int, columns: int, asks_for_most: bool) -> DraftedExercise | None:
    plan = random_plan(random, rows, columns, highest=3, least_occupied=rows + columns)
    if plan is None:
        return None
    seen_from_front = [max(column) for column in zip(*plan.heights_by_row)]
    rows_from_front_to_back = list(reversed(plan.heights_by_row))
    seen_from_right = [max(heights) for heights in rows_from_front_to_back]
    if len(set(seen_from_front)) == 1 or len(set(seen_from_right)) == 1:
        return None
    most = most_cubes_for_views(seen_from_front, seen_from_right)
    fewest = fewest_cubes_for_views(seen_from_front, seen_from_right)
    if asks_for_most:
        prompt = "Z kolika nejvíce krychliček může stavba být?"
        answer = most
    else:
        prompt = "Z kolika nejméně krychliček může stavba být?"
        answer = fewest
    return DraftedExercise(
        story=(
            "Stavba z krychliček stojí na stole. Každá krychlička leží buď na stole, nebo na jiné krychličce. "
            "Obrázky ukazují, jak stavba vypadá zepředu a zprava."
        ),
        prompt=prompt,
        correct_answer=answer,
        picture_svg=front_and_right_views_svg(seen_from_front, seen_from_right),
    )


def hidden_number_in_plan(random: Random, rows: int, columns: int, hidden_count: int) -> DraftedExercise | None:
    plan = random_plan(random, rows, columns, highest=5, least_occupied=rows * columns - 1)
    if plan is None:
        return None
    occupied = [
        PlanPlace(row, column)
        for row, heights in enumerate(plan.heights_by_row)
        for column, height in enumerate(heights)
        if height > 0
    ]
    hidden = random.sample(occupied, hidden_count)
    hidden_heights = {plan.heights_by_row[place.row][place.column] for place in hidden}
    if len(hidden_heights) != 1:
        return None
    hidden_height = hidden_heights.pop()
    if hidden_count == 1:
        story = f"{STORY_OF_PLAN} Jedno číslo je zakryté otazníkem. Celá stavba má {plan.cube_count()} krychliček."
        prompt = "Kolik krychliček stojí na místě s otazníkem?"
    else:
        story = (
            f"{STORY_OF_PLAN} Dvě čísla jsou zakrytá otazníkem a pod oběma je stejné číslo. "
            f"Celá stavba má {plan.cube_count()} krychliček."
        )
        prompt = "Jaké číslo je pod otazníkem?"
    return DraftedExercise(
        story=story,
        prompt=prompt,
        correct_answer=hidden_height,
        picture_svg=height_plan_svg(plan, frozenset(hidden)),
    )


def random_hole(random: Random, edge: int, axis: Axis) -> Hole:
    """The hole goes through the inside of the cube, never along its edge, so that it looks like a hole."""
    return Hole(axis, random.randint(1, edge - 2), random.randint(1, edge - 2))


def cube_with_holes(random: Random, edges: list[int], axes: list[Axis]) -> DraftedExercise | None:
    edge = random.choice(edges)
    holes = [random_hole(random, edge, axis) for axis in axes]
    if len(set(holes)) != len(holes):
        return None
    size = CuboidSize(edge, edge, edge)
    solid = cuboid_with_holes(size, holes)
    pushed_out = cuboid(size) - solid
    return DraftedExercise(
        story=(
            f"Krychli {dimensions_text(size)} jsme slepili z malých krychliček. Pak jsme z ní vytlačili krychličky "
            "tak, že vznikly rovné otvory skrz celou krychli, jak ukazuje obrázek."
        ),
        prompt="Kolik malých krychliček v krychli zůstalo?",
        correct_answer=len(solid),
        picture_svg=building_svg(solid, holes=pushed_out),
    )


def solid_without_corners(random: Random, sizes: list[CuboidSize], asks_for_surface: bool) -> DraftedExercise:
    size = random.choice(sizes)
    solid = cuboid_without_corners(size)
    if asks_for_surface:
        prompt = "Kolik čtverečků je na celém povrchu tělesa, i zespodu?"
        answer = surface_square_count(solid)
    else:
        prompt = "Kolik malých krychliček v tělese zůstalo?"
        answer = len(solid)
    return DraftedExercise(
        story=(
            f"{name_of_solid_in_accusative(size)} jsme slepili z malých krychliček. "
            "Pak jsme odebrali všech 8 rohových krychliček, i ty, které na obrázku nejsou vidět."
        ),
        prompt=prompt,
        correct_answer=answer,
        picture_svg=building_svg(solid),
    )


@dataclass(frozen=True)
class PyramidBottom:
    width: int
    depth: int


class PyramidQuestion(Enum):
    ALL_CUBES = "Kolik krychliček je v pyramidě?"
    HIDDEN_CUBES = "Kolik krychliček není vidět, ani když pyramidu obejdeme a podíváme se na ni shora?"
    CUBES_SEEN_FROM_ABOVE = "Kolik krychliček uvidíme, když se na pyramidu podíváme přímo shora?"


def answer_about_pyramid(question: PyramidQuestion, solid: frozenset[Cube]) -> int:
    if question == PyramidQuestion.ALL_CUBES:
        return len(solid)
    if question == PyramidQuestion.HIDDEN_CUBES:
        return cubes_hidden_inside(solid)
    return sum(1 for cube in solid if cube.z == 0)


def pyramid(random: Random, bottoms: list[PyramidBottom], question: PyramidQuestion) -> DraftedExercise:
    bottom = random.choice(bottoms)
    solid = stepped_pyramid(bottom.width, bottom.depth)
    prompt = question.value
    answer = answer_about_pyramid(question, solid)
    return DraftedExercise(
        story=(
            f"Pyramida stojí na stole. Spodní patro má {bottom.width} × {bottom.depth} krychliček "
            "a každé vyšší patro je z každé strany o jednu krychličku menší než patro pod ním."
        ),
        prompt=prompt,
        correct_answer=answer,
        picture_svg=building_svg(solid),
    )


def cube_sizes(*edges: int) -> list[CuboidSize]:
    return [CuboidSize(edge, edge, edge) for edge in edges]


EXERCISE_RECIPES = [
    ExerciseRecipe(
        "count-cubes-easy", 1, partial(count_cubes, size=StaircaseSize(2, 3, 3), cube_counts=range(6, 11))
    ),
    ExerciseRecipe(
        "count-cubes-hard", 2, partial(count_cubes, size=StaircaseSize(3, 4, 4), cube_counts=range(15, 23))
    ),
    ExerciseRecipe(
        "complete-to-cube-easy", 1, partial(complete_to_cube, size=StaircaseSize(2, 2, 2), cube_counts=range(3, 7))
    ),
    ExerciseRecipe(
        "complete-to-cube-hard", 2, partial(complete_to_cube, size=StaircaseSize(3, 3, 3), cube_counts=range(8, 19))
    ),
    ExerciseRecipe("cubes-not-touching-table-easy", 1, partial(cubes_not_touching_table, rows=2, columns=3, highest=3)),
    ExerciseRecipe("cubes-not-touching-table-hard", 2, partial(cubes_not_touching_table, rows=3, columns=4, highest=5)),
    ExerciseRecipe("painted-cube-easy", 2, partial(painted_solid, sizes=cube_sizes(3, 4), painted_faces=2)),
    ExerciseRecipe(
        "painted-cube-hard",
        3,
        partial(
            painted_solid,
            sizes=[CuboidSize(4, 3, 5), CuboidSize(5, 3, 4), CuboidSize(6, 3, 3), CuboidSize(5, 4, 3)],
            painted_faces=1,
        ),
    ),
    ExerciseRecipe(
        "painted-cube-inside",
        3,
        partial(painted_solid, sizes=[CuboidSize(5, 3, 4), CuboidSize(4, 4, 5), CuboidSize(6, 4, 3)], painted_faces=0),
    ),
    ExerciseRecipe(
        "dots-on-surface-easy", 1, partial(dots_on_surface, size=StaircaseSize(2, 2, 2), cube_counts=range(3, 6))
    ),
    ExerciseRecipe(
        "dots-on-surface-hard", 2, partial(dots_on_surface, size=StaircaseSize(3, 3, 3), cube_counts=range(8, 12))
    ),
    ExerciseRecipe(
        "views-from-plan-easy", 1, partial(views_from_plan, rows=2, columns=3, is_seen_from_front=True)
    ),
    ExerciseRecipe(
        "views-from-plan-hard", 2, partial(views_from_plan, rows=3, columns=4, is_seen_from_front=False)
    ),
    ExerciseRecipe(
        "removed-cubes-easy", 1, partial(removed_cubes, size=StaircaseSize(2, 3, 3), removed_counts=range(2, 4))
    ),
    ExerciseRecipe(
        "removed-cubes-hard", 2, partial(removed_cubes, size=StaircaseSize(3, 3, 4), removed_counts=range(5, 9))
    ),
    ExerciseRecipe(
        "building-in-corner-easy",
        1,
        partial(
            building_in_corner, size=StaircaseSize(2, 3, 3), cube_counts=range(6, 11), question=CornerQuestion.BACK_WALL
        ),
    ),
    ExerciseRecipe(
        "building-in-corner-hard",
        2,
        partial(
            building_in_corner, size=StaircaseSize(3, 3, 4), cube_counts=range(12, 20), question=CornerQuestion.ANY_WALL
        ),
    ),
    ExerciseRecipe(
        "building-in-corner-inside",
        2,
        partial(
            building_in_corner, size=StaircaseSize(3, 4, 4), cube_counts=range(14, 24), question=CornerQuestion.NOTHING
        ),
    ),
    ExerciseRecipe(
        "dice-glued-together-easy",
        2,
        partial(dice_glued_together, size=StaircaseSize(1, 3, 1), dice_counts=range(2, 4), asks_for_most=True),
    ),
    ExerciseRecipe(
        "dice-glued-together-hard",
        3,
        partial(dice_glued_together, size=StaircaseSize(2, 3, 2), dice_counts=range(4, 6), asks_for_most=False),
    ),
    ExerciseRecipe("pieces-filling-box", 2, pieces_filling_box),
    ExerciseRecipe("pieces-making-smallest-cube", 3, pieces_making_smallest_cube),
    ExerciseRecipe("ball-and-rod-models-easy", 2, partial(ball_and_rod_models, sizes=cube_sizes(3), asks_for_balls=True)),
    ExerciseRecipe(
        "ball-and-rod-models-hard",
        3,
        partial(ball_and_rod_models, sizes=[CuboidSize(3, 2, 2), CuboidSize(4, 2, 1), CuboidSize(3, 1, 2)], asks_for_balls=False),
    ),
    ExerciseRecipe(
        "building-from-two-views-easy", 2, partial(building_from_two_views, rows=2, columns=3, asks_for_most=True)
    ),
    ExerciseRecipe(
        "building-from-two-views-hard", 3, partial(building_from_two_views, rows=3, columns=3, asks_for_most=False)
    ),
    ExerciseRecipe("hidden-number-in-plan-easy", 1, partial(hidden_number_in_plan, rows=2, columns=3, hidden_count=1)),
    ExerciseRecipe("hidden-number-in-plan-hard", 2, partial(hidden_number_in_plan, rows=3, columns=3, hidden_count=2)),
    ExerciseRecipe(
        "cube-with-holes-easy", 2, partial(cube_with_holes, edges=[3], axes=[Axis.FRONT_TO_BACK])
    ),
    ExerciseRecipe(
        "cube-with-holes-hard",
        3,
        partial(cube_with_holes, edges=[4, 5], axes=[Axis.FRONT_TO_BACK, Axis.LEFT_TO_RIGHT, Axis.BOTTOM_TO_TOP]),
    ),
    ExerciseRecipe(
        "solid-without-corners-easy", 1, partial(solid_without_corners, sizes=cube_sizes(3, 4), asks_for_surface=False)
    ),
    ExerciseRecipe(
        "solid-without-corners-hard",
        2,
        partial(solid_without_corners, sizes=[CuboidSize(4, 3, 3), CuboidSize(5, 3, 2), CuboidSize(4, 4, 3)], asks_for_surface=True),
    ),
    ExerciseRecipe(
        "pyramid-easy", 1, partial(pyramid, bottoms=[PyramidBottom(5, 5), PyramidBottom(5, 3)], question=PyramidQuestion.ALL_CUBES)
    ),
    ExerciseRecipe(
        "pyramid-hard", 2, partial(pyramid, bottoms=[PyramidBottom(5, 5), PyramidBottom(7, 5)], question=PyramidQuestion.HIDDEN_CUBES)
    ),
    ExerciseRecipe(
        "pyramid-from-above",
        2,
        partial(pyramid, bottoms=[PyramidBottom(7, 3), PyramidBottom(6, 4)], question=PyramidQuestion.CUBES_SEEN_FROM_ABOVE),
    ),
    ExerciseRecipe(
        "complete-to-cuboid", 2, partial(complete_to_cuboid, size=StaircaseSize(2, 4, 3), cube_counts=range(8, 15))
    ),
    ExerciseRecipe(
        "cubes-with-one-neighbour",
        2,
        partial(cubes_with_one_neighbour, size=StaircaseSize(3, 4, 3), cube_counts=range(9, 16)),
    ),
    ExerciseRecipe(
        "painted-cuboid-corners",
        1,
        partial(painted_solid, sizes=[CuboidSize(6, 2, 3), CuboidSize(5, 4, 2)], painted_faces=3),
    ),
]


def content_of_exercise(draft: DraftedExercise) -> str:
    return f"{draft.story}|{draft.prompt}|{draft.picture_svg}"


def new_drafted_exercise(recipe: ExerciseRecipe, random: Random, contents_used: set[str]) -> DraftedExercise:
    for _ in range(MOST_DRAFTS_TRIED_PER_EXERCISE):
        draft = recipe.draft(random)
        if draft is not None and content_of_exercise(draft) not in contents_used:
            contents_used.add(content_of_exercise(draft))
            return draft
    raise RuntimeError(f"No new suitable exercise found for {recipe.id}")


def exercise_fields(recipe: ExerciseRecipe, draft: DraftedExercise) -> dict:
    return {
        "id": recipe.id,
        "prompt": draft.prompt,
        "correct_answer": str(draft.correct_answer),
        "points": recipe.points,
        "story": draft.story,
        "illustration": {"static_path": f"{PICTURE_DIRECTORY_IN_STATIC}/{recipe.id}.svg"},
    }


def cermat_exercises() -> list[dict]:
    if not CERMAT_EXERCISE_FILE.exists():
        return []
    return json.loads(CERMAT_EXERCISE_FILE.read_text(encoding="utf-8"))["exercises"]


def write_exercises_and_pictures() -> None:
    PICTURE_DIRECTORY.mkdir(parents=True, exist_ok=True)
    for old_picture in PICTURE_DIRECTORY.glob("*.svg"):
        old_picture.unlink()
    random = Random(RANDOM_SEED)
    contents_used: set[str] = set()
    exercises = []
    for recipe in EXERCISE_RECIPES:
        draft = new_drafted_exercise(recipe, random, contents_used)
        (PICTURE_DIRECTORY / f"{recipe.id}.svg").write_text(draft.picture_svg, encoding="utf-8")
        exercises.append(exercise_fields(recipe, draft))
    exercises.extend(cermat_exercises())
    Random(SEED_OF_ORDER_OF_EXERCISES).shuffle(exercises)
    content = {"exercises": exercises}
    EXERCISE_FILE.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_exercises_and_pictures()
