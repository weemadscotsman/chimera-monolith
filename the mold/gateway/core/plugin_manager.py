"""
Plugin Manager - Dynamic Plugin System
Supports: Local plugins, URL-loaded plugins, hot-reload
"""
import os
import sys
import json
import importlib
import importlib.util
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime
import asyncio

@dataclass
class Plugin:
    id: str
    name: str
    version: str
    description: str
    author: str
    enabled: bool
    path: Optional[str]
    module: Any = None
    actions: Dict[str, Any] = None
    hooks: List[str] = None

class PluginManager:
    """Manages dynamic plugins"""
    
    def __init__(self, plugin_dir: str = "./plugins"):
        self.plugin_dir = Path(plugin_dir)
        self.plugin_dir.mkdir(exist_ok=True)
        self.plugins: Dict[str, Plugin] = {}
        self.hooks: Dict[str, List] = {}
        self._lock = asyncio.Lock()
    
    async def discover_plugins(self):
        """Discover and load all plugins"""
        # Add plugin dir to path
        if str(self.plugin_dir) not in sys.path:
            sys.path.insert(0, str(self.plugin_dir))
        
        # Scan for plugins
        for item in self.plugin_dir.iterdir():
            if item.is_dir() and (item / 'plugin.json').exists():
                await self._load_plugin_from_dir(item)
            elif item.suffix == '.py' and not item.name.startswith('_'):
                await self._load_plugin_from_file(item)
    
    async def _load_plugin_from_dir(self, plugin_dir: Path) -> Optional[Plugin]:
        """Load plugin from directory"""
        try:
            # Read manifest
            with open(plugin_dir / 'plugin.json', 'r') as f:
                manifest = json.load(f)
            
            plugin_id = manifest.get('id', plugin_dir.name)
            
            # Load module
            module_path = plugin_dir / manifest.get('entry', '__init__.py')
            if module_path.exists():
                spec = importlib.util.spec_from_file_location(
                    f"plugin_{plugin_id}", module_path
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                plugin = Plugin(
                    id=plugin_id,
                    name=manifest.get('name', plugin_id),
                    version=manifest.get('version', '0.1.0'),
                    description=manifest.get('description', ''),
                    author=manifest.get('author', 'Unknown'),
                    enabled=manifest.get('enabled', True),
                    path=str(plugin_dir),
                    module=module,
                    actions=getattr(module, 'ACTIONS', {}),
                    hooks=manifest.get('hooks', [])
                )
                
                async with self._lock:
                    self.plugins[plugin_id] = plugin
                
                # Register hooks
                for hook in plugin.hooks:
                    if hook not in self.hooks:
                        self.hooks[hook] = []
                    self.hooks[hook].append(plugin)
                
                return plugin
                
        except Exception as e:
            print(f"Error loading plugin from {plugin_dir}: {e}")
        
        return None
    
    async def _load_plugin_from_file(self, plugin_file: Path) -> Optional[Plugin]:
        """Load plugin from single file"""
        try:
            plugin_id = plugin_file.stem
            
            spec = importlib.util.spec_from_file_location(
                f"plugin_{plugin_id}", plugin_file
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # Get metadata from module
            plugin = Plugin(
                id=plugin_id,
                name=getattr(module, 'NAME', plugin_id),
                version=getattr(module, 'VERSION', '0.1.0'),
                description=getattr(module, 'DESCRIPTION', ''),
                author=getattr(module, 'AUTHOR', 'Unknown'),
                enabled=True,
                path=str(plugin_file),
                module=module,
                actions=getattr(module, 'ACTIONS', {}),
                hooks=getattr(module, 'HOOKS', [])
            )
            
            async with self._lock:
                self.plugins[plugin_id] = plugin
            
            return plugin
            
        except Exception as e:
            print(f"Error loading plugin from {plugin_file}: {e}")
        
        return None
    
    async def install(self, source: str, plugin_type: str = 'local') -> Dict:
        """Install a new plugin"""
        try:
            if plugin_type == 'local':
                # Copy from path
                src_path = Path(source)
                if not src_path.exists():
                    return {'success': False, 'error': f'Source not found: {source}'}
                
                dst_path = self.plugin_dir / src_path.name
                
                import shutil
                if src_path.is_dir():
                    shutil.copytree(src_path, dst_path, dirs_exist_ok=True)
                else:
                    shutil.copy2(src_path, dst_path)
                
                # Load the plugin
                if dst_path.is_dir():
                    plugin = await self._load_plugin_from_dir(dst_path)
                else:
                    plugin = await self._load_plugin_from_file(dst_path)
                
                if plugin:
                    return {'success': True, 'plugin_id': plugin.id}
                else:
                    return {'success': False, 'error': 'Failed to load plugin'}
            
            elif plugin_type == 'url':
                # Download from URL
                import httpx
                async with httpx.AsyncClient() as client:
                    response = await client.get(source)
                    response.raise_for_status()
                
                # Save to file
                filename = source.split('/')[-1]
                plugin_path = self.plugin_dir / filename
                with open(plugin_path, 'wb') as f:
                    f.write(response.content)
                
                # Load
                plugin = await self._load_plugin_from_file(plugin_path)
                
                if plugin:
                    return {'success': True, 'plugin_id': plugin.id}
                else:
                    return {'success': False, 'error': 'Failed to load plugin'}
            
            else:
                return {'success': False, 'error': f'Unknown plugin type: {plugin_type}'}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    async def uninstall(self, plugin_id: str):
        """Uninstall a plugin"""
        async with self._lock:
            if plugin_id in self.plugins:
                plugin = self.plugins[plugin_id]
                
                # Remove from hooks
                for hook_plugins in self.hooks.values():
                    if plugin in hook_plugins:
                        hook_plugins.remove(plugin)
                
                # Remove files
                if plugin.path:
                    import shutil
                    path = Path(plugin.path)
                    if path.exists():
                        if path.is_dir():
                            shutil.rmtree(path)
                        else:
                            path.unlink()
                
                del self.plugins[plugin_id]
    
    async def execute(self, plugin_id: str, action: str, params: Dict) -> Dict:
        """Execute a plugin action"""
        if plugin_id not in self.plugins:
            return {'success': False, 'error': 'Plugin not found'}
        
        plugin = self.plugins[plugin_id]
        
        if not plugin.enabled:
            return {'success': False, 'error': 'Plugin is disabled'}
        
        if not plugin.actions or action not in plugin.actions:
            return {'success': False, 'error': f'Action {action} not found'}
        
        try:
            action_func = plugin.actions[action]
            if asyncio.iscoroutinefunction(action_func):
                result = await action_func(**params)
            else:
                result = action_func(**params)
            
            return {'success': True, 'result': result}
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    async def list_plugins(self) -> List[Dict]:
        """List all plugins"""
        return [
            {
                'id': p.id,
                'name': p.name,
                'version': p.version,
                'description': p.description,
                'author': p.author,
                'enabled': p.enabled,
                'actions': list(p.actions.keys()) if p.actions else []
            }
            for p in self.plugins.values()
        ]
    
    async def enable_plugin(self, plugin_id: str, enabled: bool = True):
        """Enable/disable a plugin"""
        if plugin_id in self.plugins:
            self.plugins[plugin_id].enabled = enabled
    
    async def unload_all(self):
        """Unload all plugins"""
        async with self._lock:
            self.plugins.clear()
            self.hooks.clear()
    
    async def trigger_hook(self, hook_name: str, context: Dict) -> List[Dict]:
        """Trigger a hook across all registered plugins"""
        results = []
        
        if hook_name in self.hooks:
            for plugin in self.hooks[hook_name]:
                if plugin.enabled and hasattr(plugin.module, 'on_hook'):
                    try:
                        result = plugin.module.on_hook(hook_name, context)
                        if asyncio.iscoroutine(result):
                            result = await result
                        results.append({
                            'plugin': plugin.id,
                            'result': result
                        })
                    except Exception as e:
                        results.append({
                            'plugin': plugin.id,
                            'error': str(e)
                        })
        
        return results
