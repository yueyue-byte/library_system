import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import Config
from models import get_config

def send_mail(to_email, subject, body):
    if get_config('enable_mail', '0') != '1':
        return True
    if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        print("邮件未配置，跳过发送")
        return False
    try:
        msg = MIMEMultipart()
        msg['From'] = Config.MAIL_DEFAULT_SENDER
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        server = smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT)
        server.starttls()
        server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"邮件发送失败: {e}")
        return False

def send_reservation_notify(to_email, book_title):
    subject = "图书预约到馆通知"
    body = f"您预约的《{book_title}》已可借阅，请尽快前往图书馆办理借阅手续。"
    return send_mail(to_email, subject, body)

def send_overdue_notify(to_email, book_title, days, fine):
    subject = "图书逾期提醒"
    body = f"您借阅的《{book_title}》已逾期{days}天，产生罚款{fine}元，请尽快归还。"
    return send_mail(to_email, subject, body)

def send_reminder(to_email, book_title, due_date):
    subject = "图书即将到期提醒"
    body = f"您借阅的《{book_title}》将于{due_date}到期，请及时归还或续借。"
    return send_mail(to_email, subject, body)