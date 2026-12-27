from utils.helper import (
    get_active_mothers,
    update_registration_step,
    region_prompt,
    county_prompt,
    send_message
)

def request_missing_locations():
    mothers = get_active_mothers()

    for mother in mothers:
        lid = mother[0]
        region = mother[4]
        county = mother[5]

        if not region:
            update_registration_step(lid, "awaiting_region")
            send_message(lid, region_prompt())

        elif not county:
            update_registration_step(lid, "awaiting_county")
            send_message(lid, county_prompt(region))


if __name__ == "__main__":
    request_missing_locations()