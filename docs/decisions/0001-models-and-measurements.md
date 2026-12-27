# 1. Models and measurements

Date: 2026-12-25. Test computer: Mac M4, 16 GB. The RTX 3080 computer has not been tested yet.

## Choices

| Job | Choice | Why |
|---|---|---|
| English speech | Whisper large-v3 turbo, whisper.cpp on Mac, CTranslate2 on NVIDIA | 5.5% word errors on 14 test clips, 1.3 s a clip |
| Bangla speech | Bangla Whisper medium, live version, CTranslate2 | 13.8% word errors, about 1 s a clip. The normal turbo model had 98.3% |
| Correction, translation and notes | Gemma 4 E2B, llama.cpp | One model for three jobs saves memory, so IndicTrans2 is not needed |
| English voice | Kokoro, ONNX | 1 s to make 5.5 s of speech. Pronunciation uses a word list and g2p_en, so no GPL code is needed |
| Bangla voice | VITS, ONNX | 0.8 s to make 4.5 s of speech |

The clips are read sentences from FLEURS, one clean voice at a time. Real meetings will be harder.

## Telling speakers apart

CAM++ from WeSpeaker compares each sentence with the voices heard before. It was measured on 118
clips of 16 people reading in English (LibriSpeech).

- Clips of 2.5 seconds: the same person scored 0.54 or more in 95% of pairs, and different people
  scored 0.37 or less in 99%. The limit is 0.4.
- Six made-up conversations of three people: always three voices, with no mix-ups.
- About 0.1 seconds a sentence. Sentences under 1.5 seconds are not given a number.

Real calls have compressed sound and people who talk at the same time, so more mistakes are likely.

## A complete meeting

Seven sentences were sent to the real engine at normal speaking speed, with Better English, the
Bangla voice and notes in both languages turned on. Six were made with the app's own voices and one
was a person's recording.

- Every sentence was recognized, answered with a voice and saved.
- The voice started 5.4 to 9 seconds after the end of each sentence. The test was limited to the
  Mac's efficiency cores to keep it cool. **The delay at normal speed has not been measured**, so
  the targets in [ARCHITECTURE.md](../ARCHITECTURE.md) are not proven.
- Notes in both languages took 24 seconds.
- An early run wrote "work will start before Friday" when the speaker said it would not. Notes and
  translations are now compared for "not" as well as for numbers, and the summary is made only from
  compared sentences.
- One unclear English sentence was heard wrongly ("client know like the color") and said that way.
  Correction cannot repair words that were heard wrongly. Review first is safer for important calls.

## A shorter delay

Measured on the Mac at normal speed on 2026-12-26, with seven sentences sent to the real engine.

- The voice started 2.0 to 3.4 seconds after the end of each sentence.
- Recognition starts after 0.3 seconds of silence. A complete sentence is sent after 0.55 seconds,
  and an incomplete one after 0.9 (microphone) or 0.6 (meeting).
- Whisper looks at a window that fits the sentence instead of 30 seconds: 0.5 instead of 2.3
  seconds, with the same 3.8% word errors on 14 clips. One of 80 clips was then written twice, so a
  repeated sentence is recognized again with the full window.
- Long answers are spoken in parts, so that the beginning does not wait for the end.
- Phrases of 1.5 seconds: Bangla was taken for English in 7 to 9 of 24 clips. Now English must be
  certain (0.7, or 0.5 and 0.9 after English and Bangla), which left none of 24, and 1 to 3 of 24
  English clips were taken for Bangla. At 3 seconds there were no mistakes.

## Short English with a Bangla accent

Measured on 2026-12-27, after "How are you" was written as "হাবারেও মনো" in a real call.

- With a Bangla voice speaking English, the old rule was wrong in 7 of 14 short phrases, and in 11
  after a Bangla sentence. With four other voices it was wrong in none of 56, and 4 after Bangla.
- Now, when the sound alone does not decide, the Bangla model writes the sentence. It was at least
  85% sure of real Bangla phrases, and usually less sure of English. Below that, English is used.
- Wrong now: 3 of 14 with the Bangla voice, none of 56 with the others, none of 25 complete Bangla
  phrases. Bangla cut off in the middle of a word is taken for English more often: 10 of 24.
- The Bangla voice is a computer voice. A person's accent was not measured.

## Real loudspeakers and microphone

Measured on the MacBook Air with its own speakers and microphone at 63% volume on 2026-12-26.

- A client's voice and the Bangla voice were played aloud. Without echo cancellation the microphone
  gave four false sentences, and with it none.
- The original voice became 16 to 18 dB quieter during the Bangla voice, or silent when chosen, and
  was back within about a second.
- Both people talking at once was tested only with a simulated room.

## Not tested yet

- A person's voice through a real microphone, and a real call in Meet, Zoom or Teams
- A virtual microphone (BlackHole or VB-CABLE)
- Windows with an NVIDIA card
- A 60-minute meeting
- Gemma 4 E4B, which may write better notes
