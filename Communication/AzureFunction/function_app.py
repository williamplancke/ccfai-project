
import azure.functions as func
from azure.iot.hub import IoTHubRegistryManager
from azure.iot.hub.models import Twin, TwinProperties
from jsonschema import Draft202012Validator, validators
import os
import json
import logging


app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)

INTERVAL_SCHEMA = {"type": "integer", "minimum": 1}
DEVICE_CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "upload_interval": INTERVAL_SCHEMA,
        "config_update_interval": INTERVAL_SCHEMA,
    },
    "minProperties": 1,
    "additionalProperties": False,
}

# JSON Schema normally treats 8.0 as an integer. The device expects Python ints.
strict_integer_checker = Draft202012Validator.TYPE_CHECKER.redefine(
    "integer", lambda _, value: type(value) is int
)
config_validator = validators.extend(
    Draft202012Validator, type_checker=strict_integer_checker
)(DEVICE_CONFIG_SCHEMA)


@app.route(route="update_device_twin/{device_id}", methods=["PATCH"])
def update_device_twin(req: func.HttpRequest) -> func.HttpResponse:

    device_id = req.route_params.get("device_id")

    try:
        desired_properties = req.get_json()

    except ValueError:
        return func.HttpResponse("Invalid JSON body", status_code=422)

    error = next(config_validator.iter_errors(desired_properties), None)
    if error is not None:
        field = ".".join(map(str, error.path)) or "Request body"
        return func.HttpResponse(f"{field}: {error.message}", status_code=422)

    try:
        registry_manager = IoTHubRegistryManager.from_connection_string(
            os.environ["IOTHUB_SERVICE_CONNECTION_STRING"]
        )

        twin = registry_manager.get_twin(device_id)

        twin_patch = Twin(
            properties=TwinProperties(
                desired=desired_properties
            )
        )

        updated_twin = registry_manager.update_twin(
            device_id,
            twin_patch,
            twin.etag
        )

        return func.HttpResponse(
            json.dumps(updated_twin.properties.desired),
            status_code=200,
            mimetype="application/json"
        )

    except Exception:
        logging.exception("Failed to update device twin")

        return func.HttpResponse(
            "Failed to update device twin",
            status_code=500
        )
