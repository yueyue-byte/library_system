from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, IntegerField
from wtforms.validators import DataRequired, Length, EqualTo, Regexp, NumberRange

class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(3, 20)])
    password = PasswordField('密码', validators=[DataRequired(), Length(6, 20)])
    confirm = PasswordField('确认密码', validators=[DataRequired(), EqualTo('password')])
    real_name = StringField('真实姓名', validators=[DataRequired()])
    id_card = StringField('身份证号', validators=[DataRequired(), Length(18, 18)])
    phone = StringField('手机号', validators=[DataRequired(), Regexp(r'^1[3-9]\d{9}$')])
    email = StringField('电子邮箱')

class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired()])
    password = PasswordField('密码', validators=[DataRequired()])

class BookForm(FlaskForm):
    title = StringField('书名', validators=[DataRequired()])
    author = StringField('作者', validators=[DataRequired()])
    publisher = StringField('出版社')
    isbn = StringField('ISBN', validators=[DataRequired()])
    category_id = SelectField('分类', coerce=int, validators=[DataRequired()])
    quantity = IntegerField('库存', validators=[DataRequired(), NumberRange(min=1)])