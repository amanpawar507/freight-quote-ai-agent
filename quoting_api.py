from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import uuid
import math
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Expanded mock distance database (zip code to coordinates)
ZIP_DATABASE = {
    # California
    "90021": {"city": "Los Angeles", "state": "CA", "lat": 34.017, "lng": -118.243},
    "95101": {"city": "San Jose", "state": "CA", "lat": 37.338, "lng": -121.886},
    "94101": {"city": "San Francisco", "state": "CA", "lat": 37.774, "lng": -122.419},
    "92101": {"city": "San Diego", "state": "CA", "lat": 32.715, "lng": -117.161},
    "95801": {"city": "Sacramento", "state": "CA", "lat": 38.581, "lng": -121.494},
    
    # Illinois
    "60601": {"city": "Chicago", "state": "IL", "lat": 41.885, "lng": -87.622},
    
    # New York
    "10001": {"city": "New York", "state": "NY", "lat": 40.750, "lng": -73.997},
    
    # Texas
    "77001": {"city": "Houston", "state": "TX", "lat": 29.750, "lng": -95.362},
    "73301": {"city": "Austin", "state": "TX", "lat": 30.267, "lng": -97.743},
    "75201": {"city": "Dallas", "state": "TX", "lat": 32.776, "lng": -96.796},
    
    # Arizona
    "85001": {"city": "Phoenix", "state": "AZ", "lat": 33.450, "lng": -112.067},
    
    # Pennsylvania
    "19102": {"city": "Philadelphia", "state": "PA", "lat": 39.950, "lng": -75.166},
    
    # Washington
    "98101": {"city": "Seattle", "state": "WA", "lat": 47.606, "lng": -122.332},
    
    # Georgia
    "30301": {"city": "Atlanta", "state": "GA", "lat": 33.749, "lng": -84.388},
    
    # Colorado
    "80202": {"city": "Denver", "state": "CO", "lat": 39.739, "lng": -104.990},
    
    # Florida
    "33101": {"city": "Miami", "state": "FL", "lat": 25.761, "lng": -80.191},
    "32801": {"city": "Orlando", "state": "FL", "lat": 28.538, "lng": -81.379},
    
    # Michigan
    "48201": {"city": "Detroit", "state": "MI", "lat": 42.331, "lng": -83.045},
    
    # Ohio
    "44101": {"city": "Cleveland", "state": "OH", "lat": 41.499, "lng": -81.694},
    
    # North Carolina
    "28201": {"city": "Charlotte", "state": "NC", "lat": 35.227, "lng": -80.843},
    
    # Massachusetts
    "02101": {"city": "Boston", "state": "MA", "lat": 42.360, "lng": -71.058},
    
    # Minnesota
    "55401": {"city": "Minneapolis", "state": "MN", "lat": 44.977, "lng": -93.265},
    
    # Nevada
    "89101": {"city": "Las Vegas", "state": "NV", "lat": 36.169, "lng": -115.139},
    
    # Oregon
    "97201": {"city": "Portland", "state": "OR", "lat": 45.515, "lng": -122.678},
    
    # Utah
    "84101": {"city": "Salt Lake City", "state": "UT", "lat": 40.760, "lng": -111.890},
}

def calculate_distance(origin_zip, destination_zip):
    """Calculate approximate distance between zips using haversine formula"""
    if origin_zip in ZIP_DATABASE and destination_zip in ZIP_DATABASE:
        orig = ZIP_DATABASE[origin_zip]
        dest = ZIP_DATABASE[destination_zip]
        
        # Haversine distance calculation
        lat1, lon1 = math.radians(orig['lat']), math.radians(orig['lng'])
        lat2, lon2 = math.radians(dest['lat']), math.radians(dest['lng'])
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        radius = 3958.8  # Earth radius in miles
        
        distance = radius * c
        logger.info(f"Distance from {origin_zip} to {destination_zip}: {distance:.1f} miles")
        return distance
    
    # Fallback: estimate based on common routes
    common_distances = {
        ("90021", "60601"): 2000,  # LA to Chicago
        ("90021", "10001"): 2800,  # LA to NYC
        ("60601", "10001"): 800,   # Chicago to NYC
        ("95101", "73301"): 1500,  # San Jose to Austin
        ("48201", "44101"): 170,   # Detroit to Cleveland
        ("30301", "28201"): 240,   # Atlanta to Charlotte
        ("02101", "33101"): 1250,  # Boston to Miami
        ("98101", "92101"): 1250,  # Seattle to San Diego
        ("85001", "89101"): 300,   # Phoenix to Las Vegas
        ("19102", "55401"): 1000,  # Philadelphia to Minneapolis
        ("97201", "84101"): 760,   # Portland to Salt Lake City
    }
    
    for (orig, dest), dist in common_distances.items():
        if origin_zip == orig and destination_zip == dest:
            logger.info(f"Using common distance: {origin_zip} to {destination_zip}: {dist} miles")
            return dist
    
    # Default distance for unknown routes
    default_distance = 500
    logger.info(f"Using default distance: {origin_zip} to {destination_zip}: {default_distance} miles")
    return default_distance

