"""Reader for the IL2CPP global-metadata file shipped with the game (metadata version 108).

Only what the database needs is decoded: enum definitions (member name -> value). Tables are located
from the header instead of hard-coded offsets, and every structural assumption is asserted so that a
future metadata layout change fails loudly instead of returning silently wrong values.

Verified against Steam builds 26921030 (game 4.21.0), 27031189 (game 4.21.1) and 27106409 (game 4.21.3),
all Unity 6000.6.8f1.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

METADATA_MAGIC = 0xFAB11BAF
SUPPORTED_VERSION = 108

# Header layout (v108): magic, version, then (offset, size, count) triples. Indices of the tables we read.
HEADER_TRIPLES = 41
IDX_NAMES = 2            # NUL-separated name blob
IDX_FIELD_DEFAULTS = 7   # (fieldIndex, typeIndex, dataIndex) -> 12 bytes/entry
IDX_DEFAULT_DATA = 8     # blob indexed by dataIndex
IDX_FIELDS = 11          # (nameOffset, typeIndex, token) -> 12 bytes/entry
IDX_TYPE_DEFS = 19       # 72 bytes/entry

TYPE_SIZE = 72
FIELD_SIZE = 12
DEFAULT_SIZE = 12
TYPE_COUNTS_OFFSET = 48   # u16 counts start here, in order: method, property, field, event, ...
TYPE_FIELD_COUNT_OFFSET = TYPE_COUNTS_OFFSET + 4
TYPE_TOKEN_OFFSET = 68
TYPEDEF_TOKEN = 0x02
FIELD_TOKEN = 0x04


class MetadataError(RuntimeError):
    """The metadata file does not match the layout this reader was verified against."""


@dataclass(frozen=True)
class TypeDef:
    name: str
    namespace: str
    field_start: int
    field_count: int

    @property
    def full_name(self) -> str:
        return f"{self.namespace}.{self.name}" if self.namespace else self.name


class Metadata:
    def __init__(self, data: bytes):
        self.data = data
        if len(data) < 8 + HEADER_TRIPLES * 12:
            raise MetadataError("metadata file too small")
        magic, version = int.from_bytes(data[0:4], "little"), int.from_bytes(data[4:8], "little")
        if magic != METADATA_MAGIC:
            raise MetadataError(f"unexpected metadata magic {magic:#x}")
        if version != SUPPORTED_VERSION:
            raise MetadataError(f"unsupported metadata version {version} (verified: {SUPPORTED_VERSION})")
        self.triples: List[Tuple[int, int, int]] = [
            _read_triple(data, 8 + i * 12) for i in range(HEADER_TRIPLES)
        ]
        for idx, entry_size, what in (
            (IDX_NAMES, None, "names"),
            (IDX_FIELD_DEFAULTS, DEFAULT_SIZE, "field default values"),
            (IDX_DEFAULT_DATA, 1, "default value data"),
            (IDX_FIELDS, FIELD_SIZE, "fields"),
            (IDX_TYPE_DEFS, TYPE_SIZE, "type definitions"),
        ):
            offset, size, count = self.triples[idx]
            if offset + size > len(data) or (entry_size and size != count * entry_size):
                raise MetadataError(f"table {what!r} (index {idx}) has an unexpected shape: {self.triples[idx]}")
        self._names_off, self._names_size, _ = self.triples[IDX_NAMES]
        self._blob = data[self._names_off : self._names_off + self._names_size]
        self.types: List[TypeDef] = self._read_types()
        self._field_names: List[str] = self._read_field_names()
        self._defaults: Dict[int, Tuple[int, int]] = self._read_defaults()

    # -- tables ---------------------------------------------------------------------------------
    def _name_at(self, offset: int) -> str:
        if not 0 <= offset < len(self._blob):
            raise MetadataError(f"name offset {offset} outside the names blob")
        end = self._blob.find(b"\0", offset)
        return self._blob[offset:end].decode("utf-8")

    def _read_types(self) -> List[TypeDef]:
        offset, size, count = self.triples[IDX_TYPE_DEFS]
        types, field_start = [], 0
        for i in range(count):
            base = offset + i * TYPE_SIZE
            name_ref, ns_ref = _read_i32(self.data, base), _read_i32(self.data, base + 4)
            field_count = int.from_bytes(self.data[base + TYPE_FIELD_COUNT_OFFSET : base + TYPE_FIELD_COUNT_OFFSET + 2], "little")
            token = int.from_bytes(self.data[base + TYPE_TOKEN_OFFSET : base + TYPE_TOKEN_OFFSET + 4], "little")
            if token >> 24 != TYPEDEF_TOKEN:
                raise MetadataError(f"type #{i} has an unexpected token {token:#x}")
            types.append(TypeDef(self._name_at(name_ref), self._name_at(ns_ref), field_start, field_count))
            field_start += field_count
        if field_start != self.triples[IDX_FIELDS][2]:
            raise MetadataError("field counts do not add up to the field table size")
        return types

    def _read_field_names(self) -> List[str]:
        offset, size, count = self.triples[IDX_FIELDS]
        names = []
        for i in range(count):
            name_ref, _, token = _read_triple(self.data, offset + i * FIELD_SIZE)
            if token >> 24 != FIELD_TOKEN:
                raise MetadataError(f"field #{i} has an unexpected token {token:#x}")
            names.append(self._name_at(name_ref))
        return names

    def _read_defaults(self) -> Dict[int, Tuple[int, int]]:
        offset, size, count = self.triples[IDX_FIELD_DEFAULTS]
        data_size = self.triples[IDX_DEFAULT_DATA][1]
        defaults = {}
        for i in range(count):
            field_index, type_index, data_index = _read_triple(self.data, offset + i * DEFAULT_SIZE)
            if not 0 <= data_index < data_size:
                raise MetadataError(f"default value of field #{field_index} points outside the data blob")
            defaults[field_index] = (type_index, data_index)
        return defaults

    # -- enums ----------------------------------------------------------------------------------
    def find_type(self, full_name: str) -> TypeDef:
        for t in self.types:
            if t.full_name == full_name:
                return t
        raise KeyError(full_name)

    def is_enum(self, t: TypeDef) -> bool:
        return t.field_count >= 2 and self._field_names[t.field_start] == "value__"

    def enums(self, namespaces: Iterable[str]) -> Dict[str, Dict[str, int]]:
        """Return {full type name: {member: value}} for every enum declared in one of ``namespaces``.

        Members whose stored value uses an encoding form that is not verified for this metadata
        version are omitted from the mapping (never guessed).
        """
        wanted = set(namespaces)
        result = {}
        for t in self.types:
            if not self.is_enum(t) or t.namespace not in wanted:
                continue
            members = {}
            for k in range(1, t.field_count):
                field_index = t.field_start + k
                if field_index in self._defaults:
                    value = self.read_compressed_int32(self._defaults[field_index][1])
                    if value is not None:
                        members[self._field_names[field_index]] = value
            result[t.full_name] = members
        return result

    def read_compressed_int32(self, data_index: int) -> Optional[int]:
        """Decode IL2CPP's compressed integer default value at ``data_index``.

        Encoding (established from this build's data, see tests): the first byte is a big-endian
        prefix. Below 0x80 it holds a 7-bit value; 0x80-0xBF hold the top 7 bits of a 15-bit value
        whose low 8 bits follow; 0xC0-0xDF introduce a 30-bit value in three following bytes.
        The unsigned result is zig-zag encoded. Larger forms are not verified and return None.
        """
        data, base = self.data, self.triples[IDX_DEFAULT_DATA][0]
        first = data[base + data_index]
        if first < 0x80:
            raw = first
        elif first < 0xC0:
            raw = ((first & 0x7F) << 8) | data[base + data_index + 1]
        elif first < 0xE0:
            raw = ((first & 0x1F) << 24) | int.from_bytes(data[base + data_index + 1 : base + data_index + 4], "big")
        else:
            return None
        return (raw >> 1) ^ -(raw & 1)


def _read_i32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "little", signed=True)


def _read_triple(data: bytes, offset: int) -> Tuple[int, int, int]:
    return _read_i32(data, offset), _read_i32(data, offset + 4), _read_i32(data, offset + 8)
