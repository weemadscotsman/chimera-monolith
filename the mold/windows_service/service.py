"""
Windows Service - Run MoldySpot as 24/7 Background Service
"""
import os
import sys
import asyncio
import win32service
import win32serviceutil
import win32event
import servicemanager
import socket

# Ensure gateway is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gateway.main import initialize_components, app
import uvicorn

class MoldySpotService(win32serviceutil.ServiceFramework):
    _svc_name_ = "MoldySpotAgent"
    _svc_display_name_ = "MoldySpot Agent (24/7)"
    _svc_description_ = "Autonomous agent console with multi-model support and proactive task management"

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        socket.setdefaulttimeout(60)
        self.is_alive = True

    def SvcStop(self):
        """Service stop signal"""
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.stop_event)
        self.is_alive = False

    def SvcDoRun(self):
        """Service main loop"""
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STARTED,
            (self._svc_name_, '')
        )

        self.main()

    def main(self):
        """Run the FastAPI gateway as service"""
        async def run_service():
            # Initialize all components
            await initialize_components()

            # Start server
            config = uvicorn.Config(
                app,
                host="127.0.0.1",
                port=7345,
                log_level="info",
                reload=False
            )
            server = uvicorn.Server(config)

            # Run until stop signal
            await server.serve()

        try:
            asyncio.run(run_service())
        except Exception as e:
            servicemanager.LogErrorMsg(f"Service error: {str(e)}")

        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STOPPED,
            (self._svc_name_, '')
        )

def install_service():
    """Install Windows service"""
    win32serviceutil.HandleCommandLine(MoldySpotService, argv=['', 'install'])
    print("✅ MoldySpot service installed")
    print("   Start: sc start MoldySpotAgent")
    print("   Stop:  sc stop MoldySpotAgent")
    print("   Auto-start: Set to Automatic in services.msc")

def remove_service():
    """Remove Windows service"""
    win32serviceutil.HandleCommandLine(MoldySpotService, argv=['', 'remove'])
    print("✅ MoldySpot service removed")

if __name__ == '__main__':
    if len(sys.argv) == 1:
        # Run as standalone (debug mode)
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(MoldySpotService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        win32serviceutil.HandleCommandLine(MoldySpotService)
