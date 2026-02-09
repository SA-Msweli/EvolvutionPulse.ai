"""Plan export service for PDF, JSON, and CSV formats"""

import json
import csv
import logging
from io import BytesIO, StringIO
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from uuid import UUID

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

logger = logging.getLogger(__name__)


class ExportService:
    """Service for exporting plans in multiple formats"""
    
    def __init__(self):
        """Initialize ExportService with default configuration"""
        # Configuration for PDF export
        self.page_size = letter
        self.margin = 0.5 * inch
        self.styles = getSampleStyleSheet()
    
    def export_to_json(self, plan: Dict[str, Any]) -> str:
        """
        Export plan to JSON format.
        
        Requirements:
        - Requirement 10.2: Support JSON format
        - Requirement 10.4: Include all details and metadata
        - Requirement 10.5: Preserve formatting and structure
        
        Args:
            plan: Plan dictionary to export
            
        Returns:
            JSON string representation of the plan
            
        Raises:
            ValueError: If plan is invalid
        """
        if not isinstance(plan, dict):
            raise ValueError("Plan must be a dictionary")
        
        if "id" not in plan:
            raise ValueError("Plan must have an id field")
        
        # Create export structure with all details
        export_data = {
            "export_metadata": {
                "format": "json",
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "version": "1.0",
            },
            "plan": plan,
        }
        
        # Convert to JSON with proper formatting
        json_str = json.dumps(export_data, indent=2, default=str)
        
        return json_str
    
    def export_to_csv(self, plan: Dict[str, Any]) -> str:
        """
        Export plan to CSV format.
        
        CSV structure:
        - Header row with plan metadata
        - Task rows with task details
        - Milestone rows with milestone details
        
        Requirements:
        - Requirement 10.3: Support CSV format
        - Requirement 10.4: Include all details and metadata
        - Requirement 10.5: Preserve formatting and structure
        
        Args:
            plan: Plan dictionary to export
            
        Returns:
            CSV string representation of the plan
            
        Raises:
            ValueError: If plan is invalid
        """
        if not isinstance(plan, dict):
            raise ValueError("Plan must be a dictionary")
        
        if "id" not in plan:
            raise ValueError("Plan must have an id field")
        
        output = StringIO()
        writer = csv.writer(output)
        
        # Write plan metadata header
        writer.writerow(["PLAN EXPORT"])
        writer.writerow(["Plan ID", plan.get("id", "")])
        writer.writerow(["Title", plan.get("title", "")])
        writer.writerow(["Description", plan.get("description", "")])
        writer.writerow(["Status", plan.get("status", "")])
        writer.writerow(["Difficulty Level", plan.get("difficulty_level", "")])
        writer.writerow(["Estimated Duration (days)", plan.get("estimated_duration_days", "")])
        writer.writerow(["Version", plan.get("version", "")])
        writer.writerow(["Exported At", datetime.now(timezone.utc).isoformat()])
        writer.writerow([])  # Blank row
        
        # Write tasks section
        writer.writerow(["TASKS"])
        writer.writerow(["Task Title", "Description", "Duration (days)", "Priority", "Status", "Dependencies"])
        
        tasks = plan.get("tasks", [])
        if isinstance(tasks, dict):
            tasks = list(tasks.values()) if tasks else []
        elif not isinstance(tasks, list):
            tasks = []
        
        for task in tasks:
            if isinstance(task, dict):
                writer.writerow([
                    task.get("title", ""),
                    task.get("description", ""),
                    task.get("duration_days", ""),
                    task.get("priority", ""),
                    task.get("status", ""),
                    ",".join(task.get("dependencies", [])) if isinstance(task.get("dependencies"), list) else "",
                ])
        
        writer.writerow([])  # Blank row
        
        # Write milestones section
        writer.writerow(["MILESTONES"])
        writer.writerow(["Milestone Title", "Description", "Target Date", "Status"])
        
        milestones = plan.get("milestones", [])
        if isinstance(milestones, dict):
            milestones = list(milestones.values()) if milestones else []
        elif not isinstance(milestones, list):
            milestones = []
        
        for milestone in milestones:
            if isinstance(milestone, dict):
                writer.writerow([
                    milestone.get("title", ""),
                    milestone.get("description", ""),
                    milestone.get("target_date", ""),
                    milestone.get("status", ""),
                ])
        
        csv_str = output.getvalue()
        output.close()
        
        return csv_str
    
    def export_to_pdf(self, plan: Dict[str, Any]) -> bytes:
        """
        Export plan to PDF format.
        
        PDF structure:
        - Title page with plan metadata
        - Tasks section with task details
        - Milestones section with milestone details
        - Summary section
        
        Requirements:
        - Requirement 10.1: Support PDF format
        - Requirement 10.4: Include all details and metadata
        - Requirement 10.5: Preserve formatting and structure
        
        Args:
            plan: Plan dictionary to export
            
        Returns:
            PDF bytes
            
        Raises:
            ValueError: If plan is invalid
        """
        if not isinstance(plan, dict):
            raise ValueError("Plan must be a dictionary")
        
        if "id" not in plan:
            raise ValueError("Plan must have an id field")
        
        # Create PDF in memory
        pdf_buffer = BytesIO()
        doc = SimpleDocTemplate(
            pdf_buffer,
            pagesize=letter,
            rightMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
        )
        
        # Container for PDF elements
        elements = []
        
        # Get styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            textColor=colors.HexColor("#1f2937"),
            spaceAfter=12,
            alignment=TA_CENTER,
        )
        
        heading_style = ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#374151"),
            spaceAfter=10,
            spaceBefore=10,
        )
        
        normal_style = ParagraphStyle(
            "CustomNormal",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#4b5563"),
            spaceAfter=6,
        )
        
        # Title
        title = plan.get("title", "Plan Export")
        elements.append(Paragraph(title, title_style))
        elements.append(Spacer(1, 0.2 * inch))
        
        # Plan metadata
        metadata_data = [
            ["Plan ID:", plan.get("id", "")],
            ["Status:", plan.get("status", "")],
            ["Difficulty Level:", plan.get("difficulty_level", "")],
            ["Estimated Duration:", f"{plan.get('estimated_duration_days', '')} days"],
            ["Version:", str(plan.get("version", ""))],
            ["Exported:", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")],
        ]
        
        metadata_table = Table(metadata_data, colWidths=[2 * inch, 4 * inch])
        metadata_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1f2937")),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#e5e7eb")),
        ]))
        
        elements.append(metadata_table)
        elements.append(Spacer(1, 0.3 * inch))
        
        # Description
        if plan.get("description"):
            elements.append(Paragraph("Description", heading_style))
            elements.append(Paragraph(plan.get("description", ""), normal_style))
            elements.append(Spacer(1, 0.2 * inch))
        
        # Tasks section
        elements.append(Paragraph("Tasks", heading_style))
        
        tasks = plan.get("tasks", [])
        if isinstance(tasks, dict):
            tasks = list(tasks.values()) if tasks else []
        elif not isinstance(tasks, list):
            tasks = []
        
        if tasks:
            task_data = [["#", "Task", "Duration", "Priority", "Status"]]
            
            for idx, task in enumerate(tasks, 1):
                if isinstance(task, dict):
                    task_data.append([
                        str(idx),
                        task.get("title", ""),
                        f"{task.get('duration_days', '')} days",
                        task.get("priority", ""),
                        task.get("status", ""),
                    ])
            
            task_table = Table(task_data, colWidths=[0.5 * inch, 2.5 * inch, 1 * inch, 1 * inch, 1 * inch])
            task_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d1d5db")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#e5e7eb")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
            ]))
            
            elements.append(task_table)
        else:
            elements.append(Paragraph("No tasks defined", normal_style))
        
        elements.append(Spacer(1, 0.2 * inch))
        
        # Milestones section
        elements.append(Paragraph("Milestones", heading_style))
        
        milestones = plan.get("milestones", [])
        if isinstance(milestones, dict):
            milestones = list(milestones.values()) if milestones else []
        elif not isinstance(milestones, list):
            milestones = []
        
        if milestones:
            milestone_data = [["#", "Milestone", "Target Date", "Status"]]
            
            for idx, milestone in enumerate(milestones, 1):
                if isinstance(milestone, dict):
                    milestone_data.append([
                        str(idx),
                        milestone.get("title", ""),
                        milestone.get("target_date", ""),
                        milestone.get("status", ""),
                    ])
            
            milestone_table = Table(milestone_data, colWidths=[0.5 * inch, 2.5 * inch, 1.5 * inch, 1.5 * inch])
            milestone_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d1d5db")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#e5e7eb")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
            ]))
            
            elements.append(milestone_table)
        else:
            elements.append(Paragraph("No milestones defined", normal_style))
        
        # Build PDF
        doc.build(elements)
        
        # Get PDF bytes
        pdf_bytes = pdf_buffer.getvalue()
        pdf_buffer.close()
        
        return pdf_bytes
    
    def export_plan(
        self,
        plan: Dict[str, Any],
        format: str = "json",
    ) -> bytes | str:
        """
        Export plan in the specified format.
        
        Requirements:
        - Requirement 10.1: Support PDF format
        - Requirement 10.2: Support JSON format
        - Requirement 10.3: Support CSV format
        - Requirement 10.4: Include all details and metadata
        - Requirement 10.5: Preserve formatting and structure
        
        Args:
            plan: Plan dictionary to export
            format: Export format (pdf, json, csv)
            
        Returns:
            Exported plan as bytes (PDF) or string (JSON, CSV)
            
        Raises:
            ValueError: If format is not supported or plan is invalid
        """
        format_lower = format.lower().strip()
        
        if format_lower == "pdf":
            return self.export_to_pdf(plan)
        elif format_lower == "json":
            return self.export_to_json(plan)
        elif format_lower == "csv":
            return self.export_to_csv(plan)
        else:
            raise ValueError(f"Unsupported export format: {format}. Supported formats: pdf, json, csv")
    
    def get_export_filename(self, plan: Dict[str, Any], format: str) -> str:
        """
        Generate a filename for the exported plan.
        
        Args:
            plan: Plan dictionary
            format: Export format (pdf, json, csv)
            
        Returns:
            Suggested filename for the export
        """
        title = plan.get("title", "plan").replace(" ", "_").lower()
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        format_lower = format.lower().strip()
        if format_lower == "pdf":
            extension = "pdf"
        elif format_lower == "json":
            extension = "json"
        elif format_lower == "csv":
            extension = "csv"
        else:
            extension = "txt"
        
        return f"{title}_{timestamp}.{extension}"
