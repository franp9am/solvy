import json
from dataclasses import dataclass
from pathlib import Path

from app.construction import ConstructionTask, construction_task_from_fields


@dataclass(frozen=True)
class Illustration:
    static_path: str
    credit: str | None = None
    source_url: str | None = None


@dataclass(frozen=True)
class RewardPicture:
    """The caption is shown to the child once the whole picture is revealed."""

    static_path: str
    caption: str
    credit: str
    source_url: str


@dataclass(frozen=True)
class Exercise:
    """The answer is either typed and compared with correct_answer, or drawn as a construction."""

    id: str
    prompt: str
    points: int
    correct_answer: str | None = None
    construction: ConstructionTask | None = None
    story: str | None = None
    illustration: Illustration | None = None
    shortcut: str | None = None


def exercise_from_fields(fields: dict) -> Exercise:
    illustration_fields = fields["illustration"]
    construction_fields = fields.get("construction")
    return Exercise(
        id=fields["id"],
        prompt=fields["prompt"],
        points=fields["points"],
        correct_answer=fields.get("correct_answer"),
        construction=construction_task_from_fields(construction_fields) if construction_fields else None,
        story=fields["story"],
        illustration=Illustration(**illustration_fields) if illustration_fields else None,
        shortcut=fields.get("shortcut"),
    )


def load_exercises(path: Path) -> list[Exercise]:
    content = json.loads(path.read_text(encoding="utf-8"))
    return [exercise_from_fields(fields) for fields in content["exercises"]]


def load_reward_pictures(path: Path) -> list[RewardPicture]:
    content = json.loads(path.read_text(encoding="utf-8"))
    return [RewardPicture(**fields) for fields in content.get("reward_pictures", [])]
