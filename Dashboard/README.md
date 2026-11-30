# Cat Camera Dashboard

The dashboard sends a `PATCH` request to the existing Azure Function. The Function validates the request and updates the device twin in IoT Hub. The dashboard does not need an IoT Hub connection string.

## Run locally

1. From the project root, install the dashboard dependencies: `python -m pip install -r Dashboard/requirements.txt`.
2. Add these settings to the project root's `.env` file (or export them as environment variables):

   ```dotenv
   AZURE_FUNCTION_BASE_URL=https://<your-function-app-hostname>
   AZURE_FUNCTION_KEY=<key-for-the-update_device_twin-function>
   IOT_DEVICE_ID=<your-iot-hub-device-id>
   ```

   Use the Function App's base URL, with no `/api/...` path or `?code=...` query. The key is sent by the dashboard server in the `x-functions-key` header. Do not commit the key.

3. Run `python -m streamlit run Dashboard/app.py --server.address 127.0.0.1` and open <http://127.0.0.1:8501>.
4. Enter one or both intervals in seconds and select **Update device twin**. Blank fields are omitted from the patch.

A successful response shows the twin's **desired** settings, not confirmation that the device has applied them. To confirm application, check the twin's **reported** properties in IoT Hub after the device checks for updates. If hosting the dashboard for others, put it behind authentication: anyone who can access it can request changes to the configured device.
