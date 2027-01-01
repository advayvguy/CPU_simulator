"""Tests for the whole CPU.

The ROM and RAM are plain Python lists here, so these tests are quick and
only the CPU can be at fault.
"""

import random
from itertools import product

import pytest
from memory_helpers import get_number, make_wires, set_number, settle

from my_computer.cpu.cpu import Cpu
from my_computer.memory.clock import Clock

(HALT, SET, COPY, LOAD, STORE, JUMP, JZ, JC,
 ADD, SUB, AND, OR, XOR, NOT, SHL, SHR) = range(16)
NAMES = ["HALT", "SET", "COPY", "LOAD", "STORE", "JUMP", "JZ", "JC",
         "ADD", "SUB", "AND", "OR", "XOR", "NOT", "SHL", "SHR"]
CALCULATIONS = range(ADD, SHR + 1)
A, B, C, D = range(4)

every_pair = pytest.mark.parametrize("one, two",
                                     list(product(range(4), repeat=2)))


def encode(opcode, first=0, second=0, number=0):
    """The 16 bits of an instruction, as a number.

    LOAD and STORE both have the register first and the address second, so
    STORE [B], A is encode(STORE, A, B).
    """
    return opcode << 12 | first << 10 | second << 8 | number


def calculate(opcode, a, b):
    """Result, zero and carry, worked out with ordinary Python numbers."""
    result, carry = {
        ADD: (a + b, a + b > 255), SUB: (a - b, a >= b),
        AND: (a & b, False), OR: (a | b, False), XOR: (a ^ b, False),
        NOT: (~a, False), SHL: (a << 1, a > 127), SHR: (a >> 1, a % 2 == 1),
    }[opcode]
    result %= 256
    return result, int(result == 0), int(carry)


class TestBench:
    """A Cpu with all its wires, a list for RAM, and ways to look inside."""

    __test__ = False                    # not a test class itself

    def __init__(self):
        self.instruction, self.ram_out = make_wires(16), make_wires(8)
        self.rom_address, self.ram_address, self.ram_data = (
            make_wires(8), make_wires(8), make_wires(8))
        self.clk, self.reset, self.ram_load = make_wires(3)
        self.clock = Clock([self.clk])
        self.cpu = Cpu(self.instruction, self.ram_out, self.clk, self.reset,
                       self.rom_address, self.ram_address, self.ram_data,
                       self.ram_load)
        self.ram = [0] * 256
        settle()

    def show(self, *instruction):
        """Put an instruction and the RAM's answer on the wires."""
        set_number(self.instruction, encode(*instruction))
        settle()
        set_number(self.ram_out, self.ram[get_number(self.ram_address)])
        settle()

    def do(self, *instruction):
        """Carry out one instruction: one full clock cycle."""
        self.show(*instruction)
        load, address, data = (self.ram_load.get(),
                               get_number(self.ram_address),
                               get_number(self.ram_data))
        self.clock.tick()
        if load:
            self.ram[address] = data
        self.clock.tick()

    def fill(self, *numbers):
        for register, number in enumerate(numbers):
            self.do(SET, register, 0, number)

    @property
    def pc(self):
        return get_number(self.rom_address)

    @property
    def registers(self):
        values = []
        for register in range(4):
            set_number(self.instruction, encode(HALT, register))
            settle()
            values.append(get_number(self.ram_data))
        return values

    @property
    def flags(self):
        zero, _, carry, _ = self.cpu.stored_flags
        return zero.get(), carry.get()

    def run(self, program, most_cycles=2000):
        """Follow the PC through a program until it reaches HALT."""
        for cycle in range(most_cycles):
            instruction = program[self.pc]
            if instruction[0] == HALT:
                self.do(*instruction)
                return cycle
            self.do(*instruction)
        raise AssertionError("the program never reached HALT")


@pytest.fixture
def cpu():
    return TestBench()


# ---------------- starting and stopping ----------------

def test_starts_with_everything_at_0(cpu):
    assert (cpu.pc, cpu.registers, cpu.flags) == (0, [0] * 4, (0, 0))


def test_halt_changes_nothing(cpu):
    cpu.fill(200, 100, 7, 40)
    cpu.do(ADD, A, B)
    before = cpu.pc, cpu.registers, cpu.flags
    for _ in range(5):
        cpu.do(HALT, C, D, 99)
        assert (cpu.pc, cpu.registers, cpu.flags) == before
    assert cpu.ram == [0] * 256


