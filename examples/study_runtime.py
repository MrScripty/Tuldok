"""Check the dependencies shared by the three reference trainers during preparation."""
from importlib import metadata
import sys


def training_packages(cuda, *extra):
    import torch

    version = metadata.version('torch')
    if not cuda and '+cpu' not in version:
        raise ValueError('Prepare CPU profiles with CPU-only PyTorch.')
    if cuda and not torch.version.cuda:
        raise ValueError('Prepare the GPU study with a CUDA build of PyTorch.')
    try:
        from safetensors.torch import save_file  # noqa: F401
    except ImportError as exc:
        raise ValueError(
            f'Cannot import safetensors.torch.save_file ({exc}). Install safetensors[torch] '
            'in the training interpreter with the selected PyTorch build, then prepare again.'
        ) from exc
    pins = {name: metadata.version(name) for name in ('numpy', 'safetensors', *extra)}
    pins['torch'] = version
    # The 0.7 writer imports packaging. The 0.8 writer no longer needs it.
    if 'packaging.version' in sys.modules:
        from packaging.requirements import Requirement

        for requirement in map(Requirement, metadata.requires('safetensors') or ()):
            if requirement.name.lower() != 'packaging':
                continue
            if not requirement.marker or requirement.marker.evaluate({'extra': 'torch'}):
                pins['packaging'] = metadata.version('packaging')
    return pins
