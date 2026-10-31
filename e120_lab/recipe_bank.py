"""Pointer-free three-profile bank for the bounded E120 v2 control surface. MIT.

This is a laboratory data format, not Olympus settings or a firmware update.
Camera filesystem integration and durable writes are not implemented here.
"""
from dataclasses import dataclass
import struct
import zlib

from e120_lab.lab import require
from e120_lab.native_probe import MAIN_SHA

MAGIC, VERSION = b'E1BK', 1
HEADER, RECORD, COUNT = 64, 640, 3
SIZE = HEADER + RECORD * COUNT
CRC_OFFSET = 56


@dataclass(frozen=True)
class Recipe:
    identifier: int
    name: str
    wb: tuple
    grain: int
    hsl: tuple
    tone: tuple

    def validate(self):
        require(type(self.identifier) is int and 1 <= self.identifier <= COUNT,'Private bank ID must be 1..3')
        require(isinstance(self.name,str) and 1 <= len(self.name) <= 31 and
                all(32 <= ord(c) <= 126 for c in self.name) and self.name.strip() == self.name,
                'Bank name must be 1..31 printable ASCII characters without edge spaces')
        require(len(self.wb) == 2 and all(type(v) is int and -7 <= v <= 7 for v in self.wb),
                'WB shifts must be two integers in -7..7')
        require(type(self.grain) is int and 0 <= self.grain <= 1024,'Grain gain must be 0..1024')
        require(len(self.hsl) == 33 and all(type(v) is int and v in (-17,0,17) for v in self.hsl),
                'Only the 33 currently qualified HSL witness deltas -17/0/17 are admitted')
        require(len(self.tone) == 256 and all(type(v) is int and 0 <= v <= 1023 for v in self.tone) and
                all(a <= b for a,b in zip(self.tone,self.tone[1:])),
                'Tone requires 256 monotonic integer samples in 0..1023')
        return self


def checksum(data):
    require(len(data) == SIZE,'Exact bank size required')
    clean = bytearray(data)
    clean[CRC_OFFSET:CRC_OFFSET+4] = bytes(4)
    return zlib.crc32(clean) & 0xFFFFFFFF


def encode(recipes,revision=1):
    require(type(revision) is int and 1 <= revision <= 0xFFFFFFFF,'Bank revision must be 1..0xffffffff')
    require(len(recipes) == COUNT,'Exactly three independent recipe definitions required')
    for expected,recipe in enumerate(recipes,1):
        recipe.validate()
        require(recipe.identifier == expected,'Bank IDs must occur exactly once in order 1, 2, 3')
    require(len({r.name for r in recipes}) == COUNT,'Bank names must be distinct')
    out = bytearray(SIZE)
    struct.pack_into('<4sHH4I',out,0,MAGIC,VERSION,COUNT,RECORD,SIZE,revision,0)
    out[24:56] = bytes.fromhex(MAIN_SHA)
    for index,recipe in enumerate(recipes):
        at = HEADER + index*RECORD
        struct.pack_into('<I',out,at,recipe.identifier)
        name = recipe.name.encode('ascii')
        out[at+4:at+4+len(name)] = name
        struct.pack_into('<2bH',out,at+36,*recipe.wb,recipe.grain)
        struct.pack_into('<33h',out,at+40,*recipe.hsl)
        struct.pack_into('<256H',out,at+112,*recipe.tone)
    struct.pack_into('<I',out,CRC_OFFSET,checksum(out))
    return bytes(out)


def decode(data):
    require(isinstance(data,(bytes,bytearray)) and len(data) == SIZE,'Exact bank size required')
    magic,version,count,width,total,revision,flags = struct.unpack_from('<4sHH4I',data)
    require((magic,version,count,width,total,flags) == (MAGIC,VERSION,COUNT,RECORD,SIZE,0),
            'Unsupported bank format')
    require(revision != 0 and data[24:56] == bytes.fromhex(MAIN_SHA),'Wrong firmware binding or revision')
    require(data[60:64] == bytes(4),'Reserved bank header must be zero')
    require(struct.unpack_from('<I',data,CRC_OFFSET)[0] == checksum(data),'Bank CRC mismatch')
    recipes = []
    for index in range(COUNT):
        at = HEADER+index*RECORD
        identifier = struct.unpack_from('<I',data,at)[0]
        require(identifier == index+1,'Duplicate, reordered or invalid bank ID')
        label = data[at+4:at+36]
        require(0 in label,'Bank name is not terminated')
        end = label.index(0)
        require(label[end:] == bytes(32-end),'Bank name padding is not zero')
        require(all(32 <= c <= 126 for c in label[:end]),'Invalid bank name encoding')
        require(data[at+106:at+112] == bytes(6) and data[at+624:at+640] == bytes(16),
                'Reserved record bytes must be zero')
        wb0,wb1,grain = struct.unpack_from('<2bH',data,at+36)
        recipe = Recipe(identifier,label[:end].decode('ascii'),(wb0,wb1),grain,
                        struct.unpack_from('<33h',data,at+40),struct.unpack_from('<256H',data,at+112)).validate()
        recipes.append(recipe)
    require(len({r.name for r in recipes}) == COUNT,'Bank names must be distinct')
    return tuple(recipes),revision
