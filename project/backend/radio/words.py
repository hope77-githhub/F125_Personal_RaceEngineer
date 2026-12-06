"""
Numbers the way the engineer says them.

Every radio line is baked as one whole sentence, so the text holds number words, not digits
("two point one seconds", "P four"). One baked file per value.
"""
ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
        "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
        "nineteen"]
TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}
ORDINALS = ["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth",
            "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth",
            "eighteenth", "nineteenth", "twentieth", "twenty first", "twenty second"]
GRID = 22            # cars the position lines are baked for (P1 .. P22)


def clamp(n, lo, hi):
    return max(lo, min(hi, n))


def int_words(n):
    n = int(n)
    if n < 20:
        return ONES[n]
    t, o = divmod(n, 10)
    return TENS[t] if o == 0 else f"{TENS[t]} {ONES[o]}"


def tenths_words(n):
    """1 -> 'one tenth', 3 -> 'three tenths', 12 -> 'one point two seconds', 10 -> 'one second'."""
    n = int(n)
    if n < 10:
        return "one tenth" if n == 1 else f"{ONES[n]} tenths"
    whole, frac = divmod(n, 10)
    if frac == 0:
        return "one second" if whole == 1 else f"{ONES[whole]} seconds"
    return f"{ONES[whole]} point {ONES[frac]} seconds"


def decimal_words(v):
    """2.1 -> 'two point one', 3.0 -> 'three', 0.4 -> 'zero point four' (v < 10)."""
    whole, tenth = int(v), int(round(v * 10)) % 10
    return f"{ONES[whole]} point {ONES[tenth]}" if tenth else ONES[whole]


def secs_words(tenths):
    """Tenths of a second -> 'one second', 'zero point four seconds'."""
    return "one second" if tenths == 10 else f"{decimal_words(tenths / 10)} seconds"


def value_key(v):
    """The value part of a line key: 0.8 -> '0_8', 12 -> '12_0'."""
    return str(round(float(v), 1)).replace(".", "_")

