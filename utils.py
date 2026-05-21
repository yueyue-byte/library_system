from datetime import datetime, timedelta
from database import get_db

def calculate_fine(due_date, return_date, fine_per_day=0.1):
    if return_date and return_date > due_date:
        days = (return_date - due_date).days
        return round(days * fine_per_day, 2)
    return 0

def check_reservation(book_id):
    db = get_db()
    row = db.execute('SELECT user_id FROM reservations WHERE book_id = ? AND status = "waiting" ORDER BY reservation_date LIMIT 1', (book_id,)).fetchone()
    db.close()
    return row['user_id'] if row else None

def is_login_blocked(username, ip, limit=5, lock_minutes=15):
    db = get_db()
    cutoff = datetime.now() - timedelta(minutes=lock_minutes)
    count = db.execute('SELECT COUNT(*) as cnt FROM login_fails WHERE (username = ? OR ip = ?) AND fail_time > ?',
                       (username, ip, cutoff)).fetchone()['cnt']
    db.close()
    return count >= limit

def log_login_fail(username, ip):
    db = get_db()
    db.execute('INSERT INTO login_fails (username, ip) VALUES (?, ?)', (username, ip))
    db.commit()
    db.close()