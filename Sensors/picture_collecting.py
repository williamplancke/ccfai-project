import picamera2
import time, shutil
from pathlib import Path
from Data.storage_management import delete_old_assets, get_data
from Inference.cat_detection import check_cat_presence
AMOUNT_OF_DATA_KEPT = 20
CAT_CLASS = 15
KEEP_NEW_DATA = True
PROJECT_ROOT = Path(__file__).resolve().parent.parent
local_state = "off"
local_interval = 5
def toggle_state(state: str) -> str:
    global local_state
    state = state.lower().strip()
    if state != "on" and state != "off":
        raise ValueError("Requested state must either be 'on' or 'off'")
    local_state = state
    return state
def change_interval(interval: int) -> int:
    global local_interval
    if not isinstance(interval, int):
        raise TypeError("Requested interval must be an integer")
    if interval <= 0:
        raise ValueError("Requested interval must be greater than 0")
    local_interval = interval
    return interval

def queue_cat_picture(filename: Path, cat_pictures: Path):
    queued = cat_pictures / filename.name
    pending = queued.with_suffix(".tmp")
    try:
        shutil.copyfile(filename, pending)
        pending.replace(queued)
    finally:
        pending.unlink(missing_ok=True)

def main(model):
    raw_pictures = PROJECT_ROOT / "Data" / "RawPictures"
    cat_pictures = PROJECT_ROOT / "Data" / "CatPictures"
    raw_pictures.mkdir(parents=True, exist_ok=True)
    cat_pictures.mkdir(parents=True, exist_ok=True)

    camera = picamera2.Picamera2()
    config = camera.create_still_configuration(
        main={"size": (640, 480), "format": "RGB888"},
        buffer_count=2
    )
    camera.configure(config)
    camera.start()
    while True:
        if local_state == "on":
            filename = raw_pictures / f"{time.time_ns()}.jpg"
            camera.capture_file(str(filename))
            prediction = check_cat_presence(model, str(filename))
            if CAT_CLASS in prediction.boxes.cls:
                queue_cat_picture(filename, cat_pictures)
            if len(get_data("RawPictures")) > AMOUNT_OF_DATA_KEPT:
                delete_old_assets("RawPictures", AMOUNT_OF_DATA_KEPT)
        time.sleep(local_interval)
if __name__ == "__main__":
    main()