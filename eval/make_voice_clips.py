"""Make 40 synthetic spoken searches with Windows' own voices. Run on Windows: uv run --with soundfile --with numpy python make_voice_clips.py

These are not recordings of people. The voices are American, so they do not show how well Indian accents are heard.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy
import soundfile

HERE = Path(__file__).parent / "voice"
VOICES = ("Microsoft David Desktop", "Microsoft Zira Desktop")
NOISE_SHARE = 0.06
SPEAK = """Add-Type -AssemblyName System.Speech
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, 'Sixteen', 'Mono')
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
"""


def main():
    sentences = (HERE / "sentences.txt").read_text(encoding="utf-8").split("\n")
    sentences = [line for line in sentences if line]
    with tempfile.TemporaryDirectory() as folder:
        script = SPEAK
        for index, sentence in enumerate(sentences):
            script += f"$voice.SelectVoice('{VOICES[index % 2]}'); $voice.Rate = {index % 5 - 2}\n"
            script += f"$voice.SetOutputToWaveFile('{folder}\\{index:02}.wav', $format); $voice.Speak('{sentence}')\n"
        source = Path(folder) / "speak.ps1"
        source.write_text(script + "$voice.Dispose()\n", encoding="utf-8")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(source)], check=True)  # noqa: S603, S607
        random = numpy.random.default_rng(1)
        for index in range(len(sentences)):
            sound, rate = soundfile.read(f"{folder}/{index:02}.wav")
            if index % 4 >= 2:
                sound = sound + random.normal(0, NOISE_SHARE * abs(sound).max(), len(sound))
            soundfile.write(HERE / f"{index:02}.ogg", numpy.clip(sound, -1, 1), rate, format="OGG", subtype="VORBIS")
    print(len(sentences), "clips")


if __name__ == "__main__":
    sys.exit(main())
