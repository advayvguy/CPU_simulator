"""Tests for the whole computer: clock, ROM, RAM and CPU joined together.

Everything here is the real circuit. Programs are started with run() and have
to stop by themselves at HALT.
"""

import random

import pytest
from memory_helpers import get_number, set_number, settle, to_bits

from my_computer.computer import Computer
from my_computer.memory.event_queue import event_queue

(HALT, SET, COPY, LOAD, STORE, JUMP, JZ, JC,
 ADD, SUB, AND, OR, XOR, NOT, SHL, SHR) = range(16)
NAMES = ["HALT", "SET", "COPY", "LOAD", "STORE", "JUMP", "JZ", "JC",
         "ADD", "SUB", "AND", "OR", "XOR", "NOT", "SHL", "SHR"]
A, B, C, D = range(4)

FAST = 1_000_000                        # a frequency that never has to wait


def encode(opcode, first=0, second=0, number=0):
    """One instruction as 16 bits. STORE [B], A is encode(STORE, A, B)."""
    return to_bits(opcode << 12 | first << 10 | second << 8 | number, 16)


def build(*instructions):
    return Computer(tuple(encode(*line) for line in instructions), FAST)


def run(computer, most_cycles=400):
    """run(), but fail instead of hanging if it never stops. Returns ticks."""
    real_tick, ticks = type(computer.clock).tick, 0

    def counted_tick():
        nonlocal ticks
        ticks += 1
        if ticks > 2 * most_cycles:
            pytest.fail(f"still running after {most_cycles} cycles")
        real_tick(computer.clock)

    computer.clock.tick = counted_tick
    try:
        computer.run()
    finally:
        del computer.clock.tick
    return ticks


def cycle(computer):
    computer.clock.tick()
    computer.clock.tick()


def press_reset(computer):
    computer.reset.set(1)
    settle()
    computer.reset.set(0)
    settle()


def pc(computer):
    return get_number(computer.rom_address)


def ram(computer, address):
    """Look at one byte of RAM, then put the address wires back."""
    before = get_number(computer.ram_address)
    set_number(computer.ram_address, address)
    settle()
    value = get_number(computer.ram_out)
    set_number(computer.ram_address, before)
    settle()
    return value


def stores(computer, most_cycles=400):
    """Run to HALT one cycle at a time and list every (address, value)."""
    seen = []
    for _ in range(most_cycles):
        if computer.cpu.pc_inc.get() == 0:
            return seen
        if computer.ram_load.get():
            seen.append((get_number(computer.ram_address),
                         get_number(computer.ram_data)))
        cycle(computer)
    pytest.fail(f"still running after {most_cycles} cycles")


ADD_5_AND_7 = (
    (SET, A, 0, 5),
    (SET, B, 0, 7),
    (ADD, A, B),
    (SET, C, 0, 40),
    (STORE, A, C),
    (HALT,),
)

FIBONACCI = (
    (SET, A, 0, 0),
    (SET, B, 0, 1),
    (SET, C, 0, 255),
    (STORE, A, C),                      # 3: show A
    (COPY, D, A),
    (ADD, D, B),
    (COPY, A, B),
    (COPY, B, D),
    (JC, 0, 0, 10),
    (JUMP, 0, 0, 3),
    (STORE, A, C),                      # 10: show the last one
    (HALT,),
)


# ---------------------------------------------------------------- building

def test_every_group_has_the_right_number_of_wires():
    computer = build((HALT,))
    assert len(computer.instruction) == 16
    for group in (computer.rom_address, computer.ram_address,
                  computer.ram_data, computer.ram_out):
        assert len(group) == 8


def test_no_wire_is_shared_between_groups():
    computer = build((HALT,))
    wires = [computer.clk, computer.reset, computer.reset_bar,
             computer.ram_load, *computer.instruction, *computer.rom_address,
             *computer.ram_address, *computer.ram_data, *computer.ram_out]
    assert len({id(wire) for wire in wires}) == 4 + 16 + 4 * 8


def test_nothing_is_left_waiting_after_building():
    build(*ADD_5_AND_7)
    assert len(event_queue.waiting) == 0


def test_it_is_ready_before_the_first_tick():
    computer = build(*ADD_5_AND_7)
    assert pc(computer) == 0
    assert tuple(w.get() for w in computer.instruction) == encode(SET, A, 0, 5)
    assert computer.cpu.pc_inc.get() == 1
    assert computer.ram_load.get() == 0


def test_reset_is_off_at_the_start():
    computer = build((HALT,))
    assert computer.reset.get() == 0
    assert computer.reset_bar.get() == 1


def test_building_does_not_start_the_clock():
    computer = build(*ADD_5_AND_7)
    assert computer.clk.get() == 0
    assert not computer.clock.working


