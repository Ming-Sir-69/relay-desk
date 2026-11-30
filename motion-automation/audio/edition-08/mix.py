"""Keep the acoustic performance at its recorded tempo through the final chord."""
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
RATE = 48_000
DURATION = 46
N = RATE * DURATION


def decode(name, filters):
    command = ["ffmpeg", "-v", "error", "-i", str(ROOT / name), "-af", filters,
               "-ar", str(RATE), "-ac", "2", "-f", "f32le", "-"]
    return np.frombuffer(subprocess.check_output(command), dtype="<f4").reshape(-1, 2)


def export(name, signal):
    assert np.max(np.abs(signal)) < 1
    command = ["ffmpeg", "-y", "-nostdin", "-v", "error", "-f", "f32le",
               "-ar", str(RATE), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", str(ROOT / name)]
    subprocess.run(command, input=signal.astype("<f4").tobytes(), check=True)


guitar = decode("kevin.mp3", "highpass=f=75,highshelf=f=3800:g=-1.5")
# Keep the published picture timings and the recorded phrasing at both ends.
# Carry an earlier C-major passage through the policy and audit screens.
source_start = 71.70
phrase_start = 89.840
insert_at = 100.515
return_at = 112.140
splice_seconds = 0.065

start = round(source_start * RATE)
music = guitar[start:start + N].copy()
first = round((insert_at - source_start) * RATE)
last = round((return_at - source_start) * RATE)
overlap = round(splice_seconds * RATE)
phrase_first = round(phrase_start * RATE)
phrase = guitar[phrase_first:phrase_first + last - first + overlap]
ramp = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, overlap)))[:, None]
music[first:first + overlap] = (1 - ramp) * music[first:first + overlap] + ramp * phrase[:overlap]
music[first + overlap:last] = phrase[overlap:-overlap]
music[last:last + overlap] = (1 - ramp) * phrase[-overlap:] + ramp * music[last:last + overlap]
t = np.arange(N) / RATE
# Use broad phrase-level rides. The ledger and handoff accents belong to
# the recording itself. The last downstroke is at source time 114.41 s.
levels = [(0,-72),(.32,-29),(.65,-17),(1.49,-8),(2.15,-5),(4,-4.5),
          (10.2,-4.5),(12,-5),(16.5,-5),(20.5,-6),(22.4,-9),(24.1,-9),
          (25.7,-5.7),(28,-5),(38,-4.5),(42.8,-4.5),(44,-6.5),
          (44.9,-11),(45.55,-26),(45.91,-76),(46,-95)]
music *= (10 ** (np.interp(t, *zip(*levels)) / 20))[:, None]
paper = decode("paper.mp3", "highpass=f=190,lowpass=f=3400,acompressor=threshold=0.04:ratio=3:attack=0.2:release=50")
mix = music.copy()
start = round(.51 * RATE)
count = round(.53 * RATE)
edge = np.interp(np.arange(count) / RATE, [0,.04,.33,.53], [0,1,1,0])
mix[round(.11*RATE):round(.11*RATE)+count] += paper[start:start+count] * (edge * 2.5)[:, None]
export("music.wav", music)
export("mix.wav", mix)
