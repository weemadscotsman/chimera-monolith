"""
Extreme System Control - Mouse, Keyboard, Screen
Provides full automation capabilities with comprehensive safety
"""
import os
import sys
import time
import asyncio
import base64
import io
from typing import Optional, Tuple, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger('moldyspot.extreme')

class ControlLevel(Enum):
    """Permission levels for extreme controls"""
    NONE = 0
    OBSERVE = 1      # Screen capture, read-only
    INTERACT = 2     # Mouse/keyboard
    FULL = 3         # Everything including injection

@dataclass
class ControlAction:
    """Logged control action"""
    timestamp: str
    action_type: str
    details: Dict[str, Any]
    approved: bool
    user: str
    session_id: str

class SystemController:
    """
    Extreme system control with comprehensive safety and logging
    """
    
    def __init__(self):
        self.control_level = ControlLevel.NONE
        self.allowed_regions = []  # Screen regions allowed for interaction
        self.blocked_keys = []     # Keys that cannot be pressed
        self.action_log: List[ControlAction] = []
        self._lock = asyncio.Lock()
        self._initialized = False
        self._pyautogui = None
        self._pillow = None
        self._pynput = None
        
    async def initialize(self, level: ControlLevel = ControlLevel.OBSERVE):
        """Initialize system control with specified permission level"""
        async with self._lock:
            if self._initialized:
                return
                
            self.control_level = level
            
            # Lazy load dependencies
            if level.value >= ControlLevel.OBSERVE.value:
                try:
                    from PIL import Image, ImageGrab
                    self._pillow = Image
                    logger.info("Screen capture initialized")
                except ImportError:
                    logger.warning("PIL not available - screen capture disabled")
                    
            if level.value >= ControlLevel.INTERACT.value:
                try:
                    import pyautogui
                    pyautogui.FAILSAFE = True  # Move mouse to corner to abort
                    pyautogui.PAUSE = 0.1
                    self._pyautogui = pyautogui
                    logger.info("Mouse/keyboard control initialized")
                except ImportError:
                    logger.warning("PyAutoGUI not available - mouse/keyboard disabled")
                    
                try:
                    import pynput
                    self._pynput = pynput
                    logger.info("Advanced keyboard listener initialized")
                except ImportError:
                    pass
                    
            self._initialized = True
            
    def _log_action(self, action_type: str, details: Dict, approved: bool = True, 
                   user: str = "system", session_id: str = ""):
        """Log every control action"""
        action = ControlAction(
            timestamp=datetime.now().isoformat(),
            action_type=action_type,
            details=details,
            approved=approved,
            user=user,
            session_id=session_id
        )
        self.action_log.append(action)
        
        # Also log to file for persistence
        logger.warning(f"EXTREME CONTROL: {action_type} - {details} - Approved: {approved}")
        
    # =================================================================================
    # SCREEN CAPTURE (ControlLevel.OBSERVE)
    # =================================================================================
    
    async def capture_screen(self, region: Optional[Tuple[int, int, int, int]] = None,
                            format: str = "png") -> Dict[str, Any]:
        """
        Capture screen or region
        Returns base64 encoded image
        """
        if self.control_level.value < ControlLevel.OBSERVE.value:
            raise PermissionError("Screen capture not authorized")
            
        if not self._pillow:
            raise RuntimeError("Screen capture not available")
            
        self._log_action("screen_capture", {"region": region, "format": format})
        
        try:
            if region:
                screenshot = self._pillow.ImageGrab.grab(bbox=region)
            else:
                screenshot = self._pillow.ImageGrab.grab()
                
            # Convert to base64
            buffer = io.BytesIO()
            screenshot.save(buffer, format=format.upper())
            img_str = base64.b64encode(buffer.getvalue()).decode()
            
            return {
                "success": True,
                "image_base64": img_str,
                "format": format,
                "size": screenshot.size,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Screen capture failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def capture_window(self, window_title: Optional[str] = None) -> Dict[str, Any]:
        """Capture specific window by title"""
        if sys.platform == "win32":
            try:
                import win32gui
                import win32ui
                import win32con
                
                if window_title:
                    hwnd = win32gui.FindWindow(None, window_title)
                    if not hwnd:
                        return {"success": False, "error": f"Window '{window_title}' not found"}
                else:
                    hwnd = win32gui.GetForegroundWindow()
                    
                # Get window dimensions
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                width = right - left
                height = bottom - top
                
                # Capture
                hwndDC = win32gui.GetWindowDC(hwnd)
                mfcDC = win32ui.CreateDCFromHandle(hwndDC)
                saveDC = mfcDC.CreateCompatibleDC()
                
                saveBitMap = win32ui.CreateBitmap()
                saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
                saveDC.SelectObject(saveBitMap)
                saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)
                
                # Convert to PIL
                bmpinfo = saveBitMap.GetInfo()
                bmpstr = saveBitMap.GetBitmapBits(True)
                im = self._pillow.Image.frombuffer(
                    'RGB',
                    (bmpinfo['bmWidth'], bmpinfo['bmHeight']),
                    bmpstr, 'raw', 'BGRX', 0, 1
                )
                
                # Cleanup
                win32gui.DeleteObject(saveBitMap.GetHandle())
                saveDC.DeleteDC()
                mfcDC.DeleteDC()
                win32gui.ReleaseDC(hwnd, hwndDC)
                
                # Convert to base64
                buffer = io.BytesIO()
                im.save(buffer, format='PNG')
                img_str = base64.b64encode(buffer.getvalue()).decode()
                
                self._log_action("window_capture", {"window": window_title or "active"})
                
                return {
                    "success": True,
                    "image_base64": img_str,
                    "window_title": window_title,
                    "size": (width, height)
                }
                
            except Exception as e:
                return {"success": False, "error": str(e)}
        else:
            return {"success": False, "error": "Window capture only supported on Windows"}
    
    async def find_on_screen(self, image_base64: str, confidence: float = 0.9) -> Dict[str, Any]:
        """Find an image on screen using template matching"""
        if not self._pyautogui:
            return {"success": False, "error": "PyAutoGUI not available"}
            
        try:
            # Decode image
            img_data = base64.b64decode(image_base64)
            img = self._pillow.Image.open(io.BytesIO(img_data))
            
            # Save temporarily
            temp_path = f"/tmp/moldyspot_find_{datetime.now().timestamp()}.png"
            img.save(temp_path)
            
            # Find on screen
            location = self._pyautogui.locateOnScreen(temp_path, confidence=confidence)
            
            # Cleanup
            os.remove(temp_path)
            
            if location:
                self._log_action("find_on_screen", {
                    "found": True,
                    "location": (location.left, location.top, location.width, location.height)
                })
                return {
                    "success": True,
                    "found": True,
                    "location": {
                        "x": location.left,
                        "y": location.top,
                        "width": location.width,
                        "height": location.height,
                        "center": (location.left + location.width // 2, 
                                  location.top + location.height // 2)
                    }
                }
            else:
                return {"success": True, "found": False}
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # MOUSE CONTROL (ControlLevel.INTERACT)
    # =================================================================================
    
    async def mouse_move(self, x: int, y: int, duration: float = 0.5,
                        tween: str = "easeInOutQuad") -> Dict[str, Any]:
        """Move mouse to coordinates"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Mouse control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Mouse control not available"}
            
        # Check if within allowed regions
        if self.allowed_regions and not any(
            r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in self.allowed_regions
        ):
            self._log_action("mouse_move", {"x": x, "y": y}, approved=False)
            raise PermissionError(f"Coordinates ({x}, {y}) outside allowed regions")
            
        self._log_action("mouse_move", {"x": x, "y": y, "duration": duration})
        
        try:
            self._pyautogui.moveTo(x, y, duration=duration)
            return {"success": True, "x": x, "y": y}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def mouse_click(self, x: Optional[int] = None, y: Optional[int] = None,
                         button: str = "left", clicks: int = 1) -> Dict[str, Any]:
        """Click mouse at position or current location"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Mouse control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Mouse control not available"}
            
        self._log_action("mouse_click", {
            "x": x, "y": y, "button": button, "clicks": clicks
        })
        
        try:
            if x is not None and y is not None:
                self._pyautogui.click(x, y, clicks=clicks, button=button)
            else:
                self._pyautogui.click(clicks=clicks, button=button)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def mouse_scroll(self, amount: int, x: Optional[int] = None, 
                          y: Optional[int] = None) -> Dict[str, Any]:
        """Scroll mouse wheel"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Mouse control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Mouse control not available"}
            
        self._log_action("mouse_scroll", {"amount": amount, "x": x, "y": y})
        
        try:
            if x is not None and y is not None:
                self._pyautogui.scroll(amount, x, y)
            else:
                self._pyautogui.scroll(amount)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def mouse_drag(self, start_x: int, start_y: int, end_x: int, end_y: int,
                        duration: float = 0.5, button: str = "left") -> Dict[str, Any]:
        """Drag mouse from start to end"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Mouse control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Mouse control not available"}
            
        self._log_action("mouse_drag", {
            "start": (start_x, start_y), "end": (end_x, end_y), "button": button
        })
        
        try:
            self._pyautogui.moveTo(start_x, start_y)
            self._pyautogui.dragTo(end_x, end_y, duration=duration, button=button)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_mouse_position(self) -> Dict[str, Any]:
        """Get current mouse position"""
        if not self._pyautogui:
            return {"success": False, "error": "Mouse control not available"}
            
        try:
            x, y = self._pyautogui.position()
            return {"success": True, "x": x, "y": y}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_screen_size(self) -> Dict[str, Any]:
        """Get screen dimensions"""
        if not self._pyautogui:
            return {"success": False, "error": "Screen info not available"}
            
        try:
            width, height = self._pyautogui.size()
            return {"success": True, "width": width, "height": height}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # KEYBOARD CONTROL (ControlLevel.INTERACT)
    # =================================================================================
    
    async def key_press(self, key: str, presses: int = 1, interval: float = 0.0) -> Dict[str, Any]:
        """Press a key or key combination"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Keyboard control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Keyboard control not available"}
            
        # Check blocked keys
        if key in self.blocked_keys:
            self._log_action("key_press", {"key": key}, approved=False)
            raise PermissionError(f"Key '{key}' is blocked")
            
        self._log_action("key_press", {"key": key, "presses": presses})
        
        try:
            self._pyautogui.press(key, presses=presses, interval=interval)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def type_text(self, text: str, interval: float = 0.01) -> Dict[str, Any]:
        """Type text"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Keyboard control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Keyboard control not available"}
            
        # Log but truncate for privacy
        log_text = text[:50] + "..." if len(text) > 50 else text
        self._log_action("type_text", {"text": log_text, "length": len(text)})
        
        try:
            self._pyautogui.typewrite(text, interval=interval)
            return {"success": True, "chars_typed": len(text)}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def hotkey(self, *keys: str) -> Dict[str, Any]:
        """Press key combination (e.g., ctrl, c)"""
        if self.control_level.value < ControlLevel.INTERACT.value:
            raise PermissionError("Keyboard control not authorized")
            
        if not self._pyautogui:
            return {"success": False, "error": "Keyboard control not available"}
            
        # Check for dangerous combinations
        dangerous = [
            {'alt', 'f4'}, {'ctrl', 'alt', 'delete'},
            {'command', 'q'}, {'ctrl', 'shift', 'esc'}
        ]
        key_set = set(k.lower() for k in keys)
        if any(key_set >= d for d in dangerous):
            self._log_action("hotkey", {"keys": keys}, approved=False)
            raise PermissionError(f"Key combination {keys} is blocked for safety")
            
        self._log_action("hotkey", {"keys": keys})
        
        try:
            self._pyautogui.hotkey(*keys)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_clipboard(self) -> Dict[str, Any]:
        """Get clipboard content"""
        if not self._pyautogui:
            return {"success": False, "error": "Clipboard access not available"}
            
        try:
            text = self._pyautogui.clipboard()
            self._log_action("get_clipboard", {"length": len(text) if text else 0})
            return {"success": True, "content": text}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def set_clipboard(self, text: str) -> Dict[str, Any]:
        """Set clipboard content"""
        if not self._pyautogui:
            return {"success": False, "error": "Clipboard access not available"}
            
        try:
            self._pyautogui.copy(text)
            self._log_action("set_clipboard", {"length": len(text)})
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # ADVANCED CONTROLS (ControlLevel.FULL)
    # =================================================================================
    
    async def execute_sequence(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Execute a sequence of actions
        Actions: {type: "move"|"click"|"type"|"key"|"wait", ...}
        """
        if self.control_level.value < ControlLevel.FULL.value:
            raise PermissionError("Sequence execution requires FULL control level")
            
        self._log_action("execute_sequence", {"action_count": len(actions)})
        
        results = []
        for i, action in enumerate(actions):
            try:
                action_type = action.get("type")
                
                if action_type == "move":
                    result = await self.mouse_move(
                        action["x"], action["y"], 
                        action.get("duration", 0.5)
                    )
                elif action_type == "click":
                    result = await self.mouse_click(
                        action.get("x"), action.get("y"),
                        action.get("button", "left"),
                        action.get("clicks", 1)
                    )
                elif action_type == "type":
                    result = await self.type_text(
                        action["text"],
                        action.get("interval", 0.01)
                    )
                elif action_type == "key":
                    result = await self.key_press(action["key"])
                elif action_type == "hotkey":
                    result = await self.hotkey(*action["keys"])
                elif action_type == "wait":
                    await asyncio.sleep(action.get("seconds", 1))
                    result = {"success": True}
                else:
                    result = {"success": False, "error": f"Unknown action type: {action_type}"}
                    
                results.append({"index": i, "type": action_type, **result})
                
                if not result.get("success"):
                    break
                    
            except Exception as e:
                results.append({"index": i, "error": str(e)})
                break
                
        return {
            "success": all(r.get("success") for r in results),
            "results": results,
            "completed": len(results),
            "total": len(actions)
        }
    
    def get_action_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent control actions"""
        return [
            {
                "timestamp": a.timestamp,
                "action_type": a.action_type,
                "details": a.details,
                "approved": a.approved,
                "user": a.user
            }
            for a in self.action_log[-limit:]
        ]
    
    def set_allowed_regions(self, regions: List[Tuple[int, int, int, int]]):
        """Set screen regions allowed for interaction"""
        self.allowed_regions = regions
        
    def set_blocked_keys(self, keys: List[str]):
        """Set keys that cannot be pressed"""
        self.blocked_keys = keys
