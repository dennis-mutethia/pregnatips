

import logging

from dotenv import load_dotenv
from flask import request, jsonify

from utils import helper
from utils.waha import WAHA

load_dotenv()

# Configure logging for debugging and monitoring
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
           
            
def message():
    try:
        # Process the incoming request
        if request.method == 'POST':
            data = request.get_json() 
            # logger.info(json.dumps(data))   
            
            body = data.get("payload").get("body")
            from_lid = data.get("payload").get("from")
            
            #Added to Group
            if data.get("event") == "message" and body and '@g.us' not in from_lid:  
                mother = helper.get_mother(from_lid)

                if mother:
                    # WAHA().send_text(
                    #     from_lid, 
                    #     "Thank you for your inquiry. One of our support agents will get back to you."
                    # )   
                    
                    week = helper.extract_week(body)
                    logger.info("Extracted week: %s from message: %s", week, body)  
                    if week:
                        helper.update_mother_week(from_lid, week)
                        WAHA().send_text(
                            from_lid,
                            f"Thank you for updating your pregnancy week to {week}. We will continue sending you relevant tips."
                        ) 
                        helper.send_tip_to_mother(mother) 
                    
                else:
                    week = helper.extract_week(body)
                    logger.info("Extracted week: %s from message: %s", week, body)

                    if week is None:
                        # WAHA().send_text(
                        #     from_lid,
                        #     'Kindly reply with your pregnancy week e.g. "week 15".'
                        # )
                        pass
                    
                    else:
                        helper.create_mother(
                            lid=from_lid,
                            start_week=week
                        )

                        WAHA().send_text(
                            from_lid,
                            """Welcome to PregnaTips! 🤰

We will send you daily pregnancy tips covering diet, nutrition, medications, warning signs and other useful information throughout your pregnancy.

These tips are for general education and DO NOT replace advice from a qualified healthcare professional."""
                )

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

