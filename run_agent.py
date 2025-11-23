#!/usr/bin/env python3
"""
Startup script for the Automated Email-to-Quote Agent
"""

import subprocess
import sys
import time
import requests
import logging
from threading import Thread

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def start_quote_api():
    """Start the FastAPI quote service in a separate process"""
    try:
        process = subprocess.Popen([
            sys.executable, "quoting_api.py"
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        logger.info("✓ Quote API process started")
        return process
    except Exception as e:
        logger.error(f"✗ Failed to start Quote API: {e}")
        return None

def wait_for_api(max_retries=15, delay=2):
    """Wait for the API to be ready"""
    logger.info("Waiting for Quote API to be ready...")
    
    for i in range(max_retries):
        try:
            response = requests.get("http://localhost:8000/health", timeout=5)
            if response.status_code == 200:
                logger.info("✓ Quote API is ready and healthy")
                return True
        except requests.exceptions.RequestException:
            if i < max_retries - 1:
                logger.info(f"  API not ready yet... ({i + 1}/{max_retries})")
                time.sleep(delay)
            else:
                logger.error("✗ Quote API failed to start within expected time")
                return False
    
    return False

def main():
    print("\n" + "="*60)
    print("🚀 Starting Automated Email-to-Quote System")
    print("="*60)
    
    # Start the quote API
    api_process = start_quote_api()
    if not api_process:
        sys.exit(1)
    
    # Wait for API to be ready
    if wait_for_api():
        # Import and start the main agent
        try:
            from main import EmailToQuoteAgent
            agent = EmailToQuoteAgent()
            
            print("\n" + "-"*60)
            print("✓ Starting main agent...")
            print("System is now running. Press Ctrl+C to stop.")
            print("-"*60 + "\n")
            
            agent.run_continuously(poll_interval=30)  # Check every 30 seconds
            
        except KeyboardInterrupt:
            print("\n🛑 System stopped by user")
        except Exception as e:
            logger.error(f"Failed to start main agent: {e}")
        finally:
            # Cleanup
            if api_process:
                api_process.terminate()
                logger.info("Quote API process terminated")
    else:
        logger.error("Failed to start system. Exiting.")
        if api_process:
            api_process.terminate()
        sys.exit(1)

if __name__ == "__main__":
    main()