def test_reset_clears_the_pc_registers_and_flags(cpu):
    cpu.fill(200, 100, 7, 40)
    cpu.do(ADD, A, B)
    assert cpu.flags == (0, 1)
    cpu.reset.set(1)
    settle()
    assert (cpu.pc, cpu.registers, cpu.flags) == (0, [0] * 4, (0, 0))
    cpu.reset.set(0)
    settle()
    cpu.do(SET, B, 0, 9)
    assert (cpu.pc, cpu.registers) == (1, [0, 9, 0, 0])


# ---------------- moving values ----------------

@pytest.mark.parametrize("register", range(4), ids="ABCD")
def test_set_every_number(cpu, register):
    for number in range(256):
        cpu.do(SET, register, 0, number)
        expected = [0] * 4
        expected[register] = number
        assert cpu.registers == expected
        assert cpu.pc == (number + 1) % 256


@every_pair
def test_copy(cpu, one, two):
    cpu.fill(11, 22, 33, 44)
    cpu.do(COPY, one, two, 99)
    expected = [11, 22, 33, 44]
    expected[one] = expected[two]
    assert cpu.registers == expected


@every_pair
def test_store_puts_the_first_register_at_the_address_in_the_second(
        cpu, one, two):
    numbers = [11, 22, 33, 44]
    cpu.fill(*numbers)
    cpu.do(STORE, one, two, 99)
    expected = [0] * 256
    expected[numbers[two]] = numbers[one]
    assert cpu.ram == expected
    assert cpu.registers == numbers


@every_pair
def test_load_reads_from_the_address_in_the_second(cpu, one, two):
    numbers = [11, 22, 33, 44]
    cpu.ram = [255 - address for address in range(256)]
    cpu.fill(*numbers)
    cpu.do(LOAD, one, two, 99)
    expected = list(numbers)
    expected[one] = 255 - numbers[two]
    assert cpu.registers == expected
    assert cpu.ram == [255 - address for address in range(256)]


def test_store_then_load_at_every_address(cpu):
    for address in range(256):
        cpu.do(SET, A, 0, 255 - address)
        cpu.do(SET, D, 0, address)
        cpu.do(STORE, A, D)
        cpu.do(LOAD, B, D)
        assert cpu.registers[B] == 255 - address
    assert cpu.ram == [255 - address for address in range(256)]


# ---------------- calculating ----------------

@pytest.mark.parametrize("opcode", CALCULATIONS, ids=NAMES[ADD:])
def test_calculations_on_every_pair_of_registers(cpu, opcode):
    numbers = [200, 100, 1, 255]
    for one, two in product(range(4), repeat=2):
        cpu.fill(*numbers)
        cpu.do(opcode, one, two, 99)
        result, zero, carry = calculate(opcode, numbers[one], numbers[two])
        expected = list(numbers)
        expected[one] = result
        assert cpu.registers == expected
        assert cpu.flags == (zero, carry)


@pytest.mark.parametrize("a, b, zero, carry", [
    (5, 7, 0, 0), (200, 100, 0, 1), (128, 128, 1, 1), (0, 0, 1, 0)])
def test_only_calculations_change_the_flags(cpu, a, b, zero, carry):
    cpu.fill(a, b)
    cpu.do(ADD, A, B)
    for opcode in range(ADD):
        cpu.do(opcode, C, D, 5)
        assert cpu.flags == (zero, carry), NAMES[opcode]


# ---------------- jumping ----------------

def test_jump_to_every_address(cpu):
    for address in range(255, -1, -1):
        cpu.do(JUMP, 0, 0, address)
        assert cpu.pc == address


@pytest.mark.parametrize("a, b, zero, carry", [
    (5, 7, 0, 0), (200, 100, 0, 1), (128, 128, 1, 1), (0, 0, 1, 0)])
def test_jz_and_jc_follow_the_last_calculation(cpu, a, b, zero, carry):
    for opcode, jumps in ((JZ, zero), (JC, carry)):
        cpu.do(JUMP, 0, 0, 0)
        cpu.fill(a, b)
        cpu.do(ADD, A, B)
        cpu.do(COPY, C, D)              # must not disturb the flags
        assert cpu.pc == 4
        cpu.do(opcode, 0, 0, 77)
        assert cpu.pc == (77 if jumps else 5)


