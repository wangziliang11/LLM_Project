# import pytest
from core.tools.text_split import split_summary

def test_split_summary_basic():
    text = "小明来到森林。发现小鹿受伤！他决定帮助？最后一起回家。"
    beats = split_summary(text, max_beats=3)
    assert 1 <= len(beats) <= 3
    assert all(isinstance(b, str) and len(b) > 0 for b in beats)
    print(len(beats))
    for beat in beats:
        print(beat)

if __name__ == "__main__":
    test_split_summary_basic()
    print("Basic split test passed!")