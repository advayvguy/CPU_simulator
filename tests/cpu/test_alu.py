import random
from itertools import product

import pytest
from memory_helpers import get_number, make_wires, set_number, settle, to_bits

from my_computer.cpu.alu import Alu
from my_computer.cpu.register_file import RegisterFile
from my_computer.memory.clock import Clock
from my_computer.memory.wire import Wire

ADD, SUB, AND, OR, XOR, NOT, SHL, SHR = range(8)
NAMES = ["ADD", "SUB", "AND", "OR", "XOR", "NOT", "SHL", "SHR"]
EDGES = (0, 1, 2, 15, 16, 85, 127, 128, 129, 170, 254, 255)

every_op = pytest.mark.parametrize("op", range(8), ids=NAMES)


def signed(number):
    return number - 256 if number > 127 else number


def expected(a, b, op):
    """The right answer, worked out with ordinary Python numbers."""
    carry = overflow = False
    if op == ADD:
        result = a + b
        carry = result > 255
        overflow = not -128 <= signed(a) + signed(b) <= 127
    elif op == SUB:
        result = a - b
        carry = a >= b                  # 1 means there was no borrow
        overflow = not -128 <= signed(a) - signed(b) <= 127
    elif op == AND:
        result = a & b
    elif op == OR:
        result = a | b
    elif op == XOR:
        result = a ^ b
    elif op == NOT:
        result = ~a
    elif op == SHL:
        result = a << 1
        carry = a > 127
    else:
        result = a >> 1
        carry = a % 2 == 1
    result %= 256
    return (result, int(result == 0), int(result > 127), int(carry),
            int(overflow))


class WiredAlu:
    """An Alu with all its wires."""

    def __init__(self, a=0, b=0, op=0):
        self.a, self.b, self.op = make_wires(8), make_wires(8), make_wires(3)
        self.out = make_wires(8)
        self.flags = make_wires(4)      # zero, sign, carry, overflow
        self.put(a, b, op)
        Alu(self.a, self.b, self.op, self.out, *self.flags)

    def put(self, a, b, op):
        set_number(self.a, a)
        set_number(self.b, b)
        set_number(self.op, op)

    @property
    def answer(self):
        return (get_number(self.out), *(flag.get() for flag in self.flags))

    def work_out(self, a, b, op):
        self.put(a, b, op)
        settle()
        return self.answer


@pytest.fixture
def alu():
    return WiredAlu()


# ---------------- every operation ----------------

@every_op
def test_edge_values(alu, op):
    for a, b in product(EDGES, repeat=2):
        assert alu.work_out(a, b, op) == expected(a, b, op), (a, b)


@every_op
def test_random_values(alu, op):
    rng = random.Random(op)
    for _ in range(1000):
        a, b = rng.randrange(256), rng.randrange(256)
        assert alu.work_out(a, b, op) == expected(a, b, op), (a, b)


@every_op
def test_every_value_of_a(alu, op):
    for a in range(256):
        assert alu.work_out(a, 37, op) == expected(a, 37, op), a


@pytest.mark.parametrize("op", [NOT, SHL, SHR], ids=["NOT", "SHL", "SHR"])
def test_operations_with_one_input_ignore_b(alu, op):
    for a in EDGES:
        answers = {alu.work_out(a, b, op) for b in EDGES}
        assert answers == {expected(a, 0, op)}


# ---------------- examples to read ----------------

@pytest.mark.parametrize("a, b, op, out, zero, sign, carry, overflow", [
    (5, 7, ADD, 12, 0, 0, 0, 0),
    (200, 100, ADD, 44, 0, 0, 1, 0),        # 300 does not fit
    (144, 233, ADD, 121, 0, 0, 1, 1),       # where Fibonacci stops
    (127, 1, ADD, 128, 0, 1, 0, 1),         # signed: 127 + 1 = -128
    (255, 1, ADD, 0, 1, 0, 1, 0),
    (9, 9, SUB, 0, 1, 0, 1, 0),             # equal, so zero is on
    (3, 5, SUB, 254, 0, 1, 0, 0),           # smaller, so carry is off
    (5, 3, SUB, 2, 0, 0, 1, 0),
    (0b11110000, 0b10101010, AND, 0b10100000, 0, 1, 0, 0),
    (0b11110000, 0b10101010, OR, 0b11111010, 0, 1, 0, 0),
    (77, 77, XOR, 0, 1, 0, 0, 0),
    (0, 0, NOT, 255, 0, 1, 0, 0),
    (0b10000001, 0, SHL, 0b00000010, 0, 0, 1, 0),
    (0b10000001, 0, SHR, 0b01000000, 0, 0, 1, 0),
])
def test_examples(alu, a, b, op, out, zero, sign, carry, overflow):
    assert alu.work_out(a, b, op) == (out, zero, sign, carry, overflow)


