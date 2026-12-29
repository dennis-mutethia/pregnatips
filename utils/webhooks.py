
import logging
import re

from dotenv import load_dotenv
from flask import request, jsonify

from utils import helper
from utils.waha import WAHA

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


WELCOME_MESSAGE = (
    "Welcome to PregnaTips! 🤰\n\n"
    "We will send you daily pregnancy tips covering diet, nutrition, "
    "medications, warning signs and other useful information throughout "
    "your pregnancy.\n\n"
    "These tips are for general education and DO NOT replace advice "
    "from a qualified healthcare professional.\n\n"
    "Reply with the word \"stop\" or \"unsubscribe\" anytime to stop "
    "receiving the tips."
)


UNSUBSCRIBE_MESSAGE = (
    "You have been unsubscribed from PregnaTips and will no longer "
    "receive tips.\n\n"
    "Reply with your pregnancy week e.g. \"week 15\" anytime to "
    "subscribe again."
)


# =========================================================
# WHATSAPP MESSAGE SENDING
# =========================================================

def send_text(lid, message):
    try:
        WAHA().send_text(lid, message)

    except Exception:
        logger.exception(
            "Failed to send WhatsApp message to %s",
            lid
        )


# =========================================================
# PREGNANCY WEEK EXTRACTION
# =========================================================

def extract_week_update_message(body):
    """
    Recognize explicit pregnancy-week updates only.

    Avoid interpreting questions such as:
    "What happens in week 15?"
    as a request to update the mother's pregnancy week.
    """

    text = (body or "").strip().lower()

    patterns = (
        r"(?:week|weeks|wk|wks|wiki)(?:\s+ya)?\s*[:\-]?\s*(\d{1,2})",
        r"(?:i am|i'm|im)\s+(?:in\s+)?(?:week\s+)?(\d{1,2})\s+weeks?(?:\s+pregnant)?",
        r"(?:nina|niko)\s+wiki\s+ya?\s*(\d{1,2})",
    )

    if text.isdigit():
        week = int(text)
        return week if 1 <= week <= 42 else None

    for pattern in patterns:
        match = re.fullmatch(pattern, text)

        if match:
            week = int(match.group(1))
            return week if 1 <= week <= 42 else None

    return None


# =========================================================
# REGISTRATION PROCESSING
# =========================================================

