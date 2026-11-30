"""Check required Windows assets and the exact SHA-256 of runtime models."""
from pathlib import Path
import sys

from download_runtime_models import MODELS, digest

ROOT = Path(__file__).resolve().parents[1]


def usable(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return False
    with path.open('rb') as stream:
        return not stream.read(128).startswith(b'version https://git-lfs.github.com/spec/v1')


REQUIRED_FILES = (
    'build-support/icon.ico',
    'build-support/electron-installer.nsh',
    'build-support/redist/vc_redist.x64.exe',
    'runtime/piper/piper/piper.exe',
    'runtime/piper/pt_BR-faber-medium.onnx.json',
    'runtime/whisper.cpp/systems-go-16k.wav',
    'runtime/whisper.cpp/Vulkan/whisper-cli.exe',
    'runtime/whisper.cpp/Vulkan/whisper.dll',
    'runtime/whisper.cpp/Vulkan/ggml.dll',
    'runtime/whisper.cpp/Vulkan/ggml-base.dll',
    'runtime/whisper.cpp/Vulkan/ggml-cpu.dll',
    'runtime/whisper.cpp/Vulkan/ggml-vulkan.dll',
    'runtime/whisper.cpp/Win32/Release/whisper-cli.exe',
    'runtime/whisper.cpp/Win32/Release/whisper-cli-cpu.exe',
)


def main() -> int:
    missing = [name for name in REQUIRED_FILES if not usable(ROOT / name)]
    for relative, _, checksum in MODELS:
        path = ROOT / relative
        if not usable(path) or digest(path) != checksum:
            missing.append(relative)
    if missing:
        print('BLOQUEADO: insumos ausentes, vazios, com SHA-256 incorreto ou representados por ponteiros Git LFS:')
        print('\n'.join(missing))
        return 1
    print('Arquivos obrigatorios presentes. Execucao e qualidade de voz ainda exigem Windows.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
