"""Reproducible neighbourhood shared by first load and reset."""

from random import Random

from .models import Building, Category, Scene


PARKS = {(0, 82), (-82, -82), (164, 0)}
PARKING = {(82, -82), (-164, 82), (82, 164)}
PALETTE = {
    "Skyscraper": ("#4b677c", "#608189", "#405c6c", "#819398", "#506778"),
    "Commercial": ("#acb0af", "#8295a1", "#beb9aa", "#917e6f", "#c9c4b9", "#717a81"),
    "Residential": ("#b17659", "#ddcbb6", "#ad9983", "#c3afa0", "#d9d6ca", "#af8974"),
}
SUFFIXES = {
    "Skyscraper": ("Tower", "Spire", "Heights", "Point"),
    "Residential": ("House", "Court", "Lofts", "Terrace"),
    "Commercial": ("Plaza", "Exchange", "Hall", "Centre"),
}
DISTRICTS = (
    "Meridian", "Alder", "Barlow", "Juniper", "Beckett", "Parkside", "Canal",
    "Crown", "Emery", "Wharf", "Linden", "Westgate", "Oak", "Hudson",
    "Stonebridge", "Briar", "Foundry", "Milton", "Ashford",
)
# Frame the central tower with a taller skyline to the north-west.
TOWERS = {
    (16, 16): 80, (-16, -16): 106, (-16, 16): 53, (16, -16): 61,
    (-66, -16): 72, (-98, 16): 56, (16, -98): 88, (-16, -66): 50,
    (66, -16): 46, (-98, -148): 75, (-148, -66): 54, (98, -148): 66,
}


def default_scene() -> Scene:
    rng = Random(4050)
    grid = range(-164, 165, 82)
    blocks = [(0, 0)] + [
        (x, z) for z in grid for x in grid
        if (x, z) != (0, 0) and (x, z) not in PARKS | PARKING
    ]
    buildings = []
    for district, (cx, cz) in zip(DISTRICTS, blocks, strict=True):
        for index, (dx, dz) in enumerate([(16, 16), (-16, 16), (16, -16), (-16, -16)]):
            x, z = cx + dx, cz + dz
            category: Category
            if (x, z) in TOWERS:
                category = "Skyscraper"
                height = TOWERS[x, z]
            elif rng.random() < 0.42:
                category = "Commercial"
                height = 4 * rng.randint(3, 11 if z < 0 else 7)
            else:
                category = "Residential"
                height = 3.2 * rng.randint(4, 10 if z < 0 else 8)
            hero = (x, z) == (16, 16)
            buildings.append(Building(
                id=f"BLD-{len(buildings) + 1:03d}",
                name=f"{district} {SUFFIXES[category][index]}",
                category=category, x=x, z=z,
                width=25 if hero else rng.randint(18, 27),
                depth=22 if hero else rng.randint(18, 27),
                height=round(height, 1), rotation=0,
                color="#537889" if hero else rng.choice(PALETTE[category]),
            ))
    return Scene(revision=0, buildings=buildings, demonstrations=[])
