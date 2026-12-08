FROM python:3.9-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLBACKEND=Agg \
    OMP_NUM_THREADS=2 \
    TORCH_THREADS=2

RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN pip install torch==1.13.1 torchvision==0.14.1 --extra-index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install -r requirements.txt && pip install --no-deps super-gradients==3.7.1 && pip install --force-reinstall --no-deps opencv-python-headless

COPY fix_execstack.py /tmp/fix_execstack.py
RUN python /tmp/fix_execstack.py && python -c "import onnxruntime; print(onnxruntime.__version__)"

COPY best.pth meta.json app.py ./
COPY static ./static

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]