def process_registration(lid, mother, body):

    step = mother[6] or "complete"
    language = mother[3] or "en"

    selection = body.strip().lower()

    # -----------------------------------------------------
    # LANGUAGE SELECTION
    # -----------------------------------------------------

    if step in ("awaiting_language", "changing_language"):

        changing_language = step == "changing_language"

        if selection in ("skip", "s"):

            selected_language = "en"

        elif selection in ("1", "english", "en"):

            selected_language = "en"

        elif selection in (
            "2",
            "kiswahili",
            "swahili",
            "sw"
        ):

            selected_language = "sw"

        else:

            send_text(
                lid,
                helper.language_prompt()
            )

            return True

        updated = helper.update_mother_language(
            lid,
            selected_language
        )

        if not updated:
            return True

        if changing_language:

            helper.update_registration_step(
                lid,
                "complete"
            )

            send_text(
                lid,
                helper.get_language_message(
                    selected_language,
                    "Your language preference has been updated to English. "
                    "Your daily pregnancy tips will now be sent in English.",
                    "Lugha yako imebadilishwa kuwa Kiswahili. "
                    "Sasa utapokea ujumbe wako wa kila siku kwa Kiswahili."
                )
            )

        else:

            helper.update_registration_step(
                lid,
                "awaiting_region"
            )

            send_text(
                lid,
                helper.region_prompt(selected_language)
            )

        return True

    # -----------------------------------------------------
    # REGION SELECTION
    # -----------------------------------------------------

    if step == "awaiting_region":

        if selection in ("skip", "s"):

            helper.update_registration_step(
                lid,
                "complete"
            )

            send_text(
                lid,
                helper.get_language_message(
                    language,
                    "No problem! You can provide your location anytime.\n\n"
                    "You will continue receiving your daily pregnancy tips. ❤️",
                    "Hakuna shida! Unaweza kutoa eneo lako wakati wowote.\n\n"
                    "Utaendelea kupokea ujumbe wako wa kila siku kuhusu ujauzito. ❤️"
                )
            )

            return True

        if selection not in helper.REGIONS:

            send_text(
                lid,
                helper.region_prompt(language)
            )

            return True

        updated = helper.update_mother_region(
            lid,
            selection
        )

        if not updated:
            return True

        logger.info(
            "Mother %s selected region %s",
            lid,
            helper.REGIONS[selection]["name"]
        )

        send_text(
            lid,
            helper.county_prompt(
                selection,
                language
            )
        )

        return True

    # -----------------------------------------------------
    # COUNTY SELECTION
    # -----------------------------------------------------

    if step == "awaiting_county":

        if selection in ("skip", "s"):

            helper.update_registration_step(
                lid,
                "complete"
            )

            send_text(
                lid,
                helper.get_language_message(
                    language,
                    "Thank you! You can provide your county anytime.\n\n"
                    "You will continue receiving your daily pregnancy tips. ❤️",
                    "Asante! Unaweza kutoa kaunti yako wakati wowote.\n\n"
                    "Utaendelea kupokea ujumbe wako wa kila siku kuhusu ujauzito. ❤️"
                )
            )

            return True

        region_name = mother[4]

        region_key = next(
            (
                key
                for key, value in helper.REGIONS.items()
                if value["name"] == region_name
            ),
            None
        )

        if not region_key:

            helper.update_registration_step(
                lid,
                "awaiting_region"
            )

            send_text(
                lid,
                helper.region_prompt(language)
            )

            return True

        counties = helper.REGIONS[region_key]["counties"]

        if not selection.isdigit():

            send_text(
                lid,
                helper.county_prompt(
                    region_key,
                    language
                )
            )

            return True

        county_index = int(selection) - 1

        if county_index < 0 or county_index >= len(counties):

            send_text(
                lid,
                helper.county_prompt(
                    region_key,
                    language
                )
            )

            return True

        county = counties[county_index]

        updated = helper.update_mother_county(
            lid,
            county
        )

        if not updated:
            return True

        logger.info(
            "Mother %s selected county %s",
            lid,
            county
        )

        send_text(
            lid,
            helper.get_language_message(
                language,

                (
                    "Registration completed! ❤️\n\n"
                    f"Region: {region_name}\n"
                    f"County: {county}\n\n"
                    "Thank you for sharing your location. "
                    "You will continue receiving your daily pregnancy tips.\n\n"
                    "Reply LANGUAGE anytime to change your preferred language.\n"
                    "Reply LOCATION anytime to change your location."
                ),

                (
                    "Usajili umekamilika! ❤️\n\n"
                    f"Eneo: {region_name}\n"
                    f"Kaunti: {county}\n\n"
                    "Asante kwa kushiriki eneo lako. "
                    "Utaendelea kukutumia ujumbe wako wa kila siku kuhusu ujauzito.\n\n"
                    "Jibu LANGUAGE kubadilisha lugha yako.\n"
                    "Jibu LOCATION kubadilisha eneo lako."
                )
            )
        )

        return True

    return False


# =========================================================
# MAIN WEBHOOK
# =========================================================

