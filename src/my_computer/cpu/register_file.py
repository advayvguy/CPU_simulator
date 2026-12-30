'''
We have 4 registers
A, B, C, D
A- main value where the result ends up (00)
B- second value (01)
C- Working space, temp sums and stuff (10)
D- Ram address, for LOAD and STORE (11)
'''
from my_computer.memory.chips import Mux4Way8
from my_computer.memory.chips import DMux4Way
from my_computer.memory.register8 import Register8
from my_computer.memory.wire import Wire

class RegisterFile:
    def __init__(self, first, second, data, load, clk, first_out, second_out, clr_bar=None):
        #for the first
        self.wires = tuple(Wire() for i in range(4))
        self.wires12 = tuple(tuple(Wire() for _ in range(8)) for i in range(4))
        self.dmux1 = DMux4Way(load, first, self.wires) #load is 1 bit
        self.mux1 = Mux4Way8(self.wires12, first, first_out)
        self.registers1 = tuple(Register8(self.wires[i], data, clk, self.wires12[i], tuple(Wire() for i in range(8)), clr_bar) for i in range(4))

        #for the second
        self.mux2 = Mux4Way8(self.wires12, second, second_out)

        #write happens sequentially whereas read can happen in parallel
        