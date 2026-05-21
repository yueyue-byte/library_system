from flask import Blueprint, render_template, request, jsonify, session, flash, redirect, url_for
from database import get_db
from models import get_config, add_points, get_user_points, get_points_logs
from config import Config as DefaultConfig
from datetime import datetime, timedelta
from utils import calculate_fine, check_reservation
from functools import wraps
import traceback

reader_bp = Blueprint('reader', __name__, url_prefix='/reader')

def reader_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'reader':
            flash('需要读者权限', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

@reader_bp.route('/')
@reader_required
def dashboard():
    uid = session['user_id']
    db = get_db()
    # 检查用户是否存在
    user = db.execute('SELECT id, points FROM users WHERE id = ? AND deleted = 0', (uid,)).fetchone()
    if not user:
        session.clear()
        flash('用户不存在或已被删除，请重新登录', 'danger')
        db.close()
        return redirect(url_for('auth.login'))
    points = user['points']
    current = db.execute('SELECT COUNT(*) as cnt FROM borrow_records WHERE user_id = ? AND status = "borrowed"', (uid,)).fetchone()['cnt']
    history = db.execute('SELECT COUNT(*) as cnt FROM borrow_records WHERE user_id = ? AND status = "returned"', (uid,)).fetchone()['cnt']
    recent = db.execute('''
        SELECT br.*, b.title FROM borrow_records br JOIN books b ON br.book_id = b.id
        WHERE br.user_id = ? ORDER BY br.borrow_date DESC LIMIT 5
    ''', (uid,)).fetchall()
    max_borrow = int(get_config('max_borrow_per_user', DefaultConfig.MAX_BORROW_PER_USER))
    db.close()
    return render_template('reader_dashboard.html', current=current, history=history,
                           recent=recent, points=points, max_borrow=max_borrow)

@reader_bp.route('/books')
@reader_required
def books():
    page = request.args.get('page', 1, type=int)
    per_page = 12
    keyword = request.args.get('keyword', '').strip()
    category_id = request.args.get('category', type=int)
    db = get_db()
    query = 'SELECT b.*, c.name as category_name, (b.quantity - b.borrowed) as available FROM books b JOIN categories c ON b.category_id = c.id WHERE b.deleted = 0'
    params = []
    if keyword:
        query += ' AND (b.title LIKE ? OR b.author LIKE ? OR b.isbn LIKE ?)'
        like = f'%{keyword}%'
        params.extend([like, like, like])
    if category_id:
        query += ' AND b.category_id = ?'
        params.append(category_id)
    query += ' ORDER BY b.id LIMIT ? OFFSET ?'
    params.extend([per_page, (page-1)*per_page])
    books = db.execute(query, params).fetchall()
    total = db.execute('SELECT COUNT(*) as cnt FROM books b WHERE b.deleted = 0' + (' AND title LIKE ?' if keyword else ''),
                       (f'%{keyword}%',) if keyword else ()).fetchone()['cnt']
    categories = db.execute('SELECT * FROM categories ORDER BY name').fetchall()
    db.close()
    return render_template('reader_books.html', books=books, categories=categories,
                           keyword=keyword, category=category_id, page=page, total=total, per_page=per_page)

@reader_bp.route('/borrow/<int:book_id>', methods=['POST'])
@reader_required
def borrow_ajax(book_id):
    try:
        uid = session['user_id']
        db = get_db()
        # 检查用户
        user = db.execute('SELECT id FROM users WHERE id = ? AND deleted = 0', (uid,)).fetchone()
        if not user:
            db.close()
            return jsonify({'success': False, 'msg': '用户无效'})
        # 检查图书
        book = db.execute('SELECT id, quantity, borrowed, title FROM books WHERE id = ? AND deleted = 0', (book_id,)).fetchone()
        if not book:
            db.close()
            return jsonify({'success': False, 'msg': '图书不存在'})
        available = book['quantity'] - book['borrowed']
        if available <= 0:
            # 预约
            existing = db.execute('SELECT id FROM reservations WHERE user_id = ? AND book_id = ? AND status = "waiting"', (uid, book_id)).fetchone()
            if not existing:
                db.execute('INSERT INTO reservations (user_id, book_id, reservation_date, status) VALUES (?, ?, ?, ?)',
                           (uid, book_id, datetime.now().date(), 'waiting'))
                db.commit()
                db.close()
                return jsonify({'success': True, 'msg': f'《{book["title"]}》已无库存，已为您添加预约，请留意通知'})
            else:
                db.close()
                return jsonify({'success': False, 'msg': '您已预约过这本书，请耐心等待'})
        # 正常借阅
        max_borrow = int(get_config('max_borrow_per_user', DefaultConfig.MAX_BORROW_PER_USER))
        cur = db.execute('SELECT COUNT(*) as cnt FROM borrow_records WHERE user_id = ? AND status = "borrowed"', (uid,)).fetchone()['cnt']
        if cur >= max_borrow:
            db.close()
            return jsonify({'success': False, 'msg': f'最多同时借{max_borrow}本书'})
        loan_days = int(get_config('loan_days', DefaultConfig.LOAN_DAYS))
        borrow_date = datetime.now().date()
        due_date = borrow_date + timedelta(days=loan_days)
        db.execute('INSERT INTO borrow_records (user_id, book_id, borrow_date, due_date, status) VALUES (?, ?, ?, ?, ?)',
                   (uid, book_id, borrow_date, due_date, 'borrowed'))
        db.execute('UPDATE books SET borrowed = borrowed + 1, borrow_count = borrow_count + 1 WHERE id = ?', (book_id,))
        points = int(get_config('points_per_borrow', DefaultConfig.POINTS_PER_BORROW))
        if points > 0:
            db.execute('UPDATE users SET points = points + ? WHERE id = ?', (points, uid))
            db.execute('INSERT INTO points_logs (user_id, change, reason, related_id) VALUES (?, ?, ?, ?)',
                       (uid, points, f'借阅《{book["title"]}》', book_id))
        db.commit()
        db.close()
        return jsonify({'success': True, 'msg': f'《{book["title"]}》借阅成功，应还日期：{due_date}'})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'msg': str(e)})

