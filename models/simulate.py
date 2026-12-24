"""Terminal fire spread demo. Run: python simulate.py"""
import random
from spread import spread_step

ROWS, COLS = 4, 4
RATE_KMH = 1.0       # base spread rate
WIND = "E"           # fire pushed toward the east (right)
HOURS = 8


def draw(burning):
    for r in range(ROWS):
        print("  " + " ".join("F" if (r, c) in burning else "." for c in range(COLS)))


def main():
    rng = random.Random(7)
    burning = {(1, 1): 0}
    print("Hour 0: fire starts at chunk (1,1)")
    draw(burning)
    for hour in range(1, HOURS + 1):
        for cell in burning:
            burning[cell] += 1
        newly = spread_step(burning, ROWS, COLS, RATE_KMH, WIND, rng)
        for cell in newly:
            burning[cell] = 0
        print(f"\nHour {hour}: {len(burning)} chunks burning, new: {newly or 'none'}")
        draw(burning)
    print("\nF = burning chunk, . = not burning. Wind blows toward the right (E).")


if __name__ == "__main__":
    main()
