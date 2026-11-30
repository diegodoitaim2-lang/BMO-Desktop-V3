"""Recover the required model files and verify their exact SHA-256."""
import hashlib
from pathlib import Path
import tempfile
import urllib.request
from http.client import HTTPException

ROOT = Path(__file__).resolve().parents[1]
MODELS = [
    ('runtime/wakeword-assets/melspectrogram.onnx',
     'https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/melspectrogram.onnx',
     'ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f'),
    ('runtime/wakeword-assets/embedding_model.onnx',
     'https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/embedding_model.onnx',
     '70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f'),
    ('runtime/wakeword.onnx',
     None,  # Provide a verified local copy; never initiate GitHub LFS traffic.
     '2b359120c5facbc7cfe58e87812cb7c303b697f3360cb99d3cd6f9a5e1dd64b9'),
    ('runtime/piper/pt_BR-faber-medium.onnx',
     'https://huggingface.co/rhasspy/piper-voices/resolve/4ddc3e5fe132918785d98c0c8c7d6ca295c0034c/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx',
     '858555e3a064209c57088fe6bd70c4c3dc54d03eaa00c45d5ecaf43a33f95aa7'),
    ('runtime/whisper.cpp/models/ggml-base.bin',
     'https://huggingface.co/ggerganov/whisper.cpp/resolve/fb5ed9369c26eaf08392504d8446da431e0fffb9/ggml-base.bin',
     '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'),
    ('runtime/whisper.cpp/models/ggml-tiny.bin',
     'https://huggingface.co/ggerganov/whisper.cpp/resolve/fb5ed9369c26eaf08392504d8446da431e0fffb9/ggml-tiny.bin',
     'be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21'),
]


def digest(path):
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            checksum.update(chunk)
    return checksum.hexdigest()


def recover(target, url, expected):
    if target.is_file() and digest(target) == expected:
        return 'OK'
    if url is None:
        raise ValueError(f'Forneça uma cópia local com SHA-256 {expected}')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        temporary = Path(temp.name)
    try:
        with urllib.request.urlopen(url, timeout=60) as source, temporary.open('wb') as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)
        if digest(temporary) != expected:
            raise ValueError('Checksum incorreto; arquivo atual preservado.')
        temporary.replace(target)
        return 'Recuperado'
    finally:
        temporary.unlink(missing_ok=True)


def main():
    failed = False
    for relative, url, expected in MODELS:
        try:
            print(f'{recover(ROOT / relative, url, expected)}: {relative}')
        except (OSError, HTTPException, ValueError) as error:
            failed = True
            print(f'BLOQUEADO: {relative}: {error}')
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
