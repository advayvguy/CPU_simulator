-fibonacci sequence 

#0 SET A 0
#1 SET B 1
#2 SET C 255
#3 STORE [C] A
#4 COPY D A
#5 ADD A B
#6 COPY B D
#7 JC 9
#8 JUMP 3
#9 HALT