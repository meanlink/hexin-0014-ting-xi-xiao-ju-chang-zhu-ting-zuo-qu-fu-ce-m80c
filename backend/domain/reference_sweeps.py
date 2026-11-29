import random


def sweeps():
    randomizer = random.Random(1414)
    for i in range(16):
        level = randomizer.uniform(-2, 2)
        slope = randomizer.uniform(-1.5, 1.5)
        bands = [
            round(-3 + level + slope * factor + randomizer.uniform(-0.09, 0.09), 3)
            for factor in (-1, -0.5, 0.5, 1)
        ]
        yield (f"ref-{i:02d}", "front", "reference", *bands, -50)
    yield ("spot-01", "front", "spot", -3, -3, -3, -3, -48)
    yield ("spot-02", "wing", "spot", -5, -3, -3, -15, -40)
    yield ("spot-03", "rear", "spot", -3.3, -3.1, -3, -2.8, -46)
