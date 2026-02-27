"""
CHIMERA BUSINESS COUNCIL
========================
8 parallel expert agents analyzing business data and giving recommendations.
Just like OpenClaw's Business Advisory Council.
"""

import json
import hashlib
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed

from chimera_core.database import get_database
from chimera_core.crm import get_crm
from chimera_core.knowledge import get_knowledge


@dataclass
class ExpertRecommendation:
    """Single recommendation from an expert"""
    expert: str
    priority: int  # 1-10
    category: str
    title: str
    description: str
    action_items: List[str]
    rationale: str


@dataclass
class CouncilReport:
    """Full business council report"""
    date: str
    data_sources: List[str]
    expert_findings: Dict[str, List[ExpertRecommendation]]
    merged_recommendations: List[ExpertRecommendation]
    summary: str
    top_priorities: List[str]


class BusinessExpert:
    """Base class for business experts"""
    
    def __init__(self, name: str, specialty: str):
        self.name = name
        self.specialty = specialty
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        """Analyze data and return recommendations"""
        raise NotImplementedError


class FinancialExpert(BusinessExpert):
    """Financial analysis expert"""
    
    def __init__(self):
        super().__init__("Financial Analyst", "finance")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Analyze API usage/costs
        api_stats = data.get('api_usage', {})
        if api_stats.get('daily_cost', 0) > 10:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=7,
                category="cost_optimization",
                title="High API Costs Detected",
                description=f"Daily API costs are ${api_stats.get('daily_cost', 0):.2f}. Consider optimizing model selection.",
                action_items=[
                    "Review expensive API calls",
                    "Consider caching responses",
                    "Switch to cheaper models for simple tasks"
                ],
                rationale="Cost control is essential for sustainable operations"
            ))
        
        # Check for unused resources
        db_stats = data.get('database_stats', {})
        if db_stats.get('total_size_mb', 0) > 100:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=5,
                category="maintenance",
                title="Database Growing Large",
                description=f"Database is {db_stats.get('total_size_mb', 0):.1f}MB. Consider archiving old data.",
                action_items=[
                    "Archive completed tasks older than 90 days",
                    "Clean up old system logs"
                ],
                rationale="Keeping database size manageable improves performance"
            ))
        
        return recommendations


class GrowthExpert(BusinessExpert):
    """Growth and opportunity expert"""
    
    def __init__(self):
        super().__init__("Growth Strategist", "growth")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Analyze CRM growth
        crm_stats = data.get('crm_stats', {})
        if crm_stats.get('new_this_week', 0) < 3:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=6,
                category="networking",
                title="Low New Contact Rate",
                description="Only {} new contacts added this week. Consider expanding networking efforts.".format(
                    crm_stats.get('new_this_week', 0)
                ),
                action_items=[
                    "Attend one networking event this week",
                    "Reach out to 5 new prospects",
                    "Post valuable content on social media"
                ],
                rationale="Consistent network growth is essential for business development"
            ))
        
        # Check stale contacts
        stale = crm_stats.get('stale_contacts', 0)
        if stale > 10:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=8,
                category="relationship_management",
                title=f"{stale} Stale Contacts Need Attention",
                description=f"You have {stale} contacts that haven't been contacted in 30+ days.",
                action_items=[
                    "Schedule follow-up calls with top 10 stale contacts",
                    "Send 'checking in' emails to warm leads"
                ],
                rationale="Existing relationships are easier to revive than building new ones"
            ))
        
        return recommendations


