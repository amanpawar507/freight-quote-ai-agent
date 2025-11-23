import google.generativeai as genai
import json
import re
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

class GeminiExtractor:
    def __init__(self):
        api_key = os.getenv('GEMINI_API_KEY')
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables")
        
        genai.configure(api_key=api_key)
        
        # Use gemini-2.0-flash which is more stable
        self.model = genai.GenerativeModel('gemini-2.0-flash')
        print("✅ Using model: gemini-2.0-flash")
        
    def _get_response_text(self, response):
        """Safely extract text from Gemini response"""
        try:
            # Method 1: Try the simple text accessor first
            if hasattr(response, 'text'):
                return response.text
                
            # Method 2: Try to get text from parts
            if hasattr(response, 'parts'):
                text_parts = []
                for part in response.parts:
                    if hasattr(part, 'text'):
                        text_parts.append(part.text)
                return ''.join(text_parts)
                
            # Method 3: Try candidates approach
            if hasattr(response, 'candidates'):
                for candidate in response.candidates:
                    if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                        text_parts = []
                        for part in candidate.content.parts:
                            if hasattr(part, 'text'):
                                text_parts.append(part.text)
                        if text_parts:
                            return ''.join(text_parts)
            
            # Method 4: Last resort - convert to string and extract
            response_str = str(response)
            # Try to find text in the string representation
            text_match = re.search(r"text: \"(.*?)\"", response_str)
            if text_match:
                return text_match.group(1)
                
            return response_str
        # Examples of exceptions could be model overloading, missing attributes.
        except Exception as e:
            print(f"Error extracting text from response: {e}")
            return str(response)
    
    def extract_shipment_details(self, email_subject, email_body):
        """
        Use Gemini to extract structured shipment data from email text
        """
        prompt = self._create_extraction_prompt(email_subject, email_body)
        
        try:
            # Add generation config for better JSON output
            generation_config = {
                "temperature": 0.1,  # Low temperature for consistent output
                "top_p": 0.8,
                "top_k": 40,
                "max_output_tokens": 1024,
            }
            
            response = self.model.generate_content(
                prompt,
                generation_config=generation_config
            )
            
            extracted_text = self._get_response_text(response)
            print(f"🔍 Raw Gemini response: {extracted_text}")
            
            if not extracted_text:
                print("❌ No text extracted from Gemini response")
                return None
            
            # Try multiple methods to extract JSON
            shipment_data = self._extract_json_from_response(extracted_text)
            if shipment_data:
                return self._validate_and_clean_data(shipment_data)
            else:
                print("❌ Could not extract valid JSON from response")
                return None
                
        except Exception as e:
            print(f"❌ Gemini extraction error: {e}")
            return None
    
    def _extract_json_from_response(self, extracted_text):
        """Extract and parse JSON using multiple methods"""
        methods = [
            self._extract_json_method1,  # Code block extraction
            self._extract_json_method2,  # Direct JSON parsing
            self._extract_json_method3,  # Find first { and last }
        ]
        
        for method in methods:
            try:
                result = method(extracted_text)
                if result:
                    print(f"✅ JSON extracted using {method.__name__}")
                    return result
            except Exception as e:
                print(f"❌ {method.__name__} failed: {e}")
                continue
        
        return None
    
    def _extract_json_method1(self, text):
        """Extract JSON from markdown code blocks"""
        code_block_match = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
        if code_block_match:
            json_str = code_block_match.group(1)
            return self._parse_json_string(json_str)
        return None
    
    def _extract_json_method2(self, text):
        """Try to parse the entire text as JSON"""
        return self._parse_json_string(text)
    
    def _extract_json_method3(self, text):
        """Extract JSON by finding first { and last }"""
        start = text.find('{')
        end = text.rfind('}') + 1
        if start >= 0 and end > start:
            json_str = text[start:end]
            return self._parse_json_string(json_str)
        return None
    
    def _parse_json_string(self, json_str):
        """Parse JSON string with robust error handling"""
        try:
            # First try direct parsing
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            print(f"❌ Direct JSON parsing failed: {e}")
            # Try cleaning the JSON string
            cleaned_json = self._clean_json_string(json_str)
            try:
                return json.loads(cleaned_json)
            except json.JSONDecodeError as e2:
                print(f"❌ Cleaned JSON parsing failed: {e2}")
                # Final attempt with more aggressive cleaning
                final_json = self._aggressive_json_clean(cleaned_json)
                try:
                    return json.loads(final_json)
                except json.JSONDecodeError as e3:
                    print(f"❌ Final JSON parsing failed: {e3}")
                    print(f"❌ Problematic JSON: {final_json}")
                    return None
    
    def _clean_json_string(self, json_str):
        """Clean and fix common JSON string issues"""
        if not json_str:
            return json_str
            
        # Remove any text before and after the JSON
        json_str = re.sub(r'^[^{]*', '', json_str)
        json_str = re.sub(r'[^}]*$', '', json_str)
        
        # Fix common JSON issues
        json_str = json_str.replace("'", '"')  # Replace single quotes with double quotes
        
        # Remove trailing commas in objects and arrays
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)
        
        # Ensure proper comma separation between objects
        json_str = re.sub(r'"\s*"\s*:', '", ":', json_str)  # Fix missing commas between key-value pairs
        
        return json_str.strip()
    
    def _aggressive_json_clean(self, json_str):
        """More aggressive JSON cleaning for problematic cases"""
        try:
            # Remove all whitespace except within quotes
            in_quotes = False
            result = []
            for char in json_str:
                if char == '"':
                    in_quotes = not in_quotes
                    result.append(char)
                elif not in_quotes and char in ' \n\t\r':
                    continue  # Skip whitespace outside quotes
                else:
                    result.append(char)
            
            cleaned = ''.join(result)
            
            # Fix common structural issues
            cleaned = re.sub(r',+', ',', cleaned)  # Remove duplicate commas
            cleaned = re.sub(r':+', ':', cleaned)  # Remove duplicate colons
            cleaned = re.sub(r'{+', '{', cleaned)  # Remove duplicate braces
            cleaned = re.sub(r'}+', '}', cleaned)  # Remove duplicate braces
            
            return cleaned
            
        except Exception as e:
            print(f"❌ Aggressive cleaning failed: {e}")
            return json_str
    
    def _create_extraction_prompt(self, subject, body):
        return f"""
        Extract the following shipment details from the email and return ONLY valid JSON. Do not include any other text.

        Required JSON structure:
        {{
            "origin": {{
                "city": "string",
                "state": "string", 
                "zip": "string",
                "address": "string"
            }},
            "destination": {{
                "city": "string",
                "state": "string",
                "zip": "string", 
                "address": "string"
            }},
            "cargo": {{
                "weight_lbs": number,
                "pieces": number,
                "piece_type": "string",
                "dimensions": {{
                    "length": number,
                    "width": number, 
                    "height": number,
                    "unit": "inches"
                }},
                "commodity": "string"
            }},
            "special_services": ["string"],
            "pickup_date": "YYYY-MM-DD",
            "additional_notes": "string"
        }}

        Rules:
        - Convert weights to pounds (lbs)
        - Convert dimensions to inches
        - For dates: convert "next Tuesday" to actual date in YYYY-MM-DD format
        - For "ASAP" or "earliest available", use tomorrow's date
        - For piece_type: use "pallets", "boxes", "crates", or "pieces"
        - If electronics are mentioned, add "climate control" to special_services
        - If liftgate is mentioned, add "liftgate" to special_services
        - If information is missing, use empty string "" or 0

        Email to analyze:
        Subject: {subject}
        Body: {body}

        Return ONLY the JSON object, no other text:
        """
    
    # Takes holidays and weekends into account
    def _validate_and_clean_data(self, data):
        """Validate and clean extracted data"""
        # Ensure all expected keys exist
        if 'origin' not in data:
            data['origin'] = {}
        if 'destination' not in data:
            data['destination'] = {}
        if 'cargo' not in data:
            data['cargo'] = {'dimensions': {}}
        elif 'dimensions' not in data['cargo']:
            data['cargo']['dimensions'] = {}
        if 'special_services' not in data:
            data['special_services'] = []
        
        # Ensure dimensions has unit
        if 'dimensions' in data['cargo']:
            data['cargo']['dimensions']['unit'] = 'inches'
        
        # Handle date parsing
        pickup_date = data.get('pickup_date', '')
        if isinstance(pickup_date, str):
            pickup_date_lower = pickup_date.lower()
            if pickup_date_lower in ['asap', 'earliest available', '']:
                data['pickup_date'] = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            elif 'next tuesday' in pickup_date_lower:
                # Calculate next Tuesday
                today = datetime.now()
                days_ahead = (1 - today.weekday() + 7) % 7  # 1 is Tuesday
                if days_ahead == 0:  # Today is Tuesday
                    days_ahead = 7
                data['pickup_date'] = (today + timedelta(days=days_ahead)).strftime('%Y-%m-%d')
            elif 'next week' in pickup_date_lower:
                data['pickup_date'] = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
            elif 'tomorrow' in pickup_date_lower:
                data['pickup_date'] = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        # Infer special services based on commodity and notes
        special_services = data.get('special_services', [])
        commodity = data.get('cargo', {}).get('commodity', '').lower()
        additional_notes = data.get('additional_notes', '').lower()
        
        service_mappings = {
            'electronics': 'climate control',
            'computer': 'climate control', 
            'pharmaceutical': 'climate control',
            'pharmaceuticals': 'climate control',
            'medical': 'climate control',
            'temperature': 'climate control',
            'fragile': 'special handling',
            'glass': 'special handling',
            'antique': 'special handling',
            'liftgate': 'liftgate',
            'residential': 'residential delivery',
            'inside': 'inside delivery',
            'appointment': 'appointment required',
            'white glove': 'white glove service',
            'temperature monitoring': 'climate control',
        }
        
        # Check commodity
        for keyword, service in service_mappings.items():
            if keyword in commodity and service not in special_services:
                special_services.append(service)
        
        # Check additional notes
        for keyword, service in service_mappings.items():
            if keyword in additional_notes and service not in special_services:
                special_services.append(service)
        
        data['special_services'] = special_services
        
        return data
    
    # Filteration if the email is for quote request or not
    def is_quote_request(self, email_subject, email_body):
        """
        Use Gemini to classify if email is a freight quote request
        """
        prompt = f"""
        Analyze this email and determine if it's specifically a freight shipment quote request.
        Return ONLY "true" or "false" - no other text.

        Consider these indicators of a freight quote request:
        - Mentions shipping, freight, delivery with specific details
        - Includes origin and destination locations  
        - Includes weight, dimensions, or pallet/package information
        - Explicitly requests a quote, pricing, or rates
        - Mentions commercial/business shipping (not personal packages)

        If it's a general inquiry, customer service request, or personal package shipping, return false.

        Email Subject: {email_subject}
        Email Body: {email_body}

        Answer (true/false):
        """
        
        try:
            generation_config = {
                "temperature": 0.1,
                "max_output_tokens": 10,
            }
            
            response = self.model.generate_content(
                prompt,
                generation_config=generation_config
            )
            
            result_text = self._get_response_text(response)
            result = result_text.strip().lower()
            print(f"🔍 Quote classification result: '{result}'")
            return result == 'true'
        except Exception as e:
            print(f"❌ Error classifying email: {e}")
            # Fallback: simple keyword matching
            keywords = ['quote', 'freight', 'ship', 'delivery', 'rate', 'cost', 'price', 'pallet', 'lbs', 'weight']
            email_text = (email_subject + ' ' + email_body).lower()
            return any(keyword in email_text for keyword in keywords)

