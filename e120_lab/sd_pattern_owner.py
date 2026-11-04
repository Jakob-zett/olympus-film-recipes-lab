"""Verify the copied-Main-DATA owner of the original E120 SD pattern array."""
import argparse, hashlib, json, struct
from pathlib import Path

from e120_lab import initialization_probe
from e120_lab.lab import sha

BASE = 0x60021020
SHA = "309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39"
SRC, DST, LENGTH = 0x601D0000, 0x615DC540, 0x1F4CC
RECORD = 0x60F6EA70

def run(path):
    image = Path(path).read_bytes()
    assert len(image) == 21364672 and hashlib.sha256(image).hexdigest() == SHA
    runtime, startup = initialization_probe.startup_data(image)
    assert startup["source_flash"] == "0x404af000"
    assert startup["destination_alias"] == "0xa15dc540"
    assert startup["runtime_start"] == "0x615dc540"
    assert startup["source_flat_start"] == "0x601d0000"
    assert startup["source_flat_end"] == "0x601ef4cc"
    assert startup["bytes"] == LENGTH
    runtime_end = DST + len(runtime)
    assert runtime_end == 0x615FBA0C
    record = struct.unpack_from("<7I", image, RECORD - BASE)
    assert record[4:7] == (0x615F949C, 4, 1)
    source_array = SRC + (record[4] - DST)
    assert source_array == 0x601ECF5C
    target_offset = record[4] - DST
    assert 0 <= target_offset and target_offset + record[5] * 4 <= len(runtime)
    copied_words = runtime[target_offset:target_offset + record[5] * 4]
    flat_words = image[source_array - BASE:source_array - BASE + record[5] * 4]
    assert copied_words == flat_words
    pointers = struct.unpack("<4I", copied_words)
    patterns = [image[p - BASE:p - BASE + 11].decode("ascii") for p in pointers]
    assert patterns == ["E120????BIN", "G120????BIN", "H120????BIN", "W120????BIN"]
    source_hashes = {}
    for candidate in (Path(__file__), Path(initialization_probe.__file__),
                      initialization_probe.ROOT / "e120_lab/pipeline_probe.py",
                      initialization_probe.ROOT / "e120_lab/native_probe.py",
                      initialization_probe.ENGINE,
                      initialization_probe.ROOT / "tools/penf_emulator.py"):
        source_hashes[str(candidate.relative_to(initialization_probe.ROOT))] = sha(candidate.read_bytes())
    return {"passed": True, "main_sha256": SHA, "source": hex(SRC),
            "destination": hex(DST), "length": hex(LENGTH),
            "destination_end_exclusive": hex(runtime_end), "record": hex(RECORD),
            "source_array": hex(source_array), "pointers": [hex(x) for x in pointers],
            "patterns": patterns, "probe_completed": True,
            "startup_data": startup, "runtime_sha256": sha(runtime),
            "copied_array_matches_flat_source": True,
            "camera_accessed": False, "firmware_exported": False,
            "native_tuple_proof": True, "storage_service_executed": False,
            "physical_activation_proven": False, "physical_recovery_proven": False,
            "source_sha256": source_hashes}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("--out")
    args = ap.parse_args(); result = run(args.image)
    if args.out: Path(args.out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
