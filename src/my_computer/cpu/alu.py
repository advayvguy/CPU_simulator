from my_computer.arithmetic.alu8 import alu8
from my_computer.memory.gates import Gate

'''
class Add8(Gate):
    def __init__(self, a, b, out, carry_out):
        self.carry_out = carry_out
        super().__init__(add8, a + b, out)

    def update(self):
        values = tuple(wire.get() for wire in self.inputs)
        result, carry = self.function(values[0:8], values[8:16])
        for wire, value in zip(self.out, result):
            wire.set(int(value))
        self.carry_out.set(int(carry))
'''


class Alu(Gate):
    def __init__(self, a, b, op, out, zero, sign, carry, overflow):
        self.zero = zero
        self.sign = sign
        self.carry = carry
        self.overflow = overflow

        super().__init__(alu8, a + b + op, out)

    def update(self): #overriding
        values = tuple(wire.get() for wire in self.inputs)
        output, Z, S, C, V = self.function(values[0:8], values[8:16], values[16:19]) #3 bit for op
        for wire, value in zip(self.out, output):
            wire.set(int(value))
        self.zero.set(int(Z))
        self.sign.set(int(S))
        self.carry.set(int(C))
        self.overflow.set(int(V))