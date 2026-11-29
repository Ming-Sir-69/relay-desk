#!/bin/sh
# Downloads the CC0 VCSL samples used by score.py, pinned to one upstream commit.
set -eu
cd "$(dirname "$0")"
REV=c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e
BASE="https://raw.githubusercontent.com/sgossner/VCSL/$REV"
mkdir -p samples/ep samples/kit

get() {
  dest="$1"; src="$2"
  [ -s "$dest" ] && return 0
  url="$BASE/$(printf '%s' "$src" | sed 's/ /%20/g; s/,/%2C/g; s/#/%23/g')"
  curl -sfL "$url" -o "$dest"
}

get samples/VCSL-LICENSE LICENSE
for n in C E G#; do
  for o in 2 3 4 5; do
    for v in 1 2 3; do
      f="FMPiano_${n}${o}_vl${v}.wav"
      get "samples/ep/$(printf '%s' "$f" | sed 's/#/s/')" "Electrophones/TX81Z/FM Piano/$f"
    done
  done
done

M="Membranophones/Struck Membranophones"
I="Idiophones/Struck Idiophones"
for f in BDrumNew_hit_v3_rr1_Sum BDrumNew_hit_v3_rr2_Sum BDrumNew_hit_v5_rr1_Sum BDrumNew_hit_v5_rr2_Sum; do
  get "samples/kit/$f.wav" "$M/Bass Drum 1/$f.wav"
done
for f in Snare3M_HitSN_v2_rr1_Mid Snare3M_HitSN_v2_rr2_Mid Snare3M_HitSN_v3_rr1_Mid Snare3M_HitSN_v3_rr2_Mid \
         Snare3M_HitSN_v4_rr1_Mid Snare3M_HitSN_v4_rr2_Mid Snare3M_HitSN_v5_rr1_Mid Snare3M_HitSN_v5_rr2_Mid \
         Snare3M_Xstick_v2_rr1_Mid Snare3M_Xstick_v2_rr2_Mid Snare3M_taps_v4_rr1_Mid Snare3M_taps_v4_rr2_Mid; do
  get "samples/kit/$f.wav" "$M/Snare Drum, Modern 2/$f.wav"
done
for f in Cajon_hit1_mp_rr1 Cajon_hit1_mp_rr2 Cajon_hit1_f_rr1 Cajon_hit1_f_rr2; do
  get "samples/kit/$f.wav" "$I/Cajon/$f.wav"
done
for f in HiHat_HitC_v1_rr1_Mid HiHat_HitC_v1_rr2_Mid HiHat_HitC_v2_rr1_Mid HiHat_HitC_v2_rr2_Mid \
         HiHat_HitC_v3_rr1_Mid HiHat_HitC_v3_rr2_Mid HiHat_Close_rr1_Mid HiHat_Close_rr2_Mid HiHat_HitOC_rr5_Mid; do
  get "samples/kit/$f.wav" "$I/Hi-Hat Cymbal/$f.wav"
done
for f in Mid_ShakerDouble_Down_rr1 Mid_ShakerDouble_Down_rr2 Mid_ShakerDouble_Up_rr1 Mid_ShakerDouble_Up_rr2 \
         Mid_ShakerLowFaster_Down_rr1 Mid_ShakerLowFaster_Up_rr1; do
  get "samples/kit/$f.wav" "$I/Shaker, Small/$f.wav"
done
echo "samples ready"
