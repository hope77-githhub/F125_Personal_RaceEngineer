"""
The engineer's team radio.

    lines/        what he can say: every sentence, by topic (english + korean)
    situations/   when he says it: one detector per topic, reading the game state
    snapshot.py   the game state a detector sees, read once per tick
    director.py   which call goes out now: priority, pauses between calls, no repeats
    voices.py     voice packs: where the baked files of each voice live
    words.py      numbers as he says them

README.md in this folder explains how the radio is put together and how to add a line, a situation or a voice.
"""
