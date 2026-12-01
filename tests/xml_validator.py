from enum import Enum, auto
from pathlib import Path

import xmlschema

from scenariogeneration.xosc import OpenSCENARIOVersionError


class ValidationResponse(Enum):
    """Enum for MarkRule"""

    OK = auto()
    OSC_VERSION = auto()
    XSD_FAILURE = auto()  # should not be asserted as true!
    UNKNOWN_ERROR = auto()


SCHEMA_DIR = Path("scenariogeneration", "schemas")

schemas = [
    xmlschema.XMLSchema(SCHEMA_DIR / f"OpenSCENARIO_1_{minor}.xsd")
    for minor in ("0", "1", "2", "3_1", "4")
]
xodr_schema_1_8 = xmlschema.XMLSchema11(SCHEMA_DIR / "opendrive_1_8_core.xsd")
xodr_schema = xmlschema.XMLSchema11(
    SCHEMA_DIR / "opendrive_1_9" / "OpenDRIVE_Core.xsd"
)


def version_validation(
    top_element_name,
    scenariogeneration_object,
    osc_version=2,
    wanted_schema="xosc",
    wanted_name_of_element=None,
):
    if wanted_schema == "xosc":
        schema = schemas[osc_version]
        scenariogeneration_object.setVersion(minor=osc_version)
    elif wanted_schema == "xodr":
        schema = xodr_schema
    no_xsd = True
    validator = None
    try:
        if top_element_name:
            validator = schema.create_element("Test", type=top_element_name)
        else:
            validator = schema

    except xmlschema.validators.exceptions.XMLSchemaParseError as e:
        no_xsd = True

    try:
        if wanted_name_of_element is None:
            element_to_test = scenariogeneration_object.get_element()
        else:
            element_to_test = scenariogeneration_object.get_element(
                wanted_name_of_element
            )
    except OpenSCENARIOVersionError as e:
        if validator or no_xsd:
            return ValidationResponse.OSC_VERSION
        else:
            return ValidationResponse.UNKNOWN_ERROR
    except Exception as e:
        return ValidationResponse.UNKNOWN_ERROR

    if validator is None:
        return ValidationResponse.UNKNOWN_ERROR

    try:
        validator.validate(element_to_test)
        return ValidationResponse.OK
    except Exception as e:
        print(e)
        return ValidationResponse.XSD_FAILURE
