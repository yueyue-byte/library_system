from flask import Blueprint, render_template, request, jsonify, session, flash, redirect, url_for, current_app
from database import get_db
from models import add_log, get_config, set_config
from forms import BookForm
import openpyxl
import os
import requests
import re
from werkzeug.utils import secure_filename
from functools import wraps

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('需要管理员权限', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

def download_cover(isbn, save_folder):
    try:
        url = f"https://book.douban.com/isbn/{isbn}/"
        headers = {'User-Agent': 'Mozilla/5.0'}
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            match = re.search(r'<img[^>]+src="([^"]+)"[^>]+class="[^"]*cover[^"]*"', resp.text)
            if not match:
                match = re.search(r'<img[^>]+src="([^"]+)"[^>]+title="[^"]*封面[^"]*"', resp.text)
            if match:
                img_url = match.group(1)
                if not img_url.startswith('http'):
                    img_url = 'https:' + img_url
                img_data = requests.get(img_url, timeout=10).content
                ext = img_url.split('.')[-1].split('?')[0].lower()
                if ext not in ['jpg', 'jpeg', 'png', 'gif']:
                    ext = 'jpg'
                filename = secure_filename(f"{isbn}.{ext}")
                filepath = os.path.join(save_folder, filename)
                with open(filepath, 'wb') as f:
                    f.write(img_data)
                return filename
        api_url = f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg"
        img_data = requests.get(api_url, timeout=10).content
        if len(img_data) > 5000:
            filename = secure_filename(f"{isbn}.jpg")
            filepath = os.path.join(save_folder, filename)
            with open(filepath, 'wb') as f:
                f.write(img_data)
            return filename
        return None
    except Exception as e:
        print(f"下载封面失败 {isbn}: {e}")
        return None

@admin_bp.route('/')
@admin_required
def dashboard():
    db = get_db()
    total_users = db.execute('SELECT COUNT(*) as cnt FROM users WHERE role = "reader" AND deleted = 0').fetchone()['cnt']
    total_books = db.execute('SELECT COUNT(*) as cnt FROM books WHERE deleted = 0').fetchone()['cnt']
    total_categories = db.execute('SELECT COUNT(*) as cnt FROM categories').fetchone()['cnt']
    total_borrowed = db.execute('SELECT SUM(borrowed) as cnt FROM books WHERE deleted = 0').fetchone()['cnt'] or 0
    top_books = db.execute('SELECT title, borrow_count FROM books WHERE deleted = 0 ORDER BY borrow_count DESC LIMIT 10').fetchall()
    trend_rows = db.execute('''
        SELECT DATE(borrow_date) as date, COUNT(*) as count FROM borrow_records
        WHERE borrow_date >= DATE('now', '-30 days') GROUP BY DATE(borrow_date) ORDER BY date
    ''').fetchall()
    trend = [{'date': r['date'], 'count': r['count']} for r in trend_rows]
    db.close()
    return render_template('admin_dashboard.html', total_users=total_users, total_books=total_books,
                           total_categories=total_categories, total_borrowed=total_borrowed,
                           top_books=top_books, trend=trend)

@admin_bp.route('/readers')
@admin_required
def readers():
    db = get_db()
    # 移除 email 字段，避免数据库没有该列时报错
    readers = db.execute('''
        SELECT u.id, u.username, u.real_name, u.id_card, u.phone, u.points, u.created_at,
               (SELECT COUNT(*) FROM borrow_records WHERE user_id = u.id) as total_borrows,
               (SELECT COUNT(*) FROM borrow_records WHERE user_id = u.id AND status = 'borrowed') as current_borrows
        FROM users u WHERE u.role = 'reader' AND u.deleted = 0 ORDER BY u.created_at DESC
    ''').fetchall()
    db.close()
    return render_template('admin_readers.html', readers=readers)

@admin_bp.route('/reader/<int:user_id>/borrows')
@admin_required
def reader_borrows(user_id):
    db = get_db()
    reader = db.execute('SELECT * FROM users WHERE id = ? AND role = "reader"', (user_id,)).fetchone()
    if not reader:
        flash('读者不存在', 'danger')
        return redirect(url_for('admin.readers'))
    records = db.execute('''
        SELECT br.*, b.title, b.isbn FROM borrow_records br JOIN books b ON br.book_id = b.id
        WHERE br.user_id = ? ORDER BY br.borrow_date DESC
    ''', (user_id,)).fetchall()
    db.close()
    return render_template('admin_reader_borrows.html', reader=reader, records=records)

@admin_bp.route('/reader/<int:user_id>/points')
@admin_required
def reader_points(user_id):
    db = get_db()
    reader = db.execute('SELECT * FROM users WHERE id = ? AND role = "reader"', (user_id,)).fetchone()
    if not reader:
        flash('读者不存在', 'danger')
        return redirect(url_for('admin.readers'))
    logs = db.execute('SELECT * FROM points_logs WHERE user_id = ? ORDER BY created_at DESC LIMIT 50', (user_id,)).fetchall()
    db.close()
    return render_template('admin_reader_points.html', reader=reader, logs=logs)

@admin_bp.route('/books')
@admin_required
def books():
    db = get_db()
    books = db.execute('''
        SELECT b.*, c.name as category_name, (b.quantity - b.borrowed) as available
        FROM books b JOIN categories c ON b.category_id = c.id WHERE b.deleted = 0 ORDER BY b.id DESC
    ''').fetchall()
    categories = db.execute('SELECT * FROM categories ORDER BY name').fetchall()
    db.close()
    return render_template('admin_books.html', books=books, categories=categories)

@admin_bp.route('/book/add', methods=['POST'])
@admin_required
def add_book():
    title = request.form.get('title', '').strip()
    author = request.form.get('author', '').strip()
    publisher = request.form.get('publisher', '').strip()
    isbn = request.form.get('isbn', '').strip()
    category_id = request.form.get('category_id', type=int)
    quantity = request.form.get('quantity', 1, type=int)
    cover_file = request.files.get('cover')
    if not title or not author or not category_id or not isbn:
        flash('请填写完整信息', 'danger')
        return redirect(url_for('admin.books'))
    db = get_db()
    if db.execute('SELECT id FROM books WHERE isbn = ?', (isbn,)).fetchone():
        flash('ISBN已存在', 'danger')
        db.close()
        return redirect(url_for('admin.books'))
    cover_filename = ''
    if cover_file and cover_file.filename and allowed_file(cover_file.filename):
        ext = cover_file.filename.rsplit('.', 1)[1].lower()
        cover_filename = secure_filename(f"{isbn}.{ext}")
        cover_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], cover_filename))
    else:
        cover_filename = download_cover(isbn, current_app.config['UPLOAD_FOLDER'])
    db.execute('''
        INSERT INTO books (title, author, publisher, isbn, cover, category_id, quantity, borrowed)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0)
    ''', (title, author, publisher, isbn, cover_filename, category_id, quantity))
    db.commit()
    add_log(session['user_id'], 'ADD', 'book', db.lastrowid, f'添加图书《{title}》')
    db.close()
    flash('图书添加成功', 'success')
    return redirect(url_for('admin.books'))

