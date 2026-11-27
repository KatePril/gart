from src.core.input import Action, InputState


def test_axis_with_wasd_and_arrows():
    state = InputState()
    assert state.axis == 0
    state.key_down("KeyA")
    assert state.axis == -1
    state.key_up("KeyA")
    state.key_down("ArrowRight")
    assert state.axis == 1


def test_opposite_keys_cancel():
    state = InputState()
    state.key_down("KeyA")
    state.key_down("KeyD")
    assert state.axis == 0


def test_two_keys_same_action_release_one():
    state = InputState()
    state.key_down("KeyA")
    state.key_down("ArrowLeft")
    state.key_up("KeyA")
    assert state.is_held(Action.LEFT)


def test_pressed_is_consumed_once():
    state = InputState()
    state.key_down("Space")
    assert state.consume_pressed() == {Action.CONFIRM}
    assert state.consume_pressed() == set()


def test_auto_repeat_does_not_repress():
    state = InputState()
    state.key_down("KeyE")
    state.consume_pressed()
    state.key_down("KeyE")
    assert state.consume_pressed() == set()


def test_unknown_key_ignored():
    state = InputState()
    state.key_down("KeyQ")
    assert state.consume_pressed() == set()
    assert state.axis == 0


def test_release_all():
    state = InputState()
    state.key_down("KeyD")
    state.release_all()
    assert state.axis == 0


def test_vertical_keys_are_pressed_but_do_not_move_the_axis():
    state = InputState()
    for code in ("KeyW", "ArrowUp", "KeyS", "ArrowDown"):
        state.key_down(code)
    assert state.consume_pressed() == {Action.UP, Action.DOWN}
    assert state.axis == 0
