# Deploy TA YOLO-NAS PWA — Docker Hub, Kubernetes, Cloudflare Tunnel, Autocannon

## Struktur folder

Ekstrak `pwa_app_bundle.zip` dari Colab, lalu salin semua file di paket ini ke dalam folder `pwa_app` (timpa `app.py`).

```
pwa_app/
  app.py
  best.pth
  meta.json
  requirements.txt
  Dockerfile
  .dockerignore
  static/
  k8s/deployment.yaml
  k8s/service.yaml
  k8s/cloudflared.yaml
  loadtest/make_body.py
```

## 1. Build dan uji lokal

```
docker build -t DOCKERHUB_USER/crack-severity-pwa:1.0 .
docker run --rm -p 8000:8000 DOCKERHUB_USER/crack-severity-pwa:1.0
```

Buka http://localhost:8000/health lalu http://localhost:8000 dan coba upload foto retak.

## 2. Push ke Docker Hub

```
docker login
docker push DOCKERHUB_USER/crack-severity-pwa:1.0
```

Ganti `DOCKERHUB_USER` di `k8s/deployment.yaml` dengan username Docker Hub.

## 3. Kubernetes + Metrics Server

```
kubectl config use-context docker-desktop
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl patch deployment metrics-server -n kube-system --type=json -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl get pods,svc
kubectl top pods
```

Docker Desktop minimal RAM 6 GB (Settings → Resources) karena 2 pod x 1 GiB request.

## 4. Cloudflare Tunnel

1. Pastikan `meera.my.id` sudah memakai nameserver Cloudflare (status Active).
2. Cloudflare Dashboard → Zero Trust → Networks → Tunnels → Create tunnel → Cloudflared → nama `crack-k8s`.
3. Salin token (string panjang setelah `--token`).
4. Tab Public Hostname → Add: subdomain `crack`, domain `meera.my.id`, service type `HTTP`, URL `crack-service.default.svc.cluster.local:80`.
5. DNS CNAME ke `*.cfargotunnel.com` dibuat otomatis dengan status Proxied (awan oranye). Cek di DNS → Records.
6. Pasang di cluster:

```
kubectl create secret generic cloudflared-token --from-literal=token=TOKEN_DARI_CLOUDFLARE
kubectl apply -f k8s/cloudflared.yaml
kubectl get pods
```

7. Verifikasi: `curl -i https://crack.meera.my.id/health` lalu buka https://crack.meera.my.id di browser (PWA bisa di-install karena HTTPS).

Untuk apex `meera.my.id`, kosongkan subdomain di langkah 4.

Catatan edge:
- Cloudflare tidak men-cache JSON dan POST secara default, jadi `/health` dan `/predict` selalu sampai ke pod.
- Bot Fight Mode (Security → Bots) bisa memblokir/menantang autocannon dan muncul sebagai non-2xx. Matikan sementara saat load test, nyalakan lagi sesudahnya, dan catat di laporan.
- Rate limiting/WAF custom rule: pastikan tidak ada yang aktif untuk hostname ini selama test.

## 5. Load test

Terminal A (monitoring):

```
kubectl top pods
kubectl get pods -w
```

Terminal B:

```
npx autocannon -c 10 -d 15 https://crack.meera.my.id/health | tee loadtest/scenario1.log
npx autocannon -c 60 -d 30 https://crack.meera.my.id/health | tee loadtest/scenario2.log
```

Scenario 3 (inferensi, berat di CPU, concurrency kecil):

```
python loadtest/make_body.py contoh_retak.jpg loadtest/body.bin
npx autocannon -c 4 -d 30 -m POST -H "content-type: multipart/form-data; boundary=----crackboundary7MA4YWxkTrZu0gW" -i loadtest/body.bin https://crack.meera.my.id/predict | tee loadtest/scenario3.log
```

Jalankan `kubectl top pods` tiap ~5 detik selama test dan screenshot saat puncak.

## 6. Bahan laporan

- Bandingkan Req/sec, latency avg, p99, jumlah 2xx vs non-2xx per skenario.
- CPU (m) dan memori (Mi) per pod sebelum vs saat beban; skenario 3 menunjukkan CPU mendekati limit 2 core karena inferensi PyTorch.
- Alur: client → Cloudflare edge (TLS, proxy) → tunnel cloudflared (pod) → Service `crack-service` → pod `crack-app`.
- `/health` menampilkan nama pod, jadi distribusi ke 2 replika bisa dibuktikan dengan `curl` berulang.
- Troubleshooting: tulis masalah yang benar-benar kamu temui (mis. `Metrics API not available` → `--kubelet-insecure-tls`, pod `0/1` karena model belum selesai dimuat → `startupProbe`).
