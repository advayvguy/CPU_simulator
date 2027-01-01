import random
from itertools import product

import pytest
from memory_helpers import Recorder, make_wires, set_number, settle

from my_computer.cpu.alu import Alu
from my_computer.cpu.flags import Flags
from my_computer.memory.clock import Clock
from my_computer.memory.wire import Wire

EVERY_MIX = list(product((0, 1), repeat=4))     # zero, sign, carry, overflow
NAMES = ["zero", "sign", "carry", "overflow"]
ADD, SUB, AND, OR, XOR, NOT, SHL, SHR = range(8)


class WiredFlags:
    """A Flags register with all its wires."""

    def __init__(self, with_clear=True):
        self.inputs, self.out = make_wires(4), make_wires(4)
        self.load, clk = Wire(), Wire()
        self.clr_bar = Wire(1) if with_clear else None
        self.clock = Clock([clk])
        Flags(*self.inputs, self.load, clk, self.out, self.clr_bar)
        settle()

    def put(self, flags, load):
        for wire, value in zip(self.inputs, flags):
            wire.set(value)
        self.load.set(load)
        settle()

    def cycle(self):
        self.clock.tick()
        self.clock.tick()

    def store(self, flags):
        self.put(flags, load=1)
        self.cycle()
        self.put(flags, load=0)

    @property
    def stored(self):
        return tuple(wire.get() for wire in self.out)


@pytest.fixture
def flags():
    return WiredFlags()


# ---------------- storing and holding ----------------

def test_all_start_at_0(flags):
    assert flags.stored == (0, 0, 0, 0)


def test_every_change_from_any_mix_to_any_other(flags):
    for before, after in product(EVERY_MIX, repeat=2):
        flags.store(before)
        assert flags.stored == before
        flags.store(after)
        assert flags.stored == after


@pytest.mark.parametrize("position", range(4), ids=NAMES)
def test_each_flag_has_its_own_place(flags, position):
    """The order is zero, sign, carry, overflow."""
    only_one = tuple(int(n == position) for n in range(4))
    flags.store(only_one)
    assert flags.stored == only_one


@pytest.mark.parametrize("kept", EVERY_MIX)
def test_kept_while_load_is_0(flags, kept):
    flags.store(kept)
    for other in EVERY_MIX:
        flags.put(other, load=0)
        flags.cycle()
        assert flags.stored == kept


def test_all_four_are_stored_on_the_same_edge(flags):
    flags.put((1, 1, 1, 1), load=1)
    flags.clock.tick()
    assert flags.stored == (1, 1, 1, 1)


# ---------------- timing ----------------

def test_stores_only_on_the_rising_edge(flags):
    flags.put((1, 0, 1, 0), load=1)
    assert flags.stored == (0, 0, 0, 0), "changed before the clock"
    flags.clock.tick()
    assert flags.stored == (1, 0, 1, 0), "not stored on the rising edge"
    flags.put((0, 1, 0, 1), load=1)
    assert flags.stored == (1, 0, 1, 0), "changed while the clock was high"
    flags.clock.tick()
    assert flags.stored == (1, 0, 1, 0), "changed on the falling edge"


def test_a_load_pulse_between_edges_stores_nothing(flags):
    flags.put((1, 1, 1, 1), load=1)
    flags.put((1, 1, 1, 1), load=0)
    flags.cycle()
    assert flags.stored == (0, 0, 0, 0)


# ---------------- clear ----------------

def test_clear_resets_all_four_at_once(flags):
    flags.store((1, 1, 1, 1))
    flags.clr_bar.set(0)
    settle()
    assert flags.stored == (0, 0, 0, 0)
    flags.clr_bar.set(1)
    settle()
    assert flags.stored == (0, 0, 0, 0), "values came back"


def test_works_without_a_clear_wire():
    flags = WiredFlags(with_clear=False)
    flags.store((1, 0, 0, 1))
    assert flags.stored == (1, 0, 0, 1)


# ---------------- connected to the ALU ----------------

class AluWithFlags:
    """The ALU's four flags go straight into the flags register."""

    def __init__(self):
        self.a, self.b, self.op = make_wires(8), make_wires(8), make_wires(3)
        live, self.out = make_wires(4), make_wires(4)
        self.load, clk = Wire(), Wire()
        self.clock = Clock([clk])
        Alu(self.a, self.b, self.op, make_wires(8), *live)
        Flags(*live, self.load, clk, self.out)
        settle()

    def run(self, a, b, op, load):
        set_number(self.a, a)
        set_number(self.b, b)
        set_number(self.op, op)
        self.load.set(load)
        self.clock.tick()
        self.clock.tick()
        return tuple(wire.get() for wire in self.out)


@pytest.mark.parametrize("a, b, op, expected", [
    (5, 7, ADD, (0, 0, 0, 0)),
    (200, 100, ADD, (0, 0, 1, 0)),          # too big, so carry
    (127, 1, ADD, (0, 1, 0, 1)),            # too big for a signed number
    (128, 128, ADD, (1, 0, 1, 1)),
    (9, 9, SUB, (1, 0, 1, 0)),              # equal, so zero
    (3, 5, SUB, (0, 1, 0, 0)),              # smaller, so no carry
    (129, 0, SHL, (0, 0, 1, 0)),
    (1, 0, SHR, (1, 0, 1, 0)),
])
def test_flags_of_a_calculation_are_kept(a, b, op, expected):
    parts = AluWithFlags()
    assert parts.run(a, b, op, load=1) == expected
    # Later instructions that are not calculations must not change them.
    for other in ((0, 0, ADD), (255, 255, ADD), (1, 2, SUB), (0, 0, NOT)):
        assert parts.run(*other, load=0) == expected


def test_a_countdown_stops_when_zero_is_stored():
    """What a loop with SUB and JZ relies on."""
    parts, counter, rounds = AluWithFlags(), 10, 0
    while True:
        zero, *_ = parts.run(counter, 1, SUB, load=1)
        counter -= 1
        rounds += 1
        if zero:
            break
        assert rounds < 20, "zero was never stored"
    assert (rounds, counter) == (10, 0)


# ---------------- everything at once ----------------

@pytest.mark.parametrize("seed", range(5))
def test_random_steps_and_no_flicker(flags, seed):
    rng, expected = random.Random(seed), (0, 0, 0, 0)
    recorders = [Recorder(wire) for wire in flags.out]
    for step in range(3000):
        before, seen = expected, [len(r.values) for r in recorders]
        action = rng.random()
        if action < 0.02:
            flags.clr_bar.set(0)
            settle()
            flags.clr_bar.set(1)
            settle()
            expected = (0, 0, 0, 0)
        elif action < 0.5:
            flags.put(rng.choice(EVERY_MIX), load=rng.randrange(2))
        else:
            flags.clock.tick()
            if flags.clock.current_state == 1 and flags.load.get() == 1:
                expected = tuple(wire.get() for wire in flags.inputs)
        assert flags.stored == expected, f"step {step}"
        changes = [len(r.values) - n for r, n in zip(recorders, seen)]
        assert changes == [int(a != b) for a, b in zip(before, expected)]
