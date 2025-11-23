import sqlite3
import json
import os
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class QuoteDatabase:
    def __init__(self, db_file='quotes.db'):
        self.db_file = db_file
        self._init_database()
    
    def _init_database(self):
        """Initialize the database with required tables"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            # Create quotes table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS quotes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    quote_id TEXT UNIQUE NOT NULL,
                    customer_email TEXT NOT NULL,
                    customer_name TEXT,
                    subject TEXT,
                    origin_city TEXT,
                    origin_state TEXT,
                    origin_zip TEXT,
                    destination_city TEXT,
                    destination_state TEXT,
                    destination_zip TEXT,
                    weight_lbs REAL,
                    pieces INTEGER,
                    commodity TEXT,
                    special_services TEXT,
                    total_cost REAL,
                    transit_days INTEGER,
                    quote_data TEXT,
                    pdf_path TEXT,
                    email_body TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'sent'
                )
            ''')
            
            # Create indexes for faster queries
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_quote_id ON quotes(quote_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_customer_email ON quotes(customer_email)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_created_at ON quotes(created_at)')
            
            conn.commit()
            conn.close()
            logger.info("Database initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
    
    def save_quote(self, quote_data, shipment_data, email_data, pdf_path):
        """Save a quote to the database"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            # Extract customer email from "From" field
            from_header = email_data['from']
            customer_email = from_header.split('<')[-1].split('>')[0] if '<' in from_header else from_header
            
            # Extract customer name if available
            customer_name = None
            if '<' in from_header:
                customer_name = from_header.split('<')[0].strip().strip('"')
            
            # Prepare special services as JSON string
            special_services = json.dumps(shipment_data.get('special_services', []))
            
            # Prepare full quote data as JSON string
            full_quote_data = json.dumps({
                'quote': quote_data,
                'shipment': shipment_data,
                'email_metadata': {
                    'subject': email_data['subject'],
                    'from': email_data['from'],
                    'date': email_data['date']
                }
            })
            
            cursor.execute('''
                INSERT INTO quotes (
                    quote_id, customer_email, customer_name, subject,
                    origin_city, origin_state, origin_zip,
                    destination_city, destination_state, destination_zip,
                    weight_lbs, pieces, commodity, special_services,
                    total_cost, transit_days, quote_data, pdf_path, email_body
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                quote_data['quote_id'],
                customer_email,
                customer_name,
                email_data['subject'],
                shipment_data.get('origin', {}).get('city', ''),
                shipment_data.get('origin', {}).get('state', ''),
                shipment_data.get('origin', {}).get('zip', ''),
                shipment_data.get('destination', {}).get('city', ''),
                shipment_data.get('destination', {}).get('state', ''),
                shipment_data.get('destination', {}).get('zip', ''),
                shipment_data.get('cargo', {}).get('weight_lbs', 0),
                shipment_data.get('cargo', {}).get('pieces', 0),
                shipment_data.get('cargo', {}).get('commodity', ''),
                special_services,
                quote_data.get('total_cost', 0),
                quote_data.get('transit_days', 0),
                full_quote_data,
                pdf_path,
                email_data.get('body', '')
            ))
            
            conn.commit()
            conn.close()
            logger.info(f"Quote {quote_data['quote_id']} saved to database")
            return True
            
        except Exception as e:
            logger.error(f"Error saving quote to database: {e}")
            return False
    
    def get_quote(self, quote_id):
        """Retrieve a quote by ID"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM quotes WHERE quote_id = ?', (quote_id,))
            row = cursor.fetchone()
            
            if not row:
                return None
            
            # Convert row to dictionary
            columns = [description[0] for description in cursor.description]
            quote = dict(zip(columns, row))
            
            # Parse JSON fields
            if quote.get('special_services'):
                quote['special_services'] = json.loads(quote['special_services'])
            if quote.get('quote_data'):
                quote['quote_data'] = json.loads(quote['quote_data'])
            
            conn.close()
            return quote
            
        except Exception as e:
            logger.error(f"Error retrieving quote {quote_id}: {e}")
            return None
    
    def get_quotes_by_email(self, customer_email):
        """Get all quotes for a customer email"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT quote_id, customer_name, subject, total_cost, created_at, status 
                FROM quotes 
                WHERE customer_email = ? 
                ORDER BY created_at DESC
            ''', (customer_email,))
            
            quotes = cursor.fetchall()
            conn.close()
            return quotes
            
        except Exception as e:
            logger.error(f"Error retrieving quotes for {customer_email}: {e}")
            return []
    
    def get_recent_quotes(self, limit=10):
        """Get recent quotes"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT quote_id, customer_email, customer_name, subject, 
                       total_cost, created_at, status 
                FROM quotes 
                ORDER BY created_at DESC 
                LIMIT ?
            ''', (limit,))
            
            quotes = cursor.fetchall()
            conn.close()
            return quotes
            
        except Exception as e:
            logger.error(f"Error retrieving recent quotes: {e}")
            return []
    
    def update_quote_status(self, quote_id, status):
        """Update quote status (sent, viewed, converted, expired)"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE quotes SET status = ? WHERE quote_id = ?
            ''', (status, quote_id))
            
            conn.commit()
            conn.close()
            logger.info(f"Updated quote {quote_id} status to {status}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating quote status: {e}")
            return False
    
    def get_statistics(self):
        """Get database statistics"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            stats = {}
            
            # Total quotes
            cursor.execute('SELECT COUNT(*) FROM quotes')
            stats['total_quotes'] = cursor.fetchone()[0]
            
            # Quotes by status
            cursor.execute('SELECT status, COUNT(*) FROM quotes GROUP BY status')
            stats['quotes_by_status'] = dict(cursor.fetchall())
            
            # Recent quote activity (last 7 days)
            cursor.execute('''
                SELECT DATE(created_at), COUNT(*) 
                FROM quotes 
                WHERE created_at >= date('now', '-7 days') 
                GROUP BY DATE(created_at)
            ''')
            stats['recent_activity'] = dict(cursor.fetchall())
            
            # Top customers
            cursor.execute('''
                SELECT customer_email, COUNT(*) as quote_count 
                FROM quotes 
                GROUP BY customer_email 
                ORDER BY quote_count DESC 
                LIMIT 5
            ''')
            stats['top_customers'] = cursor.fetchall()
            
            conn.close()
            return stats
            
        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
            return {}
    
    # Add this to see full statistics
    def display_statistics(self):
        """Display statistics in a readable format"""
        stats = self.get_statistics()
        print("\n" + "="*50)
        print("QUOTE DATABASE STATISTICS")
        print("="*50)
        print(f"Total Quotes: {stats.get('total_quotes', 0)}")
        print(f"Quotes by Status: {json.dumps(stats.get('quotes_by_status', {}), indent=2)}")
        print(f"Recent Activity (7 days): {stats.get('recent_activity', {})}")
        print("Top Customers:")
        for email, count in stats.get('top_customers', []):
            print(f"  - {email}: {count} quotes")

# Test function
def test_database():
    
    """Test the database functionality"""
    print("🧪 Testing Quote Database...")
    
    try:
        db = QuoteDatabase()
        db.display_statistics()
        
        
        # Test statistics
        stats = db.get_statistics()
        print(f"✅ Database initialized. Total quotes: {stats.get('total_quotes', 0)}")
        
        # Test with sample data
        sample_quote = {
            'quote_id': 'TEST-12345',
            'total_cost': 1250.00,
            'transit_days': 3
        }
        
        sample_shipment = {
            'origin': {'city': 'Test City', 'state': 'TS', 'zip': '12345'},
            'destination': {'city': 'Test Dest', 'state': 'TD', 'zip': '67890'},
            'cargo': {'weight_lbs': 500, 'pieces': 2, 'commodity': 'test'},
            'special_services': ['liftgate']
        }
        
        sample_email = {
            'from': 'Test User <test@example.com>',
            'subject': 'Test Quote',
            'body': 'Test email body',
            'date': '2024-01-01'
        }
        
        success = db.save_quote(sample_quote, sample_shipment, sample_email, 'test.pdf')
        if success:
            print("✅ Sample quote saved successfully")
        else:
            print("❌ Failed to save sample quote")
            
        return True
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        return False
    

# Add this to see full statistics

if __name__ == "__main__":
    test_database()
    