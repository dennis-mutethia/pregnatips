
URGENT_KEYWORDS = [
    # English
    "heavy bleeding",
    "severe bleeding",
    "bleeding heavily",
    "seizure",
    "convulsions",
    "difficulty breathing",
    "cannot breathe",
    "severe abdominal pain",
    "severe stomach pain",
    "unconscious",
    "fainted",
    "loss of consciousness",
    "severe headache with blurred vision",

    # Kiswahili
    "kutokwa damu nyingi",
    "damu nyingi",
    "degedege",
    "kupumua kwa shida",
    "kushindwa kupumua",
    "maumivu makali ya tumbo",
    "amepoteza fahamu",
    "kupoteza fahamu",
    "kichwa kinauma sana",
]


def contains_urgent_warning(message):
    if not message:
        return False

    message = message.lower().strip()

    return any(
        keyword in message
        for keyword in URGENT_KEYWORDS
    )


def urgent_response(language="en"):
    if language == "sw":
        return (
            "⚠️ *Tafadhali tafuta msaada wa kitabibu mara moja.*\n\n"
            "Dalili unazoeleza zinaweza kuhitaji huduma ya dharura. "
            "Nenda hospitalini au kituo cha afya kilicho karibu nawe "
            "sasa hivi. Usichelewe kusubiri majibu kupitia WhatsApp.\n\n"
            "Ikiwezekana, mwombe mtu akusindikize."
        )

    return (
        "⚠️ *Please seek medical attention immediately.*\n\n"
        "The symptoms you describe may require emergency care. "
        "Please go to the nearest hospital or healthcare facility "
        "now. Do not delay treatment while waiting for WhatsApp replies.\n\n"
        "If possible, ask someone to accompany you."
    )
