"""
CHIMERA EMAIL NOTIFIER
======================
Send daily briefings and alerts via email.
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict
from datetime import datetime


class EmailNotifier:
    """Send email notifications"""
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.smtp_server = self.config.get('smtp_server', 'smtp.gmail.com')
        self.smtp_port = self.config.get('smtp_port', 587)
        self.sender_email = self.config.get('sender_email')
        self.sender_password = self.config.get('sender_password')
        self.recipient = self.config.get('recipient')
    
    def send_daily_briefing(self, briefing: Dict) -> bool:
        """Send daily briefing email"""
        if not all([self.sender_email, self.sender_password, self.recipient]):
            print("[EMAIL] Not configured, skipping")
            return False
        
        try:
            subject = f"Daily Briefing - {datetime.now().strftime('%Y-%m-%d')}"
            
            html = self._format_briefing_html(briefing)
            
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.sender_email
            msg["To"] = self.recipient
            
            msg.attach(MIMEText(html, "html"))
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, self.recipient, msg.as_string())
            
            print(f"[EMAIL] Daily briefing sent to {self.recipient}")
            return True
            
        except Exception as e:
            print(f"[EMAIL] Failed to send: {e}")
            return False
    
    def send_security_alert(self, report: Dict) -> bool:
        """Send security alert email"""
        if not all([self.sender_email, self.sender_password, self.recipient]):
            return False
        
        try:
            severity = report.get('severity', 'LOW')
            if severity not in ['HIGH', 'CRITICAL']:
                return True  # Don't spam for low severity
            
            subject = f"🚨 Security Alert - {severity} Severity"
            
            html = f"""
            <html>
            <body style="font-family: Arial, sans-serif;">
                <h1 style="color: {'#ff0000' if severity == 'CRITICAL' else '#ff6600'};">
                    Security Alert: {severity}
                </h1>
                <p>Security Council has detected issues requiring your attention.</p>
                
                <h2>Summary</h2>
                <ul>
                    <li>Code Issues: {len(report.get('code_review', []))}</li>
                    <li>Dependency Issues: {len(report.get('dependency_check', []))}</li>
                    <li>Open Ports: {len(report.get('network_scan', []))}</li>
                </ul>
                
                <p>Review the full report in the Chimera Control Center.</p>
            </body>
            </html>
            """
            
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.sender_email
            msg["To"] = self.recipient
            msg.attach(MIMEText(html, "html"))
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, self.recipient, msg.as_string())
            
            return True
            
        except Exception as e:
            print(f"[EMAIL] Alert failed: {e}")
            return False
    
    def _format_briefing_html(self, briefing: Dict) -> str:
        """Format briefing as HTML email"""
        
        # Action items list
        action_items_html = ""
        for item in briefing.get('action_items', []):
            action_items_html += f"<li>{item.get('title', 'Task')}</li>"
        
        # Calendar events
        calendar_html = ""
        for event in briefing.get('calendar', {}).get('events', []):
            calendar_html += f"<li><strong>{event.get('time', '??:??')}</strong> - {event.get('title', 'Event')}</li>"
        
        # Social stats
        social = briefing.get('social', {})
        youtube_stats = social.get('youtube', [])
        x_stats = social.get('x', [])
        
        youtube_count = youtube_stats[-1][1] if youtube_stats else 'N/A'
        x_count = x_stats[-1][1] if x_stats else 'N/A'
        
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h1 style="color: #333; border-bottom: 2px solid #007bff;">
                Daily Briefing - {briefing.get('date', datetime.now().strftime('%Y-%m-%d'))}
            </h1>
            
            <div style="background: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                <h2 style="margin-top: 0;">🌤️ Weather</h2>
                <p>{briefing.get('weather', {}).get('temp', '?')}°C, 
                   {briefing.get('weather', {}).get('condition', 'Unknown')}</p>
            </div>
            
            <h2>📅 Today's Schedule</h2>
            <ul>{calendar_html}</ul>
            
            <h2>⚡ Action Items</h2>
            <ul>{action_items_html}</ul>
            
            <h2>📊 Social Stats</h2>
            <p>YouTube Subscribers: <strong>{youtube_count}</strong></p>
            <p>X Followers: <strong>{x_count}</strong></p>
            
            <hr style="border: none; border-top: 1px solid #ddd; margin: 30px 0;">
            <p style="color: #666; font-size: 12px;">
                Sent by CHIMERA AI Assistant
            </p>
        </body>
        </html>
        """
        
        return html


# Singleton
_email_notifier = None

def get_email_notifier(config: Dict = None):
    global _email_notifier
    if _email_notifier is None:
        _email_notifier = EmailNotifier(config)
    return _email_notifier
