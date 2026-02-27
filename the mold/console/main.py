"""
Console Main - Rich TUI Interface for MoldySpot
Real-time updates, session tree visualization, proactive agent status
"""
import json
import asyncio
import aiohttp
from pathlib import Path
from typing import Optional

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, Container
from textual.widgets import (
    Header, Footer, DataTable, Tree, Static, Input, RichLog,
    Button, Label, TabbedContent, TabPane, Markdown, LoadingIndicator
)
from textual.reactive import reactive
from textual.binding import Binding
from textual.worker import Worker, get_current_worker

# API Configuration
API_BASE = "http://127.0.0.1:7345"

class SessionTree(Tree):
    """Visual tree of conversation branches"""
    def __init__(self):
        super().__init__("Sessions", id="session-tree")
        self.root.expand()

    def on_mount(self):
        self.load_sessions()

    async def load_sessions(self):
        """Load session tree from gateway"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{API_BASE}/sessions") as resp:
                    # For now, just show placeholder
                    pass
        except:
            pass

class AgentStatus(Static):
    """Real-time agent status panel"""
    status = reactive("Idle")
    current_model = reactive("-")
    tasks_active = reactive(0)
    tasks_stalled = reactive(0)

    def compose(self) -> ComposeResult:
        with Container(classes="status-panel"):
            yield Label("🤖 AGENT STATUS", classes="panel-title")
            yield Label(lambda: f"State: {self.status}", id="agent-state")
            yield Label(lambda: f"Model: {self.current_model}", id="current-model")
            yield Label(lambda: f"Active Tasks: {self.tasks_active}", id="active-tasks")
            yield Label(lambda: f"Stalled: {self.tasks_stalled}", id="stalled-tasks")

class ChatPane(Static):
    """Main chat interface with real-time updates"""
    def __init__(self):
        super().__init__()
        self.current_session: Optional[str] = None
        self.messages = []

    def compose(self) -> ComposeResult:
        with Container(classes="chat-container"):
            yield RichLog(id="chat-log", highlight=True, markup=True)
            yield Input(id="chat-input", placeholder="Type message... (Enter to send, Tab for commands)")

    async def on_mount(self):
        self.chat_log = self.query_one("#chat-log", RichLog)
        self.input = self.query_one("#chat-input", Input)

        # Create initial session
        await self.create_session()

        # Start WebSocket listener
        asyncio.create_task(self.ws_listener())

    async def create_session(self):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{API_BASE}/sessions", params={"title": "Main"}) as resp:
                    data = await resp.json()
                    self.current_session = data['session_id']
                    self.chat_log.write(f"[green]Connected: Session {self.current_session[:8]}[/green]")
        except Exception as e:
            self.chat_log.write(f"[red]Failed to create session: {e}[/red]")

    async def ws_listener(self):
        """Listen for WebSocket updates from gateway"""
        while True:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.ws_connect(f"{API_BASE}/ws") as ws:
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                data = json.loads(msg.data)
                                await self.handle_update(data)
            except Exception as e:
                await asyncio.sleep(5)  # Reconnect delay

    async def handle_update(self, data: dict):
        """Handle real-time updates"""
        msg_type = data.get('type')

        if msg_type == 'message':
            role = data.get('role')
            content = data.get('content', '')

            if role == 'assistant':
                self.chat_log.write(f"[blue]🤖 {content}[/blue]")
                if data.get('fallback'):
                    self.chat_log.write("[yellow]   ↳ (fallback model used)[/yellow]")
            elif role == 'system':
                self.chat_log.write(f"[dim]💡 {content}[/dim]")

        elif msg_type == 'tool_start':
            tools = ', '.join(data.get('tools', []))
            self.chat_log.write(f"[dim]🔧 Using tools: {tools}...[/dim]")

        elif msg_type == 'tool_complete':
            self.chat_log.write("[green]   ✓ Done[/green]")

    async def on_input_submitted(self, event: Input.Submitted):
        """Handle chat input"""
        if not event.value.strip():
            return

        message = event.value
        self.input.value = ""

        # Show user message
        self.chat_log.write(f"[white]You: {message}[/white]")

        # Handle commands
        if message.startswith('/'):
            await self.handle_command(message)
            return

        # Send to gateway
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{API_BASE}/chat",
                    json={
                        "session_id": self.current_session,
                        "message": message
                    }
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if 'error' in data:
                            self.chat_log.write(f"[red]Error: {data['error']}[/red]")
                    else:
                        text = await resp.text()
                        self.chat_log.write(f"[red]Gateway error: {text}[/red]")
        except Exception as e:
            self.chat_log.write(f"[red]Connection failed: {e}[/red]")

    async def handle_command(self, cmd: str):
        """Handle slash commands"""
        parts = cmd.split()
        command = parts[0].lower()

        if command == '/branch':
            self.chat_log.write("[yellow]Creating new branch...[/yellow]")
            # TODO: Implement branching UI

        elif command == '/model':
            if len(parts) > 1:
                model = parts[1]
                self.chat_log.write(f"[green]Switched to model: {model}[/green]")
            else:
                self.chat_log.write("[dim]Models: claude, gemini, gpt4, or auto[/dim]")

        elif command == '/task':
            if len(parts) > 1:
                title = ' '.join(parts[1:])
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{API_BASE}/tasks",
                            json={
                                "title": title,
                                "description": title,
                                "auto_approve": False
                            }
                        ) as resp:
                            data = await resp.json()
                            self.chat_log.write(f"[green]Task created: {data['task_id'][:8]}[/green]")
                except Exception as e:
                    self.chat_log.write(f"[red]Failed: {e}[/red]")

        elif command == '/tasks':
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"{API_BASE}/tasks") as resp:
                        data = await resp.json()
                        self.chat_log.write("[bold]Active Tasks:[/bold]")
                        for task in data.get('tasks', []):
                            icon = "🟢" if task['state'] == 'active' else "🟡" if task['state'] == 'auto_advancing' else "🔴"
                            self.chat_log.write(f"  {icon} {task['title']} ({task['state']})")
            except Exception as e:
                self.chat_log.write(f"[red]Failed: {e}[/red]")

        elif command == '/access':
            if len(parts) > 1:
                path = parts[1]
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{API_BASE}/access/request",
                            json={"path": path}
                        ) as resp:
                            data = await resp.json()
                            if data['approved']:
                                self.chat_log.write(f"[green]✓ Access granted: {path}[/green]")
                            else:
                                self.chat_log.write(f"[red]✗ Access denied: {path}[/red]")
                except Exception as e:
                    self.chat_log.write(f"[red]Request failed: {e}[/red]")

        elif command == '/clear':
            self.chat_log.clear()

        elif command == '/help':
            self.chat_log.write("""
