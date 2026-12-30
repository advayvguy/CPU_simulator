import random
from itertools import product
 
import pytest
from memory_helpers import get_number, make_wires, set_number, settle

from my_computer.cpu.register_file import RegisterFile
from my_computer.memory.clock import Clock
from my_computer.memory.wire import Wire

A, B, C, D = range(4)
ALL = (A, B, C, D)
every_register = pytest.mark.parametrize("register", ALL, ids="ABCD")
every_pair = pytest.mark.parametrize("one, two", list(product(ALL, repeat=2)))


class Registers:
    """A RegisterFile with all its wires, and simple ways to use it."""

    def __init__(self, with_clear=True):
        self.first, self.second = make_wires(2), make_wires(2)
        self.data = make_wires(8)
        self.first_out, self.second_out = make_wires(8), make_wires(8)
        self.load, self.clk = Wire(), Wire()
        self.clr_bar = Wire(1) if with_clear else None
        self.clock = Clock([self.clk])
        RegisterFile(self.first, self.second, self.data, self.load, self.clk,
                     self.first_out, self.second_out, self.clr_bar)
        settle()

    def choose(self, first, second):
        set_number(self.first, first)
        set_number(self.second, second)
        settle()

    def cycle(self):
        self.clock.tick()
        self.clock.tick()

    def store(self, register, number):
        set_number(self.first, register)
        set_number(self.data, number)
        self.load.set(1)
        self.cycle()
        self.load.set(0)
        settle()

    def fill(self, *numbers):
        for register, number in enumerate(numbers):
            self.store(register, number)

    @property
    def outputs(self):
        return get_number(self.first_out), get_number(self.second_out)

    def read(self, first, second):
        self.choose(first, second)
        return self.outputs

    def read_all(self):
        """Every register, seen through both outputs."""
        seen = [self.read(register, register) for register in ALL]
        assert all(one == two for one, two in seen), "the outputs disagree"
        return [one for one, _ in seen]


@pytest.fixture
def registers():
    return Registers()


# ---------------- storing ----------------

def test_all_start_at_0(registers):
    assert registers.read_all() == [0, 0, 0, 0]


def test_each_register_is_separate(registers):
    registers.fill(11, 22, 33, 44)
    assert registers.read_all() == [11, 22, 33, 44]


@every_register
def test_storing_in_one_leaves_the_others_alone(registers, register):
    expected = [11, 22, 33, 44]
    registers.fill(*expected)
    for number in (0, 255, 170, 85):
        registers.store(register, number)
        expected[register] = number
        assert registers.read_all() == expected


@every_register
def test_every_number_in_every_register(registers, register):
    for number in range(256):
        registers.store(register, number)
        assert registers.read(register, register) == (number, number)


@every_pair
def test_second_never_decides_where_to_store(registers, one, two):
    """Finds a second set of registers, or a dmux steered by second."""
    registers.fill(11, 22, 33, 44)
    set_number(registers.second, two)
    registers.store(one, 200)
    expected = [11, 22, 33, 44]
    expected[one] = 200
    assert registers.read_all() == expected


def test_nothing_is_stored_when_load_is_0(registers):
    registers.fill(11, 22, 33, 44)
    set_number(registers.data, 255)
    for register in ALL:
        registers.choose(register, register)
        registers.cycle()
    assert registers.read_all() == [11, 22, 33, 44]


# ---------------- reading ----------------

@every_pair
def test_any_two_registers_can_be_read_at_once(registers, one, two):
    numbers = (11, 22, 33, 44)
    registers.fill(*numbers)
    assert registers.read(one, two) == (numbers[one], numbers[two])


@every_pair
def test_each_output_follows_only_its_own_choice(registers, one, two):
    numbers = (11, 22, 33, 44)
    registers.fill(*numbers)
    registers.choose(one, two)
    for other in ALL:
        set_number(registers.second, other)
        settle()
        assert get_number(registers.first_out) == numbers[one]
    set_number(registers.second, two)
    for other in ALL:
        set_number(registers.first, other)
        settle()
        assert get_number(registers.second_out) == numbers[two]


