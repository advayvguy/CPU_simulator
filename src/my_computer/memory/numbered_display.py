class NumberedDisplay:
    def __init__(self, clk, load, address, data, signed=False):
        self.clk = clk
        self.load = load
        self.address = address
        self.data = data
        self.signed = signed
        clk.connect(self)

    def to_number(self, wires):
        value = 0
        for wire in wires:
            value = value * 2 + wire.get()
        return value

    def update(self):
        if self.clk.get() == 1 or self.load.get() == 0:
            return

        if self.to_number(self.address) != 255:
            return

        value = self.to_number(self.data)
        if self.signed and value > 127:
            value = value - 256
        print(value)