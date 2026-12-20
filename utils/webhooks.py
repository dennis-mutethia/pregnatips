import logging

from dotenv import load_dotenv
from flask import request, jsonify

from utils import helper
from utils.waha import WAHA

load_dotenv()

# Configure logging for debugging and monitoring
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

WELCOME_MESSAGE = (
    "Welcome to PregnaTips! 🤰\n\n"
    "We will send you daily pregnancy tips covering diet, nutrition, medications, warning signs and other useful information throughout your pregnancy.\n\n"
    "These tips are for general education and DO NOT replace advice from a qualified healthcare professional.\n"
    "Reply with the word \"stop\" or \"unsubscribe\" anytime to stop receiving the tips."
)

UNSUBSCRIBE_MESSAGE = (
    "You have been unsubscribed from PregnaTips and tou will no longer receive tips.\n\n"
    "Reply with your pregnancy week e.g. \"week 15\" anytime to subscribe again."
)


def message():
    try:
        # Process the incoming request
        if request.method == 'POST':
            data = request.get_json()
            # logger.info(json.dumps(data))

            payload = data.get("payload") or {}
            body = payload.get("body")
            from_lid = payload.get("from")

            # Ignore group messages and empty bodies
            if data.get("event") == "message" and body and '@g.us' not in from_lid:
                mother = helper.get_mother(from_lid)

                # Unsubscribe request
                if body.strip().lower() in ("stop", "unsubscribe"):
                    if mother:
                        helper.deactivate_mother(from_lid)
                        WAHA().send_text(from_lid, UNSUBSCRIBE_MESSAGE)

                    return jsonify({
                        'status': 'success',
                        'code': 200,
                        'message': 'Unsubscribed'
                    }), 200

                week = helper.extract_week(body)
                logger.info("Extracted week: %s from message: %s", week, body)

                if mother:
                    # Existing subscriber updating their week
                    if week:
                        helper.update_mother_week(from_lid, week)
                        WAHA().send_text(
                            from_lid,
                            f"Thank you for updating your pregnancy week to {week}. "
                            "We will continue sending you relevant tips."
                        )
                                       
                        updated_mother = helper.get_mother(from_lid)
                        helper.send_tip_to_mother(updated_mother)

                else:
                    # New (or previously unsubscribed) user
                    if week:
                        helper.create_mother(
                            lid=from_lid,
                            start_week=week
                        )

                        WAHA().send_text(from_lid, WELCOME_MESSAGE)

                        mother = helper.get_mother(from_lid)
                        if mother:
                            helper.send_tip_to_mother(mother)

    except Exception as e:
        # Handle any errors
        logger.exception(e)

    return jsonify({
        'status': 'success',
        'code': 200,
        'message': 'Webhook received and processed successfully'
    }), 200