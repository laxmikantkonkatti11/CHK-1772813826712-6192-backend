from google import genai
import os
import json
from pathlib import Path
from dotenv import load_dotenv
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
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
            "gemini-1.5-flash",
            "gemini-2.5-flash",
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
            # Add the Cloudinary image URL to the response
            analysis_result['image_url'] = image_url
            return analysis_result
        except json.JSONDecodeError:
            print(f"Failed to parse JSON. Raw text: {cleaned_text}")
            # Fallback for demo - still include image URL
            return {
                "issue": "Error parsing AI response",
                "severity": "Unknown",
                "location": "Unknown",
                "department": "Admin",
                "urgency_score": 0.0,
                "summary": cleaned_text,
                "image_url": image_url
            }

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
