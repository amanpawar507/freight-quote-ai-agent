import base64
import pickle
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import logging

logger = logging.getLogger(__name__)

class GmailProcessor:
    def __init__(self, credentials_file='credentials.json', 
                 scopes=['https://www.googleapis.com/auth/gmail.modify']):
        self.credentials_file = credentials_file
        self.scopes = scopes
        self.service = self.authenticate_gmail()
    
    def authenticate_gmail(self):
        creds = None
        if os.path.exists('token.pickle'):
            with open('token.pickle', 'rb') as token:
                creds = pickle.load(token)
        
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file, self.scopes)
                creds = flow.run_local_server(port=0)
            
            with open('token.pickle', 'wb') as token:
                pickle.dump(creds, token)
        
        return build('gmail', 'v1', credentials=creds)
    
    # Checks unread emails
    def get_unread_emails(self, max_results=10):
        """Get unread emails with pagination"""
        try:
            result = self.service.users().messages().list(
                userId='me', 
                q='is:unread',
                maxResults=max_results
            ).execute()
            
            messages = result.get('messages', [])
            logger.info(f"Found {len(messages)} unread emails (limited to {max_results})")
            return messages
            
        except Exception as e:
            logger.error(f"Error fetching emails: {e}")
            return []
    
    # Recent emails based on timestamp
    def get_recent_emails(self, max_results=10):
        """Get recent emails regardless of read status"""
        try:
            result = self.service.users().messages().list(
                userId='me', 
                q='',
                maxResults=max_results
            ).execute()
            
            messages = result.get('messages', [])
            logger.info(f"Found {len(messages)} recent emails")
            return messages
            
        except Exception as e:
            logger.error(f"Error fetching recent emails: {e}")
            return []
    
    def get_email_content(self, message_id):
        """Extract full email content including headers and body"""
        try:
            message = self.service.users().messages().get(
                userId='me', 
                id=message_id, 
                format='full'
            ).execute()
            
            payload = message['payload']
            headers = payload.get('headers', [])
            
            email_data = {
                'id': message_id,
                'threadId': message['threadId'],
                'subject': '',
                'from': '',
                'body': '',
                'date': '',
                'internalDate': message.get('internalDate', '')
            }
            
            # Extract headers
            for header in headers:
                if header['name'] == 'Subject':
                    email_data['subject'] = header['value']
                elif header['name'] == 'From':
                    email_data['from'] = header['value']
                elif header['name'] == 'Date':
                    email_data['date'] = header['value']
            
            # Extract body
            email_data['body'] = self._extract_body(payload)
            
            return email_data
            
        except Exception as e:
            logger.error(f"Error reading email {message_id}: {e}")
            return None
    
    def _extract_body(self, payload):
        """Recursively extract email body from payload"""
        body = ""
        
        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    if 'data' in part['body']:
                        data = part['body']['data']
                        body = base64.urlsafe_b64decode(data).decode('utf-8')
                        break
                elif part['mimeType'] == 'multipart/alternative':
                    # Recursively check parts
                    body = self._extract_body(part)
                    if body:
                        break
        else:
            if payload['mimeType'] == 'text/plain' and 'data' in payload['body']:
                data = payload['body']['data']
                body = base64.urlsafe_b64decode(data).decode('utf-8')
        
        return body
    
    # marks as processed when quotation is sent
    def mark_as_processed(self, message_id):
        """Mark email as processed by removing unread label"""
        try:
            # Only remove UNREAD label
            self.service.users().messages().modify(
                userId='me',
                id=message_id,
                body={'removeLabelIds': ['UNREAD']}
            ).execute()
            
            logger.info(f"Marked email {message_id} as processed (removed UNREAD)")
            return True
            
        except Exception as e:
            logger.error(f"Error marking email as processed: {e}")
            return False
    
    def send_reply(self, recipient, subject, body):
        """Send a reply email without attachment"""
        try:
            message = MIMEText(body)
            message['to'] = recipient
            message['subject'] = subject
            message['from'] = 'me'

            raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
            self.service.users().messages().send(
                userId='me',
                body={'raw': raw_message}
            ).execute()
            
            logger.info(f"Sent reply to {recipient}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending reply: {e}")
            return False
    
    def send_reply_with_attachment(self, recipient, subject, body, attachment_path, quote_id):
        """Send a reply email with PDF attachment using Gmail API"""
        try:
            message = MIMEMultipart()
            message['to'] = recipient
            message['subject'] = subject
            message['from'] = 'me'

            # Add body
            message.attach(MIMEText(body))

            # Add attachment
            with open(attachment_path, 'rb') as file:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(file.read())
            
            encoders.encode_base64(part)
            part.add_header(
                'Content-DISposition',
                f'attachment; filename= "{quote_id}.pdf"'
            )
            message.attach(part)

            # Encode and send
            raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
            self.service.users().messages().send(
                userId='me',
                body={'raw': raw_message}
            ).execute()
            
            logger.info(f"Sent reply with attachment to {recipient}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending reply with attachment: {e}")
            return False

    def test_connection(self):
        """Simple test to verify Gmail connection works"""
        try:
            unread_emails = self.get_unread_emails()
            logger.info(f"Gmail connection successful. Found {len(unread_emails)} unread emails.")
            return True
        except Exception as e:
            logger.error(f"Gmail connection failed: {e}")
            return False

if __name__ == "__main__":
    # Test the Gmail integration
    gmail = GmailProcessor()
    gmail.test_connection()