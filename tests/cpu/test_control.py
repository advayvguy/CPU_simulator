import random
from itertools import product

import pytest
from memory_helpers import get_number, make_wires, set_number, settle

from my_computer.cpu.control import Control
from my_computer.memory.clock import Clock
from my_computer.memory.program_counter import ProgramCounter
from my_computer.memory.wire import Wire

NAMES = ["HALT", "SET", "COPY", "LOAD", "STORE", "JUMP", "JZ", "JC",
         "ADD", "SUB", "AND", "OR", "XOR", "NOT", "SHL", "SHR"]
(HALT, SET, COPY, LOAD, STORE, JUMP, JZ, JC,
 ADD, SUB, AND, OR, XOR, NOT, SHL, SHR) = range(16)
CALCULATIONS = range(ADD, SHR + 1)

# What the register's new value comes from.
ALU, NUMBER, SECOND, RAM = range(4)

every_opcode = pytest.mark.parametrize("opcode", range(16), ids=NAMES)
every_flag = pytest.mark.parametrize(
    "zero, carry", list(product((0, 1), repeat=2)))


class WiredControl:
    """The Control with all its wires."""

    def __init__(self):
        self.opcode, self.source = make_wires(4), make_wires(2)
        (self.zero, self.carry, self.register_load, self.flags_load,
         self.ram_load, self.pc_load, self.pc_inc) = make_wires(7)
        Control(self.opcode, self.zero, self.carry, self.register_load,
                self.source, self.flags_load, self.ram_load, self.pc_load,
                self.pc_inc)
        settle()

    def put(self, opcode, zero=0, carry=0):
        set_number(self.opcode, opcode)
        self.zero.set(zero)
        self.carry.set(carry)
        settle()
        return self

    @property
    def signals(self):
        return (self.register_load.get(), self.source[0].get(),
                self.source[1].get(), self.flags_load.get(),
                self.ram_load.get(), self.pc_load.get(), self.pc_inc.get())


@pytest.fixture
def control():
    return WiredControl()


def row(opcode, zero, carry):
    """The control table. The order is register_load, source[0], source[1],
    flags_load, ram_load, pc_load, pc_inc."""
    return {
        HALT:  (0, 0, 0, 0, 0, 0, 0),
        SET:   (1, 0, 1, 0, 0, 0, 1),
        COPY:  (1, 1, 0, 0, 0, 0, 1),
        LOAD:  (1, 1, 1, 0, 0, 0, 1),
        STORE: (0, 0, 0, 0, 1, 0, 1),
        JUMP:  (0, 0, 0, 0, 0, 1, 1),
        JZ:    (0, 0, 0, 0, 0, zero, 1),
        JC:    (0, 0, 0, 0, 0, carry, 1),
    }.get(opcode, (1, 0, 0, 1, 0, 0, 1))        # all 8 calculations


# ---------------- the whole table ----------------

@every_opcode
@every_flag
def test_every_opcode_with_every_flag(control, opcode, zero, carry):
    """All 64 possible inputs."""
    assert control.put(opcode, zero, carry).signals == row(opcode, zero, carry)


def test_every_change_from_any_input_to_any_other(control):
    cases = list(product(range(16), (0, 1), (0, 1)))
    for before, after in product(cases, repeat=2):
        assert control.put(*before).signals == row(*before)
        assert control.put(*after).signals == row(*after)


# ---------------- what each signal means ----------------

@every_opcode
def test_only_instructions_that_change_a_register_store_in_one(control, opcode):
    stores = opcode in (SET, COPY, LOAD, *CALCULATIONS)
    assert control.put(opcode).register_load.get() == int(stores)


@pytest.mark.parametrize("opcode, source", [
    (SET, NUMBER), (COPY, SECOND), (LOAD, RAM),
    *((opcode, ALU) for opcode in CALCULATIONS),
])
def test_where_the_new_value_comes_from(control, opcode, source):
    assert get_number(control.put(opcode).source) == source


@every_opcode
def test_only_calculations_keep_the_flags(control, opcode):
    assert control.put(opcode).flags_load.get() == int(opcode in CALCULATIONS)


@every_opcode
def test_only_store_writes_to_ram(control, opcode):
    assert control.put(opcode).ram_load.get() == int(opcode == STORE)


@every_opcode
@every_flag
def test_nothing_stores_in_two_places(control, opcode, zero, carry):
    """A register and the RAM never change in the same instruction."""
    control.put(opcode, zero, carry)
    assert not (control.register_load.get() and control.ram_load.get())


# ---------------- jumps ----------------

@every_flag
def test_jumps(control, zero, carry):
    assert control.put(JUMP, zero, carry).pc_load.get() == 1
    assert control.put(JZ, zero, carry).pc_load.get() == zero
    assert control.put(JC, zero, carry).pc_load.get() == carry


@every_flag
@pytest.mark.parametrize(
    "opcode", [n for n in range(16) if n not in (JUMP, JZ, JC)],
    ids=[NAMES[n] for n in range(16) if n not in (JUMP, JZ, JC)])
def test_flags_never_make_another_instruction_jump(control, opcode, zero,
                                                   carry):
    assert control.put(opcode, zero, carry).pc_load.get() == 0


def test_a_jump_follows_its_flag_straight_away(control):
    control.put(JZ, zero=0)
    for zero in (1, 0, 1):
        control.zero.set(zero)
        settle()
        assert control.pc_load.get() == zero


@every_flag
def test_halt_turns_everything_off(control, zero, carry):
    assert control.put(HALT, zero, carry).signals == (0,) * 7


def test_starts_as_halt_before_any_opcode_arrives():
    assert WiredControl().signals == (0,) * 7


# ---------------- connected to the program counter ----------------

class ControlledCounter:
    """The control's pc_load and pc_inc drive the program counter."""

    def __init__(self):
        self.control = WiredControl()
        self.number, self.out = make_wires(8), make_wires(8)
        clk = Wire()
        self.clock = Clock([clk])
        ProgramCounter(self.number, self.control.pc_load, self.control.pc_inc,
                       Wire(), clk, self.out)
        settle()

    def run(self, opcode, number=0, zero=0, carry=0):
        """One instruction. Gives the address of the next one."""
        self.control.put(opcode, zero, carry)
        set_number(self.number, number)
        self.clock.tick()
        self.clock.tick()
        return get_number(self.out)


@pytest.mark.parametrize("opcode, zero, carry, jumps", [
    (JUMP, 0, 0, True), (JUMP, 1, 1, True),
    (JZ, 1, 0, True), (JZ, 0, 1, False),
    (JC, 0, 1, True), (JC, 1, 0, False),
])
def test_program_counter_jumps_or_moves_on(opcode, zero, carry, jumps):
    computer = ControlledCounter()
    computer.run(JUMP, 50)
    assert computer.run(opcode, 200, zero, carry) == (200 if jumps else 51)


def test_program_counter_stays_on_halt():
    computer = ControlledCounter()
    computer.run(JUMP, 50)
    for _ in range(5):
        assert computer.run(HALT, 200, zero=1, carry=1) == 50


@pytest.mark.parametrize("seed", range(3))
def test_program_counter_through_random_instructions(seed):
    rng, computer, address = random.Random(seed), ControlledCounter(), 0
    for _ in range(500):
        opcode, number = rng.randrange(16), rng.randrange(256)
        zero, carry = rng.randrange(2), rng.randrange(2)
        if opcode == JUMP or (opcode == JZ and zero) or (
                opcode == JC and carry):
            address = number
        elif opcode != HALT:
            address = (address + 1) % 256
        assert computer.run(opcode, number, zero, carry) == address
