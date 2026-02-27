"""
CHIMERA VIDEO PIPELINE
======================
Research → Asana tasks for video production workflow.
"""

import json
import urllib.request
from typing import Dict, List, Optional
from datetime import datetime, timedelta

from chimera_core.database import get_database


class VideoPipeline:
    """Video idea pipeline with Asana integration"""
    
    def __init__(self, asana_token: str = None, project_id: str = None):
        self.asana_token = asana_token
        self.project_id = project_id
        self.db = get_database()
        
        self.headers = {
            'Authorization': f'Bearer {asana_token}' if asana_token else '',
            'Content-Type': 'application/json'
        }
    
    def create_video_idea(self, title: str, description: str, 
                         research: str = None, tags: List[str] = None) -> Dict:
        """Create a video idea in the database and optionally Asana"""
        
        idea_id = f"video_{int(datetime.now().timestamp())}"
        
        # Save to database
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS video_ideas (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    description TEXT,
                    research TEXT,
                    status TEXT DEFAULT 'idea',
                    asana_gid TEXT,
                    tags TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''', ())
            
            conn.execute('''
                INSERT INTO video_ideas (id, title, description, research, tags)
                VALUES (?, ?, ?, ?, ?)
            ''', (idea_id, title, description, research, json.dumps(tags or [])))
            conn.commit()
        
        # Create in Asana if configured
        asana_gid = None
        if self.asana_token and self.project_id:
            asana_gid = self._create_asana_task({
                'title': title,
                'description': description,
                'research': research,
                'tags': tags or ['video-idea']
            })
            
            if asana_gid:
                with sqlite3.connect(str(self.db.db_path)) as conn:
                    conn.execute('''
                        UPDATE video_ideas SET asana_gid = ? WHERE id = ?
                    ''', (asana_gid, idea_id))
                    conn.commit()
        
        return {
            "success": True,
            "idea_id": idea_id,
            "asana_gid": asana_gid
        }
    
    def _create_asana_task(self, task_data: Dict) -> Optional[str]:
        """Create task in Asana"""
        try:
            url = 'https://app.asana.com/api/1.0/tasks'
            
            notes = task_data.get('description', '')
            if task_data.get('research'):
                notes += f"\n\n---\nRESEARCH:\n{task_data['research'][:1000]}"
            
            payload = json.dumps({
                'data': {
                    'name': f"[VIDEO IDEA] {task_data['title']}",
                    'notes': notes,
                    'projects': [self.project_id],
                    'tags': task_data.get('tags', ['video-idea'])
                }
            }).encode()
            
            req = urllib.request.Request(
                url, 
                data=payload,
                headers=self.headers,
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode())
                return data.get('data', {}).get('gid')
                
        except Exception as e:
            print(f"[VIDEO PIPELINE] Asana error: {e}")
            return None
    
    def get_ideas(self, status: str = None, limit: int = 20) -> List[Dict]:
        """Get video ideas"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            
            if status:
                cur = conn.execute('''
                    SELECT * FROM video_ideas WHERE status = ?
                    ORDER BY created_at DESC LIMIT ?
                ''', (status, limit))
            else:
                cur = conn.execute('''
                    SELECT * FROM video_ideas
                    ORDER BY created_at DESC LIMIT ?
                ''', (limit,))
            
            ideas = []
            for row in cur.fetchall():
                idea = dict(row)
                idea['tags'] = json.loads(idea.get('tags', '[]'))
                ideas.append(idea)
            
            return ideas
    
    def update_status(self, idea_id: str, status: str):
        """Update video idea status"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.execute('''
                UPDATE video_ideas SET status = ? WHERE id = ?
            ''', (status, idea_id))
            conn.commit()


import sqlite3

# Singleton
_video_pipeline = None

def get_video_pipeline(asana_token: str = None, project_id: str = None):
    global _video_pipeline
    if _video_pipeline is None:
        _video_pipeline = VideoPipeline(asana_token, project_id)
    return _video_pipeline
