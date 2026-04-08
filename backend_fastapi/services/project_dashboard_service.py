from sqlalchemy import select, func, desc, or_, and_, case, text
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta, date
from backend_fastapi.models.pm_models import PMProject, PMRequirement, PMDefect, PMSubRequirement
from backend_fastapi.core.constants import (
    ACTIVE_PROJECT_EXCLUDED_STATUSES, 
    RISK_DELAY_THRESHOLD_SLIGHT,
    RISK_LEVEL_NAMES,
    RESOURCE_ALERT_PRIORITIES,
    WEEKDAYS_MAP
)

class ProjectDashboardService:
    @staticmethod
    async def get_quality_trend(db: AsyncSession, start_date_str: str, end_date_str: str, space_ids: list[int] = None):
        try:
            # If space_ids is provided but empty, return empty data immediately (User has no access)
            if space_ids is not None and len(space_ids) == 0:
                return {
                    "xAxis": [],
                    "new_bugs": [],
                    "solved_bugs": []
                }

            start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
            end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
            
            quality_xAxis = []
            quality_new = []
            quality_solved = []
            
            # Calculate number of days
            delta = (end_date - start_date).days
            
            for i in range(delta + 1):
                target_day = start_date + timedelta(days=i)
                # Format: 周一 03/24
                weekday_str = WEEKDAYS_MAP[target_day.weekday()]
                date_str = target_day.strftime("%m/%d")
                quality_xAxis.append(f"{weekday_str} {date_str}")
                
                q_new = select(func.count(PMDefect.defect_id))\
                    .where(func.date(PMDefect.create_time) == target_day)\
                    .where(PMDefect.del_flag == 0)
                
                if space_ids:
                    q_new = q_new.join(PMProject, PMDefect.project_id == PMProject.project_id)\
                        .where(PMProject.space_id.in_(space_ids))

                new_count = await db.scalar(q_new) or 0
                quality_new.append(new_count)
                
                q_solved = select(func.count(PMDefect.defect_id))\
                    .where(PMDefect.status.in_(['Fixed', 'Closed', 'Resolved']))\
                    .where(func.date(PMDefect.update_time) == target_day)\
                    .where(PMDefect.del_flag == 0)

                if space_ids:
                    q_solved = q_solved.join(PMProject, PMDefect.project_id == PMProject.project_id)\
                        .where(PMProject.space_id.in_(space_ids))

                solved_count = await db.scalar(q_solved) or 0
                quality_solved.append(solved_count)
                
            return {
                "xAxis": quality_xAxis,
                "new_bugs": quality_new,
                "solved_bugs": quality_solved
            }
        except Exception as e:
            import traceback
            print(f"Error in get_quality_trend: {str(e)}")
            print(traceback.format_exc())
            return {
                "xAxis": [],
                "new_bugs": [],
                "solved_bugs": []
            }

    @staticmethod
    async def get_dashboard_stats(db: AsyncSession, space_ids: list[int] = None):
        try:
            # If space_ids is provided but empty, return empty data (User has no access)
            if space_ids is not None and len(space_ids) == 0:
                return {
                    "kpi": {
                        "active_projects": 0, "completed_reqs_month": 0, "risk_projects": 0, "avg_cycle_days": 0,
                        "trends": {"active": 0, "completed": 0, "risk": 0, "cycle": 0}
                    },
                    "req_kpi": {
                        "active_requirements": 0, "pending_requirements": 0, "completed_requirements": 0, "delayed_requirements": 0
                    },
                    "risk_distribution": [],
                    "capacity_trend": {"xAxis": [], "series": []},
                    "project_progress": {"projects": [], "completed": [], "ongoing": [], "pending": []},
                    "quality_trend": {"xAxis": [], "new_bugs": [], "solved_bugs": []},
                    "response_metrics": {"avg_response_hours": 0, "avg_delivery_days": 0, "sla_rate": 0}
                }

            now = datetime.now()
            today = now.date()
            start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            # --- 1. KPI Stats ---
            
            # 1.1 Active Projects
            # Based on src/utils/constants.js: Planning, InProgress, Completed, Suspended, Aborted
            # We consider active as not Completed, Aborted, or Suspended
            query_active = select(func.count(PMProject.project_id))\
                .where(PMProject.status.notin_(ACTIVE_PROJECT_EXCLUDED_STATUSES))\
                .where(PMProject.del_flag == 0)
            
            if space_ids:
                query_active = query_active.where(PMProject.space_id.in_(space_ids))

            active_projects_count = await db.scalar(query_active) or 0
                
            # 1.2 Completed Requirements this month (Inc. Sub-reqs)
            # Parent
            query_completed = select(func.count(PMRequirement.req_id))\
                .where(PMRequirement.status == 'Completed')\
                .where(PMRequirement.completed_at >= start_of_month)\
                .where(PMRequirement.del_flag == 0)
            
            if space_ids:
                query_completed = query_completed.join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                    .where(PMProject.space_id.in_(space_ids))

            completed_parent = await db.scalar(query_completed) or 0
            
            # Sub
            query_completed_sub = select(func.count(PMSubRequirement.sub_req_id))\
                .where(PMSubRequirement.status == 'online')\
                .where(PMSubRequirement.completed_at >= start_of_month)\
                .where(PMSubRequirement.del_flag == 0)
            
            if space_ids:
                query_completed_sub = query_completed_sub.join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                    .where(PMProject.space_id.in_(space_ids))

            completed_sub = await db.scalar(query_completed_sub) or 0
            
            completed_reqs_month = completed_parent + completed_sub
                
            # 1.3 Risk Projects
            query_risk = select(func.count(PMProject.project_id))\
                .where(PMProject.end_date < today)\
                .where(PMProject.status.notin_(ACTIVE_PROJECT_EXCLUDED_STATUSES))\
                .where(PMProject.del_flag == 0)

            if space_ids:
                query_risk = query_risk.where(PMProject.space_id.in_(space_ids))

            risk_projects_count = await db.scalar(query_risk) or 0
                
            # 1.4 Avg Cycle Time (Inc. Sub-reqs)
            thirty_days_ago = now - timedelta(days=30)
            
            # Parent
            query_recent_reqs = select(PMRequirement)\
                .where(PMRequirement.status == 'Completed')\
                .where(PMRequirement.completed_at >= thirty_days_ago)\
                .where(PMRequirement.del_flag == 0)

            if space_ids:
                query_recent_reqs = query_recent_reqs.join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                    .where(PMProject.space_id.in_(space_ids))

            result_recent = await db.execute(query_recent_reqs)
            completed_reqs_recent = result_recent.scalars().all()
            
            # Sub
            query_recent_subs = select(PMSubRequirement)\
                .where(PMSubRequirement.status == 'online')\
                .where(PMSubRequirement.completed_at >= thirty_days_ago)\
                .where(PMSubRequirement.del_flag == 0)
            
            if space_ids:
                query_recent_subs = query_recent_subs.join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                    .where(PMProject.space_id.in_(space_ids))

            result_recent_sub = await db.execute(query_recent_subs)
            completed_subs_recent = result_recent_sub.scalars().all()
                
            avg_cycle_days = 0.0
            total_items = len(completed_reqs_recent) + len(completed_subs_recent)
            
            if total_items > 0:
                total_seconds_p = sum([(req.completed_at - req.create_time).total_seconds() for req in completed_reqs_recent if req.create_time and req.completed_at])
                total_seconds_s = sum([(sub.completed_at - sub.create_time).total_seconds() for sub in completed_subs_recent if sub.create_time and sub.completed_at])
                
                avg_cycle_days = round((total_seconds_p + total_seconds_s) / (total_items * 86400), 1)

            # --- 1.5 Requirement KPI Stats ---
            # Active Requirements (Exclude specific parent/sub statuses)
            # Parent
            query_req_active_p = select(func.count(PMRequirement.req_id))\
                .where(PMRequirement.status.notin_(['draft', 'completed', 'closed', 'suspended']))\
                .where(PMRequirement.del_flag == 0)
            if space_ids:
                query_req_active_p = query_req_active_p.join(PMProject, PMRequirement.project_id == PMProject.project_id).where(PMProject.space_id.in_(space_ids))
            req_active_count_p = await db.scalar(query_req_active_p) or 0
            
            # Sub
            query_req_active_s = select(func.count(PMSubRequirement.sub_req_id))\
                .where(PMSubRequirement.status.notin_(['online', 'not_started']))\
                .where(PMSubRequirement.del_flag == 0)
            if space_ids:
                query_req_active_s = query_req_active_s.join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .join(PMProject, PMRequirement.project_id == PMProject.project_id).where(PMProject.space_id.in_(space_ids))
            req_active_count_s = await db.scalar(query_req_active_s) or 0
            
            req_active_count = req_active_count_p + req_active_count_s

            # Pending Requirements
            query_req_pending = select(func.count(PMRequirement.req_id))\
                .where(PMRequirement.status == 'draft')\
                .where(PMRequirement.del_flag == 0)
            if space_ids:
                query_req_pending = query_req_pending.join(PMProject, PMRequirement.project_id == PMProject.project_id).where(PMProject.space_id.in_(space_ids))
            req_pending_count = await db.scalar(query_req_pending) or 0

            # Completed Requirements
            query_req_completed = select(func.count(PMRequirement.req_id))\
                .where(PMRequirement.status.in_(['completed', 'closed', 'Completed']))\
                .where(PMRequirement.del_flag == 0)
            if space_ids:
                query_req_completed = query_req_completed.join(PMProject, PMRequirement.project_id == PMProject.project_id).where(PMProject.space_id.in_(space_ids))
            req_completed_count = await db.scalar(query_req_completed) or 0

            # Delayed Requirements
            query_req_delayed = select(func.count(PMRequirement.req_id))\
                .where(PMRequirement.end_date.isnot(None))\
                .where(
                    or_(
                        and_(PMRequirement.completed_at.isnot(None), func.date(PMRequirement.completed_at) > PMRequirement.end_date),
                        and_(PMRequirement.completed_at.is_(None), today > PMRequirement.end_date)
                    )
                )\
                .where(PMRequirement.del_flag == 0)
            if space_ids:
                query_req_delayed = query_req_delayed.join(PMProject, PMRequirement.project_id == PMProject.project_id).where(PMProject.space_id.in_(space_ids))
            req_delayed_count_p = await db.scalar(query_req_delayed) or 0
            
            # Delayed Sub Requirements
            query_sub_req_delayed = select(func.count(PMSubRequirement.sub_req_id))\
                .where(PMSubRequirement.end_date.isnot(None))\
                .where(
                    or_(
                        and_(PMSubRequirement.completed_at.isnot(None), func.date(PMSubRequirement.completed_at) > PMSubRequirement.end_date),
                        and_(PMSubRequirement.completed_at.is_(None), today > PMSubRequirement.end_date)
                    )
                )\
                .where(PMSubRequirement.del_flag == 0)
            if space_ids:
                query_sub_req_delayed = query_sub_req_delayed.join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .join(PMProject, PMRequirement.project_id == PMProject.project_id).where(PMProject.space_id.in_(space_ids))
            req_delayed_count_s = await db.scalar(query_sub_req_delayed) or 0
            
            req_delayed_count = req_delayed_count_p + req_delayed_count_s

            # --- 2. Risk Distribution ---
            risk_dist = {key: 0 for key in RISK_LEVEL_NAMES.keys()}
            
            query_projects = select(PMProject).where(PMProject.status.notin_(ACTIVE_PROJECT_EXCLUDED_STATUSES)).where(PMProject.del_flag == 0)
            
            if space_ids:
                query_projects = query_projects.where(PMProject.space_id.in_(space_ids))
            
            result_projects = await db.execute(query_projects)
            active_projects = result_projects.scalars().all()
            
            for p in active_projects:
                if p.priority in RESOURCE_ALERT_PRIORITIES:
                    risk_dist["resource"] += 1
                    continue
                if not p.end_date:
                    risk_dist["normal"] += 1
                    continue
                if p.end_date >= today:
                    risk_dist["normal"] += 1
                else:
                    delay_days = (today - p.end_date).days
                    if delay_days <= RISK_DELAY_THRESHOLD_SLIGHT:
                        risk_dist["slight"] += 1
                    else:
                        risk_dist["serious"] += 1

            # --- 3. Capacity Trend ---
            capacity_xAxis = []
            capacity_series = []
            
            for i in range(5, -1, -1):
                target_date = today.replace(day=1)
                year = target_date.year
                month = target_date.month - i
                while month <= 0:
                    month += 12
                    year -= 1
                
                current_month_start = date(year, month, 1)
                if month == 12:
                    next_month_start = date(year + 1, 1, 1)
                else:
                    next_month_start = date(year, month + 1, 1)
                    
                month_label = f"{month}月"
                capacity_xAxis.append(month_label)
                
                start_dt = datetime.combine(current_month_start, datetime.min.time())
                end_dt = datetime.combine(next_month_start, datetime.min.time())
                
                # Parent
                query_cap = select(func.count(PMRequirement.req_id))\
                    .where(PMRequirement.status == 'Completed')\
                    .where(PMRequirement.completed_at >= start_dt)\
                    .where(PMRequirement.completed_at < end_dt)\
                    .where(PMRequirement.del_flag == 0)

                if space_ids:
                    query_cap = query_cap.join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                        .where(PMProject.space_id.in_(space_ids))

                count_p = await db.scalar(query_cap) or 0
                
                # Sub
                query_cap_sub = select(func.count(PMSubRequirement.sub_req_id))\
                    .where(PMSubRequirement.status == 'online')\
                    .where(PMSubRequirement.completed_at >= start_dt)\
                    .where(PMSubRequirement.completed_at < end_dt)\
                    .where(PMSubRequirement.del_flag == 0)

                if space_ids:
                    query_cap_sub = query_cap_sub.join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                        .join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                        .where(PMProject.space_id.in_(space_ids))

                count_s = await db.scalar(query_cap_sub) or 0
                
                capacity_series.append(count_p + count_s)

            # --- 4. Key Project Progress ---
            # NOTE: Removed .join for PMRequirement immediate if we filter first, but here we count.
            # We filter Projects first, then count requirements. 
            # The join(PMRequirement) is part of result.
            
            query_top = select(PMProject.project_id, PMProject.project_name, func.count(PMRequirement.req_id).label('req_count'))\
                .join(PMRequirement, PMProject.project_id == PMRequirement.project_id)\
                .where(PMProject.status.notin_(ACTIVE_PROJECT_EXCLUDED_STATUSES))\
                .where(PMProject.del_flag == 0)\
                .where(PMRequirement.del_flag == 0)
            
            if space_ids:
                query_top = query_top.where(PMProject.space_id.in_(space_ids))
                
            query_top = query_top.group_by(PMProject.project_id, PMProject.project_name)\
                .order_by(desc('req_count'))\
                .limit(5)
            
            result_top = await db.execute(query_top)
            top_projects = result_top.all()
                
            progress_data = {"projects": [], "completed": [], "ongoing": [], "pending": []}
            
            for pid, pname, _ in top_projects:
                progress_data["projects"].append(pname)
                
                # Completed
                q_completed = select(func.count(PMRequirement.req_id))\
                    .where(PMRequirement.project_id == pid, PMRequirement.status == 'Completed')\
                    .where(PMRequirement.del_flag == 0)
                c_p = await db.scalar(q_completed) or 0
                
                q_completed_sub = select(func.count(PMSubRequirement.sub_req_id))\
                    .join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .where(PMRequirement.project_id == pid, PMSubRequirement.status == 'online')\
                    .where(PMSubRequirement.del_flag == 0)
                c_s = await db.scalar(q_completed_sub) or 0
                
                # Ongoing
                q_ongoing = select(func.count(PMRequirement.req_id))\
                    .where(PMRequirement.project_id == pid, PMRequirement.status.in_(['Processing', 'Developing', 'Testing', 'In Progress']))\
                    .where(PMRequirement.del_flag == 0)
                o_p = await db.scalar(q_ongoing) or 0
                
                q_ongoing_sub = select(func.count(PMSubRequirement.sub_req_id))\
                    .join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .where(PMRequirement.project_id == pid, PMSubRequirement.status.in_(['testing', 'accepting']))\
                    .where(PMSubRequirement.del_flag == 0)
                o_s = await db.scalar(q_ongoing_sub) or 0
                
                # Pending
                q_pending = select(func.count(PMRequirement.req_id))\
                    .where(PMRequirement.project_id == pid, PMRequirement.status.in_(['Pending', 'New', 'Planned']))\
                    .where(PMRequirement.del_flag == 0)
                p_p = await db.scalar(q_pending) or 0
                
                q_pending_sub = select(func.count(PMSubRequirement.sub_req_id))\
                    .join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .where(PMRequirement.project_id == pid, PMSubRequirement.status == 'not_started')\
                    .where(PMSubRequirement.del_flag == 0)
                p_s = await db.scalar(q_pending_sub) or 0
                    
                progress_data["completed"].append(c_p + c_s)
                progress_data["ongoing"].append(o_p + o_s)
                progress_data["pending"].append(p_p + p_s)

            # --- 5. Quality Trend (Legacy support if still called elsewhere) ---
            quality_xAxis = []
            quality_new = []
            quality_solved = []
            
            for i in range(6, -1, -1):
                target_day = today - timedelta(days=i)
                weekday_str = WEEKDAYS_MAP[target_day.weekday()]
                date_str = target_day.strftime("%m/%d")
                quality_xAxis.append(f"{weekday_str} {date_str}")
                
                q_new = select(func.count(PMDefect.defect_id))\
                    .where(func.date(PMDefect.create_time) == target_day)\
                    .where(PMDefect.del_flag == 0)

                if space_ids:
                    q_new = q_new.join(PMProject, PMDefect.project_id == PMProject.project_id)\
                        .where(PMProject.space_id.in_(space_ids))

                new_count = await db.scalar(q_new) or 0
                quality_new.append(new_count)
                
                q_solved = select(func.count(PMDefect.defect_id))\
                    .where(PMDefect.status.in_(['Fixed', 'Closed', 'Resolved']))\
                    .where(func.date(PMDefect.update_time) == target_day)\
                    .where(PMDefect.del_flag == 0)

                if space_ids:
                    q_solved = q_solved.join(PMProject, PMDefect.project_id == PMProject.project_id)\
                        .where(PMProject.space_id.in_(space_ids))

                solved_count = await db.scalar(q_solved) or 0
                quality_solved.append(solved_count)

            # --- 6. SLA Rate ---
            # Parent
            query_sla = select(PMRequirement)\
                .where(PMRequirement.status == 'Completed')\
                .where(PMRequirement.end_date.isnot(None))\
                .where(PMRequirement.completed_at.isnot(None))\
                .where(PMRequirement.del_flag == 0)

            if space_ids:
                query_sla = query_sla.join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                    .where(PMProject.space_id.in_(space_ids))

            result_sla = await db.execute(query_sla)
            completed_reqs_sla = result_sla.scalars().all()
            
            # Sub
            query_sla_sub = select(PMSubRequirement)\
                .where(PMSubRequirement.status == 'online')\
                .where(PMSubRequirement.end_date.isnot(None))\
                .where(PMSubRequirement.completed_at.isnot(None))\
                .where(PMSubRequirement.del_flag == 0)

            if space_ids:
                query_sla_sub = query_sla_sub.join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
                    .join(PMProject, PMRequirement.project_id == PMProject.project_id)\
                    .where(PMProject.space_id.in_(space_ids))

            result_sla_sub = await db.execute(query_sla_sub)
            completed_subs_sla = result_sla_sub.scalars().all()
            
            sla_rate = 100.0
            total_sla_items = len(completed_reqs_sla) + len(completed_subs_sla)
            
            if total_sla_items > 0:
                met_sla_count_p = sum([1 for r in completed_reqs_sla if r.completed_at.date() <= r.end_date])
                met_sla_count_s = sum([1 for r in completed_subs_sla if r.completed_at.date() <= r.end_date])
                sla_rate = round(((met_sla_count_p + met_sla_count_s) / total_sla_items) * 100, 1)

            return {
                "kpi": {
                    "active_projects": active_projects_count,
                    "completed_reqs_month": completed_reqs_month,
                    "risk_projects": risk_projects_count,
                    "avg_cycle_days": avg_cycle_days,
                    "trends": {
                        "active": 0, 
                        "completed": 0,
                        "risk": 0,
                        "cycle": 0
                    }
                },
                "req_kpi": {
                    "active_requirements": req_active_count,
                    "pending_requirements": req_pending_count,
                    "completed_requirements": req_completed_count,
                    "delayed_requirements": req_delayed_count
                },
                "risk_distribution": [
                    { "value": risk_dist["normal"], "name": RISK_LEVEL_NAMES["normal"] },
                    { "value": risk_dist["slight"], "name": RISK_LEVEL_NAMES["slight"] },
                    { "value": risk_dist["serious"], "name": RISK_LEVEL_NAMES["serious"] },
                    { "value": risk_dist["resource"], "name": RISK_LEVEL_NAMES["resource"] }
                ],
                "capacity_trend": {
                    "xAxis": capacity_xAxis,
                    "series": capacity_series
                },
                "project_progress": progress_data,
                "quality_trend": {
                    "xAxis": quality_xAxis,
                    "new_bugs": quality_new,
                    "solved_bugs": quality_solved
                },
                "response_metrics": {
                    "avg_response_hours": 4.2, 
                    "avg_delivery_days": avg_cycle_days,
                    "sla_rate": sla_rate
                }
            }
        except Exception as e:
            import traceback
            print(f"Error in get_dashboard_stats: {str(e)}")
            print(traceback.format_exc())
            # Return empty structure to avoid 500 error crashing frontend
            return {
                "kpi": {
                    "active_projects": 0, "completed_reqs_month": 0, "risk_projects": 0, "avg_cycle_days": 0,
                    "trends": {"active": 0, "completed": 0, "risk": 0, "cycle": 0}
                },
                "req_kpi": {
                    "active_requirements": 0, "pending_requirements": 0, "completed_requirements": 0, "delayed_requirements": 0
                },
                "risk_distribution": [],
                "capacity_trend": {"xAxis": [], "series": []},
                "project_progress": {"projects": [], "completed": [], "ongoing": [], "pending": []},
                "quality_trend": {"xAxis": [], "new_bugs": [], "solved_bugs": []},
                "response_metrics": {"avg_response_hours": 0, "avg_delivery_days": 0, "sla_rate": 0}
            }
