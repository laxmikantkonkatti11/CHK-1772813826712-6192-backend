from google import genai
import os
import json
from pathlib import Path
from dotenv import load_dotenv
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from ..models.models import ComplaintCreate
from ..core.rbac import Department
import base64
import cloudinary
import cloudinary.uploader
import cloudinary.api

# Explicitly load .env from the same directory as this file
# Explicitly load .env from the backend root directory
env_path = Path(__file__).parents[2] / ".env"
load_dotenv(dotenv_path=env_path, override=True)

router = APIRouter(prefix="/ai", tags=["AI Analysis"])

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

if not GOOGLE_API_KEY:
    print("CRITICAL ERROR: GOOGLE_API_KEY not found in environment variables!")
    print(f"Looking for .env at: {env_path}")
    print(f".env exists: {env_path.exists()}")
else:
    print(f"SUCCESS: Loaded GOOGLE_API_KEY: {GOOGLE_API_KEY[:5]}... (Length: {len(GOOGLE_API_KEY)})")

# Configure Cloudinary
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET")
)

# Initialize the new genai client
client = genai.Client(api_key=GOOGLE_API_KEY)

# Use 'gemini-1.5-flash' or 'gemini-2.5-flash' depending on availability/preference. 
# 'gemini-1.5-flash' is faster and multimodal.
MODEL_NAME = 'gemini-1.5-flash' 

