'''
registers for flags
'''

from my_computer.memory.bit import Bit
from my_computer.memory.wire import Wire

class Flags:
    def __init__(self, zero, sign, carry, overflow, load, clk, out, clr_bar=None):
        flag_list = [zero, sign, carry, overflow]
        self.bits = tuple(Bit(load, flag_list[i], clk, out[i], Wire(), clr_bar) for i in range(4))