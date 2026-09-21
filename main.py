
            
from utils import helper
from utils.waha import WAHA


if __name__ == '__main__':
    mothers = helper.get_active_mothers()

    for mother in mothers:
        day = helper.get_current_day(
            mother["start_week"],
            mother["start_date"]
        )
        
        
        if day > 280:
            continue

        tip = helper.get_tip(day)

        if tip:
            WAHA().send_text(
                mother["lid"], 
                tip
            )        
    