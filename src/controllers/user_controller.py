from fastapi import APIRouter, Request, Form, status, UploadFile
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from src.utils.auth import get_logged_in_user
from ..services.user_service import UserService
from supabase_client import supabase  # Import for role lookup
from ..services.company_service import CompanyService
from ..services.testimonial_service import TestimonialService
from fastapi import Body

router = APIRouter()
templates = Jinja2Templates(directory="templates")

company_service = CompanyService()
testimonial_service = TestimonialService()

def logged_user(request: Request):
    session_token = request.cookies.get('user_session')
    user_service = UserService()
    user = user_service.current_user(session_token)
    if user:
        return user
    else:
        return None

@router.get("/")
def get_homepage(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.get("/signup")
def get_signup(request: Request):
    user = logged_user(request)
    if user:
        return RedirectResponse(
            url="/dashboard",
            status_code=status.HTTP_303_SEE_OTHER
        )
    else:
        return templates.TemplateResponse("signup.html", {"request": request})

@router.get("/login")
def get_login(request: Request):
    user = logged_user(request)
    if user:
        return RedirectResponse(
            url="/dashboard",
            status_code=status.HTTP_303_SEE_OTHER
        )
    else:
        return templates.TemplateResponse("login.html", {"request": request})

@router.post("/api/signup")
def make_signup(request: Request, name: str = Form(...), email: str = Form(...), password: str = Form(...), role: str = Form(...)):
    try:
        user_service = UserService()
        res = user_service.signup_user(email, password, role)
        
        # Check if signup was successful
        if res and hasattr(res, 'user') and res.user:
            print(f"[Success] User signed up successfully: {email}")
            return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
        else:
            # Handle different types of errors
            error_msg = "Signup failed."
            if hasattr(res, 'error') and res.error:
                if hasattr(res.error, 'message'):
                    error_msg = res.error.message
                else:
                    error_msg = str(res.error)
            elif hasattr(res, 'error_description'):
                error_msg = res.error_description
            
            print(f"[Error] Signup failed for {email}: {error_msg}")
            return templates.TemplateResponse("signup.html", {"request": request, "error": error_msg})
    except Exception as e:
        print(f"[Exception] Signup error for {email}: {str(e)}")
        return templates.TemplateResponse("signup.html", {"request": request, "error": f"Signup failed: {str(e)}"})

@router.post("/api/login")
def make_login(request: Request, email: str = Form(...), password: str = Form(...)):
    try:
        user_service = UserService()
        res = user_service.login_user(email, password)
        
        if res and hasattr(res, 'session') and res.session and hasattr(res.session, 'access_token'):
            access_token = res.session.access_token
            print(f"[Success] User logged in successfully: {email}")
            
            # Get user profile to determine role
            user = user_service.current_user(access_token)
            if not user:
                print(f"[Error] Could not get user profile for: {email}")
                return templates.TemplateResponse("login.html", {"request": request, "error": "Login failed - could not retrieve user profile"})
            
            user_id = user.get("id")
            role = user.get("role", "user")  # Default to "user" if role not found
            
            print(f"[Info] User {email} has role: {role}")
            
            # Determine redirect URL based on role
            if role == "company":
                redirect_url = "/company/dashboard"
            else:
                redirect_url = "/user/dashboard"
            
            print(f"[Info] Redirecting {email} to: {redirect_url}")
            
            response = RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)
            response.set_cookie(
                key="user_session",
                value=access_token,
                httponly=True,
                secure=False,  # Set to False for development
                samesite='lax',
                max_age=3600
            )
            return response
        else:
            error_msg = "Invalid credentials"
            if hasattr(res, 'error') and res.error:
                if hasattr(res.error, 'message'):
                    error_msg = res.error.message
                else:
                    error_msg = str(res.error)
            
            print(f"[Error] Login failed for {email}: {error_msg}")
            return templates.TemplateResponse("login.html", {"request": request, "error": error_msg})
    except Exception as e:
        print(f"[Exception] Login error for {email}: {str(e)}")
        return templates.TemplateResponse("login.html", {"request": request, "error": f"Login failed: {str(e)}"})

@router.get("/dashboard")
def get_dashboard(request: Request):
    return RedirectResponse(url="/user/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@router.get("/user/dashboard")
def get_user_dashboard(request: Request):
    user = logged_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    # Get real analytics data
    stats = testimonial_service.get_testimonial_stats_for_user(user.get("id"))
    
    return templates.TemplateResponse("user_dashboard.html", {
        "request": request,
        "user": user,
        "stats": stats
    })

@router.get("/company/dashboard")
def get_company_dashboard(request: Request):
    user = logged_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user_id = user.get("id")
    company = company_service.get_company_by_user_id(user_id)
    
    # Get real analytics data
    stats = None
    if company:
        stats = testimonial_service.get_testimonial_stats_for_company(company.get("id"))
    
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "company": company,
        "stats": stats
    })

