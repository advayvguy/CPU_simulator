from my_computer.assembler import assemble
from my_computer.computer import Computer

program1 = assemble("src/my_computer/programs/fibonacci.asm")
program2 = assemble(("src/my_computer/programs/multiplication.asm"))

sim1 = Computer(program1)
sim2 = Computer(program2)
sim2.run()