@router.post("/analyze-complaint")
async def analyze_complaint(
    file: UploadFile = File(...),  # Image is now REQUIRED
    text: str = Form(...)
):
    """
    Analyzes a complaint (text + image) using Gemini.
    Image is MANDATORY for complaint submission.
    Uploads image to Cloudinary and returns structured JSON with image URL.
    Returns: { issue, severity, location, department, urgency_score, summary, image_url }.
    """
    try:
        # Validate that an image was provided
        if not file:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image is required for complaint submission"
            )
        
        # Validate file type
        if not file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only image files are allowed"
            )
        
        # Read file bytes
        content_bytes = await file.read()
        
        # Upload to Cloudinary
        try:
            # Upload image to Cloudinary with automatic optimization
            upload_result = cloudinary.uploader.upload(
                content_bytes,
                folder="civic_complaints",  # Organize in a folder
                resource_type="image",
                transformation=[
                    {'quality': 'auto'},  # Automatic quality optimization
                    {'fetch_format': 'auto'}  # Automatic format optimization
                ]
            )
            image_url = upload_result.get('secure_url')
            print(f"Image uploaded to Cloudinary: {image_url}")
        except Exception as cloudinary_error:
            print(f"Cloudinary upload error: {cloudinary_error}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Failed to upload image to cloud storage: {str(cloudinary_error)}"
            )
        
        # AI Analysis Prompt
        prompt = f"""
        You are a smart civic assistant. Analyze this complaint about a public issue.
        
        Complaint Text: "{text}"
        
        An image is provided. Analyze the image to identify the issue type, severity, and location clues.
        
        Output strictly in JSON format with the following fields:
        - issue: Short title of the issue (e.g., Pothole, Garbage Dump, Water Leak).
        - severity: High, Medium, or Low.
        - location: Extracted location from text or visual clues (or "Unknown" if not found).
        - department: The municipal department responsible (e.g., general, road, sanitation, water_supply, electricity, traffic).
        - urgency_score: A number between 0.0 and 1.0 indicating urgency.
        - summary: A polite summary of the complaint in 1 sentence.
        - latitude: Numeric latitude if identifiable from visual clues (GPS metadata or street signs), otherwise 0.0.
        - longitude: Numeric longitude if identifiable from visual clues, otherwise 0.0.
        
        Do not include markdown code blocks (```json). Just return the raw JSON string.
        """
        
        # Build contents for the new API
        contents = [prompt]
        
        # Add image to contents
        image_part = {
            "inline_data": {
                "mime_type": file.content_type,
                "data": base64.b64encode(content_bytes).decode('utf-8')
            }
        }
        contents.append(image_part)
        
        candidate_models = [
            "gemini-2.0-flash",
            "gemini-2.5-flash",
            "gemini-1.5-flash",
            "gemini-1.5-pro"
        ]
        
        response = None
        last_error = None

        print(f"DEBUG: Active API Key: {GOOGLE_API_KEY[:10]}... (Length: {len(GOOGLE_API_KEY)})")

        for model_name in candidate_models:
            try:
                print(f"Attempting model: {model_name}")
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents
                )
                print(f"Success with model: {model_name}")
                break
            except Exception as e:
                print(f"Failed with {model_name}: {e}")
                last_error = e
        
        if not response:
            raise last_error

        print(f"Gemini Response: {response.text}") # DEBUG PRINT

        # Clean response text (remove backticks if Gemini adds them)
        cleaned_text = response.text.strip()
        if cleaned_text.startswith("```json"):
            cleaned_text = cleaned_text[7:]
        if cleaned_text.startswith("```"):
            cleaned_text = cleaned_text[3:]
        if cleaned_text.endswith("```"):
            cleaned_text = cleaned_text[:-3]
            
        try:
            analysis_result = json.loads(cleaned_text)
            # Add fields required for ComplaintCreate model
            analysis_result['image_url'] = image_url
            analysis_result['description'] = text # Map input text to description
            
            # Ensure latitude/longitude/urgency_score are present as floats
            # Also ensure 'department' matches valid Department enum keys
            valid_departments = [d.value for d in Department]
            if 'department' in analysis_result:
                dept = str(analysis_result['department']).lower().replace(" ", "_")
                # Handle cases like "water_supply_department" -> "water_supply"
                if dept not in valid_departments:
                    # Try to find a substring match
                    matched = False
                    for vd in valid_departments:
                        if vd in dept:
                            analysis_result['department'] = vd
                            matched = True
                            break
                    if not matched:
                        analysis_result['department'] = "general"
                else:
                    analysis_result['department'] = dept
            else:
                analysis_result['department'] = "general"

            if 'latitude' not in analysis_result:
                analysis_result['latitude'] = 0.0
            if 'longitude' not in analysis_result:
                analysis_result['longitude'] = 0.0
            
            # Cast them just in case Gemini returned them as strings
            try:
                analysis_result['latitude'] = float(analysis_result.get('latitude', 0.0))
                analysis_result['longitude'] = float(analysis_result.get('longitude', 0.0))
                analysis_result['urgency_score'] = float(analysis_result.get('urgency_score', 0.5))
            except (ValueError, TypeError):
                analysis_result['latitude'] = 0.0
                analysis_result['longitude'] = 0.0
                analysis_result['urgency_score'] = 0.5

            # Final validation check: Ensure all ComplaintCreate fields are here
            # Provide defaults for missing fields to avoid 422 in the next step
            analysis_result.setdefault("issue", "Civic Issue")
            analysis_result.setdefault("severity", "Medium")
            analysis_result.setdefault("location", "Unknown")
            analysis_result.setdefault("summary", "No summary provided.")
            
            # Validate with ComplaintCreate to be absolutely sure
            try:
                return ComplaintCreate(**analysis_result)
            except Exception as validation_error:
                print(f"Validation Error in AI Response: {validation_error}")
                # Fallback return with manual check
                return analysis_result
        except json.JSONDecodeError:
            print(f"Failed to parse JSON. Raw text: {cleaned_text}")
            # Fallback for demo - include all required fields for ComplaintCreate
            fallback = {
                "issue": "AI Analysis Result",
                "severity": "Medium",
                "location": "Unknown",
                "department": "general",
                "urgency_score": 0.5,
                "summary": "Complaint recorded, but AI analysis failed to parse.",
                "description": text,
                "latitude": 0.0,
                "longitude": 0.0,
                "image_url": image_url
            }
            return fallback

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        print(f"AI Error Traceback: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing complaint with AI: {str(e)}"
        )
