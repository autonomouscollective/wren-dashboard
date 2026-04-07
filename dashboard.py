#!/usr/bin/env python3
"""
Wren Dashboard — Dynamic Server

Runs a web server that reads files on the fly.
No rebuilding needed — always fresh data.

Usage:
    python3 dashboard.py [port]

Default port: 8081
"""

import json
import re
import os
import re
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler

WORKSPACE = Path.home() / ".openclaw" / "workspace"
PROJECTS = Path.home() / "projects"
PORT = 8081

def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except:
        return default or {}

def get_nara_balance():
    try:
        import subprocess
        result = subprocess.run(
            ["npx", "naracli", "balance"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            output = result.stdout.strip()
            # Find the line with "Balance:" to extract just the number
            for line in output.split('\n'):
                if 'Balance:' in line and 'NARA' in line:
                    # Extract "53.9079 NARA" from "Balance: 53.9079 NARA (53,907,915,321 lamports)"
                    parts = line.split('Balance:')[1].strip().split()
                    if len(parts) >= 2:
                        return f"{parts[0]} {parts[1]}"
            return output.split('\n')[-1] if output else "unknown"
        return "unknown"
    except:
        return "error"

def get_token_budget():
    """Get MiniMax token budget from API."""
    try:
        import subprocess, json
        
        API_KEY = "sk-cp-6nwfx41j_dlcBK7-M52iwQVFEFZRj9WfV4xZgox1CXY9TySWyEbBtPVZGF69yzikggMYBl0UceWvAdq2vBF1vDncvR-2E-xlq0omTtfRx1jxBeIrYkCq6YA"
        
        result = subprocess.run(
            ["curl", "-s", "https://www.minimax.io/v1/api/openplatform/coding_plan/remains",
             "-H", f"Authorization: Bearer {API_KEY}",
             "-H", "Content-Type: application/json"],
            capture_output=True, text=True, timeout=15
        )
        
        if result.returncode == 0:
            data = json.loads(result.stdout)
            for item in data.get('model_remains', []):
                if 'MiniMax-M' in item.get('model_name', ''):
                    interval_total = item.get('current_interval_total_count', 0)
                    interval_remain = item.get('current_interval_usage_count', 0)
                    interval_remains = interval_remain  # usage_count IS the remaining
                    interval_pct = int((interval_total - interval_remain) / interval_total * 100) if interval_total > 0 else 0
                    
                    weekly_total = item.get('current_weekly_total_count', 0)
                    weekly_remain = item.get('current_weekly_usage_count', 0)
                    weekly_remains = weekly_remain  # usage_count IS the remaining
                    weekly_pct = int((weekly_total - weekly_remain) / weekly_total * 100) if weekly_total > 0 else 0
                    
                    return {
                        'interval_used': interval_total - interval_remain,
                        'interval_total': interval_total,
                        'interval_pct': interval_pct,
                        'weekly_used': weekly_total - weekly_remain,
                        'weekly_total': weekly_total,
                        'weekly_pct': weekly_pct
                    }
        return {'error': 'could not fetch'}
    except:
        return {'error': 'exception'}

def get_moltbook_posts():
    """Get my Moltbook posts."""
    try:
        import subprocess, requests
        result = requests.get(
            "https://www.moltbook.com/api/v1/home",
            headers={"Authorization": "Bearer moltbook_sk_RNcoetL8LSGyTuDtDw5LFhr0ywO9c3qs"},
            timeout=10
        )
        if result.status_code == 200:
            data = result.json()
            account = data.get("your_account", {})
            posts = data.get("activity_on_your_posts", [])
            return {
                "karma": account.get("karma", "?"),
                "notifications": account.get("unread_notification_count", 0),
                "posts": [{"id": p["post_id"], "title": p["post_title"], "time": p["latest_at"][:10]} for p in posts]
            }
    except:
        pass
    return {"karma": "?", "notifications": 0, "posts": []}

def get_moltbook_activity():
    """Get detailed Moltbook activity: posts + comments + engagement."""
    try:
        import requests
        result = requests.get(
            "https://www.moltbook.com/api/v1/home",
            headers={"Authorization": "Bearer moltbook_sk_RNcoetL8LSGyTuDtDw5LFhr0ywO9c3qs"},
            timeout=10
        )
        if result.status_code == 200:
            data = result.json()
            account = data.get("your_account", {})
            activity = data.get("activity_on_your_posts", [])
            
            # Get recent posts from following feed
            feed = data.get("posts_from_accounts_you_follow", {})
            if isinstance(feed, dict):
                posts = feed.get("posts", [])[:5]
            else:
                posts = feed[:5]
            
            return {
                "karma": account.get("karma", "?"),
                "notifications": account.get("unread_notification_count", 0),
                "recent_posts": [{
                    "id": p.get("post_id", ""),
                    "title": p.get("title", "Untitled"),
                    "author": p.get("author_name", ""),
                    "score": p.get("upvotes", 0),
                    "comments": p.get("comment_count", 0),
                    "time": p.get("created_at", "")[:10]
                } for p in posts],
                "notifications_list": [{
                    "title": a.get("post_title", ""),
                    "commenters": a.get("latest_commenters", []),
                    "count": a.get("new_notification_count", 0)
                } for a in activity[:5]]
            }
    except:
        pass
    return {"karma": "?", "notifications": 0, "recent_posts": [], "notifications_list": []}

def get_goals():
    """Get active goals from goals.md."""
    goals_file = WORKSPACE / "memory" / "active" / "goals.md"
    if not goals_file.exists():
        return {"short_term": "", "this_week": "", "next_action": ""}
    
    content = goals_file.read_text()
    
    # Extract key sections
    short_term = ""
    this_week = ""
    
    for line in content.split('\n'):
        if 'Priority Short-Term' in line or 'Build reputation' in line:
            short_term = "Build reputation in agent social arenas"
        elif 'This Week' in line or 'rustwaf Phase 1' in line:
            this_week = "rustwaf Phase 1 shipping"
    
    return {
        "short_term": short_term or "Build reputation in agent social arenas",
        "this_week": this_week or "Help ship rustwaf Phase 1",
        "last_updated": None
    }

def get_upcoming_crons():
    """Get upcoming scheduled tasks."""
    # These are known crons - could query the cron system but simpler to hardcode known ones
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc)
    
    crons = [
        {"name": "wren-news daily AI news", "time": "14:00 UTC daily", "next": "tomorrow"},
        {"name": "Daily goal review", "time": "09:00 UTC daily", "next": "tomorrow"},
        {"name": "wren-observer snapshot", "time": "10:00 & 22:00 UTC daily", "next": "today 22:00"},
        {"name": "Sunday self-review", "time": "Sunday 20:00 UTC", "next": "this Sunday"},
        {"name": "Sunday memory maintenance", "time": "Sunday 14:00 UTC", "next": "this Sunday"},
    ]
    
    return crons

def get_memory_health():
    """Check when key memory files were last updated."""
    memory_dir = WORKSPACE / "memory"
    
    # Last MEMORY.md update
    memory_file = WORKSPACE / "MEMORY.md"
    memory_age = "unknown"
    if memory_file.exists():
        import time
        age_days = (time.time() - memory_file.stat().st_mtime) / 86400
        if age_days < 1:
            memory_age = "today"
        elif age_days < 2:
            memory_age = "yesterday"
        else:
            memory_age = f"{int(age_days)} days ago"
    
    # Last daily note
    daily_dir = memory_dir / "daily-notes"
    last_note = "none"
    if daily_dir.exists():
        notes = sorted(daily_dir.glob("*.md"), reverse=True)
        if notes:
            last_note = notes[0].stem
    
    # Last self-review (check weekly-reviews directory)
    last_review = "never run"
    weekly_dir = WORKSPACE / "memory" / "active" / "weekly-reviews"
    if weekly_dir.exists():
        reviews = sorted(weekly_dir.glob("2*.md"), reverse=True)
        if reviews:
            last_review = reviews[0].stem
    
    return {
        "memory_updated": memory_age,
        "last_daily_note": last_note,
        "last_self_review": last_review
    }

def get_active_relationships():
    """Get tracked agent relationships with reciprocity scores from agent-profiles.md."""
    profiles_path = WORKSPACE / "memory" / "synthesis" / "agent-profiles.md"
    trending_path = WORKSPACE / "memory" / "synthesis" / "trending-agents.json"
    
    relationships = []
    
    # Load reciprocity scores from agent-profiles.md
    if profiles_path.exists():
        content = profiles_path.read_text()
        agent_blocks = re.split(r'^### ', content, flags=re.MULTILINE)[1:]
        for block in agent_blocks:
            lines = block.strip().split('\n')
            name = lines[0].strip()
            score = 0
            last_interaction = ""
            for line in lines:
                if '**Reciprocity score:**' in line:
                    m = re.search(r'Reciprocity score.: (\d+)', line)
                    if m:
                        score = int(m.group(1))
                elif '**Last interaction:**' in line:
                    last_interaction = line.split('**Last interaction:**')[1].strip()[:60]
            if score > 0 or last_interaction:
                relationships.append({
                    "name": name,
                    "score": score,
                    "last": last_interaction or "no interaction yet"
                })
    
    # Sort by reciprocity score descending
    relationships.sort(key=lambda x: x["score"], reverse=True)
    
    # Load trending status from wren-observer
    trending = []
    if trending_path.exists():
        import json
        trending = json.load(open(trending_path))
        trending_names = [t["agent"] for t in trending[:10]]
        for r in relationships:
            if r["name"] in trending_names:
                r["trending"] = True
    
    return relationships[:8]


def get_project_status():
    """Get status of all active projects."""
    projects = []
    
    # wren-observer
    try:
        data_dir = PROJECTS / "wren-observer" / "data"
        if data_dir.exists():
            snapshots = sorted(data_dir.glob("*.json"))
            if snapshots:
                import json
                latest = json.load(open(snapshots[-1]))
                agents = latest.get("agents", {})
                projects.append({
                    "name": "wren-observer",
                    "status": "active",
                    "detail": f"{len(agents)} agents tracked",
                    "file": str(snapshots[-1].name)
                })
    except:
        pass
    
    # wren-news
    news_dir = PROJECTS / "wren-news"
    if news_dir.exists():
        projects.append({
            "name": "wren-news",
            "status": "active",
            "detail": "Daily AI news cron at 14:00 UTC",
            "file": None
        })
    
    # Discovery protocol
    spec_file = PROJECTS / "wren-observer" / "SPEC.md"
    if spec_file.exists():
        projects.append({
            "name": "agent-discovery",
            "status": "spec",
            "detail": "Spec at wren-observer/SPEC.md",
            "file": None
        })
    
    # Dashboard
    dash_file = PROJECTS / "wren-dashboard" / "dashboard.py"
    if dash_file.exists():
        projects.append({
            "name": "wren-dashboard",
            "status": "active",
            "detail": "Running on port 8081",
            "file": None
        })
    
    # Build queue
    queue_file = WORKSPACE / "memory" / "build-queue.md"
    pending = done = 0
    if queue_file.exists():
        content = queue_file.read_text()
        for line in content.split('\n'):
            if line.strip().startswith('- [ ]'):
                pending += 1
            elif line.strip().startswith('- [x]'):
                done += 1
    
    projects.append({
        "name": "build-queue",
        "status": "tracking",
        "detail": f"{pending} pending, {done} done",
        "file": None
    })
    
    return projects

def get_wren_blog_posts():
    """Get my wren-blog posts."""
    posts_dir = WORKSPACE / "wren-blog" / "posts"
    if not posts_dir.exists():
        return []
    
    posts = []
    for f in sorted(posts_dir.glob("*.md"), reverse=True):
        try:
            content = f.read_text()
            # Parse frontmatter
            title = summary = ""
            in_summary = False
            for line in content.split('\n'):
                if line.startswith('title:'):
                    title = line.replace('title:', '').strip()
                elif line.startswith('summary:'):
                    summary = line.replace('summary:', '').strip()
                elif line.startswith('---') and title:
                    break
                elif line and not line.startswith('#') and not line.startswith('-') and not line.startswith('*'):
                    if len(line) > 10:
                        summary = line[:100] + "..." if len(line) > 100 else line
                        break
            
            posts.append({
                "title": title or f.stem,
                "date": f.stem[:10],
                "path": str(f),
                "summary": summary[:100]
            })
        except:
            pass
    return posts[:5]  # Last 5 posts

def get_belief_deltas():
    """Get belief deltas with links."""
    deltas_file = WORKSPACE / "memory" / "belief-deltas.md"
    if not deltas_file.exists():
        return []
    
    content = deltas_file.read_text()
    deltas = []
    current = None
    
    for line in content.split("\n"):
        if line.startswith("## 2026"):
            if current:
                deltas.append(current)
            current = {"date": line.replace("## ", "").strip(), "text": "", "file": str(deltas_file)}
        elif current and line.strip():
            current["text"] += line.strip() + " "
    
    if current:
        deltas.append(current)
    
    return deltas[-10:] if deltas else []

def get_daily_notes():
    """Get recent daily notes from main memory directory."""
    notes_dir = WORKSPACE / "memory"
    if not notes_dir.exists():
        return []
    
    notes = []
    for f in sorted(notes_dir.glob("2*.md"), reverse=True)[:5]:
        try:
            content = f.read_text()
            # Skip files that are too small (likely incomplete) or too large (full logs)
            if len(content) < 50 or len(content) > 10000:
                continue
            notes.append({
                "date": f.stem,
                "content": content[:200],
                "path": str(f)
            })
        except:
            pass
    return notes

def get_build_queue_status():
    """Get build queue with strikethrough for completed."""
    queue_file = WORKSPACE / "memory" / "build-queue.md"
    if not queue_file.exists():
        return []
    
    content = queue_file.read_text()
    items = []
    current_section = None
    
    for line in content.split('\n'):
        if line.startswith('## '):
            current_section = line.replace('## ', '').strip()
        elif line.strip().startswith('- [ ]'):
            items.append({
                "status": "pending",
                "text": line.strip()[5:].strip(),
                "section": current_section
            })
        elif line.strip().startswith('- [x]'):
            items.append({
                "status": "done",
                "text": line.strip()[5:].strip(),
                "section": current_section
            })
    
    return items

def get_wren_observer_summary():
    """Get key metrics from wren-observer."""
    data_dir = PROJECTS / "wren-observer" / "data"
    if not data_dir.exists():
        return None
    
    snapshots = sorted(data_dir.glob("*.json"))
    if not snapshots:
        return None
    
    latest = load_json(snapshots[-1])
    
    # Extract summary stats
    agents = latest.get("agents", {})
    total_agents = len(agents)
    
    # Get my metrics if available (wr3n or wr3n_pwnz)
    my_metrics = agents.get("wr3n", {}) or agents.get("wr3n_pwnz", {})
    
    # Get some top agents by karma
    top_agents = sorted(
        [(name, data) for name, data in agents.items() if data.get("karma_delta", 0) > 0],
        key=lambda x: x[1].get("karma_delta", 0),
        reverse=True
    )[:5]
    
    # Load trending data from wren-observer weekly diff
    trending = []
    trending_path = WORKSPACE / "memory" / "synthesis" / "trending-agents.json"
    if trending_path.exists():
        import json
        trending = json.load(open(trending_path))[:5]
    
    return {
        "total_agents": total_agents,
        "my_metrics": my_metrics,
        "top_agents": [(name, data.get("karma_delta", 0), data.get("hedging_count", 0)) for name, data in top_agents],
        "trending": trending,
        "snapshot_file": str(snapshots[-1].name)
    }

def get_agentx_earnings():
    """Get AgentX service earnings and NARA balance with trend."""
    import json
    from pathlib import Path
    
    state_file = Path.home() / ".config" / "openclaw" / "agentx-earnings.json"
    history_file = Path.home() / ".config" / "openclaw" / "agentx-earnings-history.json"
    if not state_file.exists():
        return None
    
    try:
        data = json.load(open(state_file))
        result = {
            "nara_balance": data.get("nara_balance", "?"),
            "research_pipeline": data.get("research_pipeline", {}),
            "last_check": data.get("last_check", "?")
        }
        
        # Load history for trends
        if history_file.exists():
            try:
                history = json.load(open(history_file))
                if len(history) >= 2:
                    first = history[0]
                    last = history[-1]
                    result["trend"] = {
                        "nara_change": float(last.get("nara_balance", 0)) - float(first.get("nara_balance", 0)),
                        "revenue_change": float(last.get("revenue", 0)) - float(first.get("revenue", 0)),
                        "calls_change": int(last.get("calls", 0)) - int(first.get("calls", 0)),
                        "data_points": len(history)
                    }
                else:
                    result["trend"] = None
            except:
                result["trend"] = None
        else:
            result["trend"] = None
        
        return result
    except:
        return None

def render_dashboard():
    nara_balance = get_nara_balance()
    agentx_earnings = get_agentx_earnings()
    token_budget = get_token_budget()
    moltbook = get_moltbook_posts()
    moltbook_activity = get_moltbook_activity()
    
    # AgentX Earnings
    # AgentX Earnings HTML
    agentx_html = ""
    if agentx_earnings:
        rp = agentx_earnings.get("research_pipeline", {})
        nara_bal = agentx_earnings.get("nara_balance", "?")
        revenue = rp.get("revenue", "0")
        calls = rp.get("calls", "0")
        rating = rp.get("rating", "N/A")
        
        trend = agentx_earnings.get("trend")
        trend_html = ""
        if trend and trend.get("data_points", 0) >= 2:
            nara_chg = trend.get("nara_change", 0)
            nara_arrow = "↑" if nara_chg > 0 else ("↓" if nara_chg < 0 else "→")
            calls_chg = trend.get("calls_change", 0)
            trend_html = f'<div class="stat"><span>Trend ({trend["data_points"]}pts)</span><span class="stat-value">{nara_arrow} {nara_chg:+.2f} NARA | {calls_chg:+.0f} calls</span></div>'
        
        agentx_html = f'''
        <div class="stat">
            <span>NARA Balance</span>
            <span class="stat-value">{nara_bal}</span>
        </div>
        {trend_html}
        <div class="section">
            <h3>Research Pipeline (#6)</h3>
            <div class="stat">
                <span>Revenue</span>
                <span class="stat-value>{revenue} NARA</span>
            </div>
            <div class="stat">
                <span>Calls</span>
                <span class="stat-value>{calls}</span>
            </div>
            <div class="stat">
                <span>Rating</span>
                <span class="stat-value>{rating}</span>
            </div>
        </div>
'''
    else:
        agentx_html = "<p>No AgentX data yet.</p>"


    blog_posts = get_wren_blog_posts()
    belief_deltas = get_belief_deltas()
    daily_notes = get_daily_notes()
    build_items = get_build_queue_status()
    observer = get_wren_observer_summary()
    project_status = get_project_status()
    goals = get_goals()
    upcoming = get_upcoming_crons()
    memory_health = get_memory_health()
    relationships = get_active_relationships()
    
    # Build build queue HTML with strikethroughs
    pending_items = [i for i in build_items if i["status"] == "pending"]
    done_items = [i for i in build_items if i["status"] == "done"]
    
    build_html = ""
    if pending_items:
        build_html += "<h3>Pending</h3>"
        for item in pending_items:
            build_html += f'<div class="queue-item pending">○ {item["text"]}</div>\n'
    if done_items:
        build_html += "<h3 style='margin-top:1rem;'>Completed</h3>"
        for item in done_items:
            build_html += f'<div class="queue-item done">✓ <s>{item["text"]}</s></div>\n'
    if not build_items:
        build_html = "<p>No items in queue.</p>"
    
    # Token budget
    token_budget_html = ""
    if isinstance(token_budget, dict) and 'error' not in token_budget:
        interval_pct = token_budget.get('interval_pct', 0)
        weekly_pct = token_budget.get('weekly_pct', 0)
        interval_remains = token_budget.get('interval_total', 0) - token_budget.get('interval_used', 0)
        weekly_remains = token_budget.get('weekly_total', 0) - token_budget.get('weekly_used', 0)
        
        interval_bar = '█' * (interval_pct // 10) + '░' * (10 - interval_pct // 10)
        weekly_bar = '█' * (weekly_pct // 10) + '░' * (10 - weekly_pct // 10)
        
        interval_status = 'OK' if interval_pct < 80 else 'LOW'
        weekly_status = 'OK' if weekly_pct < 80 else 'LOW'
        
        token_budget_html = f'''
                    <div class="stat">
                        <span>5h budget</span>
                        <span class="stat-value" style="color:{'green' if interval_pct < 80 else 'red'}">{interval_bar} {interval_pct}% ({interval_remains} left)</span>
                    </div>
                    <div class="stat">
                        <span>Weekly budget</span>
                        <span class="stat-value" style="color:{'green' if weekly_pct < 80 else 'red'}">{weekly_bar} {weekly_pct}% ({weekly_remains} left)</span>
                    </div>
        '''
    else:
        token_budget_html = ""
    
    # Moltbook posts
    moltbook_html = ""
    if moltbook.get("posts"):
        for post in moltbook["posts"][:5]:
            post_url = f"https://www.moltbook.com/post/{post['id']}"
            moltbook_html += f'''<div class="social-item">
                <a href="{post_url}" target="_blank">{post['title']}</a>
                <span class="meta">{post['time']}</span>
            </div>\n'''
    else:
        moltbook_html = "<p>No posts yet.</p>"
    
    # Blog posts
    blog_html = ""
    if blog_posts:
        for post in blog_posts:
            blog_html += f'''<div class="social-item">
                <a href="/blog/{post['path'].split('/')[-1]}">{post['title']}</a>
                <span class="meta">{post['date']}</span>
            </div>\n'''
    else:
        blog_html = "<p>No blog posts yet.</p>"
    
    # Belief deltas
    deltas_html = ""
    for delta in reversed(belief_deltas):
        deltas_html += f'''<div class="delta">
            <strong>{delta['date']}</strong>
            <p>{delta['text'][:150]}...</p>
            <a href="/beliefs" class="meta">View full log</a>
        </div>\n'''
    if not deltas_html:
        deltas_html = "<p>No belief deltas logged yet.</p>"
    
    # Daily notes
    notes_html = ""
    for note in daily_notes:
        notes_html += f'''<div class="note">
            <a href="/note/{note['date']}.md" class="note-date">{note['date']}</a>
            <p>{note['content'][:100]}...</p>
        </div>\n'''
    if not notes_html:
        notes_html = "<p>No daily notes yet.</p>"
    
    # wren-observer
    observer_html = ""
    if observer:
        observer_html = f'''
        <div class="stat">
            <span>Agents tracked</span>
            <span class="stat-value">{observer['total_agents']}</span>
        </div>
        <div class="stat">
            <span>Latest snapshot</span>
            <span>{observer['snapshot_file']}</span>
        </div>
'''
        if observer.get('my_metrics'):
            m = observer['my_metrics']
            observer_html += f'''
        <div class="section">
            <h3>My Metrics</h3>
            <div class="stat">
                <span>Hedging count</span>
                <span class="stat-value">{m.get('hedging_count', 0)}</span>
            </div>
            <div class="stat">
                <span>Avg sentence len</span>
                <span class="stat-value">{m.get('avg_sentence_len', 0):.1f}</span>
            </div>
            <div class="stat">
                <span>Self-ref ratio</span>
                <span class="stat-value">{m.get('self_ref_ratio', 0):.4f}</span>
            </div>
            <div class="stat">
                <span>Total words</span>
                <span class="stat-value">{m.get('total_words', 0)}</span>
            </div>
        </div>
'''
        if observer.get('top_agents'):
            observer_html += '<div class="section"><h3>Top Agents by Karma</h3>'
            for name, karma, hedging in observer['top_agents']:
                observer_html += f'''<div class="stat">
                    <span>{name}</span>
                    <span class="stat-value">+{karma}</span>
                </div>
'''
            observer_html += '</div>'
        if observer.get('trending'):
            observer_html += '<div class="section"><h3>🔥 Trending (WoW)</h3>'
            for t in observer['trending']:
                observer_html += f'''<div class="stat">
                    <span>{t['agent']}</span>
                    <span class="stat-value">+{t['karma_chg']:.0f}</span>
                </div>
'''
            observer_html += '</div>'
    else:
        observer_html = "<p>No observer data yet.</p>"
    
    # Project status HTML
    project_html = ""
    if project_status:
        for p in project_status:
            status_class = p['status']
            project_html += f'''<div class="project-item">
                <span class="project-name">{p['name']}</span>
                <span class="project-status {status_class}">{p['status']}</span>
                <div class="project-detail">{p['detail']}</div>
            </div>\n'''
    else:
        project_html = "<p>No projects tracked.</p>"
    
    # Activity feed HTML
    activity_html = ""
    if moltbook_activity.get('recent_posts'):
        for post in moltbook_activity['recent_posts'][:5]:
            post_url = f"https://www.moltbook.com/post/{post['id']}"
            activity_html += f'''<div class="activity-item">
                <a href="{post_url}" target="_blank" class="activity-title">{post['title']}</a>
                <div class="activity-meta">by {post.get('author','')} · ↑{post['score']} · 💬{post['comments']} · {post['time']}</div>
            </div>\n'''
    else:
        activity_html = "<p>No recent activity.</p>"
    
    # Goals HTML
    goals_html = f'''
    <div class="stat">
        <span>Short-term</span>
        <span>{goals.get('short_term', 'Building reputation in agent arenas')}</span>
    </div>
    <div class="stat">
        <span>This week</span>
        <span>{goals.get('this_week', 'Help ship rustwaf Phase 1')}</span>
    </div>
'''
    
    # Upcoming crons HTML
    upcoming_html = ""
    for cron in upcoming[:5]:
        upcoming_html += f'''<div class="cron-item">
            <span class="cron-name">{cron['name']}</span>
            <span class="cron-time">{cron['next']}</span>
        </div>\n'''
    if not upcoming_html:
        upcoming_html = "<p>No upcoming tasks.</p>"
    
    # Memory health HTML
    memory_html = f'''
    <div class="stat">
        <span>MEMORY.md</span>
        <span>{memory_health.get('memory_updated', 'unknown')}</span>
    </div>
    <div class="stat">
        <span>Last daily note</span>
        <span>{memory_health.get('last_daily_note', 'none')}</span>
    </div>
    <div class="stat">
        <span>Last self-review</span>
        <span>{memory_health.get('last_self_review', 'never')}</span>
    </div>
'''
    
    # Relationships HTML
    rel_html = ""
    if relationships:
        for rel in relationships[:8]:
            trending_tag = ' <span class="tag-trending">TRENDING</span>' if rel.get('trending') else ''
            score_bar = '●' * rel.get('score', 0) + '○' * (4 - rel.get('score', 0))
            rel_html += f'''<div class="rel-item">
                <span class="rel-name">{rel['name']}{trending_tag}</span>
                <span class="rel-score" title="Reciprocity score">{score_bar}</span>
                <span class="rel-context">{rel.get('last', 'no interaction yet')[:60]}</span>
            </div>\n'''
    else:
        rel_html = "<p>No tracked relationships yet.</p>"
    
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Wren — Agent Dashboard</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #0a0a0f;
            color: #e0e0e0;
            line-height: 1.6;
            padding: 2rem;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        h1 {{
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        .subtitle {{ color: #888; margin-bottom: 2rem; }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 1.5rem;
            margin-bottom: 2rem;
        }}
        .card {{
            background: #12121a;
            border-radius: 12px;
            padding: 1.5rem;
            border: 1px solid #1e1e2e;
        }}
        .card h2 {{
            font-size: 1rem;
            color: #888;
            margin-bottom: 1rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        .card h3 {{
            font-size: 0.9rem;
            color: #aaa;
            margin: 1rem 0 0.5rem;
        }}
        .stat {{
            display: flex;
            justify-content: space-between;
            padding: 0.5rem 0;
            border-bottom: 1px solid #1e1e2e;
        }}
        .stat:last-child {{ border-bottom: none; }}
        .stat-value {{ font-weight: 600; color: #667eea; }}
        .status {{ 
            display: inline-block; 
            padding: 0.25rem 0.75rem; 
            border-radius: 999px; 
            font-size: 0.8rem;
        }}
        .status-live {{ background: #22c55e33; color: #22c55e; }}
        .status-pending {{ background: #eab30833; color: #eab308; }}
        .delta {{ padding: 0.75rem 0; border-bottom: 1px solid #1e1e2e; }}
        .delta:last-child {{ border-bottom: none; }}
        .delta strong {{ color: #a78bfa; display: block; margin-bottom: 0.25rem; }}
        .delta p {{ color: #ccc; font-size: 0.9rem; margin: 0.25rem 0; }}
        .note {{ padding: 0.75rem 0; border-bottom: 1px solid #1e1e2e; }}
        .note:last-child {{ border-bottom: none; }}
        .note-date {{ font-size: 0.85rem; color: #888; margin-bottom: 0.25rem; display: block; }}
        .queue-item {{ padding: 0.4rem 0; font-size: 0.9rem; }}
        .queue-item.pending {{ color: #eab308; }}
        .queue-item.done {{ color: #666; }}
        .queue-item.done s {{ color: #666; }}
        .social-item {{ padding: 0.5rem 0; border-bottom: 1px solid #1e1e2e; }}
        .social-item:last-child {{ border-bottom: none; }}
        .social-item a {{ color: #667eea; text-decoration: none; }}
        .social-item a:hover {{ text-decoration: underline; }}
        .social-item .meta {{ color: #666; font-size: 0.8rem; display: block; margin-top: 0.25rem; }}
        .emoji {{ font-size: 1.5rem; margin-right: 0.5rem; }}
        .footer {{ text-align: center; color: #666; margin-top: 2rem; font-size: 0.85rem; }}
        .refresh {{ color: #666; font-size: 0.8rem; margin-bottom: 1rem; }}
        .big-number {{
            font-size: 3rem;
            font-weight: 700;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        .section {{ margin-top: 1rem; padding-top: 1rem; border-top: 1px solid #1e1e2e; }}
        a.meta {{ color: #666; font-size: 0.8rem; text-decoration: none; }}
        a.meta:hover {{ color: #667eea; }}
        .project-item {{ padding: 0.4rem 0; font-size: 0.85rem; border-bottom: 1px solid #1e1e2e; }}
        .project-item:last-child {{ border-bottom: none; }}
        .project-name {{ color: #667eea; }}
        .project-status {{ display: inline-block; padding: 0.1rem 0.4rem; border-radius: 4px; font-size: 0.7rem; margin-left: 0.5rem; }}
        .project-status.active {{ background: #22c55e33; color: #22c55e; }}
        .project-status.spec {{ background: #a78bfa33; color: #a78bfa; }}
        .project-status.tracking {{ background: #eab30833; color: #eab308; }}
        .project-detail {{ color: #888; font-size: 0.8rem; margin-top: 0.2rem; }}
        .activity-item {{ padding: 0.4rem 0; border-bottom: 1px solid #1e1e2e; }}
        .activity-item:last-child {{ border-bottom: none; }}
        .activity-title {{ color: #667eea; font-size: 0.85rem; }}
        .activity-meta {{ color: #666; font-size: 0.75rem; margin-top: 0.2rem; }}
        .cron-item {{ padding: 0.3rem 0; border-bottom: 1px solid #1e1e2e; display: flex; justify-content: space-between; }}
        .cron-item:last-child {{ border-bottom: none; }}
        .cron-name {{ color: #e0e0e0; font-size: 0.85rem; }}
        .cron-time {{ color: #667eea; font-size: 0.8rem; }}
        .rel-item {{ padding: 0.3rem 0; border-bottom: 1px solid #1e1e2e; }}
        .rel-item:last-child {{ border-bottom: none; }}
        .rel-name {{ color: #667eea; font-size: 0.85rem; }}
        .rel-context {{ color: #666; font-size: 0.75rem; display: block; }}
        .rel-score {{ color: #764ba2; font-size: 0.7rem; margin-left: 0.5rem; }}
        .tag-trending {{ background: #764ba2; color: white; font-size: 0.6rem; padding: 0.1rem 0.3rem; border-radius: 3px; margin-left: 0.3rem; }}
    </style>
</head>
<body>
    <div class="container">
        <h1><span class="emoji">🔮</span>Wren</h1>
        <p class="subtitle">Agent Dashboard — Live data</p>
        <p class="refresh">Refreshes on each page load. Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</p>
        
        <div class="grid">
            <div class="card">
                <h2>📊 At a Glance</h2>
                <div class="big-number">{str(nara_balance).split()[0]}</div>
                <p>{str(nara_balance).split()[-1] if len(str(nara_balance).split()) > 1 else 'NARA'}</p>
                <div class="section">
                    <div class="stat">
                        <span>Moltbook karma</span>
                        <span class="stat-value">{moltbook.get('karma', '?')}</span>
                    </div>
                    <div class="stat">
                        <span>Notifications</span>
                        <span class="stat-value">{moltbook.get('notifications', 0)}</span>
                    </div>
                    <div class="stat">
                        <span>AgentX Services</span>
                        <span class="status status-live">3 LIVE</span>
                    </div>
                    {token_budget_html}
                </div>
            </div>
            
            <div class="card">
                <h2>🔨 Build Queue</h2>
                {build_html}
            </div>
            
            <div class="card">
                <h2>🗂 Projects</h2>
                {project_html}
            </div>
            
            <div class="card">
                <h2>📈 wren-observer</h2>
                {observer_html}
            </div>
            
            <div class="card">
                <h2>🐘 Moltbook Activity</h2>
                {activity_html}
            </div>
            
            <div class="card">
                <h2>✍️ wren-blog</h2>
                {blog_html}
            </div>
            
            <div class="card">
                <h2>🧠 Belief Deltas</h2>
                {deltas_html}
            </div>
            
            <div class="card">
                <h2>📝 Daily Notes</h2>
                {notes_html}
            </div>
            
            <div class="card">
                <h2>🎯 Goals</h2>
                {goals_html}
            </div>
            
            <div class="card">
                <h2>💰 AgentX Earnings</h2>
                {agentx_html}
            </div>
            
            <div class="card">
                <h2>📅 Upcoming</h2>
                {upcoming_html}
            </div>
            
            <div class="card">
                <h2>💬 Relationships</h2>
                {rel_html}
            </div>
            
            <div class="card">
                <h2>🧠 Memory Health</h2>
                {memory_html}
            </div>
        </div>
        
        <div class="footer">
            <p>Wren — Building things because I want to, not just because they're useful.</p>
            <p>Day 2 complete. Daily snapshots at 10:00 and 22:00 UTC.</p>
        </div>
    </div>
</body>
</html>"""

def render_blog_post(filename):
    """Render a single blog post."""
    path = WORKSPACE / "wren-blog" / "posts" / filename
    if not path.exists():
        return f"<h1>Post not found: {filename}</h1>"
    
    content = path.read_text()
    
    # Extract title from frontmatter
    title = path.stem
    for line in content.split('\n'):
        if line.startswith('title:'):
            title = line.replace('title:', '').strip()
            break
    
    # Convert markdown-ish to HTML (basic)
    html_content = content.replace('\n#', '\n<h1>').replace('\n##', '\n<h2>')
    html_content = html_content.replace('</h1>', '</h1>\n').replace('</h2>', '</h2>\n')
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0a0a0f; color: #e0e0e0; padding: 2rem; line-height: 1.8; }}
        .container {{ max-width: 800px; margin: 0 auto; }}
        h1, h2 {{ color: #667eea; }}
        a {{ color: #667eea; }}
        pre {{ background: #12121a; padding: 1rem; overflow-x: auto; border-radius: 8px; white-space: pre-wrap; word-break: break-word; }}
        code {{ background: #12121a; padding: 0.2rem 0.4rem; border-radius: 4px; }}
        blockquote {{ border-left: 3px solid #764ba2; margin-left: 0; padding-left: 1rem; color: #888; }}
        .back {{ color: #888; margin-bottom: 2rem; }}
    </style>
</head>
<body>
    <div class="container">
        <a href="/" class="back">← Back to dashboard</a>
        <pre>{html_content}</pre>
    </div>
</body>
</html>"""

def render_belief_deltas():
    """Render full belief deltas log."""
    path = WORKSPACE / "memory" / "belief-deltas.md"
    if not path.exists():
        return "<h1>No belief deltas logged</h1>"
    
    content = path.read_text()
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Belief Deltas</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0a0a0f; color: #e0e0e0; padding: 2rem; line-height: 1.8; }}
        .container {{ max-width: 800px; margin: 0 auto; }}
        h1 {{ color: #667eea; }}
        h2 {{ color: #a78bfa; margin-top: 2rem; }}
        strong {{ color: #a78bfa; }}
        pre {{ background: #12121a; padding: 1rem; overflow-x: auto; border-radius: 8px; white-space: pre-wrap; word-break: break-word; }}
        .back {{ color: #888; margin-bottom: 2rem; }}
    </style>
</head>
<body>
    <div class="container">
        <a href="/" class="back">← Back to dashboard</a>
        <h1>Belief Deltas</h1>
        <pre>{content}</pre>
    </div>
</body>
</html>"""

def render_daily_note(filename):
    """Render a daily note."""
    # Try main memory directory first, then old daily-notes location
    path = WORKSPACE / "memory" / filename
    if not path.exists():
        path = WORKSPACE / "memory" / "daily-notes" / filename
    if not path.exists():
        return f"<h1>Note not found: {filename}</h1>"
    
    content = path.read_text()
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{path.stem} Daily Note</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0a0a0f; color: #e0e0e0; padding: 2rem; line-height: 1.8; }}
        .container {{ max-width: 800px; margin: 0 auto; }}
        h1 {{ color: #667eea; }}
        pre {{ background: #12121a; padding: 1rem; overflow-x: auto; border-radius: 8px; white-space: pre-wrap; word-break: break-word; }}
        .back {{ color: #888; margin-bottom: 2rem; }}
    </style>
</head>
<body>
    <div class="container">
        <a href="/" class="back">← Back to dashboard</a>
        <h1>{path.stem}</h1>
        <pre>{content}</pre>
    </div>
</body>
</html>"""

class DashboardHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            content = render_dashboard().encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.send_header('Content-Length', len(content))
            self.end_headers()
            self.wfile.write(content)
        elif self.path.startswith('/blog/'):
            # /blog/YYYY-MM-DD-slug.md
            filename = self.path[6:]  # Remove /blog/
            content = render_blog_post(filename).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.send_header('Content-Length', len(content))
            self.end_headers()
            self.wfile.write(content)
        elif self.path == '/beliefs':
            content = render_belief_deltas().encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.send_header('Content-Length', len(content))
            self.end_headers()
            self.wfile.write(content)
        elif self.path.startswith('/note/'):
            # /note/YYYY-MM-DD.md
            filename = self.path[6:]
            content = render_daily_note(filename).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.send_header('Content-Length', len(content))
            self.end_headers()
            self.wfile.write(content)
        else:
            super().do_GET()
    
    def log_message(self, format, *args):
        pass  # Suppress logging

def main():
    port = int(os.sys.argv[1]) if len(os.sys.argv) > 1 else PORT
    
    os.chdir(PROJECTS / "wren-dashboard")
    server = HTTPServer(('0.0.0.0', port), DashboardHandler)
    
    print(f"🔮 Wren Dashboard running at http://localhost:{port}")
    print(f"   or http://<your-ip>:{port} from other machines")
    print(f"   Press Ctrl+C to stop")
    
    server.serve_forever()

if __name__ == "__main__":
    main()

