
import os
from pathlib import Path

from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import Base, engine, get_db
from models import User
from auth import hash_password, verify_password


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Wanderly Tourism Website")

# Use a secure environment variable in production.
SECRET_KEY = os.getenv(
    "SECRET_KEY",
    "wanderly-development-secret-change-before-deployment"
)

IS_PRODUCTION = os.getenv("RENDER") is not None

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",
    https_only=IS_PRODUCTION
)


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

Base.metadata.create_all(bind=engine)


# --------------------------------------------------
# FRONTEND CONFIGURATION
# --------------------------------------------------

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static"
)

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)


# --------------------------------------------------
# PUBLIC WANDERLY HOME PAGE
# --------------------------------------------------

@app.get("/")
def home(
    request: Request,
    db: Session = Depends(get_db)
):
    # Show the logged-in user's information if available.
    user = None
    user_id = request.session.get("user_id")

    if user_id:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if not user:
            request.session.clear()

    # IMPORTANT: Display the tourism homepage.
    # Do not redirect visitors to signin.
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "request": request,
            "user": user
        }
    )


# --------------------------------------------------
# SIGN UP PAGE
# --------------------------------------------------

@app.get("/signup")
def signup_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="signup.html",
        context={
            "request": request,
            "error": ""
        }
    )


# --------------------------------------------------
# SIGN UP FUNCTION
# --------------------------------------------------

@app.post("/signup")
def signup(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):

    name = name.strip()
    email = email.strip().lower()

    if not name or len(name) > 100:

        return templates.TemplateResponse(
            request=request,
            name="signup.html",
            context={
                "request": request,
                "error": "Please enter a valid name."
            },
            status_code=400
        )

    if len(email) > 150 or "@" not in email:

        return templates.TemplateResponse(
            request=request,
            name="signup.html",
            context={
                "request": request,
                "error": "Please enter a valid email."
            },
            status_code=400
        )

    if len(password) < 8:

        return templates.TemplateResponse(
            request=request,
            name="signup.html",
            context={
                "request": request,
                "error": "Password must contain at least 8 characters."
            },
            status_code=400
        )

    new_user = User(
        name=name,
        email=email,
        password=hash_password(password)
    )

    db.add(new_user)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        return templates.TemplateResponse(
            request=request,
            name="signup.html",
            context={
                "request": request,
                "error": "This email is already registered."
            },
            status_code=400
        )

    return RedirectResponse(
        url="/signin?registered=1",
        status_code=303
    )


# --------------------------------------------------
# SIGN IN PAGE
# --------------------------------------------------

@app.get("/signin")
def signin_page(
    request: Request,
    registered: int = 0
):

    return templates.TemplateResponse(
        request=request,
        name="signin.html",
        context={
            "request": request,
            "error": "",
            "registered": registered
        }
    )


# --------------------------------------------------
# SIGN IN FUNCTION
# --------------------------------------------------

@app.post("/signin")
def signin(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):

    email = email.strip().lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not verify_password(
        password,
        user.password
    ):

        return templates.TemplateResponse(
            request=request,
            name="signin.html",
            context={
                "request": request,
                "error": "Invalid email or password.",
                "registered": 0
            },
            status_code=401
        )

    # Clear previous session.
    request.session.clear()

    # Save authenticated user.
    request.session["user_id"] = user.id

    return RedirectResponse(
        url="/dashboard",
        status_code=303
    )


# --------------------------------------------------
# PROTECTED USER DASHBOARD
# --------------------------------------------------

@app.get("/dashboard")
def dashboard(
    request: Request,
    db: Session = Depends(get_db)
):

    user_id = request.session.get("user_id")

    if not user_id:

        return RedirectResponse(
            url="/signin",
            status_code=303
        )

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:

        request.session.clear()

        return RedirectResponse(
            url="/signin",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "request": request,
            "user": user
        }
    )


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.get("/logout")
def logout(request: Request):

    request.session.clear()

    return RedirectResponse(
        url="/",
        status_code=303
    )


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():

    return {
        "status": "success",
        "application": "Wanderly Tourism Website"
    }
