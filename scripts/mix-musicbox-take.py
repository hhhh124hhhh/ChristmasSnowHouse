"""Reconstruct the game audio on an ADB screenrecord from its event log."""
import argparse
from datetime import datetime
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('take', type=Path, help='MP4 from record-musicbox.py')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    lines = args.take.with_suffix('.log').read_text(encoding='utf-8').splitlines()
    clips = []
    for line in lines:
        event = re.search(r'\bNorthlight: (Ribbon pulled|MusicBox (?:touch [012]|caught \d+|finale|wish))', line)
        if event:
            stamp = datetime.strptime(line.split()[1], '%H:%M:%S.%f')
            clips.append((stamp, event[1]))
    if not clips or clips[0][1] != 'Ribbon pulled' or not any(event == 'MusicBox wish' for _, event in clips):
        parser.error('The take log must contain the opening and wish reveal')

    # The opening animation starts around 2.1 seconds into the calibrated take.
    origin = clips[0][0]
    assets = Path(__file__).resolve().parents[1] / 'app/src/main/res/raw'
    sounds = {
        'Ribbon pulled': [('stardust', .32), ('wishbell', .34)],
        'MusicBox touch 0': [('hearth', .65)],
        'MusicBox touch 1': [('carousel', .44), ('train_whistle', .30)],
        'MusicBox touch 2': [('whalesong', .52)],
        'MusicBox finale': [('wishbell', .44)],
        'MusicBox wish': [('wishbell', .60)],
    }
    command = ['ffmpeg', '-n', '-v', 'error', '-i', str(args.take)]
    filters = []
    for stamp, event in clips:
        offset = round(1000 * (2.1 + (stamp - origin).total_seconds() % 86400))
        cues = sounds.get(event, [('whalesong', .29), ('train_whistle', .17)])
        if event == 'MusicBox caught 5':
            cues += [('wishbell', .48)]
        for name, gain in cues:
            if name == 'stardust':
                command += ['-stream_loop', '-1']
            command += ['-i', str(next(assets.glob(f'{name}.*'))) ]
            index = len(filters) + 1
            filters.append(f'[{index}:a]aformat=sample_rates=48000:channel_layouts=stereo,'
                           f'volume={gain},adelay={offset}:all=1[a{index}]')
    inputs = ''.join(f'[a{index}]' for index in range(1, len(filters) + 1))
    filters.append(f'{inputs}amix=inputs={len(filters)}:normalize=0,alimiter=limit=0.9:level=0[mix]')
    command += ['-filter_complex', ';'.join(filters), '-map', '0:v:0', '-map', '[mix]',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest',
                '-movflags', '+faststart', str(args.output)]
    subprocess.run(command, check=True)


if __name__ == '__main__':
    main()
