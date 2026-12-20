"""The same integer input lattice is used for all three search strategies."""
from typing import Annotated

from pydantic import Field, StrictInt, model_validator

from ..models import Category, Record

Interval = tuple[StrictInt, StrictInt]
LIMITS = {"height": (4, 180), "width": (6, 60), "depth": (6, 60),
          "x": (-230, 230), "z": (-230, 230), "rotation": (-360, 360)}


class Domain(Record):
    height: Interval = (10, 90)
    width: Interval = (6, 30)
    depth: Interval = (8, 34)
    x: Interval = (-60, 60)
    z: Interval = (-50, 50)
    rotation: Interval = (0, 0)
    categories: Annotated[list[Category], Field(min_length=1, max_length=3)] = [
        "Residential", "Commercial", "Skyscraper"]

    @model_validator(mode="after")
    def check_ranges(self):
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("Choose distinct categories.")
        for key, (bottom, top) in LIMITS.items():
            lo, hi = getattr(self, key)
            if not bottom <= lo <= hi <= top:
                raise ValueError(f"Use ordered {key} bounds within [{bottom}, {top}].")
        return self
