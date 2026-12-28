"""Isolated read-only NVML helper. Each dot on stdin requests one bounded JSON line."""
import json
import sys


def sample(nvml, device):
    memory = nvml.nvmlDeviceGetMemoryInfo(device)
    processes = nvml.nvmlDeviceGetComputeRunningProcesses(device)
    if len(processes) > 512:
        return {'error': 'inventory'}
    try:
        utilization = nvml.nvmlDeviceGetUtilizationRates(device).gpu
    except nvml.NVMLError_NotSupported:
        utilization = None
    return {'total': memory.total, 'free': memory.free, 'utilization': utilization,
            'compute': [[row.pid, row.usedGpuMemory] for row in processes]}


def serve(nvml):
    nvml.nvmlInit()
    try:
        if nvml.nvmlDeviceGetCount() != 1:
            return 'inventory'
        device = nvml.nvmlDeviceGetHandleByIndex(0)
        try:
            if nvml.nvmlDeviceGetMigMode(device)[0]:
                return 'inventory'
        except nvml.NVMLError_NotSupported:
            pass
        while sys.stdin.buffer.read(1) == b'.':
            reading = sample(nvml, device)
            print(json.dumps(reading, allow_nan=False), flush=True)
            if 'error' in reading:
                return
    finally:
        nvml.nvmlShutdown()


def main():
    try:
        import pynvml
    except ImportError:
        error = 'missing'
    else:
        try:
            error = serve(pynvml)
        except Exception:
            # Device errors can contain local system details. Only return the category.
            error = 'driver'
    if error:
        print(json.dumps({'error': error}), flush=True)


if __name__ == '__main__':
    main()
