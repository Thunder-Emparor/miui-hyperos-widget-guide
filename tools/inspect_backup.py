#!/usr/bin/env python3
"""Read-only inspector for a MIUI / HyperOS System launcher backup.

Usage:
    python3 tools/inspect_backup.py <backup.zip | backup-folder>

It never modifies the backup. It reports:
  * zip / folder contents
  * where the tar archive starts inside the .bak (after the text header)
  * widget bundles found under d_f/maml/res/0/
  * placed MAML widget rows in the Classic and Drawer launcher databases
  * whether descript.xml size fields agree with the actual package
  * basic checks: tar alignment/EOF, database integrity, placed rows
    pointing at bundles that exist
"""
import io
import pathlib
import re
import sqlite3
import sys
import tempfile
import zipfile

APP = "apps/com.miui.home"
RES = f"{APP}/d_f/maml/res/0"


def load_backup(path):
    """Return (bak_bytes, descript_text) from a zip file or a folder."""
    p = pathlib.Path(path)
    if p.is_dir():
        baks = sorted(p.glob("*.bak"))
        desc = p / "descript.xml"
        if len(baks) != 1 or not desc.exists():
            raise SystemExit(f"expected exactly one .bak and descript.xml in {p}")
        return baks[0].read_bytes(), desc.read_text(encoding="utf-8", errors="replace")
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        print("zip contents:", names)
        bad = z.testzip()
        print("zip test:", "ok" if bad is None else f"corrupt entry {bad}")
        bak_name = [n for n in names if n.endswith(".bak")]
        if len(bak_name) != 1 or "descript.xml" not in names:
            raise SystemExit("zip must contain exactly one .bak and descript.xml")
        return z.read(bak_name[0]), z.read("descript.xml").decode("utf-8", "replace")


def parse_tar(tar):
    """Parse a tar byte string into {path: data}; raise ValueError if invalid."""
    if len(tar) % 512 or tar[-1024:] != b"\x00" * 1024:
        raise ValueError("tar is not 512-aligned or lacks the 1024 zero EOF bytes")
    entries, off, pending = {}, 0, None
    while off < len(tar) - 1024:
        h = tar[off:off + 512]
        if h == b"\x00" * 512:
            break
        name = h[0:100].split(b"\x00")[0].decode()
        prefix = h[345:500].split(b"\x00")[0].decode()
        full = f"{prefix}/{name}" if prefix else name
        size = int((h[124:136].split(b"\x00")[0].strip() or b"0"), 8)
        typ = h[156:157].decode()
        data = tar[off + 512:off + 512 + size]
        if typ == "x":  # pax extended header carries the real long path
            m = re.search(rb" path=(.+)\n", data)
            pending = m.group(1).decode() if m else None
        else:
            entries[pending or full] = data
            pending = None
        off += 512 + ((size + 511) // 512) * 512
    if off != len(tar) - 1024:
        raise ValueError(f"tar walk ended at {off}, expected {len(tar) - 1024}")
    return entries


def split_bak(bak):
    """Find the tar start: try the offset after each of the first 20 newlines."""
    pos = 0
    for lines in range(1, 21):
        pos = bak.find(b"\n", pos) + 1
        if pos == 0:
            break
        try:
            return lines, bak[:pos], parse_tar(bak[pos:])
        except ValueError:
            continue
    raise SystemExit("could not find a valid tar archive inside the .bak")


def check_databases(entries, bundles):
    problems = []
    for path in sorted(p for p in entries if p.endswith(".db") and "launcher" in p):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            f.write(entries[path])
            fn = f.name
        con = sqlite3.connect(f"file:{fn}?mode=ro", uri=True)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        print(f"\n{path}  ({len(entries[path]):,} bytes, integrity: {ok})")
        if ok != "ok":
            problems.append(f"{path}: integrity_check = {ok}")
        try:
            rows = con.execute(
                "SELECT _id, title, screen, cellX, cellY, spanX, spanY,"
                " appWidgetId, product_id FROM favorites"
                " WHERE itemType = 19 ORDER BY screen, cellY, cellX"
            ).fetchall()
        except sqlite3.Error as e:
            print("  could not read favorites:", e)
            con.close()
            continue
        for r in rows:
            placed = r[8] in bundles
            print(f"  screen {r[2]} cell ({r[3]},{r[4]}) {r[5]}x{r[6]}"
                  f" appWidgetId={r[7]} {r[1]!r} bundle={'ok' if placed else 'MISSING'}")
            if not placed:
                problems.append(f"{path}: row {r[0]} points at missing bundle {r[8]}")
        con.close()
        pathlib.Path(fn).unlink()
    return problems


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    bak, descript = load_backup(sys.argv[1])
    lines, header, entries = split_bak(bak)
    tar_len = len(bak) - len(header)
    print(f".bak: {len(bak):,} bytes, header {lines} lines / {len(header)} bytes,"
          f" tar {tar_len:,} bytes, {len(entries)} entries")

    bundles = {}
    for path in entries:
        m = re.match(re.escape(RES) + r"/([^/]+)/", path)
        if m:
            bundles.setdefault(m.group(1), []).append(path)
    print(f"\nwidget bundles: {len(bundles)}")
    for uuid in sorted(bundles):
        files = bundles[uuid]
        has = lambda suffix: any(p.endswith(suffix) for p in files)
        print(f"  {uuid}  files={len(files)} meta={has('/meta.json')}"
              f" description={has('/description.xml')}"
              f" preview={any('/preview/' in p for p in files)}")

    problems = check_databases(entries, bundles)

    print("\ndescript.xml size fields (expected pkg size = tar - 1024"
          f" = {tar_len - 1024:,}):")
    for tag in ("pkgSize", "completedSize", "transingTotalSize", "bakFileSize"):
        m = re.search(rf"<{tag}>(\d+)</{tag}>", descript)
        print(f"  {tag}: {int(m.group(1)):,}" if m else f"  {tag}: not present")

    if problems:
        print("\nPROBLEMS:")
        for p in problems:
            print("  -", p)
        return 1
    print("\nAll basic checks passed. Only the phone can confirm a restore.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