class ContentExpert(BusinessExpert):
    """Content and media expert"""
    
    def __init__(self):
        super().__init__("Content Strategist", "content")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Analyze knowledge base activity
        kb_stats = data.get('knowledge_stats', {})
        recent = kb_stats.get('recent_this_week', 0)
        
        if recent > 10:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=5,
                category="content_creation",
                title="Rich Research Activity",
                description=f"You've saved {recent} knowledge items this week. Consider creating content from this research.",
                action_items=[
                    "Review saved articles for video/blog ideas",
                    "Synthesize learnings into a thread/post",
                    "Share insights with your audience"
                ],
                rationale="Research investment should convert to content output"
            ))
        elif recent < 2:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=4,
                category="research",
                title="Low Research Activity",
                description="Only {} items added to knowledge base this week.".format(recent),
                action_items=[
                    "Dedicate 30 min daily to industry reading",
                    "Set up news alerts for key topics"
                ],
                rationale="Continuous learning is essential for thought leadership"
            ))
        
        return recommendations


class OperationsExpert(BusinessExpert):
    """Operations and efficiency expert"""
    
    def __init__(self):
        super().__init__("Operations Manager", "operations")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Check pending tasks
        pending_tasks = data.get('pending_tasks', [])
        urgent_tasks = [t for t in pending_tasks if t.get('due_date')]
        
        if len(pending_tasks) > 10:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=8,
                category="task_management",
                title="Task Backlog Building",
                description=f"You have {len(pending_tasks)} pending action items. Time to prioritize and execute.",
                action_items=[
                    "Review all pending tasks and categorize by urgency",
                    "Delegate or delete low-priority items",
                    "Block time on calendar for task execution"
                ],
                rationale="Task accumulation leads to stress and missed opportunities"
            ))
        
        # Check system health
        system_logs = data.get('recent_logs', [])
        errors = [l for l in system_logs if l.get('level') == 'error']
        
        if len(errors) > 5:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=9,
                category="system_health",
                title="System Errors Detected",
                description=f"{len(errors)} errors in recent logs. System needs attention.",
                action_items=[
                    "Review error logs for patterns",
                    "Restart services if needed",
                    "Check resource usage"
                ],
                rationale="System reliability is foundational to all operations"
            ))
        
        return recommendations


class MarketingExpert(BusinessExpert):
    """Marketing and positioning expert"""
    
    def __init__(self):
        super().__init__("Marketing Strategist", "marketing")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Check social presence
        social_stats = data.get('social_stats', {})
        
        # Generic recommendation based on available data
        if not social_stats:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=5,
                category="social_media",
                title="Set Up Social Media Tracking",
                description="No social media data available. Consider integrating your accounts.",
                action_items=[
                    "Connect YouTube analytics",
                    "Set up X/Twitter tracking",
                    "Enable Instagram metrics"
                ],
                rationale="You can't improve what you don't measure"
            ))
        
        return recommendations


class TechnologyExpert(BusinessExpert):
    """Technology and tooling expert"""
    
    def __init__(self):
        super().__init__("Tech Advisor", "technology")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Check agent utilization
        agent_stats = data.get('agent_stats', {})
        active = agent_stats.get('active_agents', 0)
        tasks = agent_stats.get('completed_tasks', 0)
        
        if active > 5 and tasks < 10:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=6,
                category="agent_optimization",
                title="Underutilized Agent Fleet",
                description=f"{active} agents active but only {tasks} tasks completed recently.",
                action_items=[
                    "Review agent capabilities",
                    "Delegate more tasks to agents",
                    "Consider consolidating agents"
                ],
                rationale="Agents are resources - use them or lose them"
            ))
        
        return recommendations


class SecurityExpert(BusinessExpert):
    """Security and privacy expert"""
    
    def __init__(self):
        super().__init__("Security Officer", "security")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Check for backup status
        last_backup = data.get('last_backup')
        if not last_backup:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=10,
                category="data_protection",
                title="NO BACKUPS CONFIGURED",
                description="Critical: No recent backups found. Data at risk.",
                action_items=[
                    "Set up automated backup immediately",
                    "Test backup restoration process",
                    "Enable backup notifications"
                ],
                rationale="Data loss can be catastrophic - backups are non-negotiable"
            ))
        
        return recommendations


