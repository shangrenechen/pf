"""
PathPlanner: generates multiple navigation candidates plus simple visualizations.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import heapq
import math
import time
import re


Coordinate = Tuple[int, int]
Move = Tuple[int, int]


@dataclass
class PathCandidate:
    """Lightweight container for a navigation candidate."""

    path_index: int
    moves: List[Move]
    absolute_positions: List[Coordinate]
    skill_calls: List[str]
    cost: Dict[str, float]
    meta: Dict[str, Any] = field(default_factory=dict)
    viz_file: str | None = None

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        return payload


class PathPlanner:
    """
    Multi-path navigation planner.

    - 无网格输入时：回退到简单的曼哈顿组合路线
    - 提供网格时：基于 A* 生成多条候选，并允许不同启发参数
    """

    def __init__(self, default_k: int = 3):
        self.default_k = max(1, default_k)

    def generate_candidates(
        self,
        start: Coordinate,
        goals: Sequence[Coordinate],
        k: int | None = None,
        strategy: str = "axis_combo",
        grid: Optional[Dict[Coordinate, bool]] = None,
    ) -> List[PathCandidate]:
        if not goals:
            return []

        goal_list = list(goals)
        candidate_count = min(self.default_k if k is None else max(1, k), 5)

        if grid:
            grid_candidates = self._generate_grid_candidates(
                start, goal_list, candidate_count, grid
            )
            if grid_candidates:
                return grid_candidates
            # 如果A*失败，继续使用回退策略

        return self._generate_simple_candidates(
            start, goal_list[0], candidate_count, strategy
        )

    # ------------------------------------------------------------------
    # Simple fallback (axis-first/second/alternating)
    # ------------------------------------------------------------------

    def _generate_simple_candidates(
        self,
        start: Coordinate,
        goal: Coordinate,
        candidate_count: int,
        strategy: str,
    ) -> List[PathCandidate]:
        builders = [
            self._build_axis_first,
            self._build_axis_second,
            self._build_alternating,
        ]
        moves_sets: List[List[Move]] = []
        for builder in builders:
            if len(moves_sets) >= candidate_count:
                break
            moves = builder(start, goal)
            if moves:
                moves_sets.append(moves)

        candidates: List[PathCandidate] = []
        for idx, moves in enumerate(moves_sets):
            absolute = self._accumulate_positions(start, moves)
            # 🔧 修复：生成相对移动，而不是绝对坐标
            # ActionProxy.move(x, y) 实际上是 move_relative，需要相对坐标
            skill_calls = []
            current_pos = start
            for (x, y) in absolute:
                dx = x - current_pos[0]
                dy = y - current_pos[1]
                if dx != 0 or dy != 0:
                    skill_calls.append(f"move_relative(dx={dx}, dy={dy})")
                current_pos = (x, y)
            cost = self._estimate_cost(moves, absolute)
            candidates.append(
                PathCandidate(
                    path_index=idx,
                    moves=moves,
                    absolute_positions=absolute,
                    skill_calls=skill_calls,
                    cost=cost,
                    meta={
                        "strategy": strategy,
                        "goal": goal,
                    },
                )
            )

        return candidates

    # ------------------------------------------------------------------
    # Grid-based A* candidates
    # ------------------------------------------------------------------

    def _generate_grid_candidates(
        self,
        start: Coordinate,
        goals: Sequence[Coordinate],
        candidate_count: int,
        grid: Dict[Coordinate, bool],
    ) -> List[PathCandidate]:
        heuristics = [
            (1.0, 0.0),
            (1.2, 0.0),
            (1.0, 0.5),
            (0.8, 0.0),
        ]

        candidates: List[PathCandidate] = []
        seen_paths: set[Tuple[Coordinate, ...]] = set()

        for goal in goals:
            for weight, turn_penalty in heuristics:
                if len(candidates) >= candidate_count:
                    break
                path = self._astar_path(
                    start, goal, grid, heuristic_weight=weight, turn_penalty=turn_penalty
                )
                if not path:
                    continue
                path_key = tuple(path)
                if path_key in seen_paths:
                    continue
                seen_paths.add(path_key)

                moves = self._positions_to_moves(path)
                absolute = path[1:]
                # 🔧 修复：生成相对移动，而不是绝对坐标
                skill_calls = []
                current_pos = start
                for (x, y) in absolute:
                    dx = x - current_pos[0]
                    dy = y - current_pos[1]
                    if dx != 0 or dy != 0:
                        skill_calls.append(f"move_relative(dx={dx}, dy={dy})")
                    current_pos = (x, y)
                cost = self._estimate_cost(moves, absolute)
                cost["strategy"] = "grid_astar"
                cost["heuristic_weight"] = weight
                cost["turn_penalty"] = turn_penalty

                candidates.append(
                    PathCandidate(
                        path_index=len(candidates),
                        moves=moves,
                        absolute_positions=absolute,
                        skill_calls=skill_calls,
                        cost=cost,
                        meta={
                            "strategy": "grid_astar",
                            "goal": goal,
                            "heuristic_weight": weight,
                            "turn_penalty": turn_penalty,
                        },
                    )
                )
            if len(candidates) >= candidate_count:
                break

        return candidates

    def _astar_path(
        self,
        start: Coordinate,
        goal: Coordinate,
        passable_map: Dict[Coordinate, bool],
        heuristic_weight: float = 1.0,
        turn_penalty: float = 0.0,
        max_nodes: int = 4000,
    ) -> Optional[List[Coordinate]]:
        if start == goal:
            return [start]

        bounds = self._compute_bounds(passable_map, expand=5)

        open_heap: List[Tuple[float, float, Coordinate, Optional[Move]]] = []
        heapq.heappush(open_heap, (0.0, 0.0, start, None))
        came_from: Dict[Coordinate, Coordinate] = {}
        last_move: Dict[Coordinate, Move] = {}
        g_score: Dict[Coordinate, float] = {start: 0.0}

        explored = 0

        while open_heap and explored < max_nodes:
            f_score, current_g, current, prev_move = heapq.heappop(open_heap)
            explored += 1

            if current == goal:
                return self._reconstruct_path(came_from, current)

            for move in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                neighbor = (current[0] + move[0], current[1] + move[1])

                if not self._within_bounds(neighbor, bounds):
                    continue

                if neighbor in passable_map:
                    if not passable_map[neighbor]:
                        continue
                # 未知网格，默认可通行（避免被小范围限制）

                tentative_g = current_g + 1.0
                if prev_move and move != prev_move:
                    tentative_g += turn_penalty

                if tentative_g >= g_score.get(neighbor, math.inf):
                    continue

                came_from[neighbor] = current
                last_move[neighbor] = move
                g_score[neighbor] = tentative_g
                heuristic = heuristic_weight * self._manhattan(neighbor, goal)
                heapq.heappush(
                    open_heap, (tentative_g + heuristic, tentative_g, neighbor, move)
                )

        return None

    def _reconstruct_path(
        self, came_from: Dict[Coordinate, Coordinate], current: Coordinate
    ) -> List[Coordinate]:
        path = [current]
        while current in came_from:
            current = came_from[current]
            path.append(current)
        path.reverse()
        return path

    def _positions_to_moves(self, positions: Sequence[Coordinate]) -> List[Move]:
        moves: List[Move] = []
        for prev, curr in zip(positions[:-1], positions[1:]):
            moves.append((curr[0] - prev[0], curr[1] - prev[1]))
        return moves

    def _compute_bounds(
        self, passable_map: Dict[Coordinate, bool], expand: int = 3
    ) -> Tuple[int, int, int, int]:
        if not passable_map:
            return (-9999, 9999, -9999, 9999)

        xs = [coord[0] for coord in passable_map.keys()]
        ys = [coord[1] for coord in passable_map.keys()]
        min_x = min(xs) - expand
        max_x = max(xs) + expand
        min_y = min(ys) - expand
        max_y = max(ys) + expand
        return (min_x, max_x, min_y, max_y)

    def _within_bounds(self, coord: Coordinate, bounds: Tuple[int, int, int, int]) -> bool:
        min_x, max_x, min_y, max_y = bounds
        return min_x <= coord[0] <= max_x and min_y <= coord[1] <= max_y

    def _manhattan(self, a: Coordinate, b: Coordinate) -> float:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def _build_axis_first(self, start: Coordinate, goal: Coordinate) -> List[Move]:
        return self._build_path(start, goal, primary="x")

    def _build_axis_second(self, start: Coordinate, goal: Coordinate) -> List[Move]:
        return self._build_path(start, goal, primary="y")

    def _build_alternating(self, start: Coordinate, goal: Coordinate) -> List[Move]:
        moves: List[Move] = []
        x, y = start
        gx, gy = goal
        while x != gx or y != gy:
            if x != gx:
                step = 1 if gx > x else -1
                moves.append((step, 0))
                x += step
            if y != gy:
                step = 1 if gy > y else -1
                moves.append((0, step))
                y += step
        return moves

    def _build_path(self, start: Coordinate, goal: Coordinate, primary: str) -> List[Move]:
        dx = goal[0] - start[0]
        dy = goal[1] - start[1]
        moves: List[Move] = []

        def axis_steps(delta: int, axis: str) -> Iterable[Move]:
            if delta == 0:
                return []
            step = 1 if delta > 0 else -1
            count = abs(delta)
            move = (step, 0) if axis == "x" else (0, step)
            return [move] * count

        first_axis = primary
        second_axis = "y" if primary == "x" else "x"

        for mv in axis_steps(dx if first_axis == "x" else dy, first_axis):
            moves.append(mv)
        for mv in axis_steps(dx if second_axis == "x" else dy, second_axis):
            moves.append(mv)

        return moves

    def _accumulate_positions(self, start: Coordinate, moves: Sequence[Move]) -> List[Coordinate]:
        positions: List[Coordinate] = []
        x, y = start
        for dx, dy in moves:
            x += dx
            y += dy
            positions.append((x, y))
        return positions

    def _estimate_cost(self, moves: Sequence[Move], positions: Sequence[Coordinate]) -> Dict[str, float]:
        turns = 0
        prev_move: Move | None = None
        for move in moves:
            if prev_move and move != prev_move:
                turns += 1
            prev_move = move
        return {
            "steps": float(len(moves)),
            "turns": float(turns),
        }


class PathVisualizer:
    """Path visualizer supporting both ASCII and PNG output."""

    def __init__(self, output_dir: Path | str = "path_visualizations", prefer_png: bool = True):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.prefer_png = prefer_png

    def render_ascii(
        self,
        start: Coordinate,
        goal: Coordinate,
        candidates: Sequence[PathCandidate],
        task_tag: str | None = None,
    ) -> List[str]:
        """Render paths as ASCII text files."""
        files: List[str] = []
        for candidate in candidates:
            filename = self._render_single_ascii(start, goal, candidate, task_tag)
            candidate.viz_file = filename
            files.append(filename)
        return files

    def render_png(
        self,
        start: Coordinate,
        goal: Coordinate,
        candidates: Sequence[PathCandidate],
        task_tag: str | None = None,
        grid: Optional[Dict[Coordinate, bool]] = None,
    ) -> List[str]:
        """Render paths as PNG images using matplotlib."""
        try:
            import matplotlib.pyplot as plt
            import matplotlib.patches as mpatches
            import numpy as np
        except ImportError:
            # Fallback to ASCII if matplotlib not available
            return self.render_ascii(start, goal, candidates, task_tag)

        files: List[str] = []
        for candidate in candidates:
            filename = self._render_single_png(start, goal, candidate, task_tag, grid)
            candidate.viz_file = filename
            files.append(filename)
        return files

    def render(
        self,
        start: Coordinate,
        goal: Coordinate,
        candidates: Sequence[PathCandidate],
        task_tag: str | None = None,
        grid: Optional[Dict[Coordinate, bool]] = None,
    ) -> List[str]:
        """Render paths (PNG if available, otherwise ASCII)."""
        if self.prefer_png:
            try:
                return self.render_png(start, goal, candidates, task_tag, grid)
            except Exception as e:
                # Fallback to ASCII on error
                import warnings
                warnings.warn(f"PNG rendering failed: {e}, falling back to ASCII")
                return self.render_ascii(start, goal, candidates, task_tag)
        else:
            return self.render_ascii(start, goal, candidates, task_tag)

    def _render_single_ascii(
        self,
        start: Coordinate,
        goal: Coordinate,
        candidate: PathCandidate,
        task_tag: str | None,
    ) -> str:
        """Render a single path as ASCII text."""
        coords = [start, goal] + candidate.absolute_positions
        min_x = min(pt[0] for pt in coords) - 1
        max_x = max(pt[0] for pt in coords) + 1
        min_y = min(pt[1] for pt in coords) - 1
        max_y = max(pt[1] for pt in coords) + 1

        width = max_x - min_x + 1
        height = max_y - min_y + 1

        grid = [["." for _ in range(width)] for _ in range(height)]

        def to_grid(coord: Coordinate) -> Tuple[int, int]:
            gx = coord[0] - min_x
            gy = coord[1] - min_y
            row = height - gy - 1
            col = gx
            return row, col

        s_row, s_col = to_grid(start)
        g_row, g_col = to_grid(goal)
        grid[s_row][s_col] = "S"
        grid[g_row][g_col] = "G"

        for idx, pos in enumerate(candidate.absolute_positions, 1):
            row, col = to_grid(pos)
            grid[row][col] = str(min(idx % 10, 9))

        lines = ["".join(row) for row in grid]
        header = f"# Path {candidate.path_index} steps={candidate.cost.get('steps', len(candidate.moves))}"
        content = "\n".join([header] + lines)

        timestamp = int(time.time() * 1000)
        tag = task_tag or "path"
        # 清洗 tag，避免 Windows 文件名非法字符 (< > : " \ / | ? * 等)
        safe_tag = re.sub(r"[^0-9A-Za-z_\-]+", "_", tag)
        file_path = self.output_dir / f"{safe_tag}_path_{candidate.path_index}_{timestamp}.txt"
        file_path.write_text(content, encoding="utf-8")
        return str(file_path)

    def _render_single_png(
        self,
        start: Coordinate,
        goal: Coordinate,
        candidate: PathCandidate,
        task_tag: str | None,
        grid: Optional[Dict[Coordinate, bool]] = None,
    ) -> str:
        """Render a single path as PNG image."""
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        import numpy as np

        # Calculate bounds
        coords = [start, goal] + candidate.absolute_positions
        if grid:
            grid_coords = list(grid.keys())
            all_coords = coords + grid_coords
        else:
            all_coords = coords

        min_x = min(pt[0] for pt in all_coords) - 2
        max_x = max(pt[0] for pt in all_coords) + 2
        min_y = min(pt[1] for pt in all_coords) - 2
        max_y = max(pt[1] for pt in all_coords) + 2

        width = max_x - min_x + 1
        height = max_y - min_y + 1

        # Create figure
        fig, ax = plt.subplots(figsize=(max(8, width * 0.3), max(8, height * 0.3)))
        ax.set_aspect('equal')
        ax.set_xlim(min_x - 0.5, max_x + 0.5)
        ax.set_ylim(min_y - 0.5, max_y + 0.5)
        ax.invert_yaxis()  # Match game coordinate system (y increases downward)
        ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)
        ax.set_title(f"Path {candidate.path_index} (steps={int(candidate.cost.get('steps', len(candidate.moves)))}, "
                    f"turns={int(candidate.cost.get('turns', 0))})", fontsize=12, fontweight='bold')

        # Draw grid obstacles if available
        if grid:
            for coord, passable in grid.items():
                if not passable:
                    rect = mpatches.Rectangle(
                        (coord[0] - 0.5, coord[1] - 0.5), 1, 1,
                        facecolor='gray', edgecolor='black', alpha=0.5, linewidth=0.5
                    )
                    ax.add_patch(rect)
                else:
                    # Draw passable cells lightly
                    rect = mpatches.Rectangle(
                        (coord[0] - 0.5, coord[1] - 0.5), 1, 1,
                        facecolor='lightgray', edgecolor='lightgray', alpha=0.2, linewidth=0.3
                    )
                    ax.add_patch(rect)

        # Draw path
        path_coords = [start] + candidate.absolute_positions
        path_x = [p[0] for p in path_coords]
        path_y = [p[1] for p in path_coords]
        
        # Draw path line
        ax.plot(path_x, path_y, 'b-', linewidth=2, alpha=0.6, label='Path')
        
        # Draw path points
        for i, (x, y) in enumerate(path_coords):
            if i == 0:
                # Start point
                circle = plt.Circle((x, y), 0.3, color='green', zorder=5)
                ax.add_patch(circle)
                ax.text(x, y, 'S', ha='center', va='center', fontsize=10, fontweight='bold', color='white')
            elif i == len(path_coords) - 1:
                # Goal point
                circle = plt.Circle((x, y), 0.3, color='red', zorder=5)
                ax.add_patch(circle)
                ax.text(x, y, 'G', ha='center', va='center', fontsize=10, fontweight='bold', color='white')
            else:
                # Intermediate points
                circle = plt.Circle((x, y), 0.2, color='blue', alpha=0.7, zorder=4)
                ax.add_patch(circle)
                ax.text(x, y, str(i), ha='center', va='center', fontsize=8, color='white', fontweight='bold')

        # Draw arrows for direction
        for i in range(len(path_coords) - 1):
            x1, y1 = path_coords[i]
            x2, y2 = path_coords[i + 1]
            dx = x2 - x1
            dy = y2 - y1
            # Draw arrow in the middle of the segment
            mid_x = (x1 + x2) / 2
            mid_y = (y1 + y2) / 2
            ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                       arrowprops=dict(arrowstyle='->', color='blue', lw=1.5, alpha=0.8))

        ax.legend(loc='upper right')
        ax.set_xlabel('X', fontsize=10)
        ax.set_ylabel('Y', fontsize=10)

        # Save PNG
        timestamp = int(time.time() * 1000)
        tag = task_tag or "path"
        # 与 ASCII 一致：清洗 tag，避免 Windows 非法字符
        safe_tag = re.sub(r"[^0-9A-Za-z_\-]+", "_", tag)
        file_path = self.output_dir / f"{safe_tag}_path_{candidate.path_index}_{timestamp}.png"
        plt.tight_layout()
        plt.savefig(file_path, dpi=150, bbox_inches='tight')
        plt.close()

        return str(file_path)

