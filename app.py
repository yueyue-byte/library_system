from flask import Flask, render_template
from config import Config
from database import init_db
from auth_routes import auth_bp
from reader_routes import reader_bp
from admin_routes import admin_bp
import os

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# 初始化数据库（会自动创建表和默认数据）
init_db()

app.register_blueprint(auth_bp)
app.register_blueprint(reader_bp)
app.register_blueprint(admin_bp)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/help')
def help_page():
    return render_template('help.html')

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000, threaded=False)