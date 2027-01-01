from my_computer.memory.chips import DMux8Way
from my_computer.memory.gates import Or, Not, And
from my_computer.memory.wire import Wire

class Control:
    def __init__(self, opcode, zero, carry, register_load, source, flags_load, ram_load, pc_load, pc_inc):
        self.d_mux_input = Wire()
        self.wire_list = tuple(Wire() for i in range(8))
        self.calculation_wire = opcode[0]
        Not(self.calculation_wire, self.d_mux_input)
        DMux8Way(self.d_mux_input, opcode[1:4], self.wire_list)

        #register_load
        self.rl_int_wires = tuple(Wire() for _ in range(2))
        Or(self.wire_list[1], self.wire_list[2], self.rl_int_wires[0])
        Or(self.wire_list[3], self.calculation_wire, self.rl_int_wires[1])
        Or(self.rl_int_wires[0], self.rl_int_wires[1], register_load)

        #source 0, 1
        Or(self.wire_list[2], self.wire_list[3], source[0])
        Or(self.wire_list[1], self.wire_list[3], source[1])

        #flags load
        Or(self.calculation_wire, Wire(0), flags_load)

        #ram load
        Or(self.wire_list[4], Wire(0), ram_load)

        #pc load
        self.pl_int_wires = tuple(Wire() for i in range(3))
        And(self.wire_list[6], zero, self.pl_int_wires[0])
        And(self.wire_list[7], carry, self.pl_int_wires[1])
        Or(self.pl_int_wires[0], self.wire_list[5], self.pl_int_wires[2])
        Or(self.pl_int_wires[2], self.pl_int_wires[1], pc_load)

        #pc inc
        Not(self.wire_list[0], pc_inc)