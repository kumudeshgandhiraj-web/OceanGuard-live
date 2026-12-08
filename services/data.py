"""Single entry point used by the API and the satellite gateway."""
from . import common, gdacs, openmeteo, sample


def hazards(lat, lon):
    if common.USE_SAMPLE_DATA:
        return sample.hazards(lat, lon)
    return gdacs.get_cyclone_alerts(lat, lon)


def conditions(lat, lon):
    if common.USE_SAMPLE_DATA:
        return sample.conditions(lat, lon)
    return openmeteo.get_ocean_conditions(lat, lon)


def pfz(lat, lon):
    if common.USE_SAMPLE_DATA:
        return sample.pfz(lat, lon)
    # INCOIS Potential Fishing Zone advisories have no open API we can use yet.
    return common.envelope(
        "INCOIS PFZ", [], status="not_connected",
        notices=["INCOIS fishing-zone advisories are not connected yet. "
                 "Get them from INCOIS (incois.gov.in) or your fisheries department."])
