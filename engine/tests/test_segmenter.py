from itertools import pairwise

import numpy as np

from meetsync.speech.detector import RATE, WINDOW, Audio, SileroDetector
from meetsync.speech.segmenter import Segmenter, Utterance


class LoudIsSpeech:
    def probability(self, window: Audio) -> float:
        return 1.0 if np.abs(window).max() > 0.1 else 0.0

    def reset(self) -> None:
        pass


def sound(seconds: float, level: float) -> Audio:
    return np.full(int(seconds * RATE), level, dtype=np.float32)


def feed(segmenter: Segmenter, audio: Audio, start_ms: int = 0) -> list[Utterance]:
    found: list[Utterance] = []
    for index in range(0, len(audio), 320):
        found += segmenter.add(start_ms + index * 1000 // RATE, audio[index : index + 320])
    return found


def test_splits_sentences_at_silence() -> None:
    segmenter = Segmenter(LoudIsSpeech())
    audio = np.concatenate([sound(1, 0), sound(1, 0.5), sound(1, 0), sound(2, 0.5), sound(1, 0)])
    first, second = feed(segmenter, audio)
    assert 750 <= first.start_ms <= 1000
    assert 2000 <= first.end_ms <= 2300
    assert 2750 <= second.start_ms <= 3000
    assert abs(len(first.audio) / RATE * 1000 - (first.end_ms - first.start_ms)) < 1


def test_ignores_a_cough() -> None:
    audio = np.concatenate([sound(1, 0), sound(0.15, 0.5), sound(1, 0)])
    assert feed(Segmenter(LoudIsSpeech()), audio) == []


def test_splits_long_speech_at_the_quietest_point() -> None:
    audio = np.concatenate([sound(10, 0.5), sound(0.2, 0.15), sound(5, 0.5)])
    segmenter = Segmenter(LoudIsSpeech())
    found = feed(segmenter, audio) + segmenter.flush()
    assert len(found) == 2
    assert 9_900 <= found[0].end_ms <= 10_300
    for before, after in pairwise(found):
        assert before.end_ms == after.start_ms


def test_missing_sound_ends_a_sentence() -> None:
    # Windows sends nothing at all while the computer is silent.
    segmenter = Segmenter(LoudIsSpeech())
    assert feed(segmenter, sound(1, 0.5)) == []
    found = feed(segmenter, sound(1, 0.5), start_ms=60_000)
    assert len(found) == 1
    assert found[0].end_ms <= 1000
    assert segmenter.flush()[0].start_ms == 60_000


def test_silence_and_noise_are_not_speech() -> None:
    detector = SileroDetector()
    noise = np.random.default_rng(1).normal(0, 0.02, RATE * 2).astype(np.float32)
    for audio in (sound(2, 0), noise):
        windows = [audio[i : i + WINDOW] for i in range(0, len(audio) - WINDOW, WINDOW)]
        assert max(detector.probability(window) for window in windows) < 0.5


def test_offers_a_draft_during_a_pause() -> None:
    segmenter = Segmenter(LoudIsSpeech(), 900)
    assert feed(segmenter, np.concatenate([sound(1, 0.5), sound(0.5, 0)])) == []
    draft = segmenter.draft
    assert draft
    # The speaker goes on, so the draft is only half a sentence.
    assert feed(segmenter, sound(1, 0.5), 1500) == []
    assert segmenter.draft is None
    [whole] = feed(segmenter, sound(1, 0), 2500)
    assert whole.end_ms > draft.end_ms

    segmenter = Segmenter(LoudIsSpeech(), 900)
    feed(segmenter, np.concatenate([sound(1, 0.5), sound(0.5, 0)]))
    draft = segmenter.draft
    [early] = segmenter.finish()
    assert draft
    assert (early.start_ms, early.end_ms) == (draft.start_ms, draft.end_ms)
    assert np.array_equal(early.audio, draft.audio)
    assert segmenter.finish() == []
