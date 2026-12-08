import os
os.environ["MPLBACKEND"] = "Agg"
import json, base64, threading
from pathlib import Path
import numpy as np, cv2, torch
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from super_gradients.training import models

torch.set_num_threads(int(os.getenv("TORCH_THREADS", "2")))

BASE = Path(__file__).parent
META = json.load(open(BASE / "meta.json"))
CLASSES = META["classes"]
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
model = models.get(META["model"], num_classes=len(CLASSES), checkpoint_path=str(BASE / "best.pth")).to(DEVICE)
LOCK = threading.Lock()
COLORS = {0: (0, 200, 0), 1: (255, 165, 0), 2: (220, 0, 0)}
ADVICE = {
    "ringan": "Retak halus. Pantau berkala; pertimbangkan sealing permukaan.",
    "sedang": "Retak sedang. Disarankan inspeksi lanjutan dan perbaikan (mis. injeksi epoksi).",
    "berat": "Retak berat. Segera lakukan evaluasi struktural oleh ahli.",
}

app = FastAPI(title="Klasifikasi Keparahan Retak Beton")

def infer(img, conf):
    with LOCK:
        pr = model.predict(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), conf=conf).prediction
    dets = []
    for (x1, y1, x2, y2), c, l in zip(pr.bboxes_xyxy, pr.confidence, pr.labels):
        l = int(l)
        col = COLORS[l][::-1]
        cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), col, 3)
        cv2.putText(img, f"{CLASSES[l]} {c:.2f}", (int(x1), max(18, int(y1) - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)
        dets.append({"kelas": CLASSES[l], "skor": round(float(c), 4),
                     "bbox": [round(float(v), 1) for v in (x1, y1, x2, y2)], "saran": ADVICE[CLASSES[l]]})
    ok, buf = cv2.imencode(".jpg", img)
    return dets, base64.b64encode(buf).decode()

@app.get("/health")
def health():
    return {"status": "ok", "device": DEVICE, "classes": CLASSES, "pod": os.getenv("HOSTNAME", "local")}

@app.post("/predict")
async def predict(file: UploadFile = File(...), conf: float = 0.4):
    data = np.frombuffer(await file.read(), np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        return JSONResponse({"error": "File bukan citra valid"}, status_code=400)
    dets, b64 = await run_in_threadpool(infer, img, conf)
    return {"jumlah_deteksi": len(dets), "deteksi": dets, "gambar": "data:image/jpeg;base64," + b64}

@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")

@app.get("/sw.js")
def sw():
    return FileResponse(BASE / "static" / "sw.js", media_type="application/javascript")

app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
