"""Verify a freshly packaged official GNU archive against its complete Git tree.

SPDX-License-Identifier: MIT
The source tree is identical to upstream's pinned commit, but its compressed
archive hash changed. This additional check qualifies the new archive without
removing the upstream stock-source checks or misreporting the old archive hash.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from e120_lab.lab import ROOT, require, sha

REVISION = "87ffb882e0f4d73401a0746177ffabb8e8bbe4ac"
TREE = "059d50a3cc76bd13dc10f21023863674e6da515c"
ARCHIVE_SHA = "afec66cf3187901df8faef4c970178f6791ceacb2de5ba5d96f0a2e1317169f8"


def git_object(kind, data):
    return hashlib.sha1(kind + b" " + str(len(data)).encode() + b"\0" + data).digest()


def git_tree(node):
    entries = []
    for name, value in node.items():
        directory = isinstance(value, dict)
        mode, digest = (b"40000", git_tree(value)) if directory else value
        entries.append((name.encode() + (b"/" if directory else b""),
                        mode + b" " + name.encode() + b"\0" + digest))
    return git_object(b"tree", b"".join(content for _, content in sorted(entries)))


def verify_archive(path):
    require(sha(path.read_bytes()) == ARCHIVE_SHA, "Unqualified GNU archive hash")
    root = {}
    with tarfile.open(path) as archive:
        for member in archive:
            parts = member.name.rstrip("/").split("/")
            require(all(p not in ("", ".", "..") for p in parts), "Invalid archive path")
            if member.isdir():
                continue
            node = root
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            require(parts[-1] not in node, "Duplicate archive member")
            if member.issym():
                data, mode = member.linkname.encode(), b"120000"
            elif member.isfile():
                data = archive.extractfile(member).read()
                mode = b"100755" if member.mode & 0o111 else b"100644"
            else:
                raise ValueError("Unexpected GNU archive member type")
            node[parts[-1]] = mode, git_object(b"blob", data)
    actual = git_tree(root).hex()
    require(actual == TREE, "Archive does not reproduce the pinned official Git tree")
    return {"commit": REVISION, "tree_sha1": actual, "archive_sha256": ARCHIVE_SHA,
            "all_git_file_bytes_modes_and_symlinks_verified": True,
            "official_commit_metadata": f"https://gnu.googlesource.com/binutils-gdb/+/{REVISION}?format=JSON"}


def portable_module_recipe(text):
    old = r"/^sim_install_/{s/^\(sim_install_[a-z_0-9A-Z]*\).*/\1/;p}"
    new = old.replace(";p}", ";p;}")
    require(text.count(old) + text.count(new) == 1, "Unexpected module-generator recipe")
    return text.replace(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--build", choices=("emulator", "disassembler", "assembler"))
    args = parser.parse_args()
    report = verify_archive(args.archive)
    # A conservative host limit avoids empty sysctl-derived values in restricted macOS runs.
    os.environ.setdefault("lt_cv_sys_max_cmd_len", "32768")
    print(json.dumps(report, indent=2), flush=True)
    if args.build == "emulator":
        sys.path.insert(0, str(ROOT / "tools"))
        import build_mn103_emulator as build
        require(build.REVISION == REVISION, "Upstream source revision changed")
        build.ARCHIVE_SHA256 = ARCHIVE_SHA
        sys.argv = ["build_mn103_emulator.py", "--archive", str(args.archive.resolve()), "--jobs", "4"]
        build.main()
        # GNU's generator lacks a terminator required by BSD sed. Its pipeline
        # otherwise silently creates an empty module list (zero initialized CPUs).
        # Repair the generated Makefile, leaving GNU source and CPU semantics alone.
        makefile = build.BUILD / "sim/Makefile"
        text = makefile.read_text()
        updated = portable_module_recipe(text)
        if updated != text:
            makefile.write_text(updated)
        build.run(["make", "-f", "Makefile", "-f", "penf-harness.mk", "../penf-mn103", "V=1"],
                  build.BUILD / "host-repair-build.log", build.BUILD / "sim")
        modules = (build.BUILD / "sim/mn10300/modules.c").read_text()
        require("sim_install_engine," in modules, "Native engine initialization module missing")
        manifest_path = build.BUILD / "penf-build.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["sha256"]["toolchains/mn103-gnu-build/penf-mn103"] = sha((build.BUILD / "penf-mn103").read_bytes())
        manifest["host_adjustments"] = {"bsd_sed_module_generator_terminator": True,
                                        "archive_tree_verification": report,
                                        "wrapper_sha256": sha(Path(__file__).read_bytes())}
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    elif args.build in ("disassembler", "assembler"):
        source = ROOT / "toolchains/mn103-gnu-src"
        require((source / ".penf-source.json").is_file(), "Run the verified emulator build first to extract sources")
        proof = json.loads((source / ".penf-source.json").read_text())
        require(proof == {"revision": REVISION, "archive_sha256": ARCHIVE_SHA}, "Unexpected extracted source provenance")
        target = ROOT / ("toolchains/mn103-preset-build" if args.build == "assembler"
                         else "toolchains/mn103-disasm-build")
        target.mkdir(exist_ok=True)
        options = ["--target=mn10300-elf", "--disable-gdb", "--disable-gdbserver", "--disable-sim",
                   "--disable-gprof", "--disable-gprofng",
                   "--disable-nls", "--disable-werror", "--disable-libctf", "--disable-gold", "--disable-shared"]
        if args.build == "disassembler":options.extend(("--disable-gas", "--disable-ld"))
        if not (target / "Makefile").exists():
            with (target / "configure.log").open("w") as log:
                subprocess.run([str(source / "configure"), *options], cwd=target, stdout=log,
                               stderr=subprocess.STDOUT, check=True)
        with (target / "build.log").open("w") as log:
            targets = ["all-gas", "all-ld"] if args.build == "assembler" else ["all-binutils"]
            subprocess.run(["make", "-j4", *targets, "MAKEINFO=true"], cwd=target,
                           stdout=log, stderr=subprocess.STDOUT, check=True)


if __name__ == "__main__":
    main()
