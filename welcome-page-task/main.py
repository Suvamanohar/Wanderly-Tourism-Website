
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


# Create FastAPI application
app = FastAPI(title="Welcome Page Application")


# Session configuration
app.add_middleware(
    SessionMiddleware,
    secret_key="welcome-page-development-secret-change-before-deployment",
    same_site="lax",
    https_only=False
)


# Create database tables
Base.metadata.create_all(bind=engine)


# Connect frontend folders
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


# Home route
@app.get("/")
def home():
    return RedirectResponse("/signin", status_code=303)


# SIGN UP PAGE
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


# SIGN UP FUNCTION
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


# SIGN IN PAGE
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


# SIGN IN FUNCTION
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

    if not user or not verify_password(password, user.password):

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

    # Clear old session and save logged-in user
    request.session.clear()
    request.session["user_id"] = user.id

    return RedirectResponse(
        url="/dashboard",
        status_code=303
    )


# DASHBOARD PAGE
@app.get("/dashboard")
def dashboard(
    request: Request,
    db: Session = Depends(get_db)
):
    user_id = request.session.get("user_id")

    # Check whether user is logged in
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


# LOGOUT FUNCTION
@app.get("/logout")
def logout(request: Request):

    request.session.clear()

    return RedirectResponse(
        url="/signin",
        status_code=303
    )