def test_the_speed_is_20_unless_you_give_one():
    program = (encode(HALT),)
    assert Computer(program).clock.frequency == 20
    assert Computer(program, 5).clock.frequency == 5


def test_a_program_that_does_not_fit_is_refused():
    with pytest.raises(ValueError):
        build(*[(SET, A, 0, 1)] * 257)
    event_queue.waiting.clear()         # the half-built computer's updates


# ------------------------------------------------------ run and stop at HALT

def test_it_stops_at_halt_and_stays_there():
    computer = build(*ADD_5_AND_7)
    run(computer)
    assert pc(computer) == 5
    assert not computer.clock.working
    for _ in range(3):
        cycle(computer)
    assert pc(computer) == 5
    assert ram(computer, 40) == 12


def test_each_instruction_takes_one_cycle():
    # 5 instructions are 5 full cycles, and a cycle is 2 ticks.
    assert run(build(*ADD_5_AND_7)) == 10


def test_it_finishes_the_cycle_before_stopping():
    # The display prints when clk falls, so the last fall must not be lost.
    computer = build(*ADD_5_AND_7)
    run(computer)
    assert computer.clk.get() == 0


def test_stop_at_halt_waits_while_clk_is_1():
    computer = build((HALT,))
    computer.clock.tick()
    computer.clock.working = True
    computer.stop_at_halt(computer.clock)
    assert computer.clock.working


def test_halt_as_the_first_instruction():
    computer = build((HALT,))
    assert run(computer) == 2
    assert pc(computer) == 0


def test_an_empty_program_halts_at_once():
    computer = build()
    assert run(computer) == 2
    assert pc(computer) == 0


def test_a_program_without_halt_stops_in_the_empty_rom_after_it():
    computer = build((SET, A, 0, 1), (SET, B, 0, 2))
    run(computer)
    assert pc(computer) == 2


def test_nothing_after_halt_is_carried_out():
    computer = build((SET, A, 0, 9), (SET, C, 0, 40), (HALT,), (STORE, A, C))
    run(computer)
    assert ram(computer, 40) == 0


@pytest.mark.parametrize("opcode", range(SET, SHR + 1), ids=NAMES[1:])
def test_only_halt_stops_the_clock(opcode):
    computer = build((opcode, A, B, 0))
    computer.clock.working = True
    computer.stop_at_halt(computer.clock)
    assert computer.clock.working


def test_stop_at_halt_stops_the_clock_it_is_given():
    computer = build((HALT,))
    computer.clock.working = True
    computer.stop_at_halt(computer.clock)
    assert not computer.clock.working


# ---------------------------------------------------------------- programs

@pytest.mark.parametrize("one, two, answer", [
    (5, 7, 12), (0, 0, 0), (200, 55, 255), (200, 56, 0), (255, 255, 254)])
def test_add_two_numbers(one, two, answer):
    computer = build((SET, A, 0, one), (SET, B, 0, two), (ADD, A, B),
                     (SET, C, 0, 40), (STORE, A, C), (HALT,))
    run(computer)
    assert ram(computer, 40) == answer


def test_store_writes_only_its_own_address():
    computer = build(*ADD_5_AND_7)
    run(computer)
    assert [n for n in range(256) if ram(computer, n)] == [40]


@pytest.mark.parametrize("address", [0, 1, 7, 8, 63, 64, 127, 128, 254, 255])
def test_store_then_load_it_back(address):
    computer = build(
        (SET, A, 0, 165), (SET, B, 0, address), (STORE, A, B),
        (SET, A, 0, 0), (LOAD, D, B),                   # back into D
        (SET, C, 0, address ^ 1), (STORE, D, C),        # and next door
        (HALT,))
    run(computer)
    assert ram(computer, address) == 165
    assert ram(computer, address ^ 1) == 165


def test_count_down_with_jz():
    computer = build(
        (SET, A, 0, 5), (SET, B, 0, 1), (SET, C, 0, 9),
        (STORE, A, C),                                  # 3
        (SUB, A, B), (JZ, 0, 0, 7), (JUMP, 0, 0, 3),
        (HALT,))                                        # 7
    assert stores(computer) == [(9, n) for n in (5, 4, 3, 2, 1)]


def test_fibonacci():
    computer = build(*FIBONACCI)
    assert stores(computer) == [(255, n) for n in (
        0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233)]


def test_fibonacci_with_run():
    computer = build(*FIBONACCI)
    run(computer)
    assert pc(computer) == 11
    assert ram(computer, 255) == 233


