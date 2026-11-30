"""Tests for the IL2CPP metadata reader.

A tiny synthetic metadata file is built byte by byte so the decoding rules are pinned down without
the game installed; an integration test checks the same rules against the real file when present.
"""
import struct

import pytest

from bnrr import gamefiles
from bnrr.metadata import (
    HEADER_TRIPLES,
    IDX_DEFAULT_DATA,
    IDX_FIELDS,
    IDX_FIELD_DEFAULTS,
    IDX_NAMES,
    IDX_TYPE_DEFS,
    Metadata,
    MetadataError,
)


def _int32(value):
    return int(value & 0xFFFFFFFF).to_bytes(4, "little")


def build_metadata(types):
    """Build a minimal v108 metadata file.

    ``types`` is a list of (name, [(field, raw_default_bytes | None)]); the first field of an enum is
    ``value__`` without a default entry. Default bytes are written verbatim so tests control the
    encoding form being exercised.
    """
    names = bytearray()
    name_offsets = {}

    def intern(text):
        if text not in name_offsets:
            name_offsets[text] = len(names)
            names.extend(text.encode() + b"\0")
        return name_offsets[text]

    fields, defaults, data = bytearray(), bytearray(), bytearray()
    type_defs = bytearray()
    field_index = 0
    for type_name, members in types:
        start = field_index
        for member, raw in members:
            fields.extend(_int32(intern(member)) + _int32(4242) + _int32(0x04000000 + field_index + 1))
            if raw is not None:
                defaults.extend(_int32(field_index) + _int32(4242) + _int32(len(data)))
                data.extend(raw)
            field_index += 1
        entry = bytearray(72)
        entry[0:4] = _int32(intern(type_name))
        entry[4:8] = _int32(intern("Game"))
        entry[52:54] = struct.pack("<H", len(members))  # field count (after method and property counts)
        entry[68:72] = _int32(0x02000000 + len(type_defs) // 72 + 1)
        type_defs.extend(entry)

    header_size = 8 + HEADER_TRIPLES * 12
    tables = [(IDX_NAMES, bytes(names)), (IDX_FIELD_DEFAULTS, bytes(defaults)), (IDX_DEFAULT_DATA, bytes(data)),
              (IDX_FIELDS, bytes(fields)), (IDX_TYPE_DEFS, bytes(type_defs))]
    blob = bytearray(header_size)
    blob[0:8] = _int32(0xFAB11BAF) + _int32(108)
    offset = header_size
    for index, content in tables:
        while offset % 4:
            offset += 1
            blob.append(0)
        entry_size = {IDX_TYPE_DEFS: 72, IDX_FIELDS: 12, IDX_FIELD_DEFAULTS: 12}.get(index, 1)
        blob[8 + index * 12 : 20 + index * 12] = struct.pack("<3i", offset, len(content), len(content) // entry_size)
        blob.extend(content)
        offset += len(content)
    return bytes(blob)


def test_decodes_one_and_two_byte_enum_values():
    # value 63 -> zig-zag 126 (one byte); 64 -> 128 -> "80 80"; 128 -> 256 -> "81 00"; -1 -> 1 -> "01"
    data = build_metadata([("Damage", [("value__", None), ("A", bytes([126])), ("B", bytes([0x80, 0x80])),
                                       ("C", bytes([0x81, 0x00])), ("Minus", bytes([1]))])])
    enums = Metadata(data).enums({"Game"})
    assert enums == {"Game.Damage": {"A": 63, "B": 64, "C": 128, "Minus": -1}}


def test_unverified_encoding_form_is_omitted_not_guessed():
    data = build_metadata([("Big", [("value__", None), ("Small", bytes([2])), ("Huge", bytes([0xE0, 1, 0, 0, 0]))])])
    assert Metadata(data).enums({"Game"}) == {"Game.Big": {"Small": 1}}


def test_only_requested_namespaces_are_returned():
    data = build_metadata([("In", [("value__", None), ("X", bytes([2]))]), ("Out", [("value__", None), ("Y", bytes([4]))])])
    assert set(Metadata(data).enums({"Game"})) == {"Game.In", "Game.Out"}
    assert Metadata(data).enums({"Elsewhere"}) == {}


def test_non_enum_types_are_ignored():
    data = build_metadata([("Plain", [("thing", bytes([2]))])])
    assert Metadata(data).enums({"Game"}) == {}


@pytest.mark.parametrize("mutation", ["magic", "version", "truncated", "field_count"])
def test_structural_mismatches_fail_loudly(mutation):
    data = bytearray(build_metadata([("E", [("value__", None), ("X", bytes([2]))])]))
    if mutation == "magic":
        data[0:4] = _int32(0xDEADBEEF)
    elif mutation == "version":
        data[4:8] = _int32(107)
    elif mutation == "truncated":
        data = data[:60]
    elif mutation == "field_count":
        type_defs_offset = struct.unpack_from("<i", data, 8 + IDX_TYPE_DEFS * 12)[0]
        data[type_defs_offset + 52] += 1  # claim one field more than the field table holds
    with pytest.raises(MetadataError):
        Metadata(bytes(data))


def test_real_game_metadata_matches_verified_enum_values():
    try:
        game_dir = gamefiles.resolve_game_dir(None)
    except gamefiles.GameNotFoundError:
        pytest.skip("Battle Nations is not installed")
    path = game_dir / gamefiles.GAME_DATA_DIR / "il2cpp_data" / "Metadata" / "global-metadata.dat"
    enums = Metadata(path.read_bytes()).enums({"MadronaGames.BattleNations"})
    assert enums["MadronaGames.BattleNations.DamageType"] == {
        "None": 0, "Piercing": 1, "Cold": 2, "Crushing": 3, "Explosive": 4, "Fire": 5,
        "Torpedo": 6, "DepthCharge": 7, "Melee": 8, "Projectile": 9, "Shell": 10,
    }
    tags = enums["MadronaGames.BattleNations.UnitTag"]
    assert (len(tags), tags["None"], tags["Mauler"]) == (70, 0, 69)
