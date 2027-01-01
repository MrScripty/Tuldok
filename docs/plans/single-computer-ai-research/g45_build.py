"""Local G45 experiment only. Print the digest of one new, private CPU build."""
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import platform
import subprocess
import sys
import sysconfig

import torch


def binary(directory):
    if (sys.implementation.name != 'cpython' or sys.version_info[:3] != (3, 12, 3)
            or sys.platform != 'linux' or platform.machine() != 'x86_64'
            or torch.__version__ != '2.14.0+cpu'):
        raise RuntimeError('Requires Linux x86-64, CPython 3.12.3 and torch 2.14.0+cpu.')
    return directory / ('_g45_storage' + sysconfig.get_config_var('EXT_SUFFIX'))


def digest(path):
    with path.open('rb') as source:
        return file_digest(source, 'sha256').hexdigest()


def load(directory, expected):
    path = binary(directory)
    if digest(path) != expected:
        raise ValueError('Unexpected G45 binary digest.')
    spec = spec_from_file_location('_g45_storage', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.read


def build(directory):
    path = binary(directory)
    root = Path(torch.__file__).parent
    if subprocess.check_output(['g++', '-dumpversion'], text=True).strip() != '13':
        raise RuntimeError('Use GCC 13.')
    directory.mkdir(mode=0o700)
    subprocess.run([
        'g++', '-shared', '-fPIC', '-std=c++20', '-O2', '-fvisibility=hidden',
        f'-D_GLIBCXX_USE_CXX11_ABI={int(torch.compiled_with_cxx11_abi())}',
        '-I' + sysconfig.get_path('include'), f'-I{root}/include',
        f'-I{root}/include/torch/csrc/api/include', Path(__file__).with_name('g45_storage.cpp'),
        f'-L{root}/lib', '-ltorch_python', '-ltorch_cpu', '-lc10', '-o', path,
    ], check=True)
    print(digest(path))


if __name__ == '__main__':
    build(Path(sys.argv[1]).absolute())