# New routes for enhanced testimonial functionality

@router.get("/company/{company_id}/testimonials")
def get_company_testimonials_page(request: Request, company_id: int):
    """Display all testimonials for a specific company in a grid layout"""
    company = company_service.get_company(company_id)
    testimonials = testimonial_service.get_testimonials_for_company(company_id)
    return templates.TemplateResponse("company_testimonials.html", {
        "request": request,
        "company": company,
        "testimonials": testimonials
    })

@router.get("/company/testimonials")
def get_company_own_testimonials_page(request: Request):
    """Display all testimonials for the current company user"""
    user = logged_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user_id = user.get("id")
    company = company_service.get_company_by_user_id(user_id)
    
    if not company:
        return RedirectResponse(url="/company/dashboard?error=Company not found", status_code=status.HTTP_303_SEE_OTHER)
    
    testimonials = testimonial_service.get_all_testimonials_for_company(company.get("id"))
    stats = testimonial_service.get_testimonial_stats_for_company(company.get("id"))
    
    return templates.TemplateResponse("company_manage_testimonials.html", {
        "request": request,
        "company": company,
        "testimonials": testimonials,
        "stats": stats
    })

@router.get("/user/testimonials")
def get_user_testimonials_page(request: Request):
    """Display all testimonials created by the current user"""
    user = logged_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user_id = user.get("id")
    testimonials = testimonial_service.get_testimonials_by_user(user_id)
    stats = testimonial_service.get_testimonial_stats_for_user(user_id)
    
    # Get company data for each testimonial
    companies = []
    company_ids = list(set([t.get("company_id") for t in testimonials if t.get("company_id")]))
    for company_id in company_ids:
        company = company_service.get_company(company_id)
        if company:
            companies.append(company)
    
    return templates.TemplateResponse("user_testimonials.html", {
        "request": request,
        "user": user,
        "testimonials": testimonials,
        "companies": companies,
        "stats": stats
    })

@router.get("/create-testimonial")
def get_create_testimonial_page(request: Request):
    """Show the create testimonial flow with company selection"""
    user = logged_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    return templates.TemplateResponse("create_testimonial.html", {
        "request": request,
        "user": user
    })

@router.post("/company/testimonial")
def add_company_testimonial(request: Request, type: str = Form(...), text: str = Form(None), video: UploadFile = Form(None), video_url: str = Form(None)):
    try:
        user = logged_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
        
        user_id = user.get("id")
        user_name = user.get("name") or user.get("email")
        user_email = user.get("email")
        
        print(f"Processing testimonial submission for user: {user_id}, type: {type}")
        
        # Get the company associated with this user
        company = company_service.get_company_by_user_id(user_id)
        if not company:
            print(f"Company not found for user_id: {user_id}, attempting to create one...")
            # Try to create a company for this user
            user_service = UserService()
            company = user_service.create_company_for_user(user_id, user_email)
            if not company:
                print(f"Failed to create company for user_id: {user_id}")
                return RedirectResponse(url="/company/dashboard?error=Failed to create company for this user", status_code=303)
            print(f"Successfully created company for user_id: {user_id}")
        
        company_id = company.get("id")
        print(f"Found company_id: {company_id}")
        
        if type == "text" and text:
            print(f"Adding text testimonial: {text[:50]}...")
            testimonial_service.add_testimonial(company_id, user_id, user_name, text)
            print("Testimonial added successfully")
            return RedirectResponse(url="/company/dashboard?success=Testimonial submitted", status_code=303)
        elif type == "video":
            # Video upload logic can be implemented here if needed
            if video and video.filename:
                print(f"Video file uploaded: {video.filename}")
                # Save file and record to DB here (not implemented)
                pass
            elif video_url:
                print(f"YouTube URL: {video_url}")
                # Save URL to DB here (not implemented)
                pass
            else:
                return RedirectResponse(url="/company/dashboard?error=Please provide a video file or URL", status_code=303)
            return RedirectResponse(url="/company/dashboard?success=Testimonial submitted", status_code=303)
        else:
            print(f"Invalid testimonial data - type: {type}, text: {text}")
            return RedirectResponse(url="/company/dashboard?error=Invalid testimonial data", status_code=303)
    except Exception as e:
        print(f"Error in add_company_testimonial: {str(e)}")
        return RedirectResponse(url="/company/dashboard?error=Server error occurred", status_code=303)

# New API routes for approval workflow
@router.post("/api/testimonials/{testimonial_id}/approve")
def api_approve_testimonial(request: Request, testimonial_id: int):
    """Approve a testimonial"""
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    
    try:
        testimonial = testimonial_service.approve_testimonial(testimonial_id)
        if testimonial:
            return {"success": True, "testimonial": testimonial}
        else:
            return JSONResponse({"success": False, "error": "Failed to approve testimonial"}, status_code=500)
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)

