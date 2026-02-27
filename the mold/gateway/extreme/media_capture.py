"""
Audio/Video Capture and Synthesis
Screen recording, audio capture, TTS, etc.
"""
import os
import io
import base64
import asyncio
import numpy as np
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger('moldyspot.extreme.media')

@dataclass
class AudioConfig:
    sample_rate: int = 44100
    channels: int = 2
    dtype: str = "float32"
    chunk_size: int = 1024

class MediaController:
    """
    Audio/Video capture and synthesis
    """
    
    def __init__(self):
        self._sounddevice = None
        self._pyaudio = None
        self._cv2 = None
        self._pillow = None
        self._recording = False
        self._audio_buffer = []
        
    async def initialize(self):
        """Initialize media libraries"""
        try:
            import sounddevice as sd
            self._sounddevice = sd
            logger.info("SoundDevice initialized")
        except ImportError:
            pass
            
        try:
            import pyaudio
            self._pyaudio = pyaudio
            logger.info("PyAudio initialized")
        except ImportError:
            pass
            
        try:
            import cv2
            self._cv2 = cv2
            logger.info("OpenCV initialized")
        except ImportError:
            pass
            
        try:
            from PIL import Image
            self._pillow = Image
        except ImportError:
            pass
    
    # =================================================================================
    # AUDIO CAPTURE
    # =================================================================================
    
    async def list_audio_devices(self) -> Dict[str, Any]:
        """List available audio devices"""
        if not self._sounddevice:
            return {"success": False, "error": "SoundDevice not available"}
            
        try:
            devices = self._sounddevice.query_devices()
            return {
                "success": True,
                "devices": [
                    {
                        "index": i,
                        "name": d['name'],
                        "channels_in": d['max_input_channels'],
                        "channels_out": d['max_output_channels'],
                        "sample_rate": d['default_samplerate']
                    }
                    for i, d in enumerate(devices)
                ]
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def record_audio(self, duration: float = 5.0, 
                          device: Optional[int] = None) -> Dict[str, Any]:
        """Record audio for specified duration"""
        if not self._sounddevice:
            return {"success": False, "error": "SoundDevice not available"}
            
        logger.warning(f"AUDIO RECORDING STARTED: {duration}s")
        
        try:
            import wavio
            
            # Record
            recording = self._sounddevice.rec(
                int(duration * 44100),
                samplerate=44100,
                channels=2,
                dtype='float32',
                device=device
            )
            
            self._sounddevice.wait()
            
            # Save to buffer
            buffer = io.BytesIO()
            wavio.write(buffer, recording, 44100, sampwidth=2)
            
            logger.warning(f"AUDIO RECORDING COMPLETED: {duration}s")
            
            return {
                "success": True,
                "duration": duration,
                "sample_rate": 44100,
                "channels": 2,
                "data_base64": base64.b64encode(buffer.getvalue()).decode(),
                "format": "wav"
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def start_audio_stream(self, callback, device: Optional[int] = None):
        """Start continuous audio capture stream"""
        if not self._sounddevice:
            return {"success": False, "error": "SoundDevice not available"}
            
        logger.critical("AUDIO STREAM STARTED - CONTINUOUS CAPTURE")
        
        def audio_callback(indata, frames, time_info, status):
            if status:
                print(f"Audio status: {status}")
            callback(indata.copy())
        
        try:
            stream = self._sounddevice.InputStream(
                samplerate=44100,
                channels=2,
                dtype='float32',
                device=device,
                callback=audio_callback
            )
            stream.start()
            
            return {
                "success": True,
                "stream": stream,
                "message": "Audio stream started - call stop_audio_stream() to end"
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def stop_audio_stream(self, stream):
        """Stop audio stream"""
        try:
            stream.stop()
            stream.close()
            logger.info("Audio stream stopped")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def play_audio(self, audio_base64: str, device: Optional[int] = None) -> Dict[str, Any]:
        """Play audio from base64"""
        if not self._sounddevice:
            return {"success": False, "error": "SoundDevice not available"}
            
        try:
            import wavio
            
            # Decode
            audio_data = base64.b64decode(audio_base64)
            buffer = io.BytesIO(audio_data)
            
            # Read wav
            wav = wavio.read(buffer)
            
            # Play
            self._sounddevice.play(wav.data, wav.rate, device=device)
            self._sounddevice.wait()
            
            return {"success": True, "duration": len(wav.data) / wav.rate}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # TEXT TO SPEECH
    # =================================================================================
    
    async def text_to_speech(self, text: str, voice: str = "default",
                            speed: float = 1.0) -> Dict[str, Any]:
        """Convert text to speech"""
        try:
            import pyttsx3
            
            engine = pyttsx3.init()
            engine.setProperty('rate', int(200 * speed))
            
            # Get available voices
            voices = engine.getProperty('voices')
            if voice != "default" and voices:
                for v in voices:
                    if voice.lower() in v.name.lower():
                        engine.setProperty('voice', v.id)
                        break
            
            # Save to file
            output_path = f"/tmp/moldyspot_tts_{datetime.now().timestamp()}.wav"
            engine.save_to_file(text, output_path)
            engine.runAndWait()
            
            # Read and encode
            with open(output_path, 'rb') as f:
                audio_data = f.read()
            
            os.remove(output_path)
            
            return {
                "success": True,
                "audio_base64": base64.b64encode(audio_data).decode(),
                "format": "wav",
                "text": text
            }
            
        except ImportError:
            return {"success": False, "error": "pyttsx3 not installed"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def speak(self, text: str, voice: str = "default", 
                   speed: float = 1.0) -> Dict[str, Any]:
        """Speak text immediately"""
        try:
            import pyttsx3
            
            engine = pyttsx3.init()
            engine.setProperty('rate', int(200 * speed))
            
            voices = engine.getProperty('voices')
            if voice != "default" and voices:
                for v in voices:
                    if voice.lower() in v.name.lower():
                        engine.setProperty('voice', v.id)
                        break
            
            engine.say(text)
            engine.runAndWait()
            
            logger.info(f"TTS: {text[:50]}...")
            
            return {"success": True, "text": text}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # VIDEO CAPTURE
    # =================================================================================
    
    async def list_cameras(self) -> Dict[str, Any]:
        """List available cameras"""
        if not self._cv2:
            return {"success": False, "error": "OpenCV not available"}
            
        cameras = []
        for i in range(10):  # Check first 10 indices
            cap = self._cv2.VideoCapture(i)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    cameras.append({
                        "index": i,
                        "resolution": f"{frame.shape[1]}x{frame.shape[0]}"
                    })
                cap.release()
        
        return {"success": True, "cameras": cameras}
    
    async def capture_camera(self, camera_index: int = 0, 
                            format: str = "jpg") -> Dict[str, Any]:
        """Capture single frame from camera"""
        if not self._cv2:
            return {"success": False, "error": "OpenCV not available"}
            
        logger.warning(f"CAMERA CAPTURE: Camera {camera_index}")
        
        try:
            cap = self._cv2.VideoCapture(camera_index)
            if not cap.isOpened():
                return {"success": False, "error": f"Could not open camera {camera_index}"}
            
            ret, frame = cap.read()
            cap.release()
            
            if not ret:
                return {"success": False, "error": "Failed to capture frame"}
            
            # Encode
            encode_param = [int(self._cv2.IMWRITE_JPEG_QUALITY), 90]
            _, encoded = self._cv2.imencode(f'.{format}', frame, encode_param)
            
            return {
                "success": True,
                "image_base64": base64.b64encode(encoded).decode(),
                "format": format,
                "resolution": f"{frame.shape[1]}x{frame.shape[0]}"
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def start_camera_stream(self, camera_index: int = 0, 
                                 callback=None, fps: int = 30):
        """Start continuous camera stream"""
        if not self._cv2:
            return {"success": False, "error": "OpenCV not available"}
            
        logger.critical(f"CAMERA STREAM STARTED: Camera {camera_index}")
        
        cap = self._cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            return {"success": False, "error": f"Could not open camera {camera_index}"}
        
        self._recording = True
        
        async def capture_loop():
            while self._recording:
                ret, frame = cap.read()
                if ret and callback:
                    # Encode
                    _, encoded = self._cv2.imencode('.jpg', frame)
                    callback({
                        "image_base64": base64.b64encode(encoded).decode(),
                        "timestamp": datetime.now().isoformat()
                    })
                await asyncio.sleep(1 / fps)
            
            cap.release()
        
        asyncio.create_task(capture_loop())
        
        return {
            "success": True,
            "message": "Camera stream started - call stop_camera_stream() to end"
        }
    
    async def stop_camera_stream(self):
        """Stop camera stream"""
        self._recording = False
        return {"success": True}
    
    # =================================================================================
    # SCREEN RECORDING
    # =================================================================================
    
    async def start_screen_recording(self, output_path: str, fps: int = 30,
                                     region: Optional[Tuple[int, int, int, int]] = None):
        """Start screen recording to file"""
        if not self._cv2 or not self._pillow:
            return {"success": False, "error": "OpenCV/PIL not available"}
            
        logger.critical(f"SCREEN RECORDING STARTED: {output_path}")
        
        try:
            # Get screen dimensions
            from PIL import ImageGrab
            screen_size = ImageGrab.grab().size
            
            if region:
                width = region[2] - region[0]
                height = region[3] - region[1]
            else:
                width, height = screen_size
                region = (0, 0, width, height)
            
            # Setup video writer
            fourcc = self._cv2.VideoWriter_fourcc(*'XVID')
            out = self._cv2.VideoWriter(output_path, fourcc, fps, (width, height))
            
            self._recording = True
            
            async def record_loop():
                while self._recording:
                    screenshot = ImageGrab.grab(bbox=region)
                    frame = self._cv2.cvtColor(np.array(screenshot), self._cv2.COLOR_RGB2BGR)
                    out.write(frame)
                    await asyncio.sleep(1 / fps)
                
                out.release()
                logger.info(f"Screen recording saved: {output_path}")
            
            asyncio.create_task(record_loop())
            
            return {"success": True, "output": output_path}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def stop_screen_recording(self):
        """Stop screen recording"""
        self._recording = False
        return {"success": True}
    
    # =================================================================================
    # AUDIO SYNTHESIS
    # =================================================================================
    
    async def generate_tone(self, frequency: float, duration: float,
                           volume: float = 0.5) -> Dict[str, Any]:
        """Generate a pure tone"""
        if not self._sounddevice:
            return {"success": False, "error": "SoundDevice not available"}
            
        try:
            sample_rate = 44100
            t = np.linspace(0, duration, int(sample_rate * duration), False)
            tone = np.sin(frequency * t * 2 * np.pi) * volume
            
            # Convert to 16-bit integers
            audio = (tone * 32767).astype(np.int16)
            
            # Play
            self._sounddevice.play(audio, sample_rate)
            self._sounddevice.wait()
            
            return {"success": True, "frequency": frequency, "duration": duration}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def beep(self, frequency: int = 1000, duration: float = 0.2):
        """Play a beep sound"""
        if sys.platform == "win32":
            import winsound
            winsound.Beep(frequency, int(duration * 1000))
            return {"success": True}
        else:
            return await self.generate_tone(frequency, duration)
