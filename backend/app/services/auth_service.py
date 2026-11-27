import asyncio
import base64
import hashlib
import hmac
import json
import logging
import secrets
import smtplib
import time
import uuid
from email.message import EmailMessage
from typing import Dict, Any, Optional

from app.core.config import settings
from app.core.database import get_db

logger = logging.getLogger(__name__)


class AuthService:
    @staticmethod
    def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
        if salt is None:
            salt = secrets.token_bytes(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return f"{salt.hex()}${dk.hex()}"

    @staticmethod
    def _verify_password(password: str, stored_hash: str) -> bool:
        try:
            salt_hex, dk_hex = stored_hash.split("$", 1)
            salt = bytes.fromhex(salt_hex)
            expected = AuthService._hash_password(password, salt)
            return hmac.compare_digest(expected, stored_hash)
        except Exception:
            return False

    @staticmethod
    def _create_token(user_id: str, email: str, name: str) -> str:
        payload = {
            "user_id": user_id,
            "email": email,
            "name": name,
            "exp": int(time.time()) + 60 * 60 * 24 * 30,  # 30 days
        }
        payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8")
        sig = hmac.new(
            settings.AUTH_SECRET.encode("utf-8"),
            payload_b64.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"{payload_b64}.{sig}"

    @staticmethod
    def verify_token(token: str) -> Optional[Dict[str, Any]]:
        try:
            payload_b64, sig = token.split(".", 1)
            expected_sig = hmac.new(
                settings.AUTH_SECRET.encode("utf-8"),
                payload_b64.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(sig, expected_sig):
                return None
            payload = json.loads(base64.urlsafe_b64decode(payload_b64.encode("utf-8")).decode("utf-8"))
            if payload.get("exp", 0) < int(time.time()):
                return None
            return payload
        except Exception:
            return None

    @staticmethod
    def _send_otp_email_sync(
        recipient_email: str,
        user_name: str,
        otp: str,
        subject: str = "Gyantra - Password Reset OTP",
        heading: str = "Gyantra Password Reset",
        purpose_text: str = "reset your password",
    ) -> None:
        if not settings.SMTP_EMAIL or not settings.SMTP_PASSWORD:
            raise ValueError("SMTP email credentials are not configured on the server.")

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"Gyantra AI Learning <{settings.SMTP_EMAIL}>"
        msg["To"] = recipient_email

        plain_body = (
            f"Hi {user_name},\n\n"
            f"Your one-time password (OTP) to {purpose_text} is: {otp}\n\n"
            f"This OTP is valid for 10 minutes. If you did not request this, please ignore this email.\n\n"
            f"Best regards,\nGyantra AI Learning Planner"
        )
        html_body = f"""
        <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; background: #0f172a; color: #f8fafc; padding: 28px; border-radius: 14px; border: 1px solid #1e293b;">
          <h2 style="margin: 0 0 12px; color: #f59e0b;">{heading}</h2>
          <p style="color: #cbd5e1; font-size: 14px; line-height: 1.5;">
            Hi <strong>{user_name}</strong>,
          </p>
          <p style="color: #cbd5e1; font-size: 14px; line-height: 1.5;">
            Use the following 6-digit OTP to {purpose_text}. It expires in <strong>10 minutes</strong>:
          </p>
          <div style="margin: 22px 0; text-align: center;">
            <span style="display: inline-block; font-size: 28px; font-weight: 800; letter-spacing: 6px; padding: 12px 24px; background: #1e293b; color: #fbbf24; border-radius: 10px; border: 1px solid #f59e0b;">
              {otp}
            </span>
          </div>
          <p style="color: #94a3b8; font-size: 12px;">
            If you did not request this, you can safely ignore this email.
          </p>
        </div>
        """
        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.SMTP_EMAIL, settings.SMTP_PASSWORD)
            server.send_message(msg)

    @staticmethod
    async def send_register_otp(email: str, name: str = "Student") -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        clean_email = email.strip().lower()
        if not clean_email or "@" not in clean_email:
            return {"success": False, "message": "Please enter a valid email address."}

        existing = await db.users.find_one({"email": clean_email})
        if existing:
            return {"success": False, "message": "An account with this email already exists."}

        otp = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = int(time.time()) + 600

        await db.registration_otps.update_one(
            {"email": clean_email},
            {
                "$set": {
                    "email": clean_email,
                    "otp": otp,
                    "expires_at": expires_at,
                    "verified": False,
                    "created_at": int(time.time()),
                }
            },
            upsert=True,
        )

        try:
            await asyncio.to_thread(
                AuthService._send_otp_email_sync,
                clean_email,
                name.strip() or "Student",
                otp,
                "Gyantra - Verify Your Email OTP",
                "Gyantra Email Verification",
                "verify your email and complete registration",
            )
            return {"success": True, "message": f"A 6-digit verification OTP has been sent to {clean_email}."}
        except Exception as e:
            logger.error(f"Failed to send registration OTP to {clean_email}: {e}")
            return {"success": False, "message": f"Failed to send OTP email: {str(e)}"}

    @staticmethod
    async def verify_register_otp(email: str, otp: str) -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        clean_email = email.strip().lower()
        clean_otp = otp.strip()
        record = await db.registration_otps.find_one({"email": clean_email})
        if not record:
            return {"success": False, "message": "No OTP request found for this email. Click Send OTP first."}

        if int(time.time()) > record.get("expires_at", 0):
            return {"success": False, "message": "OTP has expired. Please request a new one."}

        if not hmac.compare_digest(record.get("otp", ""), clean_otp):
            return {"success": False, "message": "Invalid OTP. Please check and try again."}

        await db.registration_otps.update_one({"email": clean_email}, {"$set": {"verified": True}})
        return {"success": True, "message": "Email verified! You can now complete your registration."}

    @staticmethod
    async def register_user(name: str, email: str, password: str, otp: str = "") -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        clean_email = email.strip().lower()
        clean_name = name.strip()
        clean_otp = otp.strip()
        if not clean_name or not clean_email or len(password) < 6:
            return {"success": False, "message": "Name, valid email, and password (min 6 characters) are required."}

        # Require verified registration OTP
        otp_record = await db.registration_otps.find_one({"email": clean_email})
        if not otp_record:
            return {"success": False, "message": "Please verify your email with OTP before registering."}
        if int(time.time()) > otp_record.get("expires_at", 0):
            return {"success": False, "message": "Registration OTP expired. Please request a new OTP."}
        if not hmac.compare_digest(otp_record.get("otp", ""), clean_otp):
            return {"success": False, "message": "Invalid email verification OTP."}

        existing = await db.users.find_one({"email": clean_email})
        if existing:
            return {"success": False, "message": "An account with this email already exists."}

        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        password_hash = AuthService._hash_password(password)
        user_doc = {
            "user_id": user_id,
            "name": clean_name,
            "email": clean_email,
            "password_hash": password_hash,
            "email_verified": True,
            "created_at": int(time.time()),
        }
        await db.users.insert_one(user_doc)
        await db.registration_otps.delete_one({"email": clean_email})

        token = AuthService._create_token(user_id, clean_email, clean_name)
        return {
            "success": True,
            "token": token,
            "user": {"user_id": user_id, "name": clean_name, "email": clean_email},
            "message": "Account created successfully.",
        }

    @staticmethod
    async def login_user(email: str, password: str) -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        clean_email = email.strip().lower()
        user = await db.users.find_one({"email": clean_email})
        if not user or not AuthService._verify_password(password, user.get("password_hash", "")):
            return {"success": False, "message": "Invalid email or password."}

        user_id = user["user_id"]
        name = user.get("name", clean_email.split("@")[0])
        token = AuthService._create_token(user_id, clean_email, name)
        return {
            "success": True,
            "token": token,
            "user": {"user_id": user_id, "name": name, "email": clean_email},
            "message": "Logged in successfully.",
        }

    @staticmethod
    async def send_password_reset_otp(email: str) -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        clean_email = email.strip().lower()
        user = await db.users.find_one({"email": clean_email})
        if not user:
            return {"success": False, "message": "No account found with this email address."}

        otp = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = int(time.time()) + 600  # 10 minutes

        await db.password_resets.update_one(
            {"email": clean_email},
            {
                "$set": {
                    "email": clean_email,
                    "otp": otp,
                    "expires_at": expires_at,
                    "verified": False,
                    "created_at": int(time.time()),
                }
            },
            upsert=True,
        )

        try:
            await asyncio.to_thread(
                AuthService._send_otp_email_sync,
                clean_email,
                user.get("name", "Student"),
                otp,
            )
            return {"success": True, "message": f"A 6-digit OTP has been sent to {clean_email}."}
        except Exception as e:
            logger.error(f"Failed to send OTP email to {clean_email}: {e}")
            return {"success": False, "message": f"Failed to send OTP email: {str(e)}"}

    @staticmethod
    async def verify_otp(email: str, otp: str) -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        clean_email = email.strip().lower()
        clean_otp = otp.strip()
        record = await db.password_resets.find_one({"email": clean_email})
        if not record:
            return {"success": False, "message": "No OTP request found for this email."}

        if int(time.time()) > record.get("expires_at", 0):
            return {"success": False, "message": "OTP has expired. Please request a new one."}

        if not hmac.compare_digest(record.get("otp", ""), clean_otp):
            return {"success": False, "message": "Invalid OTP. Please check and try again."}

        await db.password_resets.update_one({"email": clean_email}, {"$set": {"verified": True}})
        return {"success": True, "message": "OTP verified. You can now create a new password."}

    @staticmethod
    async def reset_password(email: str, otp: str, new_password: str) -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database unavailable."}

        if len(new_password) < 6:
            return {"success": False, "message": "New password must be at least 6 characters."}

        clean_email = email.strip().lower()
        clean_otp = otp.strip()
        record = await db.password_resets.find_one({"email": clean_email})
        if not record:
            return {"success": False, "message": "No OTP request found for this email."}

        if int(time.time()) > record.get("expires_at", 0):
            return {"success": False, "message": "OTP has expired. Please request a new one."}

        if not hmac.compare_digest(record.get("otp", ""), clean_otp):
            return {"success": False, "message": "Invalid OTP."}

        new_hash = AuthService._hash_password(new_password)
        await db.users.update_one({"email": clean_email}, {"$set": {"password_hash": new_hash}})
        await db.password_resets.delete_one({"email": clean_email})
        return {"success": True, "message": "Password reset successfully. You can now log in."}
