import os
import argparse
import sqlite3
import email
import datetime
import email.utils
import html2text
from email import policy
from email.parser import BytesParser


__author__ = 'Hyeonji Park'
__email__ = 'agria200@korea.ac.kr'
__version__ = '1.0.0'


def create_database(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT,
            recipient TEXT,
            cc TEXT,
            subject TEXT,
            date TEXT,
            message_id TEXT,
            body TEXT,
            attachments_names TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email_id INTEGER,
            filename TEXT,
            content BLOB,
            FOREIGN KEY (email_id) REFERENCES emails (id)
        )
    ''')
    conn.commit()
    conn.close()

def parse_eml(file_path):
    with open(file_path, 'rb') as f:
        msg = BytesParser(policy=policy.default).parse(f)
    
    sender = msg['From']
    recipient = msg['To']
    cc = msg['Cc']
    subject = msg['Subject']
    date_tuple = email.utils.parsedate_tz(msg['Date'])
    
    if date_tuple:
        timestamp = email.utils.mktime_tz(date_tuple)
        dt = datetime.datetime.fromtimestamp(timestamp, datetime.timezone(datetime.timedelta(hours=9)))
        date_iso = dt.isoformat()
    else:
        date_iso = ""
    
    message_id = msg['Message-ID']
    body = msg.get_body(preferencelist=('plain', 'html'))
    
    if body:
        if body.get_content_type() == 'text/html':
            body_text = html2text.html2text(body.get_content())
        else:
            body_text = body.get_content()
    else:
        body_text = ""
    
    attachments = []
    attachment_names = []
    for part in msg.iter_attachments():
        filename = part.get_filename()
        content = part.get_payload(decode=True)
        if filename and content:
            attachment_names.append(filename)
            attachments.append((filename, content))  # Store filename and bytes content
    
    attachment_names_str = ", ".join(attachment_names) if attachment_names else ""
    
    return {
        "sender": sender,
        "recipient": recipient,
        "cc": cc,
        "subject": subject,
        "date": date_iso,
        "message_id": message_id,
        "body": body_text,
        "attachments_names": attachment_names_str,
        "attachments": attachments
    }

def save_to_db(db_path, email_data):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO emails (sender, recipient, cc, subject, date, message_id, body, attachments_names)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (email_data['sender'], email_data['recipient'], email_data['cc'], email_data['subject'], email_data['date'], email_data['message_id'], email_data['body'],  email_data['attachments_names']))
        email_id = cursor.lastrowid
        
        for filename, content in email_data['attachments']:
            cursor.execute('''
                INSERT INTO attachments (email_id, filename, content)
                VALUES (?, ?, ?)
            ''', (email_id, filename, content))
        
        conn.commit()
    except sqlite3.IntegrityError:
        print(f"Duplicate entry: {email_data['message_id']}")
    finally:
        conn.close()

def process_eml_files(folder_path, db_path):
    create_database(db_path)
    
    for root, _, files in os.walk(folder_path):
        for file_name in files:
            if file_name.endswith(('.eml', '.em')):  # .em 확장자도 포함
                file_path = os.path.join(root, file_name)
                email_data = parse_eml(file_path)
                save_to_db(db_path, email_data)
                print(f"Processed: {file_path}")

def main():
    ap = argparse.ArgumentParser(description="Parse EML format and save as DB")
    ap.add_argument("--src", required=True, help="EML folder path")
    ap.add_argument("--db", required=True, help="DB path to save parsed EML")
    
    process_eml_files(ap.src, ap.db)



if __name__ == "__main__":
    try:
        print("\n")
        print("[*] Parsing EML Started")
        data = main()
    except Exception as e:
        import traceback
        print(traceback.format_exc())
    finally:
        print("\n")
        print("[*] Parsing EML Completed")