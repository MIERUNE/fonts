"""MapLibre/Mapbox グリフPBF（glyphs.proto）の最小限の読み書き。

message glyphs   { repeated fontstack stacks = 1; }
message fontstack{ required string name = 1; required string range = 2; repeated glyph glyphs = 3; }
message glyph    { required uint32 id = 1; optional bytes bitmap = 2; required uint32 width = 3;
                   required uint32 height = 4; required sint32 left = 5; required sint32 top = 6;
                   required uint32 advance = 7; }

グリフは解釈せず、バイト列のまま持ち回る（中身を作り変えない）。
"""


def _varint(buf, i):
    shift = 0
    val = 0
    while True:
        b = buf[i]
        i += 1
        val |= (b & 0x7F) << shift
        if not b & 0x80:
            return val, i
        shift += 7


def _enc_varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _fields(buf):
    """(field_no, wire_type, value) を順に返す。value は varint なら int、length-delimited なら bytes。"""
    i = 0
    n = len(buf)
    while i < n:
        key, i = _varint(buf, i)
        fno, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(buf, i)
        elif wt == 2:
            ln, i = _varint(buf, i)
            v = bytes(buf[i:i + ln])
            i += ln
        elif wt == 5:
            v = bytes(buf[i:i + 4])
            i += 4
        elif wt == 1:
            v = bytes(buf[i:i + 8])
            i += 8
        else:
            raise ValueError(f"unsupported wire type {wt}")
        yield fno, wt, v


def glyph_id(glyph_bytes):
    for fno, wt, v in _fields(glyph_bytes):
        if fno == 1 and wt == 0:
            return v
    raise ValueError("glyph without id")


def glyph_info(glyph_bytes):
    d = {}
    names = {1: "id", 3: "width", 4: "height", 5: "left", 6: "top", 7: "advance"}
    for fno, wt, v in _fields(glyph_bytes):
        if fno == 2:
            d["bitmap_len"] = len(v)
        elif fno in names:
            if fno in (5, 6):  # sint32 zigzag
                v = (v >> 1) ^ -(v & 1)
            d[names[fno]] = v
    return d


def read(path):
    """PBFを読み、[(name, range, {id: glyph_bytes})] を返す。"""
    data = open(path, "rb").read()
    stacks = []
    for fno, wt, v in _fields(data):
        if fno != 1:
            continue
        name = rng = None
        glyphs = {}
        for f2, w2, v2 in _fields(v):
            if f2 == 1:
                name = v2.decode("utf-8")
            elif f2 == 2:
                rng = v2.decode("utf-8")
            elif f2 == 3:
                glyphs[glyph_id(v2)] = v2
        stacks.append((name, rng, glyphs))
    return stacks


def shift_top(glyph_bytes, delta):
    """グリフの top（field 6, sint32）だけを delta ずらした新しいバイト列を返す。他のフィールドは触らない。"""
    if delta == 0:
        return glyph_bytes
    out = bytearray()
    seen = False
    for fno, wt, v in _fields(glyph_bytes):
        if fno == 6 and wt == 0:
            top = ((v >> 1) ^ -(v & 1)) + delta
            v = (top << 1) ^ (top >> 31)
            seen = True
        key = _enc_varint((fno << 3) | wt)
        if wt == 0:
            out += key + _enc_varint(v)
        elif wt == 2:
            out += key + _enc_varint(len(v)) + v
        else:
            out += key + v
    if not seen:
        raise ValueError("glyph without top")
    return bytes(out)


def _ld(fno, payload):
    return _enc_varint((fno << 3) | 2) + _enc_varint(len(payload)) + payload


def write(path, name, rng, glyphs):
    """1スタックのPBFを書く。glyphs は {id: glyph_bytes}。id順に並べる。"""
    body = _ld(1, name.encode("utf-8")) + _ld(2, rng.encode("utf-8"))
    for gid in sorted(glyphs):
        body += _ld(3, glyphs[gid])
    with open(path, "wb") as f:
        f.write(_ld(1, body))
