# Lấy thư viện đọc và giọng Ngọc Huyền lúc dựng APK (không để file nặng trong mã nguồn).
import json, shutil, tarfile, urllib.request
from pathlib import Path
import onnx

app = Path('android/app')
out = app / 'src/main/assets/giong'
out.mkdir(parents=True, exist_ok=True)
(app / 'libs').mkdir(exist_ok=True)
sherpa = 'https://github.com/k2-fsa/sherpa-onnx/releases/download'
voice = 'https://github.com/ronvotri/book-votrivalley/releases/download/giong-ngochuyen-v0.1/vi-ngochuyen-thunghiem.onnx'
get = urllib.request.urlretrieve
get(f'{sherpa}/v1.12.28/sherpa-onnx-static-link-onnxruntime-1.12.28.aar', app / 'libs/sherpa-onnx.aar')
get(voice, 'model.onnx')
get(voice + '.json', 'model.json')
get(f'{sherpa}/tts-models/espeak-ng-data.tar.bz2', 'espeak.tar.bz2')
with tarfile.open('espeak.tar.bz2') as archive:
    archive.extractall(out)
for dictionary in (out / 'espeak-ng-data').glob('*_dict'):
    if dictionary.name not in ('vi_dict', 'en_dict'):
        dictionary.unlink()

config = json.load(open('model.json', encoding='utf-8'))
with open(out / 'tokens.txt', 'w', encoding='utf-8') as tokens:
    for symbol, ids in config['phoneme_id_map'].items():
        if len(symbol) != 1:  # ký hiệu ghép (aɪ, oʊ...) thư viện không nhận, tiếng Việt không dùng
            continue
        tokens.write(f'{symbol} {ids[0]}\\n')
model = onnx.load('model.onnx')
for key, value in {'model_type': 'vits', 'comment': 'piper', 'language': 'Vietnamese', 'voice': 'vi',
                   'has_espeak': 1, 'n_speakers': 1, 'sample_rate': 22050}.items():
    entry = model.metadata_props.add()
    entry.key, entry.value = key, str(value)
onnx.save(model, out / 'model.onnx')
print('xong', sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) // 1000000, 'MB')