# ---------------- behaving like a wired part ----------------

@every_op
def test_right_as_soon_as_it_is_built(op):
    alu = WiredAlu(a=200, b=100, op=op)
    assert alu.answer == expected(200, 100, op)
    settle()


@every_op
def test_reacts_when_only_one_group_changes(alu, op):
    alu.work_out(1, 2, ADD)
    set_number(alu.op, op)
    settle()
    assert alu.answer == expected(1, 2, op)
    set_number(alu.a, 200)
    settle()
    assert alu.answer == expected(200, 2, op)
    set_number(alu.b, 100)
    settle()
    assert alu.answer == expected(200, 100, op)


def test_every_change_of_operation(alu):
    for before, after in product(range(8), repeat=2):
        assert alu.work_out(150, 150, before) == expected(150, 150, before)
        set_number(alu.op, after)
        settle()
        assert alu.answer == expected(150, 150, after)


def test_nothing_changes_until_the_circuit_settles(alu):
    alu.work_out(1, 1, ADD)
    set_number(alu.a, 9)
    assert alu.answer == expected(1, 1, ADD)
    settle()
    assert alu.answer == expected(9, 1, ADD)


def test_remembers_nothing(alu):
    first = alu.work_out(5, 7, ADD)
    alu.work_out(255, 255, ADD)
    assert alu.work_out(5, 7, ADD) == first


def test_inputs_are_not_changed(alu):
    alu.work_out(200, 100, SUB)
    assert (get_number(alu.a), get_number(alu.b)) == (200, 100)
    assert tuple(wire.get() for wire in alu.op) == to_bits(SUB, 3)


@every_op
def test_outputs_are_plain_0_or_1(alu, op):
    alu.work_out(200, 100, op)
    for wire in (*alu.out, *alu.flags):
        assert type(wire.get()) is int


# ---------------- connected to the register file ----------------

class Pair:
    """The register file feeding the ALU, whose answer goes back in."""

    def __init__(self):
        self.first, self.second, self.op = (make_wires(2), make_wires(2),
                                            make_wires(3))
        self.data, a, b = make_wires(8), make_wires(8), make_wires(8)
        self.answer, self.flags = make_wires(8), make_wires(4)
        self.load, clk = Wire(), Wire()
        self.clock = Clock([clk])
        self.a = a
        self.registers = RegisterFile(self.first, self.second, self.data,
                                      self.load, clk, a, b)
        Alu(a, b, self.op, self.answer, *self.flags)
        settle()

    def store(self, register, number):
        set_number(self.first, register)
        set_number(self.data, number)
        self.load.set(1)
        self.clock.tick()
        self.clock.tick()
        self.load.set(0)
        settle()

    def calculate(self, op, first, second):
        set_number(self.first, first)
        set_number(self.second, second)
        set_number(self.op, op)
        settle()
        answer = (get_number(self.answer), *(f.get() for f in self.flags))
        self.store(first, answer[0])
        return answer

    def read(self, register):
        set_number(self.first, register)
        settle()
        return get_number(self.a)


@every_op
def test_calculating_on_every_pair_of_registers(op):
    numbers = [200, 100, 7, 255]
    for first, second in product(range(4), repeat=2):
        pair = Pair()
        for register, number in enumerate(numbers):
            pair.store(register, number)
        right = expected(numbers[first], numbers[second], op)
        assert pair.calculate(op, first, second) == right
        after = list(numbers)
        after[first] = right[0]
        assert [pair.read(register) for register in range(4)] == after


def test_adding_1_to_10():
    """A running total in A, with B counting and C holding 1."""
    pair = Pair()
    pair.store(1, 1)
    pair.store(2, 1)
    for _ in range(10):
        pair.calculate(ADD, 0, 1)
        pair.calculate(ADD, 1, 2)
    assert pair.read(0) == 55
