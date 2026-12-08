import glob
import struct

PT_GNU_STACK = 0x6474E551
PF_X = 1

for path in glob.glob("/usr/local/lib/python3.9/site-packages/onnxruntime/capi/*.so"):
    with open(path, "r+b") as f:
        h = f.read(64)
        if h[:4] != b"\x7fELF" or h[4] != 2 or h[5] != 1:
            continue
        phoff = struct.unpack_from("<Q", h, 32)[0]
        phentsize, phnum = struct.unpack_from("<HH", h, 54)
        for i in range(phnum):
            off = phoff + i * phentsize
            f.seek(off)
            p_type, p_flags = struct.unpack("<II", f.read(8))
            if p_type == PT_GNU_STACK and p_flags & PF_X:
                f.seek(off + 4)
                f.write(struct.pack("<I", p_flags & ~PF_X))
                print("patched", path)