def test_pc_moves_on_by_one_for_everything_else(cpu):
    for opcode in (SET, COPY, LOAD, STORE, *CALCULATIONS):
        before = cpu.pc
        cpu.do(opcode, A, B, 99)
        assert cpu.pc == before + 1, NAMES[opcode]


# ---------------- timing ----------------

def test_everything_is_stored_on_the_rising_edge(cpu):
    cpu.fill(200, 100)
    cpu.show(ADD, A, B)
    assert cpu.pc == 2 and cpu.flags == (0, 0)
    cpu.clock.tick()
    assert cpu.pc == 3 and cpu.flags == (0, 1)
    assert cpu.registers[A] == 44
    cpu.clock.tick()
    assert cpu.pc == 3 and cpu.registers[A] == 44


def test_ram_load_is_on_only_during_store(cpu):
    for opcode in range(16):
        cpu.show(opcode, A, B, 99)
        assert cpu.ram_load.get() == int(opcode == STORE), NAMES[opcode]


# ---------------- small programs ----------------

def test_program_add_5_and_7(cpu):
    cpu.run([
        (SET, A, 0, 5),
        (SET, B, 0, 7),
        (ADD, A, B),
        (SET, C, 0, 40),
        (STORE, A, C),
        (HALT,),
    ])
    assert cpu.ram[40] == 12
    assert cpu.pc == 5


@pytest.mark.parametrize("n", [1, 2, 10, 22])
def test_program_add_1_to_n(cpu, n):
    cpu.run([
        (SET, A, 0, 0),
        (SET, B, 0, n),
        (SET, C, 0, 1),
        (ADD, A, B),                    # 3: the loop
        (SUB, B, C),
        (JZ, 0, 0, 7),
        (JUMP, 0, 0, 3),
        (HALT,),
    ])
    assert cpu.registers[A] == n * (n + 1) // 2


@pytest.mark.parametrize("a, b", [(3, 5), (5, 3), (9, 9), (0, 255)])
def test_program_larger_of_two(cpu, a, b):
    cpu.run([
        (SET, A, 0, a),
        (SET, B, 0, b),
        (COPY, C, A),
        (SUB, C, B),                    # carry is on when A >= B
        (JC, 0, 0, 6),
        (COPY, A, B),
        (HALT,),
    ])
    assert cpu.registers[A] == max(a, b)


def test_program_copies_a_list(cpu):
    """Copies RAM 100 to 109 into 200 to 209, using all four registers."""
    cpu.ram[100:110] = numbers = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
    cpu.run([
        (SET, D, 0, 100),
        (LOAD, A, D),                   # 1: the loop
        (SET, B, 0, 100),
        (ADD, D, B),
        (STORE, A, D),
        (SET, B, 0, 99),
        (SUB, D, B),
        (COPY, C, D),
        (SET, B, 0, 110),
        (SUB, C, B),
        (JZ, 0, 0, 12),
        (JUMP, 0, 0, 1),
        (HALT,),
    ])
    assert cpu.ram[200:210] == numbers


# ---------------- everything at once ----------------

@pytest.mark.parametrize("seed", range(4))
def test_random_instructions_against_a_simple_model(cpu, seed):
    rng = random.Random(seed)
    registers, ram, pc, zero, carry = [0] * 4, [0] * 256, 0, 0, 0
    for step in range(1500):
        opcode, one, two, number = (rng.randrange(16), rng.randrange(4),
                                    rng.randrange(4), rng.randrange(256))
        a, b, pc_before = registers[one], registers[two], pc
        pc = (pc + 1) % 256
        if opcode == HALT:
            pc = pc_before
        elif opcode == SET:
            registers[one] = number
        elif opcode == COPY:
            registers[one] = b
        elif opcode == LOAD:
            registers[one] = ram[b]
        elif opcode == STORE:
            ram[b] = a
        elif opcode in CALCULATIONS:
            registers[one], zero, carry = calculate(opcode, a, b)
        elif opcode == JUMP or (zero if opcode == JZ else carry):
            pc = number
        cpu.do(opcode, one, two, number)
        assert (cpu.pc, cpu.registers, cpu.flags) == (
            pc, registers, (zero, carry)), f"step {step}, {NAMES[opcode]}"
    assert cpu.ram == ram
