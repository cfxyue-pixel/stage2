"""Map generation and map queries."""

from __future__ import annotations

from random import Random
from typing import Iterable

from config import GameConfig
from models import City, Tile, TileType
from utils import manhattan


class GameMap:
    """Grid map with helper methods used by both gameplay and AI search."""

    def __init__(self, config: GameConfig, seed: int | None = None) -> None:
        self.config = config
        self.seed = seed
        self._rng = Random(seed)
        self.tiles: list[list[Tile]] = []

    def generate(self) -> None:
        """Generate a map with enough legal city candidates for expansion."""
        best_snapshot: list[list[Tile]] | None = None
        best_count = -1
        attempts = max(1, self.config.map_generation_max_attempts)

        for _ in range(attempts):
            self._generate_once()
            candidate_count = len(self.get_valid_city_locations(cities=[]))
            if candidate_count >= self.config.min_initial_valid_city_locations:
                return
            if candidate_count > best_count:
                best_count = candidate_count
                best_snapshot = self._snapshot_tiles()

        if best_snapshot is not None:
            self.tiles = best_snapshot
        self._force_buildable_tiles(self.config.min_initial_valid_city_locations)

    def _generate_once(self) -> None:
        populations = list(self.config.tile_weights.keys())
        weights = list(self.config.tile_weights.values())

        self.tiles = []
        for y in range(self.config.height):
            row: list[Tile] = []
            for x in range(self.config.width):
                tile_type = self._rng.choices(population=populations, weights=weights, k=1)[0]
                row.append(
                    Tile(
                        x=x,
                        y=y,
                        tile_type=tile_type,
                        base_yield=dict(self.config.tile_base_yields.get(tile_type, {})),
                    )
                )
            self.tiles.append(row)

    def _snapshot_tiles(self) -> list[list[Tile]]:
        return [
            [
                Tile(
                    x=tile.x,
                    y=tile.y,
                    tile_type=tile.tile_type,
                    base_yield=dict(tile.base_yield),
                )
                for tile in row
            ]
            for row in self.tiles
        ]

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.config.width and 0 <= y < self.config.height

    def get_tile(self, x: int, y: int) -> Tile:
        if not self.in_bounds(x, y):
            raise IndexError(f"Tile out of bounds: ({x}, {y})")
        return self.tiles[y][x]

    def get_neighbors(
        self,
        pos: tuple[int, int],
        radius: int = 1,
        include_center: bool = False,
    ) -> list[Tile]:
        """Return neighborhood tiles within Chebyshev radius around a position."""
        if radius < 0:
            raise ValueError(f"radius must be >= 0, got {radius}")

        x, y = pos
        neighbors: list[Tile] = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if not include_center and dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if self.in_bounds(nx, ny):
                    neighbors.append(self.get_tile(nx, ny))
        return neighbors

    def iter_tiles(self) -> Iterable[Tile]:
        for row in self.tiles:
            for tile in row:
                yield tile

    def get_city_control_area(self, pos: tuple[int, int]) -> list[Tile]:
        """Return all in-bound tiles controlled by a city center."""
        return self.get_neighbors(
            pos=pos,
            radius=self.config.city_influence_radius,
            include_center=True,
        )

    def iter_city_area_tiles(self, center_x: int, center_y: int) -> Iterable[Tile]:
        for tile in self.get_city_control_area((center_x, center_y)):
            yield tile

    def city_base_yield_at(self, x: int, y: int) -> dict[str, int]:
        total: dict[str, int] = {}
        for tile in self.get_city_control_area((x, y)):
            for resource, amount in tile.base_yield.items():
                total[resource] = total.get(resource, 0) + amount
        return total

    def city_base_yield(self, city: City) -> dict[str, int]:
        return self.city_base_yield_at(city.center_x, city.center_y)

    def estimate_resource_potential(self, pos: tuple[int, int]) -> int:
        """Estimate local resource potential from the true city control area."""
        total = 0
        for tile in self.get_city_control_area(pos):
            total += sum(tile.base_yield.values())
        return total

    def is_valid_city_location(self, x: int, y: int, cities: list[City]) -> bool:
        """Map-layer legality only: bounds, terrain, and city spacing."""
        if not self.in_bounds(x, y):
            return False

        tile = self.get_tile(x, y)
        if tile.tile_type not in self.config.buildable_tile_types:
            return False

        for city in cities:
            dist = manhattan((x, y), (city.center_x, city.center_y))
            if dist < self.config.min_city_distance:
                return False
        return True

    def can_found_city(self, x: int, y: int, cities: list[City]) -> bool:
        """Backward-compatible alias."""
        return self.is_valid_city_location(x, y, cities)

    def get_valid_city_locations(self, cities: list[City]) -> list[tuple[int, int]]:
        """Return all legal coordinates where a new city can be founded."""
        valid: list[tuple[int, int]] = []
        for tile in self.iter_tiles():
            if self.is_valid_city_location(tile.x, tile.y, cities):
                valid.append((tile.x, tile.y))
        return valid

    def candidate_city_sites(
        self, cities: list[City], limit: int | None = None
    ) -> list[tuple[int, int]]:
        """Enumerate legal city sites and sort by local resource potential."""
        candidates: list[tuple[int, int, int]] = []
        for x, y in self.get_valid_city_locations(cities):
            score = self.estimate_resource_potential((x, y))
            candidates.append((score, x, y))

        candidates.sort(reverse=True)
        points = [(x, y) for _, x, y in candidates]
        return points[:limit] if limit is not None else points

    def render_ascii(self, cities: list[City] | None = None) -> str:
        """Render map for command-line debugging."""
        city_lookup = {(c.center_x, c.center_y): c for c in (cities or [])}

        lines: list[str] = []
        for y in range(self.config.height):
            chars: list[str] = []
            for x in range(self.config.width):
                if (x, y) in city_lookup:
                    marker = "H" if city_lookup[(x, y)].city_id == 1 else "C"
                    chars.append(marker)
                else:
                    chars.append(self.get_tile(x, y).symbol)
            lines.append(" ".join(chars))
        return "\n".join(lines)

    def _force_buildable_tiles(self, target_count: int) -> None:
        """Force enough buildable tiles if random generation produced too few."""
        target = min(target_count, self.config.width * self.config.height)
        current = len(self.get_valid_city_locations(cities=[]))
        if current >= target:
            return

        non_buildables = [
            tile
            for tile in self.iter_tiles()
            if tile.tile_type not in self.config.buildable_tile_types
        ]
        self._rng.shuffle(non_buildables)

        for tile in non_buildables:
            if current >= target:
                break
            tile.tile_type = TileType.PLAINS
            tile.base_yield = dict(self.config.tile_base_yields[TileType.PLAINS])
            current += 1