def message():

    try:

        if request.method == "POST":

            data = request.get_json(silent=True) or {}

            payload = data.get("payload") or {}

            body = payload.get("body")
            from_lid = payload.get("from")

            # -------------------------------------------------
            # IGNORE OUR OWN OUTGOING MESSAGES
            # -------------------------------------------------

            if payload.get("fromMe") is True:

                return jsonify({
                    "status": "success",
                    "code": 200,
                    "message": "Ignored outgoing message"
                }), 200

            # -------------------------------------------------
            # IGNORE GROUPS, STATUS BROADCASTS AND NON-MESSAGE EVENTS
            # -------------------------------------------------

            if (
                data.get("event") != "message"
                or not body
                or not from_lid
                or "@g.us" in from_lid
                or "@broadcast" in from_lid
            ):

                return jsonify({
                    "status": "success",
                    "code": 200,
                    "message": "Ignored"
                }), 200

            body = body.strip()

            command = body.lower()

            logger.info(
                "Incoming message from %s: %s",
                from_lid,
                body
            )

            mother = helper.get_mother(from_lid)

            # -------------------------------------------------
            # UNSUBSCRIBE
            # -------------------------------------------------

            if command in ("stop", "unsubscribe"):

                if mother:

                    helper.deactivate_mother(from_lid)

                    send_text(
                        from_lid,
                        UNSUBSCRIBE_MESSAGE
                    )

                return jsonify({
                    "status": "success",
                    "code": 200,
                    "message": "Unsubscribed"
                }), 200

            # -------------------------------------------------
            # EXISTING SUBSCRIBER
            # -------------------------------------------------

            if mother:

                step = mother[6] or "complete"

                # ---------------------------------------------
                # CHANGE LANGUAGE
                # ---------------------------------------------

                if command == "language":

                    helper.update_registration_step(
                        from_lid,
                        "changing_language"
                    )

                    send_text(
                        from_lid,
                        helper.language_prompt()
                    )

                    return jsonify({
                        "status": "success",
                        "code": 200,
                        "message": "Language selection requested"
                    }), 200

                # ---------------------------------------------
                # CHANGE LOCATION
                # ---------------------------------------------

                if command == "location":

                    helper.update_registration_step(
                        from_lid,
                        "awaiting_region"
                    )

                    send_text(
                        from_lid,
                        helper.region_prompt(
                            mother[3] or "en"
                        )
                    )

                    return jsonify({
                        "status": "success",
                        "code": 200,
                        "message": "Location selection requested"
                    }), 200

                # ---------------------------------------------
                # PROCESS PENDING REGISTRATION
                # ---------------------------------------------

                if step in (
                    "awaiting_language",
                    "changing_language",
                    "awaiting_region",
                    "awaiting_county"
                ):

                    handled = process_registration(
                        from_lid,
                        mother,
                        body
                    )

                    if handled:

                        return jsonify({
                            "status": "success",
                            "code": 200,
                            "message": "Registration processed"
                        }), 200

                # ---------------------------------------------
                # UPDATE PREGNANCY WEEK
                # ---------------------------------------------

                week = extract_week_update_message(body)

                logger.info(
                    "Extracted week: %s from message: %s",
                    week,
                    body
                )

                if week:

                    mother = helper.update_mother_week(
                        from_lid,
                        week
                    )

                    if mother:

                        language = mother[3] or "en"

                        send_text(
                            from_lid,
                            helper.get_language_message(
                                language,

                                (
                                    f"Thank you for updating your pregnancy "
                                    f"week to {week}. We will continue sending "
                                    "you relevant tips."
                                ),

                                (
                                    f"Asante kwa kusasisha wiki yako ya "
                                    f"ujauzito hadi wiki ya {week}. "
                                    "Tutaendelea kukutumia ujumbe unaokufaa."
                                )
                            )
                        )

                        # Send the tip for the updated pregnancy week.
                        helper.send_tip_to_mother(mother)

                else:

                    # -----------------------------------------
                    # AI CONVERSATION
                    # -----------------------------------------

                    from ai.assistant import handle_message

                    ai_response = handle_message(
                        lid=from_lid,
                        message=body
                    )

                    if ai_response:
                        send_text(from_lid, ai_response)

                return jsonify({
                    "status": "success",
                    "code": 200,
                    "message": "Message processed"
                }), 200

            # -------------------------------------------------
            # NEW SUBSCRIBER
            # -------------------------------------------------

            week = extract_week_update_message(body)

            logger.info(
                "New subscriber week: %s",
                week
            )

            if week:

                created = helper.create_mother(
                    lid=from_lid,
                    start_week=week
                )

                if created:

                    mother = helper.get_mother(from_lid)

                    send_text(
                        from_lid,
                        WELCOME_MESSAGE
                    )

                    # IMPORTANT:
                    # Send the first tip immediately.
                    # Registration preferences are optional.
                    if mother:

                        helper.send_tip_to_mother(mother)

                        # Start optional registration.
                        send_text(
                            from_lid,
                            helper.language_prompt()
                        )

            else:

                send_text(
                    from_lid,
                    "Welcome to PregnaTips! 🤰\n\n"
                    "To subscribe, kindly send your pregnancy week.\n"
                    "For example: week 15."
                )

    except Exception:

        logger.exception(
            "Error processing PregnaTips webhook"
        )

    return jsonify({
        "status": "success",
        "code": 200,
        "message": "Webhook received and processed successfully"
    }), 200
