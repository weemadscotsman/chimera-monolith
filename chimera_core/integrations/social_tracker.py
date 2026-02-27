"""
CHIMERA SOCIAL TRACKER
======================
Track YouTube, X/Twitter, Instagram stats daily.
"""

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import urllib.request
import urllib.error

from chimera_core.database import get_database


class SocialTracker:
    """Track social media statistics"""
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.db = get_database()
    
    def init_db(self):
        """Initialize social stats table"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS social_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT,
                    date DATE,
                    metric TEXT,
                    value INTEGER,
                    metadata TEXT
                )
            ''')
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_social_platform_date 
                ON social_stats(platform, date)
            ''')
            conn.commit()
    
    def fetch_youtube_stats(self, channel_id: str = None) -> Dict:
        """Fetch YouTube channel statistics"""
        api_key = self.config.get('youtube_api_key')
        channel_id = channel_id or self.config.get('youtube_channel_id')
        
        if not api_key or not channel_id:
            return {"error": "YouTube API key or channel ID not configured"}
        
        try:
            url = f"https://www.googleapis.com/youtube/v3/channels"
            params = f"?part=statistics&id={channel_id}&key={api_key}"
            
            req = urllib.request.Request(url + params)
            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode())
            
            if 'items' in data and data['items']:
                stats = data['items'][0]['statistics']
                today = datetime.now().strftime('%Y-%m-%d')
                
                # Store metrics
                with sqlite3.connect(str(self.db.db_path)) as conn:
                    for metric, value in stats.items():
                        conn.execute('''
                            INSERT INTO social_stats (platform, date, metric, value)
                            VALUES (?, ?, ?, ?)
                        ''', ('youtube', today, metric, int(value)))
                    conn.commit()
                
                return {
                    "success": True,
                    "subscribers": stats.get('subscriberCount', 0),
                    "views": stats.get('viewCount', 0),
                    "videos": stats.get('videoCount', 0)
                }
            
            return {"error": "Channel not found"}
            
        except Exception as e:
            return {"error": str(e)}
    
    def fetch_x_stats(self, username: str = None) -> Dict:
        """Fetch X/Twitter statistics"""
        bearer_token = self.config.get('x_bearer_token')
        username = username or self.config.get('x_username')
        
        if not bearer_token or not username:
            return {"error": "X API token or username not configured"}
        
        try:
            # Get user by username
            url = f"https://api.twitter.com/2/users/by/username/{username}"
            headers = {'Authorization': f'Bearer {bearer_token}'}
            
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as response:
                user_data = json.loads(response.read().decode())
            
            if 'data' not in user_data:
                return {"error": "User not found"}
            
            user_id = user_data['data']['id']
            
            # Get stats
            stats_url = f"https://api.twitter.com/2/users/{user_id}?user.fields=public_metrics"
            req = urllib.request.Request(stats_url, headers=headers)
            
            with urllib.request.urlopen(req, timeout=10) as response:
                stats_data = json.loads(response.read().decode())
            
            if 'data' in stats_data:
                metrics = stats_data['data']['public_metrics']
                today = datetime.now().strftime('%Y-%m-%d')
                
                with sqlite3.connect(str(self.db.db_path)) as conn:
                    for metric, value in metrics.items():
                        conn.execute('''
                            INSERT INTO social_stats (platform, date, metric, value)
                            VALUES (?, ?, ?, ?)
                        ''', ('x', today, metric, value))
                    conn.commit()
                
                return {
                    "success": True,
                    "followers": metrics.get('followers_count', 0),
                    "following": metrics.get('following_count', 0),
                    "tweets": metrics.get('tweet_count', 0)
                }
            
            return {"error": "Failed to fetch stats"}
            
        except Exception as e:
            return {"error": str(e)}
    
    def get_trends(self, platform: str, metric: str, days: int = 30) -> List:
        """Get trend data for a platform/metric"""
        since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute('''
                SELECT date, value FROM social_stats
                WHERE platform = ? AND metric = ? AND date >= ?
                ORDER BY date
            ''', (platform, metric, since))
            
            return [(row['date'], row['value']) for row in cur.fetchall()]
    
    def get_latest_stats(self, platform: str) -> Dict:
        """Get most recent stats for a platform"""
        today = datetime.now().strftime('%Y-%m-%d')
        
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute('''
                SELECT metric, value FROM social_stats
                WHERE platform = ? AND date = ?
            ''', (platform, today))
            
            return {row['metric']: row['value'] for row in cur.fetchall()}
    
    def get_all_stats(self) -> Dict:
        """Get all platform stats"""
        return {
            'youtube': self.get_latest_stats('youtube'),
            'x': self.get_latest_stats('x'),
            'instagram': self.get_latest_stats('instagram')
        }


# Singleton
_social_tracker = None

def get_social_tracker(config: Dict = None):
    global _social_tracker
    if _social_tracker is None:
        _social_tracker = SocialTracker(config)
        _social_tracker.init_db()
    return _social_tracker
