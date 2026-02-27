"""
Session Manager - Tree-Based Conversation Branching
Solves OpenClaw's "context loss" problem with Pi-style branch management
"""
import uuid
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

class NodeStatus(Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    BRANCH = "branch"  # Side exploration
    MERGED = "merged"  # Merged back to parent

@dataclass
class TreeNode:
    """Node in conversation tree"""
    id: str
    parent_id: Optional[str]
    session_id: str
    title: str
    content: str
    role: str  # user | assistant | system | tool
    status: NodeStatus
    created_at: datetime
    children: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "parent_id": self.parent_id,
            "session_id": self.session_id,
            "title": self.title,
            "content": self.content[:100] + "..." if len(self.content) > 100 else self.content,
            "role": self.role,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "children": self.children,
            "has_full_content": len(self.content) > 100
        }

@dataclass
class SessionBranch:
    """Represents a branch in the session tree"""
    id: str
    parent_branch_id: Optional[str]
    name: str
    description: str
    root_node_id: str
    is_active: bool = True

class SessionManager:
    """Manages tree-structured conversation sessions"""

    def __init__(self, memory_manager):
        self.memory = memory_manager
        self.active_sessions: Dict[str, str] = {}  # Maps session_id to current branch_id
        self.trees: Dict[str, Dict[str, TreeNode]] = {}  # session_id -> {node_id: node}

    async def create_session(self, title: str = "New Session") -> str:
        """Create new session with initial root branch"""
        session = await self.memory.create_session(title=title)
        session_id = session.id

        # Initialize tree storage
        self.trees[session_id] = {}

        # Create root node
        root_node = TreeNode(
            id=f"node_{uuid.uuid4().hex[:8]}",
            parent_id=None,
            session_id=session_id,
            title="Session Start",
            content=f"Session initialized: {title}",
            role="system",
            status=NodeStatus.ACTIVE,
            created_at=datetime.now()
        )

        self.trees[session_id][root_node.id] = root_node

        # Set as active branch
        self.active_sessions[session_id] = root_node.id

        return session_id

    async def create_branch(self, session_id: str, from_node_id: str, 
                           title: str, description: str = "") -> str:
        """Create new branch from specific node (OpenClaw Pi feature)"""
        if session_id not in self.trees:
            raise ValueError(f"Session {session_id} not found")

        tree = self.trees[session_id]
        if from_node_id not in tree:
            raise ValueError(f"Node {from_node_id} not found")

        # Create branch node (child of from_node)
        branch_node = TreeNode(
            id=f"branch_{uuid.uuid4().hex[:8]}",
            parent_id=from_node_id,
            session_id=session_id,
            title=title,
            content=f"Branch: {description}",
            role="system",
            status=NodeStatus.BRANCH,
            created_at=datetime.now()
        )

        tree[branch_node.id] = branch_node
        tree[from_node_id].children.append(branch_node.id)

        # Persist to memory
        await self.memory.add_message(
            session_id=session_id,
            role="system",
            content=f"Created branch: {title}",
            branch_id=branch_node.id,
            metadata={"branch_node_id": branch_node.id, "parent_node": from_node_id}
        )

        return branch_node.id

    async def add_message(self, session_id: str, role: str, content: str,
                         title: str = "", parent_id: Optional[str] = None) -> str:
        """Add message to tree"""
        if session_id not in self.trees:
            raise ValueError(f"Session {session_id} not found")

        tree = self.trees[session_id]

        # Determine parent (current active node or specified)
        if parent_id is None:
            parent_id = self.active_sessions.get(session_id)

        node = TreeNode(
            id=f"node_{uuid.uuid4().hex[:8]}",
            parent_id=parent_id,
            session_id=session_id,
            title=title or f"{role.capitalize()}: {content[:30]}...",
            content=content,
            role=role,
            status=NodeStatus.ACTIVE,
            created_at=datetime.now()
        )

        tree[node.id] = node

        if parent_id and parent_id in tree:
            tree[parent_id].children.append(node.id)

        # Update active pointer
        self.active_sessions[session_id] = node.id

        # Persist
        await self.memory.add_message(
            session_id=session_id,
            role=role,
            content=content,
            metadata={"node_id": node.id, "parent_node_id": parent_id}
        )

        return node.id

    def get_tree_structure(self, session_id: str) -> Dict:
        """Get hierarchical tree structure for UI display"""
        if session_id not in self.trees:
            return {}

        tree = self.trees[session_id]

        # Find root(s)
        roots = [n for n in tree.values() if n.parent_id is None]

        def build_tree(node_id: str, depth: int = 0) -> Dict:
            node = tree.get(node_id)
            if not node:
                return {}

            return {
                **node.to_dict(),
                "depth": depth,
                "is_active": node_id == self.active_sessions.get(session_id),
                "children": [build_tree(child_id, depth + 1) for child_id in node.children]
            }

        return {
            "session_id": session_id,
            "roots": [build_tree(root.id) for root in roots],
            "node_count": len(tree),
            "active_node": self.active_sessions.get(session_id)
        }

    def get_context_chain(self, session_id: str, node_id: Optional[str] = None,
                         max_depth: int = 10) -> List[TreeNode]:
        """Get conversation context by traversing up from node"""
        if session_id not in self.trees:
            return []

        tree = self.trees[session_id]

        if node_id is None:
            node_id = self.active_sessions.get(session_id)

        chain = []
        current_id = node_id
        depth = 0

        while current_id and depth < max_depth:
            node = tree.get(current_id)
            if not node:
                break

            chain.append(node)

            # If this is a branch, include parent context up to branch point
            if node.status == NodeStatus.BRANCH and node.parent_id:
                # Include some context from parent
                parent_chain = self.get_context_chain(session_id, node.parent_id, max_depth=3)
                chain.extend(parent_chain[::-1])

            current_id = node.parent_id
            depth += 1

        return list(reversed(chain))

    def switch_branch(self, session_id: str, node_id: str) -> bool:
        """Switch active context to different branch/node"""
        if session_id not in self.trees:
            return False

        if node_id not in self.trees[session_id]:
            return False

        self.active_sessions[session_id] = node_id
        return True

    async def prune_branch(self, session_id: str, node_id: str) -> bool:
        """Archive/delete a branch"""
        if session_id not in self.trees:
            return False

        tree = self.trees[session_id]
        if node_id not in tree:
            return False

        node = tree[node_id]
        node.status = NodeStatus.ARCHIVED

        # Recursively archive children
        def archive_children(parent_id: str):
            parent = tree.get(parent_id)
            if parent:
                for child_id in parent.children:
                    child = tree.get(child_id)
                    if child:
                        child.status = NodeStatus.ARCHIVED
                        archive_children(child_id)

        archive_children(node_id)

        return True

    def get_linear_history(self, session_id: str, branch_id: Optional[str] = None) -> List[Dict]:
        """Get flat history for specific branch (for LLM context)"""
        context_chain = self.get_context_chain(session_id, branch_id)

        return [{
            "role": node.role,
            "content": node.content,
            "timestamp": node.created_at.isoformat()
        } for node in context_chain if node.role in ['user', 'assistant', 'tool']]
