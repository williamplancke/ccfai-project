The model is quantized with YOLO to int8.

See [Cat Camera Dashboard](Dashboard/README.md) to update the device twin from a Streamlit form.

### Run the camera and uploader on the Pi

On a fresh checkout, first copy the working ExecuTorch export from the Pi or your backup into `Inference/Models/yolo26n_executorch_model/`. The `model.pte` and `metadata.yaml` files are not stored in Git. Use the Pi's Python environment with Picamera2, Ultralytics, and ExecuTorch installed.

From the project root, set `IOTDEVICE_CONNECTION_STRING` in `.env`, then run:

```bash
mkdir -p Data/CatPictures
docker compose up -d --build iot-hub-service
python handler.py
```

The camera and local inference run on the Pi host. The uploader container shares `Data/CatPictures` with the host and removes queued copies after a successful upload. The originals in `Data/RawPictures` are managed separately by local retention.

### Uploader logs

After rebuilding the uploader, use `docker compose logs -f iot-hub-service` to follow its output. Compose also writes a rotating copy to `logs/iot_hub_service.log` on the Pi. Use `tail -F logs/iot_hub_service.log` to follow the file across rotations.

### Verify cloud inference

Once IoT Hub has uploaded a cat JPEG to `raw-images`, run the Azure ML `infer_cats` component on that folder with the registered cat classifier. Use a separate output folder (for example, in `inference-results`) and verify that `predictions.json` contains a successful result for the uploaded JPEG. Register and select component version `2` from [`infer_cats.yml`](Inference/AzureML/Components/infer_cats/infer_cats.yml) to fail the job explicitly when there are no input images or none can be classified.

### SSH Tunneling

`ssh -L 8501:127.0.0.1:8501 admin@rpi`