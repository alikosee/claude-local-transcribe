import benchmark


def test_parse_nvidia_smi_takes_the_largest_value():
    assert benchmark.parse_nvidia_smi("1234\n") == 1234
    assert benchmark.parse_nvidia_smi("512\n2048\n") == 2048
    assert benchmark.parse_nvidia_smi("") is None
    assert benchmark.parse_nvidia_smi("[N/A]\n") is None


def test_peak_memory_of_this_process_is_positive():
    assert benchmark.peak_memory_bytes() > 1_000_000


def test_format_row():
    result = {
        "model": "small",
        "device": "cpu",
        "compute_type": "int8",
        "language": "tr",
        "duration": 125.0,
        "load_seconds": 1.25,
        "transcribe_seconds": 50.0,
        "peak_ram_bytes": 1_480_000_000,
    }
    row = benchmark.format_row(result, peak_vram_mib=None)
    assert row == "| small | cpu/int8 | tr | 02:05 | 1.2 s | 50.0 s | 0.40 | 1480 MB | - |"


def test_format_row_with_vram():
    result = {
        "model": "large-v3",
        "device": "cuda",
        "compute_type": "float16",
        "language": "tr",
        "duration": 60.0,
        "load_seconds": 3.0,
        "transcribe_seconds": 6.0,
        "peak_ram_bytes": 2_000_000_000,
    }
    assert benchmark.format_row(result, peak_vram_mib=4321).endswith(
        "| 0.10 | 2000 MB | 4321 MiB |"
    )


def test_header_matches_row_columns():
    assert benchmark.TABLE_HEADER.splitlines()[0].count("|") == benchmark.format_row(
        {
            "model": "m",
            "device": "cpu",
            "compute_type": "int8",
            "language": "en",
            "duration": 1.0,
            "load_seconds": 1.0,
            "transcribe_seconds": 1.0,
            "peak_ram_bytes": 1,
        },
        peak_vram_mib=None,
    ).count("|")
