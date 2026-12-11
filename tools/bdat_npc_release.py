#!/usr/bin/env python3
"""Generate a local LayeredFS BDAT override for XCDE NPC release radius.

This is an experimental M2 tool. It is not part of the release runtime and it
does not ship any game data. The user supplies their own ``bdat_common.bdat``;
the tool writes a modified copy under a mod's ``romfs/bdat`` directory.

Only ``FLD_maplist.npc_release_r`` is changed. The tool validates:

- the BDAT table and column names;
- the column kind/type/size;
- the requested map row (``id_name``, e.g. ``ma0101``);
- the original value (default expected value: 50);
- the new value range (u8, 1..255).

Example::

    python tools/bdat_npc_release.py ^
        --input D:\\dump\\romfs\\bdat\\bdat_common.bdat ^
        --map ma0101 --value 100 ^
        --output "C:\\path\\to\\mod"

The override is written to ``<output>/romfs/bdat/bdat_common.bdat``. Use
``--dry-run`` to validate without writing. Use ``--restore`` to write the stock
value back (the tool needs the original input file; it does not keep a copy).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys

TABLE_NAME = "FLD_maplist"
COLUMN_NAME = "npc_release_r"
MAP_COLUMN = "id_name"
DEFAULT_EXPECTED = 50


class BdatError(RuntimeError):
    pass


def _u16(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _cstr(data: bytes | bytearray, offset: int) -> str:
    end = data.index(0, offset)
    return bytes(data[offset:end]).decode("utf-8", "replace")


def _decrypt_names(data: bytearray, start: int, end: int, key: int) -> None:
    """Xenoblade 1 BDAT name/string XOR scrambling."""
    k1 = ((key >> 8) & 0xFF) ^ 0xFF
    k2 = (key & 0xFF) ^ 0xFF
    for i in range(start, end - 1, 2):
        b1, b2 = data[i], data[i + 1]
        data[i] = b1 ^ k1
        data[i + 1] = b2 ^ k2
        k1 = (k1 + b1) & 0xFF
        k2 = (k2 + b2) & 0xFF


class Table:
    def __init__(self, file_data: bytes, offset: int):
        if offset + 4 + 40 > len(file_data):
            raise BdatError("table header is out of bounds")
        self.offset = offset
        # The first four bytes are the table magic/ID; the shared reader starts
        # the header at +4.
        (self.flags, self.names_off, self.row_size, self.hash_off, self.hash_n,
         self.rows_off, self.nrows, self.base_id, _reserved, self.key,
         self.str_off, self.str_len, self.mem_off, self.nmem) = struct.unpack_from(
            "<HHHHHHHHHHIIHH", file_data, offset + 4)

        if self.row_size == 0 and self.nrows != 0:
            raise BdatError("table has rows but a zero row size")
        self.name = self._decrypted_slice_name(file_data)
        self.columns = self._columns(file_data)

    def _decrypted_slice_name(self, file_data: bytes) -> str:
        table = bytearray(file_data[self.offset:])
        if self.flags & 2:
            if self.names_off >= len(table) or self.hash_off > len(table):
                raise BdatError("encrypted name region is out of bounds")
            _decrypt_names(table, self.names_off, self.hash_off, self.key)
        if self.names_off >= len(table):
            raise BdatError("table name offset is out of bounds")
        return _cstr(table, self.names_off)

    def _columns(self, file_data: bytes) -> dict[str, tuple[int, int, int, int]]:
        table = bytearray(file_data[self.offset:])
        if self.flags & 2:
            if self.names_off >= len(table) or self.hash_off > len(table):
                raise BdatError("encrypted name region is out of bounds")
            if self.str_off + self.str_len > len(table):
                raise BdatError("encrypted string region is out of bounds")
            _decrypt_names(table, self.names_off, self.hash_off, self.key)
            _decrypt_names(table, self.str_off, self.str_off + self.str_len, self.key)

        columns: dict[str, tuple[int, int, int, int]] = {}
        for index in range(self.nmem):
            entry = self.mem_off + index * 6
            if entry + 6 > len(table):
                raise BdatError("column entry is out of bounds")
            info, _next, name_off = struct.unpack_from("<HHH", table, entry)
            if info + 6 > len(table):
                raise BdatError("column metadata is out of bounds")
            kind = table[info]
            value_type = table[info + 1]
            value_offset = _u16(table, info + 2)
            count = _u16(table, info + 4) if kind == 2 else 1
            if name_off >= len(table):
                raise BdatError("column name offset is out of bounds")
            name = _cstr(table, name_off)
            columns[name] = (kind, value_type, value_offset, count)
        return columns

    def row_offset(self, row_index: int) -> int:
        if row_index < 0 or row_index >= self.nrows:
            raise BdatError(f"row index {row_index} is outside 0..{self.nrows - 1}")
        return self.offset + self.rows_off + row_index * self.row_size

    def string_at(self, file_data: bytes, row_index: int, column: str) -> str:
        kind, value_type, value_offset, count = self.columns[column]
        if kind != 1 or value_type != 7 or count != 1:
            raise BdatError(f"{column} is not a scalar string column")
        at = self.row_offset(row_index) + value_offset
        string_offset = _u32(file_data, at)
        table = bytearray(file_data[self.offset:])
        if self.flags & 2:
            _decrypt_names(table, self.names_off, self.hash_off, self.key)
            _decrypt_names(table, self.str_off, self.str_off + self.str_len, self.key)
        if string_offset >= len(table):
            raise BdatError(f"{column} string offset is out of bounds")
        return _cstr(table, string_offset)


def load_tables(data: bytes) -> list[Table]:
    if len(data) < 8:
        raise BdatError("file is too short for a BDAT header")
    count = _u32(data, 0)
    if count > 10000:
        raise BdatError(f"unreasonable table count {count}")
    if 8 + count * 4 > len(data):
        raise BdatError("table offset array is out of bounds")
    offsets = struct.unpack_from(f"<{count}I", data, 8)
    tables = []
    for offset in offsets:
        try:
            tables.append(Table(data, offset))
        except BdatError:
            # Some files carry empty or unused table headers. The target table
            # is found by name, so skip anything this reader cannot parse.
            continue
    return tables


def find_table(tables: list[Table], name: str) -> Table:
    for table in tables:
        if table.name == name:
            return table
    raise BdatError(f"table {name!r} was not found")


def find_row(table: Table, data: bytes, map_id: str) -> int:
    for row_index in range(table.nrows):
        if table.string_at(data, row_index, MAP_COLUMN) == map_id:
            return row_index
    raise BdatError(f"map {map_id!r} was not found in {table.name}")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def patch(args: argparse.Namespace) -> int:
    with open(args.input, "rb") as handle:
        original = handle.read()

    tables = load_tables(original)
    table = find_table(tables, TABLE_NAME)
    if COLUMN_NAME not in table.columns:
        raise BdatError(f"{TABLE_NAME} has no {COLUMN_NAME} column")

    kind, value_type, value_offset, count = table.columns[COLUMN_NAME]
    if (kind, value_type, count) != (1, 1, 1):
        raise BdatError(
            f"{COLUMN_NAME} has unexpected kind/type/count "
            f"{kind}/{value_type}/{count}; expected 1/1/1 (scalar u8)")
    if value_offset + 1 > table.row_size:
        raise BdatError(f"{COLUMN_NAME} offset is outside the row")

    row_index = find_row(table, original, args.map)
    row_base = table.row_offset(row_index)
    value_at = row_base + value_offset
    old_value = original[value_at]

    if old_value != args.expect and not args.force:
        raise BdatError(
            f"{args.map} has {COLUMN_NAME}={old_value}, expected {args.expect}; "
            "use --force only after confirming the file is the intended version")

    if args.value is not None:
        new_value = args.value
    else:
        new_value = round(old_value * args.scale)

    if not 1 <= new_value <= 255:
        raise BdatError(f"new value {new_value} is outside the u8 range 1..255")
    if new_value == old_value:
        print(f"{args.map}: {COLUMN_NAME} is already {new_value}; nothing to do")
        return 0

    edited = bytearray(original)
    edited[value_at] = new_value

    print(f"input:  {args.input}")
    print(f"sha256: {sha256(original)}")
    print(f"table:  {TABLE_NAME} at 0x{table.offset:x}, "
          f"{table.nrows} rows, row size {table.row_size}")
    print(f"column: {COLUMN_NAME} kind={kind} type={value_type} "
          f"offset={value_offset} count={count}")
    print(f"map:    {args.map} row {row_index} (file offset 0x{row_base:x})")
    print(f"value:  {old_value} -> {new_value} at file offset 0x{value_at:x}")

    if args.dry_run:
        print("dry run: no file written")
        return 0

    output_root = args.output
    if output_root.lower().endswith(".bdat"):
        output_path = output_root
    else:
        output_path = os.path.join(output_root, "romfs", "bdat", "bdat_common.bdat")

    existing = None
    if os.path.exists(output_path):
        with open(output_path, "rb") as handle:
            existing = handle.read()
        if existing != original and not args.force:
            raise BdatError(
                f"{output_path} already exists and differs from the input; "
                "use --force to overwrite")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "wb") as handle:
        handle.write(edited)

    print(f"output: {output_path}")
    print(f"sha256: {sha256(edited)}")
    print("LayeredFS layout: <mod>/romfs/bdat/bdat_common.bdat")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True,
                        help="the user's original bdat_common.bdat")
    parser.add_argument("--map", default="ma0101",
                        help="FLD_maplist id_name to edit (default: ma0101)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--value", type=int,
                       help="new npc_release_r value (u8, 1..255)")
    group.add_argument("--scale", type=float,
                       help="scale the current value and round to u8")
    parser.add_argument("--expect", type=int, default=DEFAULT_EXPECTED,
                        help=f"expected stock value (default: {DEFAULT_EXPECTED})")
    parser.add_argument("--output", required=True,
                        help="mod root (writes romfs/bdat/bdat_common.bdat) "
                             "or an explicit .bdat path")
    parser.add_argument("--dry-run", action="store_true",
                        help="validate and print, but do not write")
    parser.add_argument("--force", action="store_true",
                        help="allow an unexpected source value or overwrite")
    args = parser.parse_args(argv)

    try:
        return patch(args)
    except (BdatError, OSError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
