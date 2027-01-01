'''
RAM <-> CPU <-> ROM
'''
from my_computer.memory.wire import Wire
from my_computer.cpu.control import Control
from my_computer.cpu.flags import Flags
from my_computer.cpu.alu import Alu
from my_computer.cpu.register_file import RegisterFile
from my_computer.memory.gates import Not
from my_computer.memory.program_counter import ProgramCounter
from my_computer.memory.chips import Mux4Way8

class Cpu:
    def __init__(self, instruction, ram_out, clk, reset, rom_address, ram_address, ram_data, ram_load):
        #splitting the instructions
        self.opcode = instruction[0:4]
        self.register_1 = instruction[4:6]
        self.register_2 = instruction[6:8]
        self.address = instruction[8:16]

        self.register_data = tuple(Wire() for i in range(8))
        self.register_load = Wire()
        self.reset_bar = Wire()
        Not(reset, self.reset_bar)

        #register file
        self.registers = RegisterFile(self.register_1, 
                                      self.register_2, 
                                      self.register_data,
                                      self.register_load,
                                      clk,
                                      ram_data,
                                      ram_address, #-> register B always holds the address whenever there is a load
                                      self.reset_bar)

        #alu
        self.alu_out = tuple(Wire() for i in range(8))
        self.alu_flags = tuple(Wire() for i in range(4))

        self.alu = Alu(ram_data,
                       ram_address,
                       self.opcode[1:4],
                       self.alu_out,
                       self.alu_flags[0],
                       self.alu_flags[1],
                       self.alu_flags[2],
                       self.alu_flags[3]
                       )

        #flag
        self.flags_load = Wire()
        self.stored_flags = tuple(Wire() for i in range(4))
        self.flag = Flags(self.alu_flags[0],
                          self.alu_flags[1],
                          self.alu_flags[2],
                          self.alu_flags[3],
                          self.flags_load,
                          clk,
                          self.stored_flags,
                          self.reset_bar
                          )

        #program counter 
        self.pc_load = Wire()
        self.pc_inc = Wire()
        self.program_counter = ProgramCounter(self.address,
                                              self.pc_load,
                                              self.pc_inc,
                                              reset,
                                              clk,
                                              rom_address)

        #source mux- 00 -> alu's answer, 01 -> number, 10 -> second register's value, 11 -> ram byte
        #we decide what goes into the alu
        self.source = tuple(Wire() for i in range(2))
        options = (self.alu_out, self.address, ram_address, ram_out)
        self.source_mux = Mux4Way8(options, self.source, self.register_data)

        self.control_unit = Control(self.opcode,
                                    self.stored_flags[0],
                                    self.stored_flags[2],
                                    self.register_load,
                                    self.source,
                                    self.flags_load,
                                    ram_load,
                                    self.pc_load,
                                    self.pc_inc)