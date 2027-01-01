from my_computer.computer import Computer

#5 + 7
program = (
    (0,0,0,1, 0,0, 0,0, 0,0,0,0,0,1,0,1),   # SET A, 5
    (0,0,0,1, 0,1, 0,0, 0,0,0,0,0,1,1,1),   # SET B, 7
    (1,0,0,0, 0,0, 0,1, 0,0,0,0,0,0,0,0),   # ADD A, B
    (0,0,0,1, 1,0, 0,0, 0,0,1,0,1,0,0,0),   # SET C, 40
    (0,1,0,0, 0,0, 1,0, 0,0,0,0,0,0,0,0),   # STORE [C], A
    (0,0,0,0, 0,0, 1,0, 0,0,0,0,0,0,0,0),   # HALT
)

computer = Computer(program)
computer.run()
print([wire.get() for wire in computer.ram_out])