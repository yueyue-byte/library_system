from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from forms import RegistrationForm, LoginForm
from models import create_user, verify_user, get_user_by_username, get_user_by_id_card, get_user_by_phone
from utils import is_login_blocked, log_login_fail
from id_validator import IDCardValidator
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        if get_user_by_username(form.username.data):
            flash('用户名已存在', 'danger')
        elif get_user_by_id_card(form.id_card.data):
            flash('身份证号已被注册', 'danger')
        elif get_user_by_phone(form.phone.data):
            flash('手机号已被注册', 'danger')
        else:
            valid, msg = IDCardValidator.validate(form.id_card.data)
            if not valid:
                flash(msg, 'danger')
                return render_template('register.html', form=form)
            success, msg = create_user(
                form.username.data, form.password.data,
                form.real_name.data, form.id_card.data,
                form.phone.data, form.email.data or '', 'reader'
            )
            if success:
                flash('注册成功，请登录', 'success')
                return redirect(url_for('auth.login'))
            else:
                flash(msg, 'danger')
    return render_template('register.html', form=form)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if request.method == 'POST' and form.validate_on_submit():
        username = form.username.data
        ip = request.remote_addr
        if is_login_blocked(username, ip):
            flash('登录失败次数过多，请15分钟后再试', 'danger')
            return render_template('login.html', form=form)
        user = verify_user(username, form.password.data)
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['real_name'] = user['real_name']
            flash(f'欢迎回来，{user["real_name"]}', 'success')
            if user['role'] == 'admin':
                return redirect(url_for('admin.dashboard'))
            else:
                return redirect(url_for('reader.dashboard'))
        else:
            log_login_fail(username, ip)
            flash('用户名或密码错误', 'danger')
    return render_template('login.html', form=form)

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('index'))

@auth_bp.route('/change_password', methods=['GET', 'POST'])
def change_password():
    if 'user_id' not in session:
        flash('请先登录', 'warning')
        return redirect(url_for('auth.login'))
    if request.method == 'POST':
        old_pw = request.form.get('old_password')
        new_pw = request.form.get('new_password')
        confirm_pw = request.form.get('confirm_password')
        if not old_pw or not new_pw:
            flash('请填写完整信息', 'danger')
            return render_template('change_password.html')
        if new_pw != confirm_pw:
            flash('两次输入的新密码不一致', 'danger')
            return render_template('change_password.html')
        if len(new_pw) < 6:
            flash('新密码长度至少6位', 'danger')
            return render_template('change_password.html')
        db = get_db()
        user = db.execute('SELECT password FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        if not user or not check_password_hash(user['password'], old_pw):
            flash('原密码错误', 'danger')
            db.close()
            return render_template('change_password.html')
        hashed = generate_password_hash(new_pw)
        db.execute('UPDATE users SET password = ? WHERE id = ?', (hashed, session['user_id']))
        db.commit()
        db.close()
        flash('密码修改成功，请重新登录', 'success')
        session.clear()
        return redirect(url_for('auth.login'))
    return render_template('change_password.html')