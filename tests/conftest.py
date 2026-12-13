"""Shared fixtures and mocked Linux outputs for SpecSage AI tests."""

import json

import pytest

SAMPLE_LSCPU_JSON = json.dumps(
    {
        "lscpu": [
            {"field": "Architecture:", "data": "x86_64"},
            {"field": "CPU(s):", "data": "16"},
            {"field": "Thread(s) per core:", "data": "2"},
            {"field": "Core(s) per socket:", "data": "8"},
            {"field": "Socket(s):", "data": "1"},
            {"field": "Vendor ID:", "data": "AuthenticAMD"},
            {"field": "Model name:", "data": "AMD Ryzen 7 7840HS w/ Radeon 780M Graphics"},
            {"field": "CPU max MHz:", "data": "5137.0000"},
            {"field": "CPU min MHz:", "data": "400.0000"},
            {"field": "L1d cache:", "data": "256 KiB (8 instances)"},
            {"field": "L1i cache:", "data": "256 KiB (8 instances)"},
            {"field": "L2 cache:", "data": "8 MiB (8 instances)"},
            {"field": "L3 cache:", "data": "16 MiB (1 instance)"},
            {"field": "Virtualization:", "data": "AMD-V"},
            {"field": "Flags:", "data": "fpu vme de avx avx2 svm aes sse4_2"},
        ]
    }
)

SAMPLE_PROC_CPUINFO = """processor\t: 0
vendor_id\t: GenuineIntel
model name\t: Intel(R) Core(TM) i7-13700H
cpu MHz\t\t: 2400.000
core id\t\t: 0
physical id\t: 0
cpu cores\t: 2
flags\t\t: fpu vme avx avx2 vmx aes

processor\t: 1
vendor_id\t: GenuineIntel
model name\t: Intel(R) Core(TM) i7-13700H
cpu MHz\t\t: 2600.000
core id\t\t: 1
physical id\t: 0
cpu cores\t: 2
flags\t\t: fpu vme avx avx2 vmx aes
"""

SAMPLE_PROC_MEMINFO = """MemTotal:       16000000 kB
MemFree:         4000000 kB
MemAvailable:   10000000 kB
Buffers:          500000 kB
Cached:          4500000 kB
SwapTotal:       4194304 kB
SwapFree:        4194304 kB
"""

SAMPLE_FREE_B = """               total        used        free      shared  buff/cache   available
Mem:     16384000000  5120000000  4096000000   256000000  7168000000 10240000000
Swap:     4294967296           0  4294967296
"""

SAMPLE_DMIDECODE_MEMORY = """# dmidecode 3.5
Getting SMBIOS data from sysfs.
SMBIOS 3.5.0 present.

Handle 0x0010, DMI type 16, 23 bytes
Physical Memory Array
\tLocation: System Board Or Motherboard
\tUse: System Memory
\tMaximum Capacity: 64 GB
\tNumber Of Devices: 2

Handle 0x0011, DMI type 17, 92 bytes
Memory Device
\tTotal Width: 64 bits
\tSize: 16 GB
\tForm Factor: SODIMM
\tLocator: DIMM 0
\tBank Locator: P0 CHANNEL A
\tType: DDR5
\tSpeed: 5600 MT/s
\tManufacturer: Micron Technology
\tConfigured Memory Speed: 5600 MT/s

Handle 0x0012, DMI type 17, 92 bytes
Memory Device
\tTotal Width: Unknown
\tSize: No Module Installed
\tForm Factor: SODIMM
\tLocator: DIMM 1
\tBank Locator: P0 CHANNEL B
\tType: Unknown
"""

SAMPLE_LSPCI_NNK = """01:00.0 3D controller [0302]: NVIDIA Corporation AD107M [GeForce RTX 4060 Max-Q / Mobile] [10de:28e0] (rev a1)
\tSubsystem: Lenovo Device [17aa:3c12]
\tKernel driver in use: nvidia
02:00.0 Non-Volatile memory controller [0108]: Samsung Electronics Co Ltd NVMe SSD Controller PM9A1 [144d:a80a]
\tSubsystem: Samsung Electronics Co Ltd Device [144d:a801]
\tKernel driver in use: nvme
05:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Phoenix1 [1002:15bf] (rev c2)
\tSubsystem: Lenovo Device [17aa:3805]
\tKernel driver in use: amdgpu
"""

SAMPLE_LSBLK_JSON = json.dumps(
    {
        "blockdevices": [
            {
                "name": "nvme0n1",
                "model": "SAMSUNG MZVL21T0HCLR",
                "size": 1024209543168,
                "rota": False,
                "tran": "nvme",
                "type": "disk",
                "rm": False,
                "mountpoints": [None],
                "children": [
                    {"name": "nvme0n1p1", "mountpoints": ["/boot/efi"]},
                    {"name": "nvme0n1p2", "mountpoints": ["/"]},
                ],
            },
            {
                "name": "sda",
                "model": "Crucial MX500 SSD",
                "size": 500107862016,
                "rota": False,
                "tran": "sata",
                "type": "disk",
                "rm": False,
                "mountpoints": ["/mnt/data"],
            },
        ]
    }
)


@pytest.fixture
def linux_platform(monkeypatch):
    monkeypatch.setattr("platform.system", lambda: "Linux")