@pytest.mark.parametrize("one, two", [(6, 7), (15, 17), (9, 1)])
def test_multiply_by_adding_again_and_again(one, two):
    computer = build(
        (SET, A, 0, 0), (SET, B, 0, one), (SET, C, 0, two), (SET, D, 0, 1),
        (ADD, A, B),                                    # 4
        (SUB, C, D), (JZ, 0, 0, 8), (JUMP, 0, 0, 4),
        (SET, D, 0, 100), (STORE, A, D), (HALT,))       # 8
    run(computer)
    assert ram(computer, 100) == one * two


def test_fill_part_of_the_ram_with_a_loop():
    # Stores 0..19 at addresses 0..19.
    computer = build(
        (SET, A, 0, 0), (SET, B, 0, 1), (SET, C, 0, 20),
        (STORE, A, A),                                  # 3
        (ADD, A, B), (COPY, D, A), (SUB, D, C),
        (JZ, 0, 0, 9), (JUMP, 0, 0, 3),
        (HALT,))                                        # 9
    run(computer)
    assert [ram(computer, n) for n in range(25)] == [*range(20)] + [0] * 5


def test_a_jump_to_the_last_instruction_in_the_rom():
    program = [(HALT,)] * 256
    program[0] = (JUMP, 0, 0, 254)
    program[254] = (SET, C, 0, 77)
    program[255] = (STORE, C, C)        # then the PC wraps round to 0
    computer = build(*program)
    for _ in range(3):
        cycle(computer)
    assert pc(computer) == 0
    assert ram(computer, 77) == 77


# ------------------------------------------------------------------- reset

def test_reset_goes_back_to_the_start_and_empties_the_ram():
    computer = build(*ADD_5_AND_7)
    run(computer)
    press_reset(computer)
    assert pc(computer) == 0
    assert not any(ram(computer, n) for n in range(256))


def test_the_program_runs_again_after_a_reset():
    computer = build(*ADD_5_AND_7)
    for _ in range(3):
        run(computer)
        assert ram(computer, 40) == 12
        press_reset(computer)


def test_reset_in_the_middle_of_a_program():
    computer = build(*FIBONACCI)
    for _ in range(30):
        cycle(computer)
    press_reset(computer)
    assert [value for _, value in stores(computer)][:6] == [0, 1, 1, 2, 3, 5]


def test_nothing_moves_while_reset_is_held():
    computer = build(*ADD_5_AND_7)
    computer.reset.set(1)
    settle()
    for _ in range(4):
        cycle(computer)
        assert pc(computer) == 0


# ---------------------------------------------------------- two computers

def test_two_computers_do_not_disturb_each_other():
    first, second = build(*ADD_5_AND_7), build(*FIBONACCI)
    run(first)
    assert pc(second) == 0
    run(second)
    assert ram(first, 40) == 12
    assert ram(first, 255) == 0
    assert ram(second, 255) == 233
    assert ram(second, 40) == 0


# --------------------------------------------------------- random programs

def calculate(opcode, a, b):
    """Result, zero and carry, worked out with ordinary Python numbers."""
    result, carry = {
        ADD: (a + b, a + b > 255), SUB: (a - b, a >= b),
        AND: (a & b, False), OR: (a | b, False), XOR: (a ^ b, False),
        NOT: (~a, False), SHL: (a << 1, a > 127), SHR: (a >> 1, a % 2 == 1),
    }[opcode]
    result %= 256
    return result, result == 0, carry


class Model:
    """What the computer should do, in plain Python."""

    def __init__(self, program):
        self.program = program
        self.registers, self.ram = [0] * 4, [0] * 256
        self.pc, self.zero, self.carry = 0, False, False

    def step(self):
        opcode, first, second, number = self.program[self.pc]
        r, jump = self.registers, False
        if opcode == SET:
            r[first] = number
        elif opcode == COPY:
            r[first] = r[second]
        elif opcode == LOAD:
            r[first] = self.ram[r[second]]
        elif opcode == STORE:
            self.ram[r[second]] = r[first]
        elif opcode >= ADD:
            r[first], self.zero, self.carry = calculate(
                opcode, r[first], r[second])
        else:
            jump = (opcode == JUMP or opcode == JZ and self.zero
                    or opcode == JC and self.carry)
        if jump:
            self.pc = number
        elif opcode != HALT:
            self.pc = (self.pc + 1) % 256


@pytest.mark.parametrize("seed", range(8))
def test_random_programs_match_the_model(seed):
    rng = random.Random(seed)
    program = [(rng.randrange(1, 16), rng.randrange(4), rng.randrange(4),
                rng.randrange(256)) for _ in range(256)]
    computer, model = build(*program), Model(program)
    for step in range(100):
        line = program[model.pc]
        cycle(computer)
        model.step()
        assert pc(computer) == model.pc, f"step {step}: {line}"
    assert [ram(computer, n) for n in range(256)] == model.ram
