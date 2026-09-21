
            
from utils import helper


if __name__ == '__main__':
    mothers = helper.get_active_mothers()

    for mother in mothers:
        helper.send_tip_to_mother(mother)