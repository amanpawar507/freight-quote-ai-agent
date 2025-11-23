#!/usr/bin/env python3
"""
Database query tool for viewing quotes and statistics
"""

from quote_database import QuoteDatabase
import sys

def print_quote_details(quote):
    """Print detailed quote information"""
    print(f"\n📦 Quote ID: {quote['quote_id']}")
    print(f"👤 Customer: {quote['customer_name'] or 'N/A'} ({quote['customer_email']})")
    print(f"📧 Subject: {quote['subject']}")
    print(f"📍 Route: {quote['origin_city']}, {quote['origin_state']} → {quote['destination_city']}, {quote['destination_state']}")
    print(f"⚖️  Shipment: {quote['weight_lbs']} lbs, {quote['pieces']} pieces")
    print(f"💰 Total Cost: ${quote['total_cost']:.2f}")
    print(f"🚚 Transit: {quote['transit_days']} days")
    print(f"📄 PDF: {quote['pdf_path']}")
    print(f"⏰ Created: {quote['created_at']}")
    print(f"📊 Status: {quote['status']}")

def main():
    db = QuoteDatabase()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "recent":
            # Show recent quotes
            limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
            quotes = db.get_recent_quotes(limit)
            
            print(f"\n📋 Last {len(quotes)} Quotes:")
            print("-" * 80)
            for quote in quotes:
                print(f"{quote[0]:15} | {quote[2] or 'N/A':20} | ${quote[4]:8.2f} | {quote[5]} | {quote[6]}")
        
        elif command == "customer":
            # Show quotes for customer
            email = sys.argv[2] if len(sys.argv) > 2 else None
            if not email:
                print("Please provide customer email")
                return
            
            quotes = db.get_quotes_by_email(email)
            print(f"\n📧 Quotes for {email}:")
            for quote in quotes:
                print(f"  {quote[0]} - {quote[2]} - ${quote[3]:.2f} - {quote[4]}")
        
        elif command == "quote":
            # Show specific quote details
            quote_id = sys.argv[2] if len(sys.argv) > 2 else None
            if not quote_id:
                print("Please provide quote ID")
                return
            
            quote = db.get_quote(quote_id)
            if quote:
                print_quote_details(quote)
            else:
                print(f"Quote {quote_id} not found")
        
        elif command == "stats":
            # Show statistics
            stats = db.get_statistics()
            print("\n📊 Database Statistics:")
            print(f"Total Quotes: {stats.get('total_quotes', 0)}")
            print("By Status:")
            for status, count in stats.get('quotes_by_status', {}).items():
                print(f"  {status}: {count}")
            
            print("\n📈 Recent Activity (7 days):")
            for date, count in stats.get('recent_activity', {}).items():
                print(f"  {date}: {count} quotes")
            
            print("\n🏆 Top Customers:")
            for email, count in stats.get('top_customers', []):
                print(f"  {email}: {count} quotes")
    
    else:
        # Show help
        print("""
Database Query Tool

Usage:
  python query_database.py recent [limit]    - Show recent quotes (default: 10)
  python query_database.py customer <email>  - Show quotes for customer
  python query_database.py quote <quote_id>  - Show quote details
  python query_database.py stats             - Show database statistics

Examples:
  python query_database.py recent 5
  python query_database.py customer john@example.com
  python query_database.py quote QT-20251119-ABC123
  python query_database.py stats
        """)

if __name__ == "__main__":
    main()