@admin_bp.route('/book/edit/<int:book_id>', methods=['POST'])
@admin_required
def edit_book(book_id):
    title = request.form.get('title', '').strip()
    author = request.form.get('author', '').strip()
    publisher = request.form.get('publisher', '').strip()
    isbn = request.form.get('isbn', '').strip()
    category_id = request.form.get('category_id', type=int)
    quantity = request.form.get('quantity', 1, type=int)
    cover_file = request.files.get('cover')
    db = get_db()
    existing = db.execute('SELECT id FROM books WHERE isbn = ? AND id != ?', (isbn, book_id)).fetchone()
    if existing:
        flash('ISBN已存在，请使用其他编号', 'danger')
        db.close()
        return redirect(url_for('admin.books'))
    current = db.execute('SELECT borrowed FROM books WHERE id = ?', (book_id,)).fetchone()
    if current and quantity < current['borrowed']:
        flash(f'库存数量不能小于已借出数量（当前已借出{current["borrowed"]}本）', 'danger')
        db.close()
        return redirect(url_for('admin.books'))
    if cover_file and cover_file.filename and allowed_file(cover_file.filename):
        ext = cover_file.filename.rsplit('.', 1)[1].lower()
        cover_filename = secure_filename(f"{isbn}.{ext}")
        cover_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], cover_filename))
        db.execute('UPDATE books SET cover = ? WHERE id = ?', (cover_filename, book_id))
    else:
        book = db.execute('SELECT cover FROM books WHERE id = ?', (book_id,)).fetchone()
        if not book['cover']:
            new_cover = download_cover(isbn, current_app.config['UPLOAD_FOLDER'])
            if new_cover:
                db.execute('UPDATE books SET cover = ? WHERE id = ?', (new_cover, book_id))
    db.execute('''
        UPDATE books SET title=?, author=?, publisher=?, isbn=?, category_id=?, quantity=?
        WHERE id=?
    ''', (title, author, publisher, isbn, category_id, quantity, book_id))
    db.commit()
    add_log(session['user_id'], 'EDIT', 'book', book_id, f'编辑图书《{title}》')
    db.close()
    flash('修改成功', 'success')
    return redirect(url_for('admin.books'))

