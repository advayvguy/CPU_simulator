class NumberedDisplay:
    def __init__(self, clk, number, signed=False):
        self.clk = clk
        self.number = number
        self.signed = signed
        self.last = 0
        clk.connect(self)

    def update(self):
        if self.clk.get() == 1:
            return

        value = 0
        for wire in self.number:
            value = value * 2 + wire.get()

        if self.signed and value > 127:
            value = value - 256

        if value != self.last:
            print(value)
            self.last = value