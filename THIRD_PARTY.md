# Third-party software and models

MeetSync is licensed under Apache-2.0. It uses these parts, which keep their own licences.

## Shipped with the app

| Part                                                                                                                                                                                                 | Licence                       |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------- |
| [Electron](https://github.com/electron/electron)                                                                                                                                                     | MIT, with Chromium's licences |
| [React](https://github.com/facebook/react), [Zustand](https://github.com/pmndrs/zustand), [i18next](https://github.com/i18next/i18next), [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss) | MIT                           |
| [Lucide](https://github.com/lucide-icons/lucide)                                                                                                                                                     | ISC                           |
| [Inter](https://github.com/rsms/inter), [Noto Sans Bengali](https://github.com/notofonts/bengali)                                                                                                    | OFL-1.1                       |
| [Silero VAD](https://github.com/snakers4/silero-vad)                                                                                                                                                 | MIT                           |
| [uv](https://github.com/astral-sh/uv)                                                                                                                                                                | Apache-2.0 or MIT             |
| [cpal](https://github.com/RustAudio/cpal), [rtrb](https://github.com/mgeier/rtrb)                                                                                                                    | Apache-2.0 or MIT             |
| [sonora](https://github.com/dignifiedquire/sonora), a port of WebRTC's echo canceller                                                                                                                | BSD-3-Clause                  |

## Downloaded on first use

The exact versions and checksums are in
[catalog.json](engine/meetsync/models/catalog.json) and [uv.lock](engine/uv.lock).

| Part                                                                                                                                                                                                                                                                                              | Used for                           | Licence              |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------- | -------------------- |
| [Whisper large-v3 turbo](https://huggingface.co/openai/whisper-large-v3-turbo)                                                                                                                                                                                                                    | English speech, language detection | MIT                  |
| [Bangla Whisper medium, live](https://huggingface.co/OmiKhan/bangla-asr-whisper-medium-live-ct2)                                                                                                                                                                                                  | Bangla speech                      | Apache-2.0           |
| [CAM++](https://huggingface.co/Wespeaker/wespeaker-voxceleb-campplus-LM)                                                                                                                                                                                                                          | Telling speakers apart             | Apache-2.0           |
| [Gemma 4 E2B](https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF)                                                                                                                                                                                                                                | Notes, correction, translation     | Apache-2.0           |
| [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M)                                                                                                                                                                                                                                           | English voice                      | Apache-2.0           |
| [Bangla female voice](https://huggingface.co/bangla-speech-processing/bangla_tts_female)                                                                                                                                                                                                          | Bangla voice                       | MIT                  |
| [g2p_en](https://github.com/Kyubyong/g2p)                                                                                                                                                                                                                                                         | Pronunciation of new names         | Apache-2.0           |
| [kaldi-native-fbank](https://github.com/csukuangfj/kaldi-native-fbank)                                                                                                                                                                                                                            | Sound features for speakers        | Apache-2.0           |
| [llama.cpp](https://github.com/ggml-org/llama.cpp)                                                                                                                                                                                                                                                | Runs the language model            | MIT                  |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [pywhispercpp](https://github.com/abdeladim-s/pywhispercpp), [ONNX Runtime](https://github.com/microsoft/onnxruntime) | Run the speech models              | MIT                  |
| NVIDIA CUDA libraries, only with an NVIDIA card                                                                                                                                                                                                                                                   | Speed                              | NVIDIA's own licence |

The virtual microphone (BlackHole or VB-CABLE) is not part of MeetSync. You install it yourself
from its official website.
