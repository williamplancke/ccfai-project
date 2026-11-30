import os
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests
import streamlit as st
from dotenv import load_dotenv


def function_endpoint(base_url: str, device_id: str) -> str:
    url = urlsplit(base_url)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("Expected an HTTPS Function App URL without a path or query.")
    return f"{base_url.rstrip('/')}/api/update_device_twin/{quote(device_id, safe='')}"


def main():
    st.set_page_config(page_title="Cat Camera Configuration")
    st.title("Cat Camera Configuration")

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    base_url = os.getenv("AZURE_FUNCTION_BASE_URL", "").strip()
    function_key = os.getenv("AZURE_FUNCTION_KEY", "").strip()
    device_id = os.getenv("IOT_DEVICE_ID", "").strip()

    if not all((base_url, function_key, device_id)):
        st.error("Set AZURE_FUNCTION_BASE_URL, AZURE_FUNCTION_KEY, and IOT_DEVICE_ID before starting the dashboard.")
        return
    try:
        endpoint = function_endpoint(base_url, device_id)
    except ValueError:
        st.error("AZURE_FUNCTION_BASE_URL must be an HTTPS Function App URL without a path or query.")
        return

    st.text(f"Device: {device_id}")
    st.write("Enter one or both intervals in seconds. Leave a field blank to keep its current desired value.")

    with st.form("device_config"):
        upload_interval = st.number_input(
            "Upload interval (seconds)", min_value=1, value=None, step=1,
            placeholder="Leave unchanged", key="upload_interval",
        )
        config_update_interval = st.number_input(
            "Config update interval (seconds)", min_value=1, value=None, step=1,
            placeholder="Leave unchanged", key="config_update_interval",
        )
        submitted = st.form_submit_button("Update device twin")

    if not submitted:
        return

    patch = {
        name: value
        for name, value in (
            ("upload_interval", upload_interval),
            ("config_update_interval", config_update_interval),
        )
        if value is not None
    }
    if not patch:
        st.warning("Enter at least one interval before submitting.")
        return

    try:
        with st.spinner("Updating the device twin…"):
            response = requests.patch(
                endpoint,
                json=patch,
                headers={"x-functions-key": function_key},
                timeout=(5, 20),
                allow_redirects=False,
            )
    except requests.exceptions.Timeout:
        st.error("The Azure Function timed out. Check the device twin before retrying.")
        return
    except requests.exceptions.RequestException:
        st.error("Could not reach the Azure Function.")
        return

    if response.status_code in (400, 422):
        st.error(f"The Azure Function rejected these settings (HTTP {response.status_code}).")
    elif response.status_code in (401, 403):
        st.error("The Azure Function denied access. Check the dashboard's Function key and app access settings.")
    elif response.status_code != 200:
        st.error(f"The Azure Function returned HTTP {response.status_code}.")
    else:
        try:
            desired = response.json()
        except ValueError:
            st.error("The Azure Function returned an unexpected response. Check the device twin before retrying.")
            return
        if not isinstance(desired, dict):
            st.error("The Azure Function did not return the desired properties. Check the device twin before retrying.")
            return
        st.success("Desired settings saved in IoT Hub. The device will apply them the next time it checks for configuration while online.")
        st.json({name: desired[name] for name in ("upload_interval", "config_update_interval") if name in desired})


if __name__ == "__main__":
    main()
