from azure.iot.device import IoTHubDeviceClient, MethodResponse
from azure.iot.device.exceptions import (
    ConnectionDroppedError, ConnectionFailedError, NoConnectionError,
    OperationCancelled, OperationTimeout,
)
from azure.storage.blob import BlobClient, ContentSettings
from azure.core.exceptions import AzureError
from pathlib import Path
import dotenv
import os
import time
import mimetypes
import logging
from logging.handlers import RotatingFileHandler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CATPICTURES = PROJECT_ROOT / "Data" / "CatPictures"

RELEVANT_PROPERTIES = ["upload_interval", "config_update_interval"]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
CONFIG_RETRY_INTERVAL = 5
TRANSIENT_TWIN_ERRORS = (
    ConnectionDroppedError, ConnectionFailedError, NoConnectionError,
    OperationCancelled, OperationTimeout,
)


def handle_method_request(method_request, iothub_client):
    logging.info("Handling direct method")
    output_data = {"error": "Unknown method"}
    status = 404

    if method_request.name == "get_catphoto_count":
        output_data = get_catphoto_count()
        status = 200
    response = MethodResponse.create_from_method_request(
        method_request,
        status,
        output_data
    )

    iothub_client.send_method_response(response)

def fetch_desired_properties(iothub_client):
    return iothub_client.get_twin()["desired"]
def fetch_reported_properties(iothub_client):
    return iothub_client.get_twin()["reported"]
def update_config(iothub_client, prev_config):
    config = prev_config.copy()
    desired = fetch_desired_properties(iothub_client)

    for setting in RELEVANT_PROPERTIES:
        if setting not in desired:
            continue
        value = desired[setting]
        if type(value) is not int or value <= 0:
            logging.error(f"Ignoring invalid desired property {setting}: expected a positive integer")
            continue
        config[setting] = value

    return config
def publish_config(iothub_client, config):
    iothub_client.patch_twin_reported_properties(config)
    logging.info("Published config")
    return
def get_catphotos():
    return [
        path for path in CATPICTURES.iterdir()
        if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()
    ]

def get_catphoto_count():
    return len(get_catphotos())

def upload_catphotos(iothub_client):
    pictures = get_catphotos()

    if not pictures:
        return

    logging.info("Uploading %d pictures", len(pictures))

    uploaded_count = 0

    for path_to_file in pictures:
        blob_name = path_to_file.name

        # Request temporary access to Blob Storage
        try:
            blob_info = iothub_client.get_storage_info_for_blob(
                blob_name
            )

        except Exception as ex:
            logging.warning("Failed to obtain SAS for %s: %s", blob_name, type(ex).__name__)
            continue

        success = False
        status = 500
        description = "Upload failed"

        try:
            sas_url = "https://{}/{}/{}{}".format(
                blob_info["hostName"],
                blob_info["containerName"],
                blob_info["blobName"],
                blob_info["sasToken"]
            )

            logging.info("Uploading file: %s", path_to_file)

            content_type = (
                mimetypes.guess_type(blob_name)[0] # Tries to derive the content-type (needed to send a request) from the filename
                or "application/octet-stream"
            )

            # Upload the image
            with BlobClient.from_blob_url(sas_url) as blob_client:
                with path_to_file.open("rb") as f:
                    blob_client.upload_blob(
                        f,
                        overwrite=True,
                        content_settings=ContentSettings(
                            content_type=content_type
                        )
                    )

            success = True
            status = 200
            description = "Upload successful"

        except FileNotFoundError:
            status = 404
            description = "File not found"

        except AzureError as ex:
            status = getattr(ex, "status_code", None) or 500
            description = "Azure Storage error"

        except OSError:
            status = 500
            description = "Local file error"

        finally:
            # Notify IoT Hub regardless of upload outcome
            try:
                iothub_client.notify_blob_upload_status(
                    blob_info["correlationId"],
                    success,
                    status,
                    description
                )

            except Exception as ex:
                success = False
                logging.warning("Upload notification failed for %s: %s", blob_name, type(ex).__name__)

        # Only delete the image if upload and notification succeeded
        if success:
            uploaded_count += 1

            try:
                path_to_file.unlink()
                logging.info("Successfully uploaded and removed %s", blob_name)

            except OSError:
                logging.warning("Failed to remove local file: %s", blob_name)

        else:
            logging.warning("Upload failed: %s (%s)", blob_name, description)

    logging.info("Successfully uploaded %d/%d pictures", uploaded_count, len(pictures))


def initialise_config(iothub_client):

    initialisation_time = time.monotonic()

    iothub_client.on_method_request_received = (
        lambda request: handle_method_request(
            request,
            iothub_client
        )
    )

    # Track when each periodic event last occurred
    recent_events = {"catphoto_transmission": initialisation_time}
    config = {
        "upload_interval": 5,
        "config_update_interval": 5,
    }

    return iothub_client, recent_events, config


def main(connection_string):
    
    iothub_client = IoTHubDeviceClient.create_from_connection_string(
        connection_string
    )
    try:
        iothub_client.connect()
        logging.info("Connected to Azure IoT Hub")

        iothub_client, recent_events, config = initialise_config(
            iothub_client
        )
        next_config_update = time.monotonic()
        while True:
            if time.monotonic() >= next_config_update:
                try:
                    updated_config = update_config(iothub_client, config)
                    publish_config(iothub_client, updated_config)
                except TRANSIENT_TWIN_ERRORS as ex:
                    logging.warning("Device twin refresh failed (%s); keeping current config", type(ex).__name__)
                    delay = min(CONFIG_RETRY_INTERVAL, config["config_update_interval"])
                else:
                    config = updated_config
                    delay = config["config_update_interval"]
                next_config_update = time.monotonic() + delay

            if (
                time.monotonic()
                - recent_events["catphoto_transmission"]
                >= config["upload_interval"]
            ):
                upload_catphotos(iothub_client)

                recent_events["catphoto_transmission"] = (
                    time.monotonic()
                )
            time.sleep(1)

    except KeyboardInterrupt:
        logging.info("Shutting down IoT device")

    finally:
        iothub_client.shutdown()
        logging.info("Disconnected from Azure IoT Hub")


def configure_logging():
    handlers = [logging.StreamHandler()]
    log_file = os.environ.get("IOT_HUB_LOG_FILE")
    if log_file:
        handlers.append(RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        ))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
    )
    logging.getLogger("azure").setLevel(logging.WARNING)


if __name__ == "__main__":
    dotenv.load_dotenv(PROJECT_ROOT / ".env")
    configure_logging()
    connection_string = os.environ.get(
        "IOTDEVICE_CONNECTION_STRING"
    )

    if not connection_string:
        raise RuntimeError("Missing IoT Hub connection string")

    CATPICTURES.mkdir(parents=True, exist_ok=True)

    main(connection_string)
