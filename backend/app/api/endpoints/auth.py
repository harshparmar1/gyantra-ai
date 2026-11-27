from fastapi import APIRouter, HTTPException, Header, status
from typing import Optional
from app.models.schemas import (
    SendRegisterOtpRequest,
    VerifyRegisterOtpRequest,
    RegisterRequest,
    LoginRequest,
    AuthResponse,
    ForgotPasswordRequest,
    VerifyOtpRequest,
    ResetPasswordRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/send-register-otp")
async def send_register_otp(payload: SendRegisterOtpRequest):
    res = await AuthService.send_register_otp(payload.email, payload.name or "Student")
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message", "Could not send OTP"))
    return res


@router.post("/verify-register-otp")
async def verify_register_otp(payload: VerifyRegisterOtpRequest):
    res = await AuthService.verify_register_otp(payload.email, payload.otp)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message", "OTP verification failed"))
    return res


@router.post("/register", response_model=AuthResponse)
async def register(payload: RegisterRequest):
    res = await AuthService.register_user(payload.name, payload.email, payload.password, payload.otp)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message", "Registration failed"))
    return AuthResponse(**res)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest):
    res = await AuthService.login_user(payload.email, payload.password)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=res.get("message", "Invalid credentials"))
    return AuthResponse(**res)


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest):
    res = await AuthService.send_password_reset_otp(payload.email)
    if not res.get("success"):
        code = status.HTTP_404_NOT_FOUND if "No account" in res.get("message", "") else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=res.get("message", "Could not send OTP"))
    return res


@router.post("/verify-otp")
async def verify_otp(payload: VerifyOtpRequest):
    res = await AuthService.verify_otp(payload.email, payload.otp)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message", "OTP verification failed"))
    return res


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest):
    res = await AuthService.reset_password(payload.email, payload.otp, payload.new_password)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message", "Password reset failed"))
    return res


@router.get("/me")
async def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token")
    token = authorization.split(" ", 1)[1].strip()
    user = AuthService.verify_token(token)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return {"user": {"user_id": user["user_id"], "email": user["email"], "name": user["name"]}}
