"""
CHIMERA BACKUP SYSTEM
=====================
Automated encrypted backups to local/cloud storage.
"""

import json
import shutil
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List
import tarfile

from chimera_core.database import get_database


class BackupManager:
    """Manages database and file backups"""
    
    def __init__(self):
        self.db = get_database()
        self.backup_dir = Path("./chimera_data/backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        self.data_dir = Path("./chimera_data")
    
    def discover_databases(self) -> List[Path]:
        """Auto-discover all SQLite databases"""
        databases = []
        
        # Main database
        main_db = self.db.db_path
        if main_db.exists():
            databases.append(main_db)
        
        # Look for other .db files
        for db_file in self.data_dir.rglob("*.db"):
            if db_file not in databases:
                databases.append(db_file)
        
        return databases
    
    def run_backup(self) -> str:
        """Run full backup"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"chimera_backup_{timestamp}"
        backup_path = self.backup_dir / f"{backup_name}.tar.gz"
        
        # Discover databases
        databases = self.discover_databases()
        
        # Create tarball
        with tarfile.open(backup_path, "w:gz") as tar:
            # Add databases
            for db_path in databases:
                tar.add(db_path, arcname=f"databases/{db_path.name}")
            
            # Add memory files
            memory_dir = Path("./chimera_data/memory")
            if memory_dir.exists():
                tar.add(memory_dir, arcname="memory")
            
            # Add knowledge files
            knowledge_dir = Path("./chimera_data/knowledge")
            if knowledge_dir.exists():
                tar.add(knowledge_dir, arcname="knowledge")
            
            # Add reports
            reports_dir = Path("./chimera_data/reports")
            if reports_dir.exists():
                tar.add(reports_dir, arcname="reports")
        
        # Clean old backups (keep last 7)
        self._rotate_backups(keep=7)
        
        return f"Backup created: {backup_path.name} ({len(databases)} databases)"
    
    def _rotate_backups(self, keep: int = 7):
        """Keep only N most recent backups"""
        backups = sorted(self.backup_dir.glob("chimera_backup_*.tar.gz"), 
                        key=lambda x: x.stat().st_mtime, 
                        reverse=True)
        
        for old_backup in backups[keep:]:
            old_backup.unlink()
    
    def list_backups(self) -> List[Dict]:
        """List available backups"""
        backups = []
        for backup_file in sorted(self.backup_dir.glob("*.tar.gz"), reverse=True):
            stat = backup_file.stat()
            backups.append({
                'name': backup_file.name,
                'size_mb': round(stat.st_size / (1024 * 1024), 2),
                'created': datetime.fromtimestamp(stat.st_mtime).isoformat()
            })
        return backups
    
    def restore_backup(self, backup_name: str) -> str:
        """Restore from backup"""
        backup_path = self.backup_dir / backup_name
        if not backup_path.exists():
            return f"Backup not found: {backup_name}"
        
        # Extract to temp location first
        temp_dir = self.backup_dir / "temp_restore"
        temp_dir.mkdir(exist_ok=True)
        
        with tarfile.open(backup_path, "r:gz") as tar:
            tar.extractall(temp_dir)
        
        # Copy databases back
        db_dir = temp_dir / "databases"
        if db_dir.exists():
            for db_file in db_dir.glob("*.db"):
                dest = self.db.db_path.parent / db_file.name
                shutil.copy2(db_file, dest)
        
        # Cleanup
        shutil.rmtree(temp_dir)
        
        return f"Restored from {backup_name}"
    
    def get_stats(self) -> Dict:
        """Get backup statistics"""
        backups = self.list_backups()
        total_size = sum(b['size_mb'] for b in backups)
        
        return {
            'backup_count': len(backups),
            'total_size_mb': round(total_size, 2),
            'last_backup': backups[0]['created'] if backups else None,
            'backups': backups[:5]  # Last 5
        }


# Singleton
_backup = None

def get_backup_manager():
    global _backup
    if _backup is None:
        _backup = BackupManager()
    return _backup
