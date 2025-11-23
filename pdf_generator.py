from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color
from datetime import datetime
import os

class PDFGenerator:
    def __init__(self):
        self.company_name = "Speedy Freight Solutions"
        self.company_email = "jakeblakepaul1990@gmail.com"
        self.company_phone = "+1-555-123-4567"
        self.company_website = "www.speedyfreight.com"
    
    def generate_quote_pdf(self, quote_data, shipment_data, output_path):
        """Generate a professional PDF quote document matching the reference layout"""
        c = canvas.Canvas(output_path, pagesize=letter)
        width, height = letter
        
        # Colors
        primary_color = Color(0.2, 0.4, 0.6)  # Dark blue
        accent_color = Color(0.8, 0.2, 0.2)   # Red
        
        # Header Section
        self._draw_header(c, width, height, primary_color)
        
        # Quote Information
        y_position = height - 120
        self._draw_quote_info(c, quote_data, y_position, width)
        
        # Shipment Details - Simplified to match reference
        y_position -= 60
        self._draw_shipment_details_simple(c, y_position, width)
        
        # Cost Breakdown - Table format matching reference (returns last Y used)
        y_position -= 50
        last_y = self._draw_cost_breakdown_table(c, quote_data, y_position, width, accent_color)

        # Total Cost - placed a bit below the last table row
        total_cost_y = last_y - 20
        self._draw_total_cost(c, quote_data, total_cost_y, width, accent_color)
        
        # Terms and Footer - Position dynamically after total cost
        terms_y = total_cost_y - 80
        self._draw_terms_footer(c, terms_y, width)
        
        c.save()
        return output_path
    
    def _draw_header(self, c, width, height, primary_color):
        """Draw company header matching reference layout"""
        # Company Header - Centered
        c.setFillColor(primary_color)
        c.setFont("Helvetica-Bold", 20)
        c.drawCentredString(width/2, height - 40, self.company_name)
        
        c.setFillColorRGB(0.3, 0.3, 0.3)
        c.setFont("Helvetica-Bold", 14)
        c.drawCentredString(width/2, height - 65, "FREIGHT QUOTATION")
        
        # Contact Info - Right aligned with proper margins
        c.setFont("Helvetica", 7)
        right_x = width - 60  # x coordinate for right-aligned strings

        # Use drawRightString for reliable right alignment
        c.drawRightString(right_x, height - 40, self.company_email)
        c.drawRightString(right_x, height - 52, self.company_phone)
        c.drawRightString(right_x, height - 64, self.company_website)
        
        # Separator line
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.line(72, height - 80, width - 72, height - 80)
    
    def _draw_quote_info(self, c, quote_data, y_position, width):
        """Draw quote ID, dates, and basic info"""
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(72, y_position, "QUOTE INFORMATION")
        
        c.setFont("Helvetica", 10)
        c.drawString(72, y_position - 20, f"Quote ID: {quote_data['quote_id']}")
        c.drawString(72, y_position - 35, f"Quote Date: {quote_data.get('quote_date', datetime.now().strftime('%Y-%m-%d'))}")
        
        # Right side info - right aligned for neatness
        right_x = width - 72
        c.drawRightString(right_x, y_position - 20, f"Transit Time: {quote_data.get('transit_days', '')} business days")
        c.drawRightString(right_x, y_position - 35, f"Equipment: {quote_data.get('equipment_type', '')}")
    
    def _draw_shipment_details_simple(self, c, y_position, width):
        """Draw simplified shipment details matching reference"""
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(72, y_position, "SHIPMENT DETAILS")
        
        c.setFont("Helvetica-Bold", 10)
        c.drawString(72, y_position - 20, "ORIGIN")
        
        # Note: The reference PDF only shows ORIGIN header
        # Add actual origin details if available in your data
        c.setFont("Helvetica", 10)
        c.drawString(72, y_position - 35, "Details would appear here")
    
    def _draw_cost_breakdown_table(self, c, quote_data, y_position, width, accent_color):
        """Draw cost breakdown as a clean table matching reference"""
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(72, y_position, "COST BREAKDOWN")
        
        # Column headers
        c.setFont("Helvetica-Bold", 10)
        c.drawString(72, y_position - 25, "DESCRIPTION")
        amount_x = width - 90
        c.drawRightString(amount_x, y_position - 25, "AMOUNT")
        
        # Separator line
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.line(72, y_position - 28, width - 72, y_position - 28)
        
        # Cost items - using the exact names from reference
        items = [
            ("Base Rate", quote_data['breakdown'].get('base_rate', 1112.09)),
            ("Climate Control Fee", quote_data['breakdown'].get('climate_control_fee', 175.00)),
            ("Fuel Surcharge", quote_data['breakdown'].get('fuel_surcharge', 200.18)),
            ("Insurance", quote_data['breakdown'].get('insurance', 111.21)),
        ]
        
        current_y = y_position - 45
        c.setFont("Helvetica", 10)

        for description, amount in items:
            c.drawString(72, current_y, description)
            c.drawRightString(amount_x, current_y, f"${amount:,.2f}")
            current_y -= 20

        # return the last used Y so caller can place totals/terms consistently
        return current_y
    
    def _draw_total_cost(self, c, quote_data, y_position, width, accent_color):
        """Draw total cost prominently with proper spacing"""
        # Separator line
        c.setStrokeColorRGB(0, 0, 0)
        c.line(72, y_position + 25, width - 72, y_position + 25)
        c.setFillColor(accent_color)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(72, y_position, "TOTAL COST")
        amount_x = width - 90
        c.drawRightString(amount_x, y_position, f"${quote_data.get('total_cost', 0):,.2f}")
    
    def _draw_terms_footer(self, c, y_position, width):
        """Draw terms and conditions and footer"""
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(72, y_position, "TERMS & CONDITIONS")
        
        terms = [
            "This quote is valid for 7 days from the date of issue.",
            "Prices are subject to change based on carrier availability.",
            "Payment terms: Net 30 days from date of invoice.",
            "All shipments are subject to our standard terms and conditions.",
            "Fuel surcharge may vary based on current market rates.",
            "Additional accessorial charges may apply for special services.",
            "Claims must be filed within 30 days of delivery.",
            "Quotes are based on information provided; actual charges may vary."
        ]
        
        c.setFont("Helvetica", 9)
        current_y = y_position - 20
        for term in terms:
            if current_y > 50:
                c.drawString(72, current_y, f"• {term}")
                current_y -= 15
        
        # Footer
        c.setFont("Helvetica", 9)
        c.drawString(72, 40, "Thank you for considering Speedy Freight Solutions for your shipping needs.")
        c.drawString(72, 25, f"For questions or to book this shipment, please contact us at {self.company_email}")

# Example usage with data matching your reference PDF
if __name__ == "__main__":
    generator = PDFGenerator()
    
    quote_data = {
        'quote_id': 'QT-20251122-34C77ADF',
        'quote_date': '2025-11-22',
        'transit_days': '4',
        'equipment_type': 'reefer',
        'breakdown': {
            'base_rate': 1112.09,
            'climate_control_fee': 175.00,
            'fuel_surcharge': 200.18,
            'insurance': 111.21
        },
        'total_cost': 1598.48  # Sum of all breakdown items
    }
    
    shipment_data = {
        'origin': {'city': '', 'state': '', 'zip': ''},
        'destination': {'city': '', 'state': '', 'zip': ''},
        'cargo': {'weight_lbs': '', 'pieces': '', 'commodity': ''}
    }
    
    output_file = "freight_quote.pdf"
    generator.generate_quote_pdf(quote_data, shipment_data, output_file)
    print(f"PDF generated: {output_file}")