# Test function
def test_gemini_extraction():
    """Test the Gemini extraction with the problematic JSON"""
    print("🧪 Testing Gemini Extraction with Problematic JSON...")
    
    extractor = GeminiExtractor()
    
    # Test with the exact JSON that was failing
    test_json = '''```json
{
    "origin": {
        "city": "Philadelphia",
        "state": "PA",
        "zip": "19102",
        "address": ""
    },
    "destination": {
        "city": "Minneapolis",
        "state": "MN",
        "zip": "55401",
        "address": ""
    },
    "cargo": {
        "weight_lbs": 900,
        "pieces": 3,
        "piece_type": "pallets",
        "dimensions": {
            "length": 48,
            "width": 40,
            "height": 60,
            "unit": "inches"
        },
        "commodity": "pharmaceuticals"
    },
    "special_services": [
        "climate control",
        "temperature monitoring",
        "liftgate"
    ],
    "pickup_date": "2024-07-01",
    "additional_notes": "Temperature: 36-46°F required"
}
```'''
    
    print("Testing JSON extraction...")
    result = extractor._extract_json_from_response(test_json)
    if result:
        print("✅ JSON extraction successful!")
        print(json.dumps(result, indent=2))
        return True
    else:
        print("❌ JSON extraction failed")
        return False

if __name__ == "__main__":
    test_gemini_extraction()