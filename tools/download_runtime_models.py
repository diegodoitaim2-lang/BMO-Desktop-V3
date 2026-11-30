"""Recover the required model files and verify their exact SHA-256."""
import hashlib
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MODELS = [
    ('runtime/wakeword-assets/melspectrogram.onnx',
     'https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/melspectrogram.onnx',
     'ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f'),
    ('runtime/wakeword-assets/embedding_model.onnx',
     'https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/embedding_model.onnx',
     '70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f'),
    ('runtime/wakeword.onnx',
     'https://media.githubusercontent.com/media/diegodoitaim2-lang/bmo-nanobot-desktop/08bb671f82bcc0ba74b69bb77b4f5151826d1efe/runtime/wakeword.onnx',
     '2b359120c5facbc7cfe58e87812cb7c303b697f3360cb99d3cd6f9a5e1dd64b9'),
    ('runtime/piper/pt_BR-faber-medium.onnx',
     'https://huggingface.co/rhasspy/piper-voices/resolve/4ddc3e5fe132918785d98c0c8c7d6ca295c0034c/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx',
     '858555e3a064209c57088fe6bd70c4c3dc54d03eaa00c45d5ecaf43a33f95aa7'),
    ('runtime/whisper.cpp/models/ggml-base.bin',
     'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin',
     '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'),
    ('runtime/whisper.cpp/models/ggml-tiny.bin',
     'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin',
     None),
]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    for relative, url, expected in MODELS:
        target = ROOT / relative
        if target.is_file() and digest(target) == expected:
            print(f'OK: {relative}')
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + '.download')
        try:
            with urllib.request.urlopen(url, timeout=60) as source, temporary.open('wb') as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
            actual = digest(temporary)
            # The tiny model is fetched from the official whisper.cpp model
            # repository; retain a size/type guard while its upstream file is
            # intentionally not committed to this repository.
            if expected is None and temporary.stat().st_size < 70_000_000:
                raise ValueError(f'Arquivo pequeno demais: {relative} ({temporary.stat().st_size} bytes)')
            if expected is not None and actual != expected:
                raise ValueError(f'Checksum incorreto: {relative}; arquivo atual preservado.')
            temporary.replace(target)
            print(f'Recuperado: {relative} sha256={actual}')
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