[bold]Commands:[/bold]
  /branch <name>     - Create conversation branch
  /model <name>      - Switch LLM model
  /task <title>      - Create autonomous task
  /tasks             - List active tasks
  /access <path>     - Request PC folder access
  /clear             - Clear chat
  /help              - Show this help
""")

class WorkspacePane(Static):
    """File workspace browser"""
    def compose(self) -> ComposeResult:
        with Container(classes="workspace-panel"):
            yield Label("📁 WORKSPACE", classes="panel-title")
            yield DataTable(id="file-list")

    def on_mount(self):
        table = self.query_one("#file-list", DataTable)
        table.add_columns("Name", "Type", "Size")
        table.add_row("workspaces/", "dir", "-")
        table.add_row("memory/", "dir", "-")
        table.add_row("skills/", "dir", "-")

class MoldySpotApp(App):
    """Main TUI Application"""
    CSS = """
    Screen {
        align: center middle;
    }

    .main-container {
        width: 100%;
        height: 100%;
    }

    .sidebar {
        width: 25%;
        height: 100%;
        border-right: solid $primary-lighten-2;
    }

    .chat-area {
        width: 75%;
        height: 100%;
    }

    .status-panel {
        height: auto;
        border: solid $primary;
        padding: 1 2;
        margin: 1 0;
    }

    .panel-title {
        text-style: bold;
        color: $primary-lighten-2;
    }

    .chat-container {
        height: 100%;
        border: solid $primary;
    }

    #chat-log {
        height: 85%;
        border-bottom: solid $primary-darken-2;
        padding: 1;
    }

    #chat-input {
        height: 15%;
    }

    .workspace-panel {
        height: 50%;
        border: solid $primary;
        padding: 1;
    }

    #session-tree {
        height: 50%;
        border: solid $primary;
        padding: 1;
    }
    """

    BINDINGS = [
        Binding("ctrl+c", "quit", "Quit", show=True),
        Binding("ctrl+t", "toggle_sidebar", "Toggle Sidebar"),
        Binding("ctrl+n", "new_session", "New Session"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True, name="MoldySpot Agent Console")

        with Horizontal(classes="main-container"):
            # Sidebar
            with Vertical(classes="sidebar"):
                yield AgentStatus()
                yield WorkspacePane()
                yield SessionTree()

            # Main chat
            with Vertical(classes="chat-area"):
                yield ChatPane()

        yield Footer()

    def action_toggle_sidebar(self):
        """Toggle sidebar visibility"""
        sidebar = self.query_one(".sidebar")
        sidebar.display = not sidebar.display

    def action_new_session(self):
        """Create new session"""
        chat = self.query_one(ChatPane)
        asyncio.create_task(chat.create_session())

if __name__ == "__main__":
    app = MoldySpotApp()
    app.run()
