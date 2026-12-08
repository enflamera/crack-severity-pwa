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
    "ringan": [
        "Retak ringan adalah retak yang sangat halus, sering disebut retak rambut. Garisnya tipis dan biasanya hanya terlihat jelas dari jarak dekat. Pada umumnya retak seperti ini muncul di permukaan karena beton menyusut saat mengering, perubahan suhu, atau proses pengerjaan permukaan yang kurang sempurna.",
        "Dalam kebanyakan kasus retak ringan belum mengurangi kekuatan struktur. Risikonya ada pada jangka panjang: air hujan dan kelembapan bisa masuk perlahan lewat celah tersebut, sehingga permukaan lebih cepat kusam, berlumut, atau mengelupas bila dibiarkan bertahun-tahun.",
        "Langkah yang disarankan adalah memantau secara berkala. Foto retak dari sudut dan jarak yang sama setiap beberapa bulan, lalu bandingkan apakah makin panjang atau melebar. Bila retak ada di area yang sering terkena air, permukaannya bisa dilapisi sealant atau cat pelapis anti-rembes untuk mencegah air masuk."
    ],
    "sedang": [
        "Retak sedang sudah terlihat jelas dengan mata telanjang dan lebarnya lebih besar daripada retak rambut. Retak seperti ini bisa disebabkan oleh susut beton yang tertahan, beban yang berulang, perbedaan suhu yang besar, atau penurunan tanah yang kecil.",
        "Pada tingkat ini air, udara lembap, dan zat penyebab karat sudah lebih mudah menembus sampai ke tulangan baja di dalam beton. Bila tulangan berkarat, volumenya mengembang dan mendorong beton dari dalam sehingga retak makin lebar dan bagian beton bisa terkelupas. Karena itu retak sedang tidak sebaiknya dibiarkan terlalu lama.",
        "Langkah yang disarankan adalah inspeksi lanjutan untuk mencari penyebab retak: apakah retaknya masih bertambah, apakah ada bekas rembesan atau noda karat, dan apakah posisinya di elemen penahan beban seperti balok atau kolom. Perbaikan yang umum dipakai adalah injeksi epoksi atau grouting agar celah tertutup rapat dan tulangan terlindungi. Sebaiknya lakukan oleh tukang atau kontraktor yang berpengalaman."
    ],
    "berat": [
        "Retak berat adalah retak yang lebar dan jelas terlihat, kadang diikuti tanda lain seperti beton yang pecah atau lepas, tulangan yang tampak berkarat, noda rembesan, bagian yang melendut, atau retak yang menyambung panjang dan bercabang. Tingkat kerusakan seperti ini umumnya berkaitan dengan beban berlebih, kerusakan akibat karat tulangan, atau pergerakan struktur yang cukup besar.",
        "Retak berat berpotensi mengurangi kemampuan beton menahan beban dan mempercepat kerusakan karena air dan udara dapat masuk bebas ke dalam struktur. Bila retak berada di balok, kolom, pelat lantai, atau dinding penahan, kondisi ini bisa membahayakan keselamatan penghuni atau pengguna bangunan.",
        "Langkah yang disarankan adalah segera meminta evaluasi dari ahli struktur atau insinyur sipil. Selama menunggu, batasi penggunaan area yang bersangkutan, hindari menambah beban, dan jangan menambal permukaan saja tanpa mengetahui penyebabnya. Perkuatan atau perbaikan struktural baru dapat ditentukan setelah pemeriksaan langsung."
    ],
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