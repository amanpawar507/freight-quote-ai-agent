import time
import requests
import logging
import os
from datetime import datetime
from gmail_integration import GmailProcessor
from gemini_extraction import GeminiExtractor
from pdf_generator import PDFGenerator
from last_run_tracker import LastRunTracker
from quote_database import QuoteDatabase

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('quote_agent.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EmailToQuoteAgent:
    def __init__(self):
        self.gmail = GmailProcessor()
        self.gemini = GeminiExtractor()
        self.pdf_gen = PDFGenerator()
        self.tracker = LastRunTracker()
        self.database = QuoteDatabase()
        self.quote_api_url = "http://localhost:8000"
        
        # Create necessary directories
        os.makedirs("quotes", exist_ok=True)
        # os.makedirs("logs", exist_ok=True)
        
        logger.info(f"Agent initialized. Processing emails from: {self.tracker.get_last_run_time()}")

    def validate_shipment_data(self, shipment_data):
        """Validate that we have minimum required information"""
        errors = []
        
        origin = shipment_data.get('origin', {})
        if not origin.get('zip') and not (origin.get('city') and origin.get('state')):
            errors.append("origin location")
        
        destination = shipment_data.get('destination', {})
        if not destination.get('zip') and not (destination.get('city') and destination.get('state')):
            errors.append("destination location")
        
        cargo = shipment_data.get('cargo', {})
        if not cargo.get('weight_lbs'):
            errors.append("shipment weight")
        
        if not cargo.get('pieces'):
            errors.append("number of pieces")
        
        return ", ".join(errors) if errors else None
    
    def process_emails(self):
        """Main processing loop - process latest 10 emails and track duplicates"""
        logger.info("Starting email processing cycle...")
        
        # Get latest 10 unread emails
        unread_emails = self.gmail.get_unread_emails(max_results=10)
        logger.info(f"Processing {len(unread_emails)} unread emails")
        
        processed_count = 0
        skipped_count = 0
        error_count = 0
        
        for email in unread_emails:
            try:
                email_id = email['id']
                
                # Skip if already processed (duplicate prevention)
                if self.tracker.is_email_processed(email_id):
                    logger.info(f"Skipping already processed email: {email_id}")
                    skipped_count += 1
                    continue
                
                success = self.process_single_email(email_id)
                if success:
                    processed_count += 1
                    # Mark as processed in our tracker
                    self.tracker.mark_email_processed(email_id)
                else:
                    error_count += 1
                    
            except Exception as e:
                logger.error(f"Error processing email {email.get('id', 'unknown')}: {e}")
                error_count += 1
        
        # Update last run time after processing
        self.tracker.update_last_run_time()
        
        logger.info(f"Processing complete. Processed: {processed_count}, Skipped: {skipped_count}, Errors: {error_count}")
        
        # Log statistics
        stats = self.database.get_statistics()
        logger.info(f"Database stats - Total quotes: {stats.get('total_quotes', 0)}")
        
        return processed_count
    
    def process_single_email(self, message_id):
        """Process a single email through the entire pipeline"""
        # Step 1: Get email content
        email_data = self.gmail.get_email_content(message_id)
        if not email_data:
            logger.error(f"Could not read email {message_id}")
            return False
        
        logger.info(f"Processing email from: {email_data['from']} - Subject: {email_data['subject']}")
        
        # Step 2: Check if it's a quote request using Gemini
        is_quote_request = self.gemini.is_quote_request(
            email_data['subject'], 
            email_data['body']
        )
        
        if not is_quote_request:
            logger.info("Email is not a quote request - marking as processed")
            self.gmail.mark_as_processed(message_id)
            return True  # Return True because we processed it (decided it's not a quote request)
        
        # Step 3: Extract shipment details using Gemini
        shipment_data = self.gemini.extract_shipment_details(
            email_data['subject'],
            email_data['body']
        )
        
        if not shipment_data:
            logger.error("Failed to extract shipment details")
            self.send_error_reply(email_data, "Could not extract shipment details from your email.")
            self.gmail.mark_as_processed(message_id)
            return True  # Return True because we processed it (even though extraction failed)
        
        # Step 4: Validate critical information
        validation_error = self.validate_shipment_data(shipment_data)
        if validation_error:
            logger.warning(f"Missing critical information: {validation_error}")
            self.send_error_reply(email_data, f"Missing information: {validation_error}")
            self.gmail.mark_as_processed(message_id)
            return True  # Return True because we processed it (even though validation failed)
        
        # Step 5: Generate quote via API
        quote_data = self.generate_quote(shipment_data)
        if not quote_data:
            logger.error("Failed to generate quote")
            self.send_error_reply(email_data, "Error generating quote. Please try again later.")
            self.gmail.mark_as_processed(message_id)
            return True  # Return True because we processed it (even though quote generation failed)
        
        # Step 6: Create PDF quote
        pdf_path = f"quotes/{quote_data['quote_id']}.pdf"
        self.pdf_gen.generate_quote_pdf(quote_data, shipment_data, pdf_path)
        
        # Step 7: Save to database
        db_success = self.database.save_quote(quote_data, shipment_data, email_data, pdf_path)
        if not db_success:
            logger.warning(f"Failed to save quote {quote_data['quote_id']} to database")
        
        # Step 8: Send reply with PDF
        self.send_quote_reply(email_data, quote_data, pdf_path)
        
        # Step 9: Mark as processed in Gmail
        self.gmail.mark_as_processed(message_id)
        
        logger.info(f"Successfully processed quote {quote_data['quote_id']}")
        return True
    
    def generate_quote(self, shipment_data):
        """Call the quote API to generate pricing"""
        try:
            # Prepare API request
            cargo = shipment_data['cargo']
            request_data = {
                "origin_zip": shipment_data['origin'].get('zip', ''),
                "destination_zip": shipment_data['destination'].get('zip', ''),
                "weight_lbs": cargo['weight_lbs'],
                "pieces": cargo['pieces'],
                "dimensions": cargo.get('dimensions', {}),
                "special_services": shipment_data.get('special_services', []),
                "pickup_date": shipment_data.get('pickup_date', ''),
                "commodity": cargo.get('commodity', 'general')
            }
            
            response = requests.post(
                f"{self.quote_api_url}/api/v1/quote",
                json=request_data,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Quote API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Quote generation error: {e}")
            return None
    
    def send_quote_reply(self, original_email, quote_data, pdf_path):
        """Send reply email with PDF quote attached"""
        try:
            # Extract recipient email
            from_header = original_email['from']
            recipient = from_header.split('<')[-1].split('>')[0] if '<' in from_header else from_header
            
            # Create email
            subject = f"Re: {original_email['subject']}"
            body = f"""
Dear Customer,

Thank you for your freight quote request. Please find your detailed quote attached.

Quote Summary:
- Quote ID: {quote_data['quote_id']}
- Total Cost: ${quote_data['total_cost']:.2f}
- Transit Time: {quote_data['transit_days']} business days
- Valid Until: {quote_data['valid_until'][:10]}

Please review the attached PDF for complete details.

Best regards,
Speedy Freight Solutions
jakeblakepaul1990@gmail.com
"""
            
            self.gmail.send_reply_with_attachment(
                recipient=recipient,
                subject=subject,
                body=body,
                attachment_path=pdf_path,
                quote_id=quote_data['quote_id']
            )
            
            logger.info(f"Quote email sent to: {recipient}")
            
        except Exception as e:
            logger.error(f"Error sending reply: {e}")
    
    def send_error_reply(self, original_email, error_message):
        """Send error reply when processing fails"""
        try:
            from_header = original_email['from']
            recipient = from_header.split('<')[-1].split('>')[0] if '<' in from_header else from_header
            
            subject = f"Re: {original_email['subject']}"
            body = f"""
Dear Customer,

We received your freight quote request but encountered an issue: {error_message}

Please ensure your email includes:
- Origin and destination addresses
- Shipment weight and number of pieces
- Any special requirements

Please reply with the complete information and we'll generate your quote promptly.

Best regards,
Speedy Freight Solutions
jakeblakepaul1990@gmail.com
"""
            
            self.gmail.send_reply(recipient, subject, body)
            logger.info(f"Error reply sent to: {recipient}")
            
        except Exception as e:
            logger.error(f"Error sending error reply: {e}")
    
    def get_quote_info(self, quote_id):
        """Get quote information from database"""
        return self.database.get_quote(quote_id)
    
    def get_customer_quotes(self, customer_email):
        """Get all quotes for a customer"""
        return self.database.get_quotes_by_email(customer_email)
    
    def get_recent_activity(self, limit=10):
        """Get recent quote activity"""
        return self.database.get_recent_quotes(limit)
    
    def run_continuously(self, poll_interval=60):
        """Run the agent continuously"""
        logger.info("Starting Email-to-Quote Agent...")
        logger.info("Will process latest 10 unread emails per cycle")
        
        while True:
            try:
                processed_count = self.process_emails()
                
                if processed_count == 0:
                    logger.info("No new emails to process. Waiting...")
                
                time.sleep(poll_interval)
            except KeyboardInterrupt:
                logger.info("Agent stopped by user")
                break
            except Exception as e:
                logger.error(f"Unexpected error in main loop: {e}")
                time.sleep(poll_interval)

if __name__ == "__main__":
    agent = EmailToQuoteAgent()
    agent.run_continuously()