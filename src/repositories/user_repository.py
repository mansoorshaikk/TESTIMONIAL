import os
from supabase import create_client

class UserRepository:
    def __init__(self):
        SUPABASE_URL = "https://tmqfrqpehwwclkclwkxr.supabase.co"
        SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InRtcWZycXBlaHd3Y2xrY2x3a3hyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NDk4OTIxNDQsImV4cCI6MjA2NTQ2ODE0NH0.TSpIVEgkrlRNtrGoO-yGDhemhZNYX7VyMmizS4iVoBE"
        self.supabase = create_client(
            os.getenv("SUPABASE_URL", SUPABASE_URL),
            os.getenv("SUPABASE_KEY", SUPABASE_KEY)
        )
    
    def signup_user(self, email, password, role):
        try:
            print(f"[Info] Attempting signup for {email} with role {role}")
            
            result = self.supabase.auth.sign_up({
                "email": email,
                "password": password
            })
            
            # Check if signup was successful
            if result and hasattr(result, 'user') and result.user:
                user_id = result.user.id
                print(f"[Success] Auth signup successful for {email}, user_id: {user_id}")
                
                # Insert profile data
                try:
                    profile_data = {
                        "id": user_id,
                        "email": email,
                        "role": role
                    }
                    profile_result = self.supabase.table("profiles").insert(profile_data).execute()
                    
                    if profile_result.data:
                        print(f"[Success] Profile created for user {user_id}")
                    else:
                        print(f"[Error] Failed to create profile for user {user_id}")
                except Exception as e:
                    print(f"[Error] Exception creating profile for user {user_id}: {str(e)}")
                
                # If user is signing up as a company, create a company record
                if role == "company":
                    try:
                        company_data = {
                            "user_id": user_id,
                            "name": email.split('@')[0],  # Use email prefix as company name
                            "catagory": "General",  # Default value for NOT NULL column
                            "size": 1  # Default numeric value for NOT NULL bigint column
                        }
                        company_response = self.supabase.table("companies").insert(company_data).execute()
                        
                        if company_response.data:
                            print(f"[Success] Company created for user {user_id}")
                        else:
                            print(f"[Error] Failed to create company for user {user_id}")
                    except Exception as e:
                        print(f"[Error] Exception creating company for user {user_id}: {str(e)}")
                
                return result
            else:
                print(f"[Error] Auth signup failed for {email}")
                return result
                
        except Exception as e:
            print(f"[Exception] Signup error for {email}: {str(e)}")
            return None
    
    def login_user(self, email, password):
        try:
            print(f"[Info] Attempting login for {email}")
            
            result = self.supabase.auth.sign_in_with_password({
                "email": email,
                "password": password
            })
            
            if result and hasattr(result, 'session') and result.session:
                print(f"[Success] Login successful for {email}")
                return result
            else:
                print(f"[Error] Login failed for {email}")
                return result
                
        except Exception as e:
            print(f"[Exception] Login error for {email}: {str(e)}")
            return None
    
    def current_user(self, session_token):
        try:
            if not session_token:
                print("[Error] No session token provided")
                return None
            
            user_response = self.supabase.auth.get_user(session_token)
            
            if not user_response or not getattr(user_response, "user", None):
                print("[Error] Could not get user from session token")
                return None
            
            user_id = user_response.user.id
            print(f"[Info] Getting profile for user_id: {user_id}")
            
            profile = self.supabase.table("profiles").select("*").eq("id", user_id).single().execute()
            
            if profile.data:
                print(f"[Success] Retrieved profile for user {user_id}")
                return profile.data
            else:
                print(f"[Error] No profile found for user {user_id}")
                return None
                
        except Exception as e:
            print(f"[Exception] Error getting current user: {str(e)}")
            return None
    
    def create_company_for_user(self, user_id, email):
        """Create a company record for an existing user who doesn't have one"""
        try:
            # Check if company already exists
            existing_company = self.supabase.table("companies").select("*").eq("user_id", user_id).execute()
            if existing_company.data and len(existing_company.data) > 0:
                print(f"[Info] Company already exists for user_id: {user_id}")
                return existing_company.data[0]
            
            # Create new company
            company_response = self.supabase.table("companies").insert({
                "user_id": user_id,
                "name": email.split('@')[0],  # Use email prefix as company name
                "catagory": "General",  # Default value for NOT NULL column
                "size": 1  # Default numeric value for NOT NULL bigint column
            }).execute()
            
            if not company_response.data:
                print(f"[Error] Failed to create company for user_id: {user_id}")
                return None
            else:
                print(f"[Success] Created company for user_id: {user_id}")
                return company_response.data[0]
        except Exception as e:
            print(f"[Error] Exception creating company for user_id {user_id}: {str(e)}")
            return None