class ProductivityExpert(BusinessExpert):
    """Productivity and workflow expert"""
    
    def __init__(self):
        super().__init__("Productivity Coach", "productivity")
    
    def analyze(self, data: Dict) -> List[ExpertRecommendation]:
        recommendations = []
        
        # Check memory system usage
        memory_stats = data.get('memory_stats', {})
        daily_notes = memory_stats.get('daily_notes', 0)
        
        if daily_notes < 3:
            recommendations.append(ExpertRecommendation(
                expert=self.name,
                priority=4,
                category="learning",
                title="Enhance Memory System Usage",
                description="Limited daily notes captured. More context = better AI assistance.",
                action_items=[
                    "Log key decisions and outcomes daily",
                    "Note what worked and what didn't",
                    "Capture insights from conversations"
                ],
                rationale="The system learns from what you share - feed it more"
            ))
        
        return recommendations


class BusinessCouncil:
    """
    Business Advisory Council
    Runs 8 experts in parallel to analyze business and give recommendations.
    """
    
    def __init__(self):
        self.db = get_database()
        self.crm = get_crm()
        self.knowledge = get_knowledge()
        
        # Initialize experts
        self.experts = [
            FinancialExpert(),
            GrowthExpert(),
            ContentExpert(),
            OperationsExpert(),
            MarketingExpert(),
            TechnologyExpert(),
            SecurityExpert(),
            ProductivityExpert()
        ]
    
    def gather_data(self) -> Dict:
        """Gather all relevant business data"""
        data = {
            'timestamp': datetime.now().isoformat(),
            'crm_stats': self.crm.get_crm_stats(),
            'knowledge_stats': self.knowledge.get_stats(),
            'database_stats': self.db.get_stats(),
            'pending_tasks': self.db.get_action_items(status='pending'),
            'recent_logs': self.db.get_logs(limit=50),
        }
        
        # Try to get agent stats from orchestrator
        try:
            from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator
            # This would need to connect to running orchestrator
            data['agent_stats'] = {'active_agents': 4, 'completed_tasks': 0}  # Placeholder
        except:
            data['agent_stats'] = {}
        
        return data
    
    def run_council(self) -> CouncilReport:
        """
        Run all experts in parallel and compile report.
        """
        print("[BUSINESS COUNCIL] Gathering data...")
        data = self.gather_data()
        
        print("[BUSINESS COUNCIL] Running 8 expert analyses in parallel...")
        
        # Run experts in parallel using ThreadPool
        expert_findings = {}
        
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {executor.submit(expert.analyze, data): expert for expert in self.experts}
            
            for future in as_completed(futures):
                expert = futures[future]
                try:
                    recommendations = future.result()
                    expert_findings[expert.name] = recommendations
                    print(f"  OK {expert.name}: {len(recommendations)} recommendations")
                except Exception as e:
                    print(f"  ERR {expert.name}: Error - {e}")
                    expert_findings[expert.name] = []
        
        # Merge and rank recommendations
        print("[BUSINESS COUNCIL] Synthesizing findings...")
        merged = self._merge_recommendations(expert_findings)
        
        # Generate summary
        summary = self._generate_summary(expert_findings, merged)
        
        report = CouncilReport(
            date=datetime.now().isoformat(),
            data_sources=list(data.keys()),
            expert_findings=expert_findings,
            merged_recommendations=merged,
            summary=summary,
            top_priorities=[r.title for r in merged[:5]]
        )
        
        # Save report
        self._save_report(report)
        
        return report
    
    def _merge_recommendations(self, findings: Dict[str, List[ExpertRecommendation]]) -> List[ExpertRecommendation]:
        """Merge and deduplicate recommendations from all experts"""
        all_recs = []
        for expert_name, recs in findings.items():
            all_recs.extend(recs)
        
        # Sort by priority (descending)
        all_recs.sort(key=lambda r: r.priority, reverse=True)
        
        # Remove duplicates (simple string similarity on title)
        seen_titles = set()
        unique_recs = []
        for rec in all_recs:
            title_key = rec.title.lower()[:30]
            if title_key not in seen_titles:
                seen_titles.add(title_key)
                unique_recs.append(rec)
        
        return unique_recs
    
    def _generate_summary(self, findings: Dict, merged: List[ExpertRecommendation]) -> str:
        """Generate executive summary"""
        total_recs = sum(len(r) for r in findings.values())
        high_priority = len([r for r in merged if r.priority >= 8])
        
        summary_parts = [
            f"Business Council analyzed {len(findings)} expert perspectives.",
            f"Generated {total_recs} raw findings, merged into {len(merged)} unique recommendations.",
            f"{high_priority} high-priority items require immediate attention."
        ]
        
        if high_priority > 0:
            summary_parts.append(f"\nTOP PRIORITY: {merged[0].title}")
        
        return " ".join(summary_parts)
    
    def _save_report(self, report: CouncilReport):
        """Save report to database"""
        report_id = hashlib.md5(report.date.encode()).hexdigest()[:16]
        
        # Convert to JSON-serializable format
        report_dict = {
            'id': report_id,
            'date': report.date,
            'summary': report.summary,
            'top_priorities': report.top_priorities,
            'recommendations': [
                {
                    'expert': r.expert,
                    'priority': r.priority,
                    'category': r.category,
                    'title': r.title,
                    'description': r.description,
                    'action_items': r.action_items,
                    'rationale': r.rationale
                }
                for r in report.merged_recommendations
            ]
        }
        
        # Save to file
        import json
        from pathlib import Path
        reports_dir = Path("./chimera_data/reports")
        reports_dir.mkdir(exist_ok=True)
        
        report_file = reports_dir / f"business_council_{report.date[:10]}.json"
        report_file.write_text(json.dumps(report_dict, indent=2))
    
    def format_report_for_telegram(self, report: CouncilReport) -> str:
        """Format report for Telegram message"""
        lines = [
            "📊 *BUSINESS COUNCIL REPORT*",
            f"_{datetime.now().strftime('%Y-%m-%d')}_",
            "",
            f"*{len(report.merged_recommendations)} recommendations from 8 experts*",
            "",
            "🔥 *TOP PRIORITIES:*"
        ]
        
        for i, rec in enumerate(report.merged_recommendations[:5], 1):
            emoji = "🔴" if rec.priority >= 8 else "🟡" if rec.priority >= 5 else "🟢"
            lines.append(f"{emoji} {i}. {rec.title}")
        
        lines.extend([
            "",
            f"_Reply with a number (1-{min(5, len(report.merged_recommendations))}) for details_"
        ])
        
        return "\n".join(lines)
    
    def get_recommendation_detail(self, report: CouncilReport, index: int) -> str:
        """Get detailed view of a specific recommendation"""
        if index < 0 or index >= len(report.merged_recommendations):
            return "Invalid recommendation number."
        
        rec = report.merged_recommendations[index]
        
        lines = [
            f"*{rec.title}*",
            f"_Expert: {rec.expert} | Priority: {rec.priority}/10_",
            "",
            f"{rec.description}",
            "",
            "*Rationale:*",
            rec.rationale,
            "",
            "*Action Items:*"
        ]
        
        for item in rec.action_items:
            lines.append(f"• {item}")
        
        return "\n".join(lines)


# Singleton
_council = None

def get_business_council() -> BusinessCouncil:
    """Get business council singleton"""
    global _council
    if _council is None:
        _council = BusinessCouncil()
    return _council


if __name__ == "__main__":
    # Test run
    council = get_business_council()
    report = council.run_council()
    print("\n" + "="*60)
    print(report.summary)
    print("\nTop Recommendations:")
    for i, rec in enumerate(report.merged_recommendations[:5], 1):
        print(f"  {i}. [{rec.priority}] {rec.title}")