@admin_bp.route('/book/delete/<int:book_id>')
@admin_required
def delete_book(book_id):
    db = get_db()
    borrowed = db.execute('SELECT COUNT(*) as cnt FROM borrow_records WHERE book_id = ? AND status = "borrowed"', (book_id,)).fetchone()['cnt']
    if borrowed > 0:
        flash('该书还有未归还记录，无法删除', 'danger')
    else:
        db.execute('UPDATE books SET deleted = 1 WHERE id = ?', (book_id,))
        db.commit()
        add_log(session['user_id'], 'DELETE', 'book', book_id, '软删除图书')
        flash('删除成功', 'success')
    db.close()
    return redirect(url_for('admin.books'))

@admin_bp.route('/import', methods=['GET', 'POST'])
@admin_required
def import_books():
    if request.method == 'POST':
        file = request.files.get('file')
        if not file or file.filename == '':
            flash('请选择文件', 'danger')
            return redirect(url_for('admin.import_books'))
        if not file.filename.endswith(('.xlsx', '.xls')):
            flash('只支持 Excel 文件 (.xlsx 或 .xls)', 'danger')
            return redirect(url_for('admin.import_books'))
        try:
            wb = openpyxl.load_workbook(file)
            sheet = wb.active
            rows = list(sheet.iter_rows(min_row=2, values_only=True))
            db = get_db()
            success = 0
            for row in rows:
                if not row[0] or not row[1] or not row[2]:
                    continue
                title = str(row[0]).strip()
                author = str(row[1]).strip()
                isbn = str(row[2]).strip()
                category_name = str(row[3]).strip() if row[3] else '未分类'
                quantity = int(row[4]) if row[4] and str(row[4]).isdigit() else 1
                cat = db.execute('SELECT id FROM categories WHERE name = ?', (category_name,)).fetchone()
                if not cat:
                    db.execute('INSERT INTO categories (name) VALUES (?)', (category_name,))
                    cat_id = db.lastrowid
                else:
                    cat_id = cat['id']
                existing = db.execute('SELECT id FROM books WHERE isbn = ?', (isbn,)).fetchone()
                if not existing:
                    cover_name = download_cover(isbn, current_app.config['UPLOAD_FOLDER'])
                    db.execute('''
                        INSERT INTO books (title, author, isbn, category_id, quantity, borrowed, cover)
                        VALUES (?, ?, ?, ?, ?, 0, ?)
                    ''', (title, author, isbn, cat_id, quantity, cover_name))
                    success += 1
            db.commit()
            db.close()
            flash(f'导入完成，成功添加 {success} 本图书', 'success')
            add_log(session['user_id'], 'IMPORT', 'book', 0, f'批量导入 {success} 本图书')
        except Exception as e:
            flash(f'导入失败：{str(e)}', 'danger')
        return redirect(url_for('admin.books'))
    return render_template('admin_import.html')

