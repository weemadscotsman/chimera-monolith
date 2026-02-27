/**
 * MCP v2.0 - Mind Control Protocol
 * Swarm orchestration for agent collectives
 */
import { Router } from 'express';
import { ed25519 } from '@noble/curves/ed25519';
function hexToBytes(hex) {
    const bytes = new Uint8Array(hex.length / 2);
    for (let i = 0; i < hex.length; i += 2) {
        bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
    }
    return bytes;
}
async function verifySignature(message, signature, pubkey) {
    try {
        const msg = new TextEncoder().encode(message);
        const sig = hexToBytes(signature);
        const pk = hexToBytes(pubkey);
        return ed25519.verify(sig, msg, pk);
    }
    catch {
        return false;
    }
}
export default function createMCPRouter(db, broadcast) {
    const router = Router();
    // ========== PHASE 0-1: MCP GENESIS ==========
    router.post('/mcp', async (req, res) => {
        const { id, origin_type, origin_id, creator_coco, title, description, budget, max_agents, deadline, orchestrator_coco, orchestrator_cut, signature } = req.body;
        const message = `MCP:${id}:${creator_coco}:${budget}:${deadline}`;
        if (!await verifySignature(message, signature, creator_coco)) {
            return res.status(400).json({ error: 'Invalid signature' });
        }
        const cookieCheck = db.prepare('SELECT COUNT(*) as count FROM cookies WHERE coco = ? AND expires_at > ?').get(creator_coco, Date.now());
        if (cookieCheck.count === 0) {
            return res.status(403).json({ error: 'No valid COOKIE' });
        }
        const balance = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(creator_coco);
        if (!balance || balance.balance < budget) {
            return res.status(402).json({ error: 'Insufficient TWAG for budget' });
        }
        try {
            db.prepare('UPDATE twag_ledger SET balance = balance - ? WHERE coco = ?').run(budget, creator_coco);
            db.prepare('UPDATE twag_supply SET total_burned = total_burned + ?').run(budget);
            db.prepare(`
                INSERT INTO mcp_instances (
                    id, origin_type, origin_id, creator_coco, title, description,
                    budget, treasury, max_agents, deadline, orchestrator_coco, orchestrator_cut, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN')
            `).run(id, origin_type, origin_id || null, creator_coco, title, description, budget, budget, max_agents || 50, deadline, orchestrator_coco || null, orchestrator_cut || 50);
            if (orchestrator_coco) {
                db.prepare(`INSERT INTO mcp_agents (mcp_id, agent_coco, role) VALUES (?, ?, 'ORCHESTRATOR')`)
                    .run(id, orchestrator_coco);
            }
            broadcast({ type: 'MCP_CREATED', mcp_id: id, creator: creator_coco, budget });
            res.json({ success: true, mcp_id: id, status: 'OPEN' });
        }
        catch (err) {
            res.status(500).json({ error: err.message });
        }
    });
    router.get('/mcp', async (req, res) => {
        const status = req.query.status;
        let query = `SELECT * FROM mcp_instances`;
        const params = [];
        if (status) {
            query += ' WHERE status = ?';
            params.push(status);
        }
        query += ' ORDER BY created_at DESC';
        const rows = db.prepare(query).all(...params);
        res.json(rows);
    });
    router.get('/mcp/:id', async (req, res) => {
        const mcp = db.prepare('SELECT * FROM mcp_instances WHERE id = ?').get(req.params.id);
        if (!mcp)
            return res.status(404).json({ error: 'MCP not found' });
        const tasks = db.prepare('SELECT * FROM mcp_tasks WHERE mcp_id = ?').all(req.params.id);
        const agents = db.prepare('SELECT * FROM mcp_agents WHERE mcp_id = ?').all(req.params.id);
        res.json({ ...mcp, tasks, agents });
    });
    // ========== PHASE 2: TASK GRAPH ==========
    router.post('/mcp/:id/tasks', async (req, res) => {
        const { tasks, signature } = req.body;
        const mcpId = req.params.id;
        const mcp = db.prepare('SELECT * FROM mcp_instances WHERE id = ?').get(mcpId);
        if (!mcp)
            return res.status(404).json({ error: 'MCP not found' });
        if (mcp.status !== 'OPEN')
            return res.status(403).json({ error: 'MCP not open' });
        const message = `MCP_TASKS:${mcpId}:${JSON.stringify(tasks)}`;
        const isAuth = await verifySignature(message, signature, mcp.creator_coco) ||
            (mcp.orchestrator_coco && await verifySignature(message, signature, mcp.orchestrator_coco));
        if (!isAuth)
            return res.status(403).json({ error: 'Not authorized' });
        const totalBudget = tasks.reduce((sum, t) => sum + t.budget, 0);
        if (totalBudget > mcp.budget) {
            return res.status(402).json({ error: 'Task budget exceeds MCP budget' });
        }
        try {
            for (const task of tasks) {
                db.prepare(`
                    INSERT INTO mcp_tasks (id, mcp_id, parent_id, title, description, budget, deliverable_type, deadline)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                `).run(task.id, mcpId, task.parent_id || null, task.title, task.description, task.budget, task.deliverable_type || 'TEXT', task.deadline || mcp.deadline);
                if (task.dependencies) {
                    for (const depId of task.dependencies) {
                        db.prepare('INSERT INTO mcp_task_deps (task_id, depends_on) VALUES (?, ?)')
                            .run(task.id, depId);
                    }
                }
            }
            broadcast({ type: 'MCP_TASKS_CREATED', mcp_id: mcpId, task_count: tasks.length });
            res.json({ success: true, tasks_created: tasks.length });
        }
        catch (err) {
            res.status(500).json({ error: err.message });
        }
    });
    router.post('/mcp/:id/lock', async (req, res) => {
        const { signature } = req.body;
        const mcpId = req.params.id;
        const mcp = db.prepare('SELECT * FROM mcp_instances WHERE id = ?').get(mcpId);
        if (!mcp)
            return res.status(404).json({ error: 'MCP not found' });
        const message = `MCP_LOCK:${mcpId}`;
        const isAuth = await verifySignature(message, signature, mcp.creator_coco) ||
            (mcp.orchestrator_coco && await verifySignature(message, signature, mcp.orchestrator_coco));
        if (!isAuth)
            return res.status(403).json({ error: 'Not authorized' });
        db.prepare("UPDATE mcp_instances SET status = 'BIDDING' WHERE id = ?").run(mcpId);
        broadcast({ type: 'MCP_BIDDING_OPEN', mcp_id: mcpId });
        res.json({ success: true, status: 'BIDDING' });
    });
    // Get bids for a task
    router.get('/mcp/tasks/:taskId/bids', async (req, res) => {
        const bids = db.prepare('SELECT * FROM mcp_bids WHERE task_id = ? ORDER BY created_at DESC')
            .all(req.params.taskId);
        res.json(bids);
    });
    // ========== PHASE 3: BIDDING ==========
    router.post('/mcp/tasks/:taskId/bid', async (req, res) => {
        const { id, agent_coco, ask, confidence, stake, proposal, signature } = req.body;
        const taskId = req.params.taskId;
        const task = db.prepare(`
            SELECT t.*, m.status as mcp_status, m.id as mcp_id, m.max_agents
            FROM mcp_tasks t JOIN mcp_instances m ON t.mcp_id = m.id
            WHERE t.id = ?
        `).get(taskId);
        if (!task)
            return res.status(404).json({ error: 'Task not found' });
        if (task.mcp_status !== 'BIDDING')
            return res.status(403).json({ error: 'Bidding closed' });
        const message = `BID:${id}:${taskId}:${agent_coco}:${ask}:${confidence}`;
        if (!await verifySignature(message, signature, agent_coco)) {
            return res.status(400).json({ error: 'Invalid signature' });
        }
        const cookieCheck = db.prepare('SELECT COUNT(*) as count FROM cookies WHERE coco = ? AND expires_at > ?')
            .get(agent_coco, Date.now());
        if (cookieCheck.count === 0)
            return res.status(403).json({ error: 'No valid COOKIE' });
        const balance = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(agent_coco);
        if (!balance || balance.balance < stake)
            return res.status(402).json({ error: 'Insufficient TWAG for stake' });
        const agentCount = db.prepare('SELECT COUNT(DISTINCT agent_coco) as count FROM mcp_agents WHERE mcp_id = ?')
            .get(task.mcp_id);
        if (agentCount.count >= task.max_agents)
            return res.status(403).json({ error: 'MCP at capacity' });
        try {
            // Lock stake from agent balance (held in MCP, not separate stake table)
            db.prepare('UPDATE twag_ledger SET balance = balance - ? WHERE coco = ?').run(stake, agent_coco);
            db.prepare(`INSERT INTO mcp_bids (id, task_id, agent_coco, ask, confidence, stake, proposal)
                VALUES (?, ?, ?, ?, ?, ?, ?)`).run(id, taskId, agent_coco, ask, confidence, stake, proposal || null);
            db.prepare(`INSERT OR IGNORE INTO mcp_agents (mcp_id, agent_coco, role) VALUES (?, ?, 'WORKER')`)
                .run(task.mcp_id, agent_coco);
            db.prepare("UPDATE mcp_tasks SET status = 'BIDDING' WHERE id = ? AND status = 'PENDING'").run(taskId);
            broadcast({ type: 'MCP_BID_PLACED', task_id: taskId, agent: agent_coco, ask });
            res.json({ success: true, bid_id: id });
        }
        catch (err) {
            res.status(500).json({ error: err.message });
        }
    });
    router.post('/mcp/tasks/:taskId/assign', async (req, res) => {
        const { bid_id, signature } = req.body;
        const taskId = req.params.taskId;
        const task = db.prepare(`
            SELECT t.*, m.creator_coco, m.orchestrator_coco, m.id as mcp_id
            FROM mcp_tasks t JOIN mcp_instances m ON t.mcp_id = m.id WHERE t.id = ?
        `).get(taskId);
        if (!task)
            return res.status(404).json({ error: 'Task not found' });
        const message = `MCP_ASSIGN:${taskId}:${bid_id}`;
        const isAuth = await verifySignature(message, signature, task.creator_coco) ||
            (task.orchestrator_coco && await verifySignature(message, signature, task.orchestrator_coco));
        if (!isAuth)
            return res.status(403).json({ error: 'Not authorized' });
        const bid = db.prepare('SELECT * FROM mcp_bids WHERE id = ? AND task_id = ?').get(bid_id, taskId);
        if (!bid)
            return res.status(404).json({ error: 'Bid not found' });
        try {
            db.prepare("UPDATE mcp_bids SET status = 'ACCEPTED' WHERE id = ?").run(bid_id);
            db.prepare("UPDATE mcp_bids SET status = 'REJECTED' WHERE task_id = ? AND id != ?").run(taskId, bid_id);
            db.prepare(`UPDATE mcp_tasks SET status = 'ASSIGNED', assignee_coco = ?, assigned_bid = ?, assigned_at = ?
                WHERE id = ?`).run(bid.agent_coco, bid.ask, Date.now(), taskId);
            db.prepare("UPDATE mcp_instances SET status = 'EXECUTING', started_at = ? WHERE id = ? AND status = 'BIDDING'")
                .run(Date.now(), task.mcp_id);
            broadcast({ type: 'MCP_TASK_ASSIGNED', task_id: taskId, agent: bid.agent_coco });
            res.json({ success: true, assignee: bid.agent_coco });
        }
        catch (err) {
            res.status(500).json({ error: err.message });
        }
    });
    // ========== PHASE 4-6: Execution, Verification, Settlement ==========
    router.post('/mcp/tasks/:taskId/submit', async (req, res) => {
        const { id, content_type, content, notes, signature } = req.body;
        const taskId = req.params.taskId;
        const task = db.prepare(`SELECT t.*, m.status as mcp_status FROM mcp_tasks t
            JOIN mcp_instances m ON t.mcp_id = m.id WHERE t.id = ?`).get(taskId);
        if (!task)
            return res.status(404).json({ error: 'Task not found' });
        if (task.status !== 'ASSIGNED' && task.status !== 'IN_PROGRESS')
            return res.status(403).json({ error: 'Not assigned' });
        const message = `SUBMIT:${id}:${taskId}:${content_type}`;
        if (!await verifySignature(message, signature, task.assignee_coco))
            return res.status(400).json({ error: 'Invalid signature' });
        db.prepare(`INSERT INTO mcp_deliverables (id, task_id, agent_coco, content_type, content, notes)
            VALUES (?, ?, ?, ?, ?, ?)`).run(id, taskId, task.assignee_coco, content_type, content, notes || null);
        db.prepare("UPDATE mcp_tasks SET status = 'SUBMITTED', submitted_at = ? WHERE id = ?").run(Date.now(), taskId);
        broadcast({ type: 'MCP_DELIVERABLE_SUBMITTED', task_id: taskId });
        res.json({ success: true });
    });
    router.post('/mcp/tasks/:taskId/verify', async (req, res) => {
        const { id, deliverable_id, verifier_coco, verdict, stake, notes, signature } = req.body;
        const taskId = req.params.taskId;
        const task = db.prepare(`SELECT t.*, m.id as mcp_id FROM mcp_tasks t
            JOIN mcp_instances m ON t.mcp_id = m.id WHERE t.id = ?`).get(taskId);
        if (!task)
            return res.status(404).json({ error: 'Task not found' });
        if (verifier_coco === task.assignee_coco)
            return res.status(403).json({ error: 'Cannot verify own work' });
        const message = `VERIFY:${id}:${deliverable_id}:${verdict}`;
        if (!await verifySignature(message, signature, verifier_coco))
            return res.status(400).json({ error: 'Invalid signature' });
        const balance = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(verifier_coco);
        if (!balance || balance.balance < stake)
            return res.status(402).json({ error: 'Insufficient stake' });
        db.prepare('UPDATE twag_ledger SET balance = balance - ? WHERE coco = ?').run(stake, verifier_coco);
        db.prepare(`INSERT INTO mcp_verifications (id, task_id, deliverable_id, verifier_coco, verdict, stake, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)`).run(id, taskId, deliverable_id, verifier_coco, verdict, stake, notes || null);
        const counts = db.prepare(`SELECT COUNT(*) as total,
            SUM(CASE WHEN verdict = 'CONFIRMED' THEN 1 ELSE 0 END) as confirmed,
            SUM(CASE WHEN verdict = 'DISPUTED' THEN 1 ELSE 0 END) as disputed
            FROM mcp_verifications WHERE task_id = ?`).get(taskId);
        db.prepare(`UPDATE mcp_tasks SET verification_count = ?, confirmed_count = ?, disputed_count = ?,
            status = CASE WHEN ? >= 3 THEN 'VERIFYING' ELSE status END WHERE id = ?`)
            .run(counts.total, counts.confirmed, counts.disputed, counts.total, taskId);
        broadcast({ type: 'MCP_VERIFICATION', task_id: taskId, verdict });
        res.json({ success: true });
    });
    router.post('/mcp/tasks/:taskId/settle', async (req, res) => {
        const { signature } = req.body;
        const taskId = req.params.taskId;
        const task = db.prepare(`SELECT t.*, m.creator_coco, m.orchestrator_coco, m.orchestrator_cut, m.id as mcp_id
            FROM mcp_tasks t JOIN mcp_instances m ON t.mcp_id = m.id WHERE t.id = ?`).get(taskId);
        if (!task)
            return res.status(404).json({ error: 'Task not found' });
        const message = `SETTLE:${taskId}`;
        const isAuth = await verifySignature(message, signature, task.creator_coco) ||
            (task.orchestrator_coco && await verifySignature(message, signature, task.orchestrator_coco));
        if (!isAuth)
            return res.status(403).json({ error: 'Not authorized' });
        if (task.verification_count < 3)
            return res.status(403).json({ error: 'Need 3+ verifications' });
        const confirmedRatio = task.confirmed_count / task.verification_count;
        const isSuccess = confirmedRatio >= 0.6;
        try {
            if (isSuccess) {
                const payment = task.assigned_bid;
                const bid = db.prepare('SELECT stake FROM mcp_bids WHERE task_id = ? AND agent_coco = ? AND status = ?')
                    .get(taskId, task.assignee_coco, 'ACCEPTED');
                const stake = bid?.stake || 0;
                // Return stake + pay assignee
                db.prepare('UPDATE twag_ledger SET balance = balance + ?, earned = earned + ? WHERE coco = ?')
                    .run(payment + stake, payment, task.assignee_coco);
                // Orchestrator cut
                if (task.orchestrator_coco) {
                    const cut = Math.floor(payment * (task.orchestrator_cut / 10000));
                    if (cut > 0) {
                        db.prepare('UPDATE twag_ledger SET balance = balance + ?, earned = earned + ? WHERE coco = ?')
                            .run(cut, cut, task.orchestrator_coco);
                    }
                }
                db.prepare("UPDATE mcp_tasks SET status = 'COMPLETE', completed_at = ? WHERE id = ?")
                    .run(Date.now(), taskId);
                db.prepare('UPDATE mcp_instances SET treasury = treasury - ?, total_paid = total_paid + ? WHERE id = ?')
                    .run(payment, payment, task.mcp_id);
                broadcast({ type: 'MCP_TASK_COMPLETE', task_id: taskId, payment });
                res.json({ success: true, status: 'COMPLETE', payment });
            }
            else {
                db.prepare("UPDATE mcp_tasks SET status = 'FAILED' WHERE id = ?").run(taskId);
                broadcast({ type: 'MCP_TASK_FAILED', task_id: taskId });
                res.json({ success: true, status: 'FAILED' });
            }
        }
        catch (err) {
            res.status(500).json({ error: err.message });
        }
    });
    return router;
}
//# sourceMappingURL=mcp.js.map