
import logging
import os
from datetime import datetime
from flask import Flask, render_template
from dotenv import load_dotenv

from utils import webhooks, helper

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

secret = os.environ.get('SECRET_KEY')

if not secret:
    raise RuntimeError("SECRET_KEY not set")

app = Flask(__name__)
app.secret_key = secret
app.jinja_env.globals['now'] = datetime.now


# Routes
@app.route('/')
def index():  
    return render_template('index.html', stats=helper.get_dashboard_stats())

@app.route('/webhooks/message', methods=['POST'])
def handle_webhook_message():
    return webhooks.message()


@app.route('/terms')
def terms_route():
    return render_template('terms.html')


@app.route('/privacy')
def privacy_route():
    return render_template('privacy.html')


if __name__ == '__main__':
    debug_mode = os.getenv('IS_DEBUG', 'False') in ['True', '1', 't']
    app.run(host="0.0.0.0", port=5000, debug=debug_mode)