@app.route('/api/v1/quote', methods=['POST'])
def generate_quote():
    """Generate a freight quote based on shipment details"""
    try:
        data = request.get_json()
        
        # Input validation
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400
        
        required_fields = ['origin_zip', 'destination_zip', 'weight_lbs', 'pieces']
        for field in required_fields:
            if field not in data:
                return jsonify({"error": f"Missing required field: {field}"}), 400
        
        if data['weight_lbs'] <= 0:
            return jsonify({"error": "Weight must be positive"}), 400
        
        if data['weight_lbs'] > 50000:
            return jsonify({"error": "Weight exceeds maximum limit"}), 400
        
        if data['pieces'] <= 0:
            return jsonify({"error": "Number of pieces must be positive"}), 400
        
        # Check if zip codes are supported
        if data['origin_zip'] not in ZIP_DATABASE:
            supported_zips = ", ".join(ZIP_DATABASE.keys())
            return jsonify({
                "error": f"Origin zip code {data['origin_zip']} not supported",
                "supported_origin_zips": supported_zips
            }), 400
        
        if data['destination_zip'] not in ZIP_DATABASE:
            supported_zips = ", ".join(ZIP_DATABASE.keys())
            return jsonify({
                "error": f"Destination zip code {data['destination_zip']} not supported",
                "supported_destination_zips": supported_zips
            }), 400
        
        # Calculate base rate based on distance and weight
        distance = calculate_distance(data['origin_zip'], data['destination_zip'])
        base_rate = max(200, distance * 0.65 + (data['weight_lbs'] * 0.08))
        
        # Apply special service fees
        fuel_surcharge = base_rate * 0.18  # 18% fuel surcharge
        
        special_services = data.get('special_services', [])
        liftgate_fee = 85.00 if "liftgate" in special_services else 0.0
        
        # Insurance based on commodity value
        commodity = data.get('commodity', 'general').lower()
        if commodity in ["electronics", "high value", "pharmaceutical", "enterprise it equipment", "medical", "art"]:
            insurance = base_rate * 0.10
        else:
            insurance = base_rate * 0.04
        
        # Climate control fee
        climate_fee = 175.00 if "climate control" in special_services else 0.0
        
        # Residential delivery fee
        residential_fee = 65.00 if "residential" in special_services else 0.0
        
        # Special handling fee
        handling_fee = 95.00 if "special handling" in special_services else 0.0
        
        # Inside delivery fee
        inside_fee = 45.00 if "inside delivery" in special_services else 0.0
        
        # White glove service fee
        white_glove_fee = 120.00 if "white glove service" in special_services else 0.0
        
        # Appointment required fee
        appointment_fee = 35.00 if "appointment required" in special_services else 0.0
        
        # Express/expedited fee (if mentioned in notes)
        additional_notes = data.get('additional_notes', '').lower()
        express_fee = 200.00 if any(word in additional_notes for word in ['urgent', 'express', 'expedited', 'priority']) else 0.0
        
        total_cost = (base_rate + fuel_surcharge + liftgate_fee + insurance + 
                     climate_fee + residential_fee + handling_fee + inside_fee + 
                     white_glove_fee + appointment_fee + express_fee)
        
        # Generate quote ID
        quote_id = f"QT-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        
        # Determine equipment type based on commodity and weight
        if "climate control" in special_services:
            equipment_type = "reefer"
        elif data['weight_lbs'] > 10000:
            equipment_type = "flatbed"
        else:
            equipment_type = "dry_van"
        
        # Calculate transit days (approx 500 miles per day)
        transit_days = max(2, min(14, int(distance / 450) + 1))
        
        # Adjust transit days for express shipments
        if express_fee > 0:
            transit_days = max(1, transit_days - 2)
        
        response = {
            "quote_id": quote_id,
            "total_cost": round(total_cost, 2),
            "breakdown": {
                "base_rate": round(base_rate, 2),
                "fuel_surcharge": round(fuel_surcharge, 2),
                "liftgate_fee": round(liftgate_fee, 2),
                "insurance": round(insurance, 2),
                "climate_control_fee": round(climate_fee, 2),
                "residential_delivery_fee": round(residential_fee, 2),
                "special_handling_fee": round(handling_fee, 2),
                "inside_delivery_fee": round(inside_fee, 2),
                "white_glove_service_fee": round(white_glove_fee, 2),
                "appointment_fee": round(appointment_fee, 2),
                "express_fee": round(express_fee, 2)
            },
            "transit_days": transit_days,
            "equipment_type": equipment_type,
            "valid_until": (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%S'),
            "terms": "Payment due upon delivery. Quotes valid for 7 days. Subject to carrier availability."
        }
        
        logger.info(f"Generated quote {quote_id} for ${total_cost:.2f}")
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Error generating quote: {e}")
        return jsonify({"error": "Internal server error"}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy", 
        "timestamp": datetime.now().isoformat(),
        "service": "Freight Quote API",
        "supported_zips_count": len(ZIP_DATABASE)
    })

@app.route('/supported-zips', methods=['GET'])
def supported_zips():
    """Get list of supported zip codes"""
    return jsonify({
        "supported_zip_codes": ZIP_DATABASE,
        "total_supported": len(ZIP_DATABASE)
    })

@app.route('/')
def home():
    """Home endpoint"""
    return jsonify({
        "message": "Freight Quote API is running",
        "version": "1.0.0",
        "endpoints": {
            "POST /api/v1/quote": "Generate freight quote",
            "GET /health": "Health check",
            "GET /supported-zips": "List supported zip codes"
        }
    })

if __name__ == '__main__':
    print("🚀 Starting Freight Quote API on http://localhost:8000")
    print("📊 Available endpoints:")
    print("   POST /api/v1/quote     - Generate freight quote")
    print("   GET  /health           - Health check")
    print("   GET  /supported-zips   - List supported zip codes")
    print("   GET  /                 - API information")
    print(f"📍 Supported zip codes: {len(ZIP_DATABASE)} locations")
    print("-" * 50)
    
    app.run(host='0.0.0.0', port=8000, debug=False)