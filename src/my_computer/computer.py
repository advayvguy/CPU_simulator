from my_computer.memory.wire import Wire
from my_computer.memory.clock import Clock
from my_computer.memory.rom import Rom256
from my_computer.memory.ram256 import Ram256
from my_computer.memory.gates import Not
from my_computer.cpu.cpu import Cpu
from my_computer.memory.event_queue import event_queue
from my_computer.memory.numbered_display import NumberedDisplay

class Computer:
    def __init__(self, program, frequency=20):
        self.clk = Wire()
        
        self.reset = Wire()
        self.reset_bar = Wire()
        Not(self.reset, self.reset_bar)

        self.clock = Clock([self.clk], frequency)

        self.ram_load = Wire()
        self.ram_data = tuple(Wire() for i in range(8))
        self.ram_address = tuple(Wire() for i in range(8))
        self.ram_out = tuple(Wire() for i in range(8))

        self.rom_address = tuple(Wire() for i in range(8))
        self.instruction = tuple(Wire() for i in range(16))

        self.rom = Rom256(program, self.rom_address, self.instruction)
        self.ram = Ram256(self.ram_load, self.ram_data, self.ram_address, self.clk, 
                          self.ram_out, self.reset_bar)

        self.cpu = Cpu(self.instruction,
                       self.ram_out,
                       self.clk,
                       self.reset,
                       self.rom_address,
                       self.ram_address,
                       self.ram_data,
                       self.ram_load)
        event_queue.settle()

        self.display = NumberedDisplay(self.clk, self.ram_load, self.ram_address, self.ram_data)

    def stop_at_halt(self, clock):
        if self.cpu.pc_inc.get() == 0 and self.clk.get() == 0:
            clock.stop()

    def run(self):
        self.clock.run(self.stop_at_halt)
