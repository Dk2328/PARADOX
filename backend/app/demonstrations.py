"""Keep changes to city geometry and recorded demonstrations in lockstep."""

from datetime import UTC, datetime
from uuid import uuid4

from .models import Action, ActionType, Building, Scene, changes
from .store import Conflict


def make_action(kind: ActionType, before: Building | None, after: Building | None,
                group_id: str | None = None) -> Action:
    building = after or before
    if building is None or before == after:
        raise Conflict("No building properties changed")
    return Action(
        id=str(uuid4()), buildingId=building.id, type=kind,
        before=before, after=after,
        timestamp=datetime.now(UTC).isoformat(),
        changedProperties=changes(before, after), groupId=group_id,
    )


def replay(scene: Scene, actions: list[Action]) -> dict[str, Building]:
    if any(a.type == "program" for a in actions):
        raise Conflict("Use the program execution endpoint to generate program records")
    buildings = {b.id: b for b in scene.buildings}
    if any(a.type in ("undo", "redo") for a in actions):
        verify_navigation([*scene.demonstrations, *actions])
    for action in actions:
        if buildings.get(action.buildingId) != action.before:
            raise Conflict(f"Previous state doesn't match {action.buildingId}")
        if action.after is None:
            del buildings[action.buildingId]
        else:
            buildings[action.buildingId] = action.after
    return buildings


def verify_navigation(history: list[Action]) -> None:
    """Prevent direct API clients from corrupting the editor's undo stacks."""
    past: list[Action] = []
    future: list[Action] = []
    index = 0
    while index < len(history):
        action = history[index]
        if action.type not in ("undo", "redo"):
            future.clear()
            past.append(action)
            index += 1
            continue
        undo = action.type == "undo"
        source, dest = (past, future) if undo else (future, past)
        if not source:
            raise Conflict("No edit to undo or redo")
        group = source[-1].groupId
        while source:
            original = source.pop()
            expected = (original.after, original.before) if undo else (original.before, original.after)
            if index >= len(history):
                raise Conflict("Undo or redo the entire program together")
            step = history[index]
            if step.type != action.type or step.groupId != group or (step.before, step.after) != expected:
                raise Conflict("Undo or redo must match the latest complete edit")
            dest.append(original)
            index += 1
            if not group or not source or source[-1].groupId != group:
                break


def verify_save(current: Scene, submitted: Scene) -> None:
    if submitted.revision != current.revision:
        raise Conflict("Scene changed elsewhere. Reload before editing again.")
    boundary = len(current.demonstrations)
    if submitted.demonstrations[:boundary] != current.demonstrations:
        raise Conflict("Only reset can discard recorded history")
    expected = replay(current, submitted.demonstrations[boundary:])
    if expected != {b.id: b for b in submitted.buildings}:
        raise Conflict("Buildings must match the recorded changes")


def append_action(scene: Scene, action: Action) -> Scene:
    if any(old.id == action.id for old in scene.demonstrations):
        raise Conflict("This action ID has already been recorded")
    buildings = replay(scene, [action])
    return Scene(
        revision=scene.revision,
        buildings=list(buildings.values()),
        demonstrations=[*scene.demonstrations, action],
    )
