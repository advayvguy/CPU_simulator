'''
comment rules- 
if first character is '-' -> full line is a comment
if its # -> its a comment until the next space 
'''

def num_to_list(number):
    lst = []
    while(number > 0):
        lst.append(number%2)
        number = number//2
    while(len(lst) < 8):
        lst.append(0)
    lst.reverse()
    return lst


def assemble(path):
    
    #we split commands into tokens
    commands = []
    with open(path) as file:
        for line in file:
            token_list = line.split()
            kept = []
            if (not token_list) or (token_list[0][0] == '-'):
                continue
            for token in token_list:
                if token[0] != '#':
                    kept.append(token)
            commands.append(kept)

    #we have 4 list- opcode, register 1, register 2, for number <- at the end we join this together

    #opcode list
    opcodes = {
        "HALT"  : [0,0,0,0],
        "SET"   : [0,0,0,1],
        "COPY"  : [0,0,1,0],
        "LOAD"  : [0,0,1,1],
        "STORE" : [0,1,0,0],
        "JUMP"  : [0,1,0,1],
        "JZ"    : [0,1,1,0],
        "JC"    : [0,1,1,1],
        "ADD"   : [1,0,0,0],
        "SUB"   : [1,0,0,1],
        "AND"   : [1,0,1,0],
        "OR"    : [1,0,1,1],
        "XOR"   : [1,1,0,0],
        "NOT"   : [1,1,0,1],
        "SHL"   : [1,1,1,0],
        "SHR"   : [1,1,1,1]
    }

    #register list
    registers = {
        "A" : [0,0],
        "B" : [0,1],
        "C" : [1,0],
        "D" : [1,1]
    }

    instruction_list = []

    for cmd in commands:
        if(len(cmd) == 1):
            instruction_list.append(opcodes[cmd[0]] + [0]*12)
        elif(len(cmd) == 2):
            if(cmd[1].isdigit()):
                instruction_list.append(opcodes[cmd[0]] + [0]*4 + num_to_list(int(cmd[1])))
            else:
                instruction_list.append(opcodes[cmd[0]] + registers[cmd[1]] + [0]*10)
        elif(len(cmd) == 3):
            if(cmd[2].isdigit()):
                instruction_list.append(opcodes[cmd[0]] + registers[cmd[1]] + [0]*2 + num_to_list(int(cmd[2])))
            else:
                if(cmd[1][0] == '['):
                    instruction_list.append(opcodes[cmd[0]] +  registers[cmd[2]] + registers[cmd[1][1:2]] + [0]*8)
                else:
                    instruction_list.append(
                        opcodes[cmd[0]]
                        + registers[cmd[1]]
                        + (registers[cmd[2]] if len(cmd[2]) == 1 else registers[cmd[2][1:2]])
                        + [0]*8
                    )

    return tuple(tuple(instruction) for instruction in instruction_list)