def test_reading_needs_no_clock_and_changes_nothing(registers):
    registers.fill(11, 22, 33, 44)
    before = registers.clock.current_state
    assert registers.read_all() == registers.read_all() == [11, 22, 33, 44]
    assert registers.clock.current_state == before


def test_choice_is_most_significant_bit_first(registers):
    registers.fill(11, 22, 33, 44)
    registers.choose(A, A)
    registers.first[0].set(1)           # 10 is C
    registers.second[1].set(1)          # 01 is B
    settle()
    assert registers.outputs == (33, 22)


# ---------------- timing ----------------

def test_stores_only_on_the_rising_edge(registers):
    registers.store(B, 10)
    registers.choose(B, B)
    set_number(registers.data, 77)
    registers.load.set(1)
    settle()
    assert registers.outputs == (10, 10), "changed before the clock"
    registers.clock.tick()
    assert registers.outputs == (77, 77), "not stored on the rising edge"
    set_number(registers.data, 88)
    settle()
    assert registers.outputs == (77, 77), "changed while the clock was high"
    registers.clock.tick()
    assert registers.outputs == (77, 77), "changed on the falling edge"


def test_only_the_register_chosen_at_the_edge_is_stored(registers):
    set_number(registers.data, 99)
    registers.load.set(1)
    for register in ALL:
        registers.choose(register, A)
    registers.choose(C, A)
    registers.clock.tick()
    for register in ALL:
        registers.choose(register, A)
    registers.load.set(0)
    settle()
    assert registers.read_all() == [0, 0, 99, 0]


# ---------------- clear ----------------

def test_clear_empties_all_four_at_once(registers):
    registers.fill(255, 255, 255, 255)
    registers.clr_bar.set(0)
    settle()
    assert registers.read_all() == [0, 0, 0, 0]
    registers.clr_bar.set(1)
    settle()
    assert registers.read_all() == [0, 0, 0, 0], "values came back"


def test_works_without_a_clear_wire():
    registers = Registers(with_clear=False)
    registers.fill(11, 22, 33, 44)
    assert registers.read_all() == [11, 22, 33, 44]


# ---------------- used the way the CPU will ----------------

@every_pair
def test_add_reads_both_and_stores_in_the_first(registers, one, two):
    """What ADD does: both values are read, then first is replaced."""
    numbers = [11, 22, 33, 44]
    registers.fill(*numbers)
    total = sum(registers.read(one, two))
    set_number(registers.data, total)
    registers.load.set(1)
    registers.cycle()
    registers.load.set(0)
    settle()
    numbers[one] = total
    assert registers.read_all() == numbers


@every_pair
def test_copy(registers, one, two):
    """What COPY does: second_out goes back in as data."""
    numbers = [11, 22, 33, 44]
    registers.fill(*numbers)
    set_number(registers.data, registers.read(one, two)[1])
    registers.load.set(1)
    registers.cycle()
    registers.load.set(0)
    settle()
    numbers[one] = numbers[two]
    assert registers.read_all() == numbers


# ---------------- everything at once ----------------

@pytest.mark.parametrize("seed", range(5))
def test_random_steps_against_a_plain_list(registers, seed):
    rng, expected, one, two = random.Random(seed), [0] * 4, 0, 0
    for step in range(3000):
        action = rng.random()
        if action < 0.01:
            registers.clr_bar.set(0)
            settle()
            registers.clr_bar.set(1)
            settle()
            expected = [0] * 4
        elif action < 0.5:
            one, two = rng.randrange(4), rng.randrange(4)
            registers.load.set(rng.randrange(2))
            set_number(registers.data, rng.randrange(256))
            registers.choose(one, two)
        else:
            registers.clock.tick()
            if registers.clock.current_state == 1 and registers.load.get():
                expected[one] = get_number(registers.data)
        assert registers.outputs == (expected[one], expected[two]), (
            f"step {step}")