@reader_bp.route('/renew/<int:record_id>', methods=['POST'])
@reader_required
def renew(record_id):
    try:
        uid = session['user_id']
        db = get_db()
        renew_times = int(get_config('renew_times', DefaultConfig.RENEW_TIMES))
        renew_days = int(get_config('renew_days', DefaultConfig.RENEW_DAYS))
        record = db.execute('SELECT * FROM borrow_records WHERE id = ? AND user_id = ? AND status = "borrowed"', (record_id, uid)).fetchone()
        if not record:
            db.close()
            return jsonify({'success': False, 'msg': '记录不存在或已归还'})
        if record['renew_count'] >= renew_times:
            db.close()
            return jsonify({'success': False, 'msg': f'最多只能续借{renew_times}次'})
        new_due = datetime.strptime(record['due_date'], '%Y-%m-%d').date() + timedelta(days=renew_days)
        db.execute('UPDATE borrow_records SET due_date = ?, renew_count = renew_count + 1 WHERE id = ?', (new_due, record_id))
        db.commit()
        db.close()
        return jsonify({'success': True, 'msg': f'续借成功，新应还日期：{new_due}'})
    except Exception as e:
        return jsonify({'success': False, 'msg': str(e)})

@reader_bp.route('/return/<int:record_id>', methods=['POST'])
@reader_required
def return_ajax(record_id):
    try:
        uid = session['user_id']
        db = get_db()
        record = db.execute('''
            SELECT br.*, b.title FROM borrow_records br
            JOIN books b ON br.book_id = b.id
            WHERE br.id = ? AND br.user_id = ? AND br.status = "borrowed"
        ''', (record_id, uid)).fetchone()
        if not record:
            db.close()
            return jsonify({'success': False, 'msg': '记录不存在或已归还'})
        return_date = datetime.now().date()
        due = datetime.strptime(record['due_date'], '%Y-%m-%d').date()
        fine_per_day = float(get_config('fine_per_day', DefaultConfig.FINE_PER_DAY))
        fine = calculate_fine(due, return_date, fine_per_day)
        db.execute('UPDATE borrow_records SET return_date = ?, status = "returned", fine = ? WHERE id = ?', (return_date, fine, record_id))
        db.execute('UPDATE books SET borrowed = borrowed - 1 WHERE id = ?', (record['book_id'],))
        if fine > 0:
            points_penalty = int(get_config('points_overdue_penalty', DefaultConfig.POINTS_OVERDUE_PENALTY))
            if points_penalty < 0:
                db.execute('UPDATE users SET points = points + ? WHERE id = ?', (points_penalty, uid))
                db.execute('INSERT INTO points_logs (user_id, change, reason, related_id) VALUES (?, ?, ?, ?)',
                           (uid, points_penalty, f'逾期归还《{record["title"]}》', record_id))
        # 处理预约
        res_user = check_reservation(record['book_id'])
        if res_user:
            db.execute('UPDATE reservations SET status = "notified", notified = 1 WHERE user_id = ? AND book_id = ? AND status = "waiting"',
                       (res_user, record['book_id']))
        db.commit()
        db.close()
        msg = f'归还成功，逾期罚款：{fine}元' if fine > 0 else '归还成功'
        return jsonify({'success': True, 'msg': msg})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'msg': str(e)})

@reader_bp.route('/history')
@reader_required
def history():
    uid = session['user_id']
    db = get_db()
    records = db.execute('''
        SELECT br.*, b.title, b.author, b.isbn FROM borrow_records br
        JOIN books b ON br.book_id = b.id
        WHERE br.user_id = ? ORDER BY br.borrow_date DESC
    ''', (uid,)).fetchall()
    db.close()
    return render_template('reader_history.html', records=records)

@reader_bp.route('/reservations')
@reader_required
def reservations():
    uid = session['user_id']
    db = get_db()
    res_list = db.execute('''
        SELECT r.*, b.title as book_title
        FROM reservations r
        JOIN books b ON r.book_id = b.id
        WHERE r.user_id = ? AND r.status != 'cancelled'
        ORDER BY r.reservation_date DESC
    ''', (uid,)).fetchall()
    db.close()
    return render_template('reader_reservations.html', reservations=res_list)

@reader_bp.route('/cancel_reservation/<int:res_id>', methods=['POST'])
@reader_required
def cancel_reservation(res_id):
    uid = session['user_id']
    try:
        db = get_db()
        res = db.execute('SELECT * FROM reservations WHERE id = ? AND user_id = ? AND status = "waiting"', (res_id, uid)).fetchone()
        if not res:
            db.close()
            return jsonify({'success': False, 'msg': '预约不存在或无法取消'})
        db.execute('UPDATE reservations SET status = "cancelled" WHERE id = ?', (res_id,))
        db.commit()
        db.close()
        return jsonify({'success': True, 'msg': '已取消预约'})
    except Exception as e:
        return jsonify({'success': False, 'msg': str(e)})

@reader_bp.route('/points')
@reader_required
def points():
    uid = session['user_id']
    logs = get_points_logs(uid, 50)
    total_points = get_user_points(uid)
    return render_template('reader_points.html', logs=logs, total_points=total_points)