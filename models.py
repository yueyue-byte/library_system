from database import get_db

def get_config(key, default=''):
    db = get_db()
    row = db.execute('SELECT value FROM system_config WHERE key = ?', (key,)).fetchone()
    db.close()
    return row['value'] if row else default

def set_config(key, value):
    db = get_db()
    db.execute('UPDATE system_config SET value = ? WHERE key = ?', (value, key))
    db.commit()
    db.close()

def add_points(user_id, points, reason, related_id=0):
    if points == 0:
        return
    db = get_db()
    db.execute('UPDATE users SET points = points + ? WHERE id = ?', (points, user_id))
    db.execute('INSERT INTO points_logs (user_id, change, reason, related_id) VALUES (?, ?, ?, ?)',
               (user_id, points, reason, related_id))
    db.commit()
    db.close()

def get_user_points(user_id):
    db = get_db()
    row = db.execute('SELECT points FROM users WHERE id = ?', (user_id,)).fetchone()
    db.close()
    return row['points'] if row else 0

def get_points_logs(user_id, limit=20):
    db = get_db()
    logs = db.execute('SELECT * FROM points_logs WHERE user_id = ? ORDER BY created_at DESC LIMIT ?', (user_id, limit)).fetchall()
    db.close()
    return logs

def get_user_by_username(username):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE username = ? AND deleted = 0', (username,)).fetchone()
    db.close()
    return user

def get_user_by_id_card(id_card):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id_card = ? AND deleted = 0', (id_card,)).fetchone()
    db.close()
    return user

def get_user_by_phone(phone):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE phone = ? AND deleted = 0', (phone,)).fetchone()
    db.close()
    return user

def create_user(username, password, real_name, id_card, phone, email='', role='reader'):
    from werkzeug.security import generate_password_hash
    db = get_db()
    try:
        db.execute(
            'INSERT INTO users (username, password, real_name, id_card, phone, email, role) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (username, generate_password_hash(password), real_name, id_card, phone, email, role)
        )
        db.commit()
        db.close()
        return True, "注册成功"
    except Exception as e:
        db.rollback()
        db.close()
        if "username" in str(e):
            return False, "用户名已存在"
        elif "id_card" in str(e):
            return False, "身份证号已被注册"
        elif "phone" in str(e):
            return False, "手机号已被注册"
        return False, "注册失败"

def verify_user(username, password):
    from werkzeug.security import check_password_hash
    user = get_user_by_username(username)
    if user and check_password_hash(user['password'], password):
        return user
    return None

def add_log(admin_id, action, target_type, target_id, details=''):
    db = get_db()
    db.execute('INSERT INTO logs (admin_id, action, target_type, target_id, details) VALUES (?, ?, ?, ?, ?)',
               (admin_id, action, target_type, target_id, details))
    db.commit()
    db.close()