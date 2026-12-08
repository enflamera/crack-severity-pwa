import sys
from pathlib import Path

BOUNDARY = "----crackboundary7MA4YWxkTrZu0gW"
src = Path(sys.argv[1])
out = Path(sys.argv[2] if len(sys.argv) > 2 else "body.bin")

head = (
    f"--{BOUNDARY}\r\n"
    f'Content-Disposition: form-data; name="file"; filename="{src.name}"\r\n'
    "Content-Type: image/jpeg\r\n\r\n"
).encode()
tail = f"\r\n--{BOUNDARY}--\r\n".encode()
out.write_bytes(head + src.read_bytes() + tail)
print("content-type: multipart/form-data; boundary=" + BOUNDARY)
