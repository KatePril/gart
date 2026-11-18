from src.core.input import Action
from src.core.session import GameSession
from src.fall import texts
from tests.fall.test_gates import STEP, into_gate, make_game


def prompted():
    manager, fall = make_game()
    gate = into_gate(fall)
    manager.update(STEP)
    return manager, fall, gate


def test_entering_a_gate_asks_before_launching():
    manager, fall, gate = prompted()
    assert manager.current.name == "fall"
    assert fall.gate_prompt is gate
    prompt = manager.snapshot()["gate_prompt"]
    assert (prompt["title"], prompt["hint"]) == (texts.GATE_TITLE, texts.GATE_HINT)
    assert prompt["power"] == texts.GATE_POWER.format(power=fall.progress.power, tier=0)


def test_the_fall_is_frozen_while_asking():
    manager, fall, _ = prompted()
    depth, time = fall.body.depth, fall.time
    for _ in range(30):
        manager.update(STEP)
    assert (fall.body.depth, fall.time) == (depth, time)


def test_steering_and_mod_are_ignored_while_asking():
    manager, fall, _ = prompted()
    fall.mod.unlocked = True
    manager.handle_input({Action.MOD, Action.LEFT}, -1)
    assert fall.mod.ready
    assert fall.gate_prompt is not None


def test_space_launches_the_strike():
    manager, _, _ = prompted()
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current.name == "strike"


def test_escape_declines_and_the_same_gate_does_not_ask_again():
    manager, fall, gate = prompted()
    manager.handle_input({Action.PAUSE}, 0)
    assert fall.gate_prompt is None
    assert fall.declined_gate is gate
    manager.update(STEP)
    assert manager.current.name == "fall"
    assert fall.gate_prompt is None
    assert manager.snapshot()["gate_prompt"] is None


def test_the_next_gate_asks_again():
    manager, fall, _ = prompted()
    manager.handle_input({Action.PAUSE}, 0)
    fall.gates.ensure(fall.body.depth + 3000)
    second = fall.gates.gates[1]
    fall.body.depth, fall.body.x = second.depth + 1, second.x
    manager.update(STEP)
    assert fall.gate_prompt is second


def test_a_new_run_forgets_the_prompt():
    _, fall, _ = prompted()
    fall._reset()
    assert (fall.gate_prompt, fall.declined_gate) == (None, None)


def test_escape_in_the_prompt_does_not_open_the_pause():
    session = GameSession(seed=1)
    fall = session.scenes.switch("fall", seed=1)
    into_gate(fall)
    session.advance(STEP)
    assert fall.gate_prompt is not None
    session.input.key_down("Escape")
    snapshot = session.advance(STEP)
    assert snapshot["pause"] is None
    assert fall.gate_prompt is None