@admin_bp.route('/categories')
@admin_required
def categories():
    db = get_db()
    cats = db.execute('SELECT c.*, COUNT(b.id) as book_count FROM categories c LEFT JOIN books b ON c.id = b.category_id AND b.deleted = 0 GROUP BY c.id').fetchall()
    db.close()
    return render_template('admin_categories.html', categories=cats)

@admin_bp.route('/category/add', methods=['POST'])
@admin_required
def add_category():
    name = request.form.get('name', '').strip()
    desc = request.form.get('description', '').strip()
    if not name:
        flash('分类名称不能为空', 'danger')
    else:
        db = get_db()
        try:
            db.execute('INSERT INTO categories (name, description) VALUES (?, ?)', (name, desc))
            db.commit()
            add_log(session['user_id'], 'ADD', 'category', db.lastrowid, f'添加分类{name}')
            flash('添加成功', 'success')
        except Exception:
            flash('分类名已存在', 'danger')
        finally:
            db.close()
    return redirect(url_for('admin.categories'))

@admin_bp.route('/category/delete/<int:cat_id>')
@admin_required
def delete_category(cat_id):
    db = get_db()
    count = db.execute('SELECT COUNT(*) as cnt FROM books WHERE category_id = ? AND deleted = 0', (cat_id,)).fetchone()['cnt']
    if count > 0:
        flash('该分类下还有图书，无法删除', 'danger')
    else:
        db.execute('DELETE FROM categories WHERE id = ?', (cat_id,))
        db.commit()
        add_log(session['user_id'], 'DELETE', 'category', cat_id, '删除分类')
        flash('删除成功', 'success')
    db.close()
    return redirect(url_for('admin.categories'))

@admin_bp.route('/rules', methods=['GET', 'POST'])
@admin_required
def rules():
    if request.method == 'POST':
        keys = ['max_borrow_per_user', 'loan_days', 'renew_days', 'renew_times',
                'fine_per_day', 'points_per_borrow', 'points_overdue_penalty', 'enable_mail', 'reminder_days']
        db = get_db()
        for k in keys:
            val = request.form.get(k, '')
            db.execute('UPDATE system_config SET value = ? WHERE key = ?', (val, k))
        db.commit()
        db.close()
        flash('规则设置已保存', 'success')
        return redirect(url_for('admin.rules'))
    db = get_db()
    configs = db.execute('SELECT key, value FROM system_config').fetchall()
    db.close()
    config_dict = {row['key']: row['value'] for row in configs}
    return render_template('admin_rules.html', config=config_dict)

@admin_bp.route('/reservations')
@admin_required
def reservations():
    db = get_db()
    res_list = db.execute('''
        SELECT r.*, u.username, u.real_name, b.title as book_title
        FROM reservations r
        JOIN users u ON r.user_id = u.id
        JOIN books b ON r.book_id = b.id
        WHERE r.status != 'cancelled'
        ORDER BY r.reservation_date DESC
    ''').fetchall()
    db.close()
    return render_template('admin_reservations.html', reservations=res_list)

@admin_bp.route('/reservation/notify/<int:res_id>', methods=['POST'])
@admin_required
def notify_reservation(res_id):
    db = get_db()
    db.execute('UPDATE reservations SET status = "notified", notified = 1 WHERE id = ? AND status = "waiting"', (res_id,))
    db.commit()
    db.close()
    return jsonify({'success': True, 'msg': '已标记通知'})

@admin_bp.route('/reservation/cancel/<int:res_id>', methods=['POST'])
@admin_required
def cancel_reservation_admin(res_id):
    db = get_db()
    db.execute('UPDATE reservations SET status = "cancelled" WHERE id = ?', (res_id,))
    db.commit()
    db.close()
    return jsonify({'success': True, 'msg': '已取消预约'})

@admin_bp.route('/logs')
@admin_required
def logs():
    db = get_db()
    logs = db.execute('SELECT * FROM logs ORDER BY created_at DESC LIMIT 100').fetchall()
    db.close()
    return render_template('admin_logs.html', logs=logs)