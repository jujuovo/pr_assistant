# -*- coding: utf-8 -*-
"""
认证相关蓝图

该文件负责处理用户认证相关的API端点，包括：
- 登录
- 注册
- 密码重置
- 验证码
- 学院、系、专业列表获取（用于注册选择）
- 用户登出、登录状态检查
"""

from flask import Blueprint, request, jsonify, make_response, session
from models import User, Faculty, Department, Major, Student, Captcha, SystemSettings
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timedelta, timezone
import pytz
from extensions import db
from utils.captcha import generate_captcha
import base64
from io import BytesIO
import uuid
import hashlib
import re
from services.actors import password_stamp
from services.request_filters import positive_id, valid_student_id
from services.password_recovery import mail_configured, issue_code, redeem_code

# 引入组织信息管理模块
from .organization_bp import (
    get_all_faculties,
    get_departments_by_faculty_id,
    get_all_majors,
    get_majors_by_department_id,
    get_majors_by_faculty_id,
)


# 清理过期验证码的函数
def _captcha_now():
    """Return naive UTC for the timezone-naive Captcha datetime columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _captcha_expiry_as_utc(value):
    """Normalize legacy aware values while keeping PostgreSQL values unchanged."""
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def cleanup_expired_captchas():
    current_time = _captcha_now()
    # 从数据库中删除所有过期的验证码
    expired_count = Captcha.query.filter(Captcha.expired_at < current_time).delete()
    db.session.commit()
    if expired_count:
        print(f"清理了{expired_count}个过期验证码")


# 验证码验证函数
def validate_captcha(captcha_input, captcha_token):
    """
    验证验证码是否有效

    Args:
        captcha_input: 用户输入的验证码
        captcha_token: 验证码对应的token

    Returns:
        tuple: (是否验证成功, 错误消息)
    """
    if not isinstance(captcha_input, str) or not isinstance(captcha_token, str):
        return False, "请填写图形验证码"

    # 从数据库中获取验证码
    captcha = Captcha.query.filter_by(token=captcha_token).first()
    
    # 检查验证码是否存在
    if not captcha:
        print("验证码验证失败：未找到对应的验证码")
        return False, "验证码不存在，请刷新页面获取验证码"

    # 检查验证码是否过期
    current_time = _captcha_now()
    if current_time > _captcha_expiry_as_utc(captcha.expired_at):
        print("验证码已过期")
        # 清除过期的验证码
        db.session.delete(captcha)
        db.session.commit()
        return False, "验证码已过期，请刷新页面获取新验证码"

    matches = captcha_input.lower() == captcha.text
    consumed = Captcha.query.filter_by(id=captcha.id, token=captcha_token).delete()
    db.session.commit()
    if consumed != 1 or not matches:
        return False, "图形验证码错误或已失效，请刷新后重试"
    return True, None


# 创建蓝图
auth_bp = Blueprint("auth", __name__, url_prefix="/api")


# 验证码生成接口
@auth_bp.route("/generate-captcha", methods=["GET"])
def get_captcha():
    try:
        # 先清理过期的验证码
        cleanup_expired_captchas()
        
        # 生成用户标识符（IP地址 + User-Agent的哈希值）
        ip_address = request.remote_addr
        user_agent = request.headers.get('User-Agent', '')
        # 创建用户标识符（哈希处理以保护隐私）
        user_identifier = hashlib.sha256((ip_address + user_agent).encode()).hexdigest()[:32]
        
        # 删除同一用户的旧验证码
        current_time = _captcha_now()
        old_captchas = Captcha.query.filter(
            Captcha.user_identifier == user_identifier,
            Captcha.expired_at > current_time
        ).all()
        
        if old_captchas:
            for captcha in old_captchas:
                db.session.delete(captcha)
            db.session.commit()
            print(f"删除了用户{user_identifier[:8]}的{len(old_captchas)}个旧验证码")
        
        # 限制未过期验证码的数量，生产环境最多保留1000个
        # 可根据实际并发量调整此值
        MAX_ACTIVE_CAPTCHAS = 1000
        
        # 获取当前未过期的验证码数量
        active_captchas = Captcha.query.filter(Captcha.expired_at > current_time).count()
        
        # 如果未过期验证码数量超过限制，删除最旧的验证码
        if active_captchas >= MAX_ACTIVE_CAPTCHAS:
            # 查询最旧的未过期验证码
            oldest_captchas = Captcha.query.filter(Captcha.expired_at > current_time) \
                                           .order_by(Captcha.created_at.asc()) \
                                           .limit(active_captchas - (MAX_ACTIVE_CAPTCHAS - 1)) \
                                           .all()
            
            # 删除这些旧验证码
            for captcha in oldest_captchas:
                db.session.delete(captcha)
            db.session.commit()
            print(f"删除了{len(oldest_captchas)}个旧验证码，保持未过期验证码数量在合理范围内")

        # 生成验证码图片和文本
        # 注意：根据captcha.py的实现，返回值顺序是 (captcha_image, captcha_text)
        captcha_image, captcha_text = generate_captcha()

        # 生成唯一的token
        captcha_token = str(uuid.uuid4())

        # 计算过期时间（5分钟后）
        current_time = _captcha_now()
        expired_time = current_time + timedelta(minutes=5)

        # 创建验证码记录并存储到数据库
        captcha = Captcha(
            token=captcha_token,
            text=captcha_text.lower(),
            expired_at=expired_time,
            user_identifier=user_identifier
        )
        db.session.add(captcha)
        db.session.commit()

        # 将图片转换为base64字符串
        buffer = BytesIO()
        captcha_image.save(buffer, format="PNG")
        buffer.seek(0)
        img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")

        return jsonify({"image": img_str, "token": captcha_token}), 200
    except Exception as e:
        print(f"验证码生成错误: {str(e)}")
        return jsonify({"message": "验证码生成失败"}), 500


# 登录接口 - OPTIONS请求处理
@auth_bp.route("/login", methods=["OPTIONS"])
def login_options():
    response = make_response()
    return response


# 登录接口 - POST请求处理
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("username"), str) or not isinstance(data.get("password"), str):
        return jsonify(message="请填写账号和密码"), 400
    if len(data["password"].encode()) > 72:
        return jsonify(message="密码长度不能超过 72 字节"), 400
    username = data.get("username")
    password = data.get("password")
    captcha_input = data.get("captcha")
    captcha_token = data.get("captchaToken")

    if not username or not password:
        return jsonify({"message": "用户名和密码不能为空"}), 400

    if not captcha_input:
        return jsonify({"message": "验证码不能为空"}), 400

    if not captcha_token:
        return jsonify({"message": "验证码token不能为空"}), 400

    # 使用通用验证码验证函数
    captcha_valid, error_message = validate_captcha(captcha_input, captcha_token)
    if not captcha_valid:
        return jsonify({"message": error_message}), 400

    # 查找用户
    user = User.query.filter_by(username=username).first()

    if not user or user.status != "active" or not user.check_password(password):
        return jsonify(message="账号或密码错误，或账号已停用"), 401

    # An explicit maintenance setting is authoritative even if the public
    # announcement is stale or still loading. Missing announcements are optional.
    if user.role != "admin":
        try:
            settings = SystemSettings.query.order_by(SystemSettings.id).first()
            if settings and settings.system_status in ("maintenance", "维护中"):
                return jsonify(message="系统正在维护中，请稍后再试"), 503
        except SQLAlchemyError:
            db.session.rollback()

    # 更新最后登录时间
    user.last_login = datetime.now(pytz.timezone("Asia/Shanghai"))
    db.session.commit()

    # 设置会话变量
    session.clear()
    session["password_stamp"] = password_stamp(user)
    session["user_id"] = user.id
    session["username"] = user.username
    session["role"] = user.role
    session["logged_in"] = True

    # 获取学院、系和专业名称

    # 安全获取关联对象的名称
    faculty = Faculty.query.get(user.faculty_id) if user.faculty_id else None
    faculty_name = faculty.name if faculty else ""

    department = (
        Department.query.get(user.department_id) if user.department_id else None
    )
    department_name = department.name if department else ""

    major = Major.query.get(user.major_id) if user.major_id else None
    major_name = major.name if major else ""

    # 返回用户信息（不包含密码）
    user_data = {
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "role": user.role,
        "avatar": user.avatar,
        "faculty": faculty_name,
        "facultyId": user.faculty_id,
        "department": department_name,
        "departmentId": user.department_id,
        "major": major_name,
        "majorId": user.major_id,
        "studentId": user.student_id,
        "email": user.email,
        "phone": user.phone,
        "roleName": user.role_name,
        "lastLogin": user.last_login.isoformat() if user.last_login else None,
    }

    # 返回用户信息（不包含密码）
    return (
        jsonify(
            {"user": user_data, "message": "登录成功"}
        ),
        200,
    )


# 注册接口
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(message="请提供注册信息"), 400
    if data.get("role") != "student":
        return jsonify(message="仅允许学生注册，其他账号请联系管理员开通"), 403
    username, name, password = data.get("username"), data.get("name"), data.get("password")
    if not valid_student_id(username) or len(username) < 5:
        return jsonify(message="学号需要 5 至 20 个字符，且必须包含数字"), 400
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 20:
        return jsonify(message="姓名长度必须为 2 至 20 个字符"), 400
    if not isinstance(password, str) or len(password) < 6 or len(password.encode()) > 72:
        return jsonify(message="密码至少 6 位且不能超过 72 字节"), 400
    ok, error = validate_captcha(data.get("captcha"), data.get("captchaToken"))
    if not ok:
        return jsonify(message=error), 400

    faculty_id = positive_id(data.get("facultyId"), "facultyId")
    department_id = positive_id(data.get("departmentId"), "departmentId")
    major_id = positive_id(data.get("majorId"), "majorId")
    if (not db.session.get(Faculty, faculty_id)
            or not Department.query.filter_by(id=department_id, faculty_id=faculty_id).first()
            or not Major.query.filter_by(id=major_id, department_id=department_id).first()):
        return jsonify(message="请检查学院、系和专业是否匹配"), 400
    if User.query.filter_by(username=username).first() or Student.query.filter_by(student_id=username).first():
        return jsonify(message="账号或学号已存在，请联系管理员核验身份"), 409

    from sqlalchemy.exc import IntegrityError
    try:
        student = Student(student_id=username, student_name=name.strip(), faculty_id=faculty_id,
                          department_id=department_id, major_id=major_id)
        db.session.add(student)
        db.session.flush()
        user = User(username=username, name=name.strip(), role="student", student_id=username,
                    faculty_id=faculty_id, department_id=department_id, major_id=major_id,
                    avatar="/images/default-avatar.jpg")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(message="账号或学号已存在，请联系管理员核验身份"), 409
    return jsonify(message="注册成功"), 201


@auth_bp.post("/reset-password/code")
def request_reset_code():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("username"), str) or not data["username"].strip():
        return jsonify(message="请输入学号或工号"), 400
    ok, error = validate_captcha(data.get("captcha"), data.get("captchaToken"))
    if not ok:
        return jsonify(message=error), 400
    if not mail_configured():
        return jsonify(message="邮件服务未配置，请联系系统管理员"), 503
    issue_code(User.query.filter_by(username=data["username"].strip()).first())
    # Avoid disclosing the existence, email or role of a particular account.
    return jsonify(message="如账号可自助找回，验证码将发送至已绑定邮箱。未收到请联系管理员核验身份。"), 202


@auth_bp.post("/reset-password")
def reset_password():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(message="请填写重置信息"), 400
    username, code, password = data.get("username"), data.get("emailCode"), data.get("newPassword")
    if not isinstance(username, str) or not isinstance(code, str) or not re.fullmatch(r"[0-9]{8}", code):
        return jsonify(message="请填写账号及 8 位邮箱验证码"), 400
    if not isinstance(password, str) or len(password) < 8 or len(password.encode()) > 72:
        return jsonify(message="密码至少 8 位且不能超过 72 字节"), 400
    if not redeem_code(username.strip(), code, password):
        return jsonify(message="邮箱验证码无效或已过期，请重新获取"), 400
    session.clear()
    return jsonify(message="密码重置成功"), 200


# 获取所有学院（用于注册选择）
@auth_bp.route("/faculties", methods=["GET"])
def get_faculties():
    # 使用通用函数获取学院列表
    faculties = get_all_faculties(detailed=False)
    return jsonify({"faculties": faculties}), 200


# 根据学院ID获取系列表（用于注册选择）
@auth_bp.route("/departments/<int:faculty_id>", methods=["GET"])
def get_departments_by_faculty(faculty_id):
    # 使用通用函数根据学院ID获取系列表
    departments = get_departments_by_faculty_id(faculty_id, detailed=False)
    return jsonify({"departments": departments}), 200


# 获取所有专业列表
@auth_bp.route("/majors", methods=["GET"])
def get_all_majors_api():
    # 使用通用函数获取所有专业列表
    majors = get_all_majors(detailed=False)
    return jsonify({"majors": majors}), 200


# 根据系ID获取专业列表（用于注册选择）
@auth_bp.route("/majors/<int:department_id>", methods=["GET"])
def get_majors_by_department(department_id):
    # 使用通用函数根据系ID获取专业列表
    majors = get_majors_by_department_id(department_id, detailed=False)
    return jsonify({"majors": majors}), 200


@auth_bp.route("/majors/faculty/<int:faculty_id>", methods=["GET"])
def get_majors_by_faculty(faculty_id):
    """根据学院ID获取专业列表"""
    try:
        # 调用organization_bp中的通用函数
        majors = get_majors_by_faculty_id(faculty_id)
        return jsonify({"success": True, "majors": majors}), 200
    except Exception as e:
        print(f"根据学院获取专业列表时出错: {str(e)}")
        return jsonify({"success": False, "message": "获取专业列表失败"}), 500


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """用户登出功能"""
    try:
        # 检查用户是否已登录
        if "logged_in" not in session:
            return jsonify({"success": True, "message": "您尚未登录"}), 200

        # 获取用户名用于日志记录
        username = session.get("username", "未知用户")
        print(f"用户{username}登出系统")

        # 清除所有会话变量
        session.clear()

        return jsonify({"success": True, "message": "登出成功"}), 200
    except Exception as e:
        print(f"用户登出时出错: {str(e)}")
        return jsonify({"success": False, "message": "登出失败"}), 500


@auth_bp.route("/session-check", methods=["GET"])
def session_check():
    """检查用户会话是否有效"""
    try:
        if "logged_in" in session and session["logged_in"]:
            return (
                jsonify(
                    {
                        "success": True,
                        "logged_in": True,
                        "user": {
                            "id": session.get("user_id"),
                            "username": session.get("username"),
                            "user_type": session.get("user_type")
                            or session.get("role"),
                        },
                    }
                ),
                200,
            )
        else:
            return jsonify({"success": True, "logged_in": False}), 200
    except Exception as e:
        print(f"会话检查时出错: {str(e)}")
        return jsonify({"success": False, "message": "会话检查失败"}), 500