@router.post("/api/testimonials/{testimonial_id}/reject")
def api_reject_testimonial(request: Request, testimonial_id: int):
    """Reject a testimonial"""
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    
    try:
        testimonial = testimonial_service.reject_testimonial(testimonial_id)
        if testimonial:
            return {"success": True, "testimonial": testimonial}
        else:
            return JSONResponse({"success": False, "error": "Failed to reject testimonial"}, status_code=500)
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)

# Analytics API routes
@router.get("/api/analytics/company")
def api_get_company_analytics(request: Request):
    """Get analytics for company dashboard"""
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    
    user_id = user.get("id")
    company = company_service.get_company_by_user_id(user_id)
    
    if not company:
        return JSONResponse({"success": False, "error": "Company not found"}, status_code=404)
    
    stats = testimonial_service.get_testimonial_stats_for_company(company.get("id"))
    return {"success": True, "stats": stats}

@router.get("/api/analytics/user")
def api_get_user_analytics(request: Request):
    """Get analytics for user dashboard"""
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    
    user_id = user.get("id")
    stats = testimonial_service.get_testimonial_stats_for_user(user_id)
    return {"success": True, "stats": stats}

# Comment functionality routes
@router.get("/api/testimonials/{testimonial_id}/comments")
def api_get_testimonial_comments(testimonial_id: int):
    """Get comments for a testimonial"""
    try:
        comments = testimonial_service.get_comments_for_testimonial(testimonial_id)
        return comments
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)

@router.post("/api/testimonials/{testimonial_id}/comments")
def api_add_testimonial_comment(request: Request, testimonial_id: int, data: dict = Body(...)):
    """Add a comment to a testimonial"""
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    
    try:
        user_id = user.get("id")
        user_name = user.get("name") or user.get("email").split('@')[0]
        text = data.get("text", "").strip()
        
        if not text:
            return JSONResponse({"success": False, "error": "Comment text is required"}, status_code=400)
        
        comment = testimonial_service.add_comment_to_testimonial(testimonial_id, user_id, user_name, text)
        if comment:
            return {"success": True, "comment": comment}
        else:
            return JSONResponse({"success": False, "error": "Failed to add comment"}, status_code=500)
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)

@router.get("/api/companies/search")
def api_search_companies(q: str):
    results = company_service.search_companies(q)
    return results

@router.get("/api/companies/all-with-testimonials")
def api_get_all_companies_with_testimonials():
    results = company_service.search_companies("")  # Empty query returns all companies with testimonials
    return results

@router.get("/api/companies/{company_id}/testimonials")
def api_get_company_testimonials(company_id: int):
    testimonials = testimonial_service.get_testimonials_for_company(company_id)
    return testimonials

@router.post("/api/companies/{company_id}/testimonials")
def api_add_company_testimonial(request: Request, company_id: int, data: dict = Body(...)):
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    user_id = user.get("id") or user.get("user_id")
    user_name = user.get("name") or user.get("email")
    testimonial = testimonial_service.add_testimonial(company_id, user_id, user_name, data.get("text"))
    return {"success": True, "testimonial": testimonial}

@router.post("/api/testimonials/create")
def api_create_testimonial(request: Request, data: dict = Body(...)):
    """Create a new testimonial with company linking"""
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    
    user_id = user.get("id") or user.get("user_id")
    user_name = user.get("name") or user.get("email")
    
    company_name = data.get("company_name")
    content = data.get("content")
    rating = data.get("rating", 0)
    
    if not company_name or not content:
        return JSONResponse({"success": False, "error": "Company name and content are required"}, status_code=400)
    
    try:
        testimonial = testimonial_service.add_testimonial_with_company(
            company_name, user_id, user_name, content, rating
        )
        
        if testimonial:
            return {"success": True, "testimonial": testimonial}
        else:
            return JSONResponse({"success": False, "error": "Failed to create testimonial"}, status_code=500)
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)

@router.post("/api/testimonials/{testimonial_id}/like")
def api_like_testimonial(request: Request, testimonial_id: int):
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    likes = testimonial_service.like_testimonial(testimonial_id)
    return {"success": True, "likes": likes}

@router.post("/api/testimonials/{testimonial_id}/comment")
def api_comment_testimonial(request: Request, testimonial_id: int, data: dict = Body(...)):
    user = logged_user(request)
    if not user:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)
    user_id = user.get("id") or user.get("user_id")
    user_name = user.get("name") or user.get("email")
    comment = testimonial_service.add_comment(testimonial_id, user_id, user_name, data.get("text"))
    return {"success": True, "comment": comment}

@router.get("/logout")
def logout(request: Request):
    response = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(key="user_session")
    return response

@router.post("/api/logout")
def api_logout(request: Request):
    response = JSONResponse({"success": True, "message": "Logged out"})
    response.delete_cookie(key="user_session")
    return response