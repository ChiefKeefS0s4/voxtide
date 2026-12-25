"""QR codes, as the standard ISO/IEC 18004 describes them. Only what the pairing code needs: any text, with room for 15 percent damage."""

SPARE = (0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26)  # Bytes for repairs in each block, by size of the code
BLOCKS = (0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16)
MASKS = (lambda x, y: (x + y) % 2, lambda x, y: y % 2, lambda x, y: x % 3, lambda x, y: (x + y) % 3, lambda x, y: (x // 3 + y // 2) % 2,
         lambda x, y: x * y % 2 + x * y % 3, lambda x, y: (x * y % 2 + x * y % 3) % 2, lambda x, y: ((x + y) % 2 + x * y % 3) % 2)
EXP, LOG = [1], {}
for _ in range(254):
    EXP.append(EXP[-1] << 1 ^ (0x11D if EXP[-1] & 128 else 0))
for _power, _value in enumerate(EXP):
    LOG[_value] = _power


def times(a, b):
    return EXP[(LOG[a] + LOG[b]) % 255] if a and b else 0


def repair(data, count):
    """The bytes that let a scanner restore damaged ones (Reed and Solomon)."""
    factors = [1]
    for power in range(count):
        factors = [times(a, EXP[power]) ^ b for a, b in zip([0] + factors, factors + [0])]  # Highest power first, and that one is always 1.
    factors, rest = factors[1:], [0] * count
    for byte in data:
        lead, rest = byte ^ rest[0], rest[1:] + [0]
        rest = [old ^ times(factor, lead) for old, factor in zip(rest, factors)]
    return rest


def marks(size):
    """Where the small squares sit."""
    if size == 1:
        return []
    count, last = size // 7 + 2, size * 4 + 10
    step = (size * 4 + count * 2 + 1) // (count * 2 - 2) * 2
    return sorted([6] + [last - step * index for index in range(count - 1)])


def room(size):
    """How many bytes a code of this size carries, with those for repairs."""
    dots = (16 * size + 128) * size + 64
    if size > 1:
        count = size // 7 + 2
        dots -= (25 * count - 10) * count - 55
    return (dots - (36 if size > 6 else 0)) // 8


def encode(text):
    """The code as rows of True for dark and False for light, without a border."""
    data = text.encode("utf-8")
    for size in range(1, len(SPARE)):
        width, space = 8 if size < 10 else 16, room(size) - SPARE[size] * BLOCKS[size]
        if 4 + width + 8 * len(data) <= 8 * space:
            break
    else:
        raise ValueError("Too much text for one code.")
    stream = "0100" + format(len(data), f"0{width}b") + "".join(format(byte, "08b") for byte in data)
    stream += "0" * min(4, 8 * space - len(stream))
    stream += "0" * (-len(stream) % 8)
    filled = [int(stream[at:at + 8], 2) for at in range(0, len(stream), 8)]
    filled += [(0xEC, 0x11)[index % 2] for index in range(space - len(filled))]
    # The bytes are spread over blocks, so that a scratch never hits only one of them.
    count, each = BLOCKS[size], room(size) // BLOCKS[size] - SPARE[size]
    short, blocks, at = count - room(size) % count, [], 0
    for index in range(count):
        length = each + (index >= short)
        blocks.append(filled[at:at + length])
        at += length
    spare = [repair(block, SPARE[size]) for block in blocks]
    order = [block[index] for index in range(each + 1) for block in blocks if index < len(block)] + [block[index] for index in range(SPARE[size]) for block in spare]
    return draw(size, "".join(format(byte, "08b") for byte in order))


def draw(size, stream):
    side = size * 4 + 17
    grid, fixed = [[False] * side for _ in range(side)], [[False] * side for _ in range(side)]

    def put(x, y, dark):
        if 0 <= x < side and 0 <= y < side:
            grid[y][x], fixed[y][x] = bool(dark), True
    for at in range(side):
        put(at, 6, at % 2 == 0)
        put(6, at, at % 2 == 0)
    for cx, cy in ((3, 3), (side - 4, 3), (3, side - 4)):
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    places = marks(size)
    for x in places:
        for y in places:
            if (x, y) not in ((6, 6), (6, places[-1]), (places[-1], 6)):
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        put(x + dx, y + dy, max(abs(dx), abs(dy)) != 1)

    def describe(mask):
        """Kind of repair and mask, written twice."""
        rest = mask
        for _ in range(10):
            rest = rest << 1 ^ (rest >> 9) * 0x537
        word = (mask << 10 | rest) ^ 0x5412
        bit = lambda index: word >> index & 1
        for index in range(6):
            put(8, index, bit(index))
        put(8, 7, bit(6))
        put(8, 8, bit(7))
        put(7, 8, bit(8))
        for index in range(9, 15):
            put(14 - index, 8, bit(index))
        for index in range(8):
            put(side - 1 - index, 8, bit(index))
        for index in range(8, 15):
            put(8, side - 15 + index, bit(index))
        put(8, side - 8, True)
    describe(0)
    if size > 6:
        rest = size
        for _ in range(12):
            rest = rest << 1 ^ (rest >> 11) * 0x1F25
        word = size << 12 | rest
        for index in range(18):
            a, b = side - 11 + index % 3, index // 3
            put(a, b, word >> index & 1)
            put(b, a, word >> index & 1)
    at, right = 0, side - 1
    while right > 0:
        if right == 6:
            right = 5
        for step in range(side):
            for x in (right, right - 1):
                y = side - 1 - step if (right + 1) & 2 == 0 else step
                if not fixed[y][x] and at < len(stream):
                    grid[y][x] = stream[at] == "1"
                    at += 1
        right -= 2
    best = None
    for mask, rule in enumerate(MASKS):
        describe(mask)
        tried = [[dark ^ (not fixed[y][x] and rule(x, y) == 0) for x, dark in enumerate(line)] for y, line in enumerate(grid)]
        cost = trouble(tried)
        if best is None or cost < best[0]:
            best = cost, tried
    return best[1]


def trouble(grid):
    """How hard a scanner would find this code. Long lines, blocks and false corners count against it."""
    side, cost = len(grid), 0
    for lines in (grid, list(zip(*grid))):
        for line in lines:
            row = "".join("1" if dark else "0" for dark in line)
            run = 1
            for a, b in zip(row, row[1:] + "x"):
                if a == b:
                    run += 1
                else:
                    cost += run - 2 if run > 4 else 0
                    run = 1
            padded = "0000" + row + "0000"
            for at in range(len(padded) - 10):
                cost += 40 * (padded[at:at + 11] in ("10111010000", "00001011101"))
    for y in range(side - 1):
        for x in range(side - 1):
            cost += 3 * (grid[y][x] == grid[y][x + 1] == grid[y + 1][x] == grid[y + 1][x + 1])
    dark = sum(map(sum, grid))
    return cost + 10 * (abs(dark * 20 - side * side * 10) // (side * side))


def picture(text, wide, dark="#04050B", light="#FFFFFF", border=3):
    """The code as a picture of about this width, with whole dots."""
    from PIL import Image, ImageDraw
    grid = encode(text)
    side = len(grid) + 2 * border
    dot = max(1, wide // side)
    image = Image.new("RGB", (side * dot, side * dot), light)
    pen = ImageDraw.Draw(image)
    for y, line in enumerate(grid):
        for x, on in enumerate(line):
            if on:
                left, top = (x + border) * dot, (y + border) * dot
                pen.rectangle((left, top, left + dot - 1, top + dot - 1), fill